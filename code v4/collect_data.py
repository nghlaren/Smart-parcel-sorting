import cv2
import numpy as np
import argparse
import time
from datetime import datetime
from pathlib import Path
from flask import Flask, Response
from threading import Thread
from sshkeyboard import listen_keyboard  # <-- dùng cái này thay vì keyboard

# ====================== CẤU HÌNH ======================
DEFAULT_OUTPUT      = "dataset/images"
DEFAULT_INTERVAL    = 0.8
DEFAULT_SIM_THRESH  = 0.88
CAMERA_INDEX        = -1
CAMERA_WIDTH        = 640
CAMERA_HEIGHT       = 480
BLUR_THRESHOLD      = 70.0

app = Flask(__name__)
cap = None
frame_to_stream = None

# ====================== FLASK STREAM ======================
def generate():
    global frame_to_stream
    while True:
        if frame_to_stream is not None:
            _, buffer = cv2.imencode('.jpg', frame_to_stream)
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
        else:
            time.sleep(0.05)

@app.route('/video')
def video():
    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')

# ====================== HÀM HỖ TRỢ ======================
def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--output", default=DEFAULT_OUTPUT)
    p.add_argument("--interval", type=float, default=DEFAULT_INTERVAL)
    p.add_argument("--sim-threshold", type=float, default=DEFAULT_SIM_THRESH)
    return p.parse_args()

def is_blurry(gray, threshold=BLUR_THRESHOLD):
    return cv2.Laplacian(gray, cv2.CV_64F).var() < threshold

def histogram_similarity(gray1, gray2):
    h1 = cv2.calcHist([gray1], [0], None, [64], [0, 256])
    h2 = cv2.calcHist([gray2], [0], None, [64], [0, 256])
    cv2.normalize(h1, h1)
    cv2.normalize(h2, h2)
    return cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL)

def save_image(frame, output_dir):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    name = f"img_{ts}.jpg"
    path = output_dir / name
    cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return name

def try_capture(frame, gray, output_dir, sim_threshold):
    global count, last_gray

    if is_blurry(gray):
        return False

    if last_gray is not None:
        sim = histogram_similarity(gray, last_gray)
        if sim > sim_threshold:
            return False

    name = save_image(frame, output_dir)
    count += 1
    last_gray = gray.copy()
    print(f"✅ Đã lưu: {name}  |  Tổng: {count} ảnh")
    return True

# ====================== XỬ LÝ PHÍM ======================
def on_key_press(key):
    global auto_mode, interval, count, last_auto_time, output_dir, args, cap

    k = str(key).lower()

    if k == 'a':
        auto_mode = not auto_mode
        print(f"→ Auto Mode: {'ON ✅' if auto_mode else 'OFF ❌'}")

    elif k == ' ':          # SPACE - Chụp thủ công
        ret, frame = cap.read()
        if ret:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if try_capture(frame, gray, output_dir, args.sim_threshold):
                print(f"📸 Chụp thủ công → Tổng: {count} ảnh")
            else:
                print("⏭️  Skip (ảnh mờ hoặc trùng lặp)")

    elif k in ['+', '=']:
        interval = min(3.0, interval + 0.2)
        print(f"⏱️ Interval: {interval:.1f}s")

    elif k == '-':
        interval = max(0.3, interval - 0.2)
        print(f"⏱️ Interval: {interval:.1f}s")

    elif k in ['q', 'esc', '\x1b']:   # ESC
        print("Nhấn Ctrl + C để thoát chương trình.")

# ====================== MAIN ======================
def main():
    global cap, frame_to_stream, count, last_gray, auto_mode, interval, output_dir, args, last_auto_time

    args = parse_args()
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

    if not cap.isOpened():
        print("Không mở được camera!")
        return

    print(f"Camera OK — Lưu ảnh vào: {output_dir.resolve()}")
    print(f"Truy cập realtime: http://127.0.0.1:5000/video")
    print("Nhấn phím **A** để BẬT / TẮT Auto Mode")
    print("Nhấn **ESC** để dừng chương trình\n")

    count = 0
    auto_mode = False
    interval = args.interval
    last_auto_time = 0.0
    last_gray = None

    # Khởi động Flask
    flask_thread = Thread(target=app.run, kwargs={'host':'0.0.0.0', 'port':5000, 'debug':False})
    flask_thread.daemon = True
    flask_thread.start()

    # Khởi động lắng nghe phím (chạy song song với vòng lặp camera)
    listen_thread = Thread(target=listen_keyboard, kwargs={'on_press': on_key_press})
    listen_thread.daemon = True
    listen_thread.start()

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            now = time.time()

            # Auto capture
            if auto_mode and (now - last_auto_time) >= interval:
                if try_capture(frame, gray, output_dir, args.sim_threshold):
                    last_auto_time = now
                else:
                    last_auto_time = now

            # Chuẩn bị frame stream
            display = frame.copy()
            cv2.putText(display, f"Saved: {count}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            cv2.putText(display, f"Auto: {'ON' if auto_mode else 'OFF'}", (10, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

            frame_to_stream = display.copy()

            time.sleep(0.01)   # giảm CPU

    except KeyboardInterrupt:
        print("\nDừng chương trình...")
    finally:
        if cap is not None:
            cap.release()
        print(f"Hoàn thành! Tổng cộng lưu {count} ảnh.")

if __name__ == "__main__":
    main()
