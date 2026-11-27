# arduino_controller.py
import serial
import time
import config


class ArduinoController:
    def __init__(self):
        print("Đang kết nối Arduino...")
        self.ser = serial.Serial(
            config.SERIAL_PORT,
            config.SERIAL_BAUDRATE,
            timeout=1
        )
        time.sleep(2)  # Chờ Arduino reset

        # Xác nhận Arduino sẵn sàng
        response = self.ser.readline().decode().strip()
        if response == "READY":
            print("Kết nối Arduino thành công!")
        else:
            print(f"Arduino phản hồi: '{response}' (tiếp tục...)")

    def send(self, command: str):
        """Gửi lệnh xuống Arduino."""
        try:
            self.ser.write((command + "\n").encode())
        except Exception as e:
            print(f"[Arduino] Lỗi gửi lệnh '{command}': {e}")

    def reject_gate1(self):
        """Gạt khay 1 — damaged, transparent, white_zip_bag."""
        self.send("GATE1")
        print("[Arduino] → GATE1")

    def reject_gate2(self):
        """Gạt khay 2 — red_box, yellow_box."""
        self.send("GATE2")
        print("[Arduino] → GATE2")

    def reset(self):
        """Reset cả 2 servo về vị trí nghỉ."""
        self.send("RESET")

    def ping(self) -> bool:
        """Kiểm tra kết nối còn sống không."""
        try:
            self.send("PING")
            resp = self.ser.readline().decode().strip()
            return resp == "PONG"
        except Exception:
            return False

    def close(self):
        if self.ser.is_open:
            self.reset()
            time.sleep(0.5)
            self.ser.close()
            print("[Arduino] Đã đóng kết nối.")
