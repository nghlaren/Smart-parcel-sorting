# display_controller.py
# Điều khiển màn hình OLED SSD1306 128x64 qua I2C
# Thư viện: luma.oled  →  pip install luma.oled --break-system-packages

import threading
import time
from luma.core.interface.serial import i2c
from luma.oled.device import ssd1306
from luma.core.render import canvas
from PIL import ImageFont
import config


class DisplayController:
    """
    Hiển thị trạng thái hệ thống lên OLED 128x64.

    Layout (5 dòng):
    ┌────────────────────────┐
    │  [ RUNNING ]           │  ← trạng thái
    │  Tong:  47             │  ← tổng vật đã xử lý
    │  Loai:  12             │  ← tổng bị loại (gate1 + gate2)
    │  G1: 8     G2: 4       │  ← chi tiết từng gate
    │  Pass:  27             │  ← số vật qua
    └────────────────────────┘
    """

    def __init__(self, stats: dict, state_ref: dict):
        """
        stats     : dict dùng chung với main — {"total", "gate1", "gate2", "passed"}
        state_ref : dict dùng chung với main — {"state": "READY" | "RUNNING" | "STOPPED"}
        """
        self.stats     = stats
        self.state_ref = state_ref
        self._stop_evt = threading.Event()

        # Khởi tạo thiết bị OLED
        serial = i2c(port=config.OLED_I2C_PORT, address=config.OLED_I2C_ADDRESS)
        self.device = ssd1306(serial,
                               width=config.OLED_WIDTH,
                               height=config.OLED_HEIGHT)

        # Font — thử DejaVu trước, fallback về bitmap mặc định
        try:
            self.font       = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
            self.font_bold  = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 12)
        except OSError:
            self.font      = ImageFont.load_default()
            self.font_bold = self.font

    # ── Render 1 frame lên OLED ───────────────────────────
    def _render(self):
        state    = self.state_ref.get("state", "READY")
        total    = self.stats.get("total",  0)
        gate1    = self.stats.get("gate1",  0)
        gate2    = self.stats.get("gate2",  0)
        passed   = self.stats.get("passed", 0)
        rejected = gate1 + gate2

        with canvas(self.device) as draw:
            # Dòng 1 — trạng thái (in đậm, căn giữa)
            state_text = f"[ {state} ]"
            bbox = draw.textbbox((0, 0), state_text, font=self.font_bold)
            w = bbox[2] - bbox[0]
            draw.text(((128 - w) // 2, 0), state_text,
                      font=self.font_bold, fill="white")

            # Dòng 2–5
            draw.text((0, 14), f"Tong:  {total}",
                      font=self.font, fill="white")
            draw.text((0, 26), f"Loai:  {rejected}",
                      font=self.font, fill="white")
            draw.text((0, 38), f"G1: {gate1}     G2: {gate2}",
                      font=self.font, fill="white")
            draw.text((0, 50), f"Pass:  {passed}",
                      font=self.font, fill="white")

    # ── Hiển thị màn hình khởi động ───────────────────────
    def show_boot(self):
        with canvas(self.device) as draw:
            draw.text((20,  8), "Conveyor",  font=self.font_bold, fill="white")
            draw.text((16, 22), "Detection", font=self.font_bold, fill="white")
            draw.text(( 8, 40), "Dang khoi dong...", font=self.font, fill="white")

    # ── Thread cập nhật định kỳ ───────────────────────────
    def start(self):
        self.show_boot()
        time.sleep(1.5)

        def _loop():
            while not self._stop_evt.is_set():
                try:
                    self._render()
                except Exception as e:
                    print(f"[OLED] Lỗi render: {e}")
                time.sleep(0.5)

        t = threading.Thread(target=_loop, daemon=True)
        t.start()
        print("[OLED] Màn hình khởi động.")

    # ── Tắt màn hình ─────────────────────────────────────
    def stop(self):
        self._stop_evt.set()
        try:
            self.device.cleanup()
        except Exception:
            pass
