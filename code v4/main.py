import cv2
import threading
import time
from flask import Flask, Response
import lgpio
from detector import Detector
from tracker import CentroidTracker
from arduino_controller import ArduinoController
from display_controller import DisplayController
import config

# ── Trạng thái hệ thống (dùng chung giữa các thread) ──────
system_state = {"state": "READY"}   # READY | RUNNING | STOPPED
stats_lock   = threading.Lock()
stats = {
    "total":  0,   # tổng vật đã xử lý (stable + confirmed)
    "gate1":  0,   # bị loại tại gate 1
    "gate2":  0,   # bị loại tại gate 2
    "passed": 0,   # đi qua bình thường
}

running_event = threading.Event()   # set = đang chạy, clear = tạm dừng

# ── Khởi tạo các module ───────────────────────────────────
app      = Flask(__name__)
detector = Detector(model_path=config.MODEL_PATH, confidence=config.CONFIDENCE)
tracker  = CentroidTracker(
    max_disappeared=config.MAX_DISAPPEARED,
    vote_window=config.VOTE_WINDOW,
    vote_confirm=config.VOTE_CONFIRM,
)
arduino  = ArduinoController()
display  = DisplayController(stats=stats, state_ref=system_state)

cap = cv2.VideoCapture(config.CAMERA_INDEX, cv2.CAP_V4L2)
cap.set(cv2.CAP_PROP_FRAME_WIDTH,  config.CAMERA_WIDTH)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

# Shared stream
_stream_frame = None
_stream_lock  = threading.Lock()
processed_ids = set()


# ── Xử lý nút nhấn ───────────────────────────────────────
def on_start():
    """Nút START: bắt đầu nhận diện và điều khiển băng tải."""
    if system_state["state"] == "RUNNING":
        return
    system_state["state"] = "RUNNING"
    running_event.set()
    arduino.send("START_CONVEYOR")
    print("[BTN] START → Hệ thống đang chạy.")

def on_stop():
    """Nút STOP: tạm dừng nhận diện, giữ nguyên số liệu."""
    if system_state["state"] == "STOPPED":
        return
    system_state["state"] = "STOPPED"
    running_event.clear()
    arduino.send("STOP_CONVEYOR")
    print("[BTN] STOP → Hệ thống tạm dừng.")

def on_reset():
    """Nút RESET: xóa số liệu, về trạng thái READY cho lượt demo mới."""
    system_state["state"] = "READY"
    running_event.clear()
    arduino.send("STOP_CONVEYOR")
    arduino.reset()

    # Xóa toàn bộ số liệu
    with stats_lock:
        stats["total"]  = 0
        stats["gate1"]  = 0
        stats["gate2"]  = 0
        stats["passed"] = 0

    processed_ids.clear()
    tracker.__init__(
        max_disappeared=config.MAX_DISAPPEARED,
        vote_window=config.VOTE_WINDOW,
        vote_confirm=config.VOTE_CONFIRM,
    )
    print("[BTN] RESET → Xóa số liệu, sẵn sàng lượt mới.")


# ── Nút nhấn dùng lgpio trực tiếp ─────────────────────────
# Wiring: mỗi nút nối giữa GPIO và GND. Vì vậy dùng pull-up nội bộ,
# trạng thái thả nút = 1, nhấn nút = 0. Ta bắt cạnh xuống 1 → 0.
GPIO_CHIP = getattr(config, "GPIO_CHIP", 0)
BTN_POLL_INTERVAL = 0.01          # 10 ms
BTN_BOUNCE_TIME = 0.05            # 50 ms

_button_stop_evt = threading.Event()
_button_thread = None
_gpio_handle = None


def setup_buttons():
    """Khởi tạo 3 nút START/STOP/RESET bằng lgpio, không dùng gpiozero."""
    global _gpio_handle, _button_thread

    buttons = {
        config.BTN_START_PIN: ("START", on_start),
        config.BTN_STOP_PIN:  ("STOP",  on_stop),
        config.BTN_RESET_PIN: ("RESET", on_reset),
    }

    try:
        _gpio_handle = lgpio.gpiochip_open(GPIO_CHIP)

        # pull-up nội bộ: nút nhấn kéo chân GPIO xuống GND
        pull_up_flag = getattr(lgpio, "SET_PULL_UP", 32)
        for pin in buttons:
            lgpio.gpio_claim_input(_gpio_handle, pin, pull_up_flag)

    except Exception as e:
        print(f"[BTN] Không khởi tạo được GPIO bằng lgpio: {e}")
        print("[BTN] Kiểm tra: chạy bằng sudo hoặc thêm user vào nhóm gpio; kiểm tra GPIO_CHIP trong config.py.")
        raise

    last_level = {}
    last_press_time = {}
    for pin in buttons:
        try:
            last_level[pin] = lgpio.gpio_read(_gpio_handle, pin)
        except Exception:
            last_level[pin] = 1
        last_press_time[pin] = 0.0

    def _button_loop():
        while not _button_stop_evt.is_set():
            now = time.monotonic()

            for pin, (name, callback) in buttons.items():
                try:
                    level = lgpio.gpio_read(_gpio_handle, pin)
                except Exception as e:
                    print(f"[BTN] Lỗi đọc GPIO{pin}: {e}")
                    continue

                # Nhấn nút khi chuyển từ HIGH sang LOW do đang dùng pull-up.
                if last_level[pin] == 1 and level == 0:
                    if now - last_press_time[pin] >= BTN_BOUNCE_TIME:
                        last_press_time[pin] = now
                        try:
                            callback()
                        except Exception as e:
                            print(f"[BTN] Lỗi xử lý nút {name}: {e}")

                last_level[pin] = level

            time.sleep(BTN_POLL_INTERVAL)

    _button_thread = threading.Thread(target=_button_loop, daemon=True)
    _button_thread.start()

    print(f"[BTN] Đã khởi tạo nút bằng lgpio trên gpiochip{GPIO_CHIP}.")
    print(f"[BTN] START=GPIO{config.BTN_START_PIN}, STOP=GPIO{config.BTN_STOP_PIN}, RESET=GPIO{config.BTN_RESET_PIN}")


