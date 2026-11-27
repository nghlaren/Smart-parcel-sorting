# config.py

# ── Camera ────────────────────────────────────────────────
CAMERA_INDEX  = 0
CAMERA_WIDTH  = 640
CAMERA_HEIGHT = 480

# ── YOLOv8 ───────────────────────────────────────────────
MODEL_PATH  = "best_v2.pt"
CONFIDENCE  = 0.7

# ── Tracker ──────────────────────────────────────────────
MAX_DISAPPEARED = 15

# Voting — chờ N frame nhất quán trước khi ra quyết định
VOTE_WINDOW  = 6   # rolling window
VOTE_CONFIRM = 4   # cần 4/6 frame cùng class → xác nhận

# ── Phân loại class → khay ───────────────────────────────
GATE1_CLASSES = {"damaged_box", "transparent_box", "white_zip_bag"}
GATE2_CLASSES = {"red_box", "yellow_box"}
PASS_CLASSES  = {"square_box", "long_rect_box"}

# ── Serial (Arduino) ─────────────────────────────────────
SERIAL_PORT     = "/dev/ttyACM0"
SERIAL_BAUDRATE = 9600

# ── Stream MJPEG ─────────────────────────────────────────
STREAM_FPS          = 10
STREAM_JPEG_QUALITY = 70
STREAM_IP           = "127.0.0.1"

# ── Nút nhấn GPIO (BCM numbering) ────────────────────────
BTN_START_PIN = 17   # GPIO17 — nút START - pin 11 (GND 14)
BTN_STOP_PIN  = 27   # GPIO27 — nút STOP    - pin 13 (GND 20)
BTN_RESET_PIN = 22   # GPIO22 — nút RESET - pin 15 (GND 30)

# ── OLED I2C (SSD1306 128x64) ────────────────────────────
OLED_I2C_PORT    = 1       # /dev/i2c-1
OLED_I2C_ADDRESS = 0x3C    # địa chỉ phổ biến nhất
OLED_WIDTH       = 128
OLED_HEIGHT      = 64