def cleanup_buttons():
    """Dừng thread đọc nút và đóng gpiochip."""
    global _gpio_handle

    _button_stop_evt.set()

    if _button_thread is not None and _button_thread.is_alive():
        _button_thread.join(timeout=1.0)

    if _gpio_handle is not None:
        try:
            lgpio.gpiochip_close(_gpio_handle)
        except Exception:
            pass
        _gpio_handle = None


# ── Helper: build info từ YOLO detection ──────────────────
def build_info(class_name: str, confidence: float) -> dict:
    if class_name in config.GATE1_CLASSES:
        decision = "gate1"
    elif class_name in config.GATE2_CLASSES:
        decision = "gate2"
    else:
        decision = "pass"
    return {
        "class":      class_name,
        "confidence": confidence,
        "decision":   decision,
    }


# ── Màu hiển thị theo quyết định ──────────────────────────
def decision_color(decision, stable):
    if not stable:
        return (0, 200, 255)   # cam — chưa xác định
    if decision == "pass":
        return (0, 255, 0)     # xanh lá
    if decision == "gate1":
        return (0, 0, 255)     # đỏ
    return (255, 0, 0)         # xanh dương — gate2


# ── Luồng inference ───────────────────────────────────────
def process_loop():
    global _stream_frame

    while True:
        # Chờ khi hệ thống ở trạng thái RUNNING
        if not running_event.is_set():
            # Hiển thị frame tĩnh kèm trạng thái khi dừng
            ret, frame = cap.read()
            if ret:
                label = system_state["state"]
                cv2.putText(frame, f"[{label}]", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 200, 255), 2)
                with _stream_lock:
                    _stream_frame = frame.copy()
            time.sleep(0.1)
            continue

        ret, frame = cap.read()
        if not ret:
            time.sleep(0.01)
            continue

        # YOLO detect
        detections = detector.detect(frame)

        # Build classified list
        classified = []
        for det in detections:
            info = build_info(det["class"], det["confidence"])
            classified.append({"bbox": det["bbox"], "info": info})

            # Vẽ bbox lên frame
            x1, y1, x2, y2 = det["bbox"]
            color = decision_color(info["decision"], False)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame,
                        f"{det['class']} {det['confidence']:.2f}",
                        (x1, y1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

        # Track
        tracked = tracker.update(classified)

        # Ra quyết định
        for obj_id, obj in tracked.items():
            if obj_id in processed_ids:
                continue
            if not obj["stable"]:
                continue

            info     = obj["info"]
            decision = info["decision"]
            cx, cy   = obj["centroid"]

            print(f"[ID {obj_id}] class={info['class']}  "
                  f"conf={info['confidence']:.2f}  → {decision.upper()}")

            # Cập nhật thống kê
            with stats_lock:
                stats["total"] += 1
                if decision == "gate1":
                    stats["gate1"] += 1
                    arduino.reject_gate1()
                elif decision == "gate2":
                    stats["gate2"] += 1
                    arduino.reject_gate2()
                else:
                    stats["passed"] += 1

            # Vẽ nhãn quyết định
            color = decision_color(decision, True)
            cv2.circle(frame, (cx, cy), 6, color, -1)
            cv2.putText(frame,
                        f"ID{obj_id} {decision.upper()}",
                        (cx - 40, cy - 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

            processed_ids.add(obj_id)

        # Overlay số liệu lên stream frame
        with stats_lock:
            t = stats["total"]; g1 = stats["gate1"]
            g2 = stats["gate2"]; ps = stats["passed"]
        cv2.putText(frame, f"Tong:{t}  G1:{g1}  G2:{g2}  Pass:{ps}",
                    (4, config.CAMERA_HEIGHT - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)

        # Cập nhật stream
        with _stream_lock:
            _stream_frame = frame.copy()


# ── Flask stream ──────────────────────────────────────────
def _generate():
    encode_params = [cv2.IMWRITE_JPEG_QUALITY, config.STREAM_JPEG_QUALITY]
    while True:
        with _stream_lock:
            f = _stream_frame
        if f is None:
            time.sleep(0.02)
            continue
        ok, buf = cv2.imencode('.jpg', f, encode_params)
        if not ok:
            continue
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buf.tobytes() + b'\r\n')
        time.sleep(1.0 / config.STREAM_FPS)


@app.route('/video')
def video():
    return Response(_generate(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/')
def index():
    return (f'<html><body style="background:#111;margin:0">'
            f'<img src="/video" style="max-width:100%"></body></html>')


# ── Entry point ───────────────────────────────────────────
if __name__ == '__main__':
    # Khởi động màn hình OLED
    display.start()

    # Đăng ký nút nhấn GPIO bằng lgpio trực tiếp
    setup_buttons()

    # Khởi động luồng inference
    t = threading.Thread(target=process_loop, daemon=True)
    t.start()

    print(f"\n{'='*50}")
    print(f"  Hệ thống sẵn sàng!")
    print(f"  Nhấn START để bắt đầu.")
    print(f"  Stream (tùy chọn): http://{config.STREAM_IP}:5000")
    print(f"  Ctrl+C để thoát")
    print(f"{'='*50}\n")

    try:
        app.run(host='0.0.0.0', port=5000, threaded=True)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup_buttons()
        display.stop()
        arduino.close()
        cap.release()
        print("Đã tắt hệ thống.")
