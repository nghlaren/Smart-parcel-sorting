# Smart Parcel Sorting System

**Hệ thống phân loại bưu kiện thông minh sử dụng xử lý ảnh và deep learning**

Tôi xây dựng mô hình phân loại bưu kiện trên băng chuyền bằng camera USB, Raspberry Pi 5 và YOLOv8. Kết quả nhận diện được gửi qua Serial tới Arduino Uno để điều khiển hai servo gạt. Nút nhấn vật lý, màn hình OLED và video stream hỗ trợ vận hành, giám sát trực tiếp trên mô hình.

## Quá trình phát triển

| Mốc trong repo | Nội dung | Thay đổi so với mốc trước |
| --- | --- | --- |
| [27/11/2026 — công bố mã nguồn](https://github.com/nghlaren/Smart-parcel-sorting/tree/46cef65) | Ứng dụng Raspberry Pi và firmware Arduino trong `code v4/`, model `best_v2.pt`, hướng dẫn chạy từ gốc repo | Đây là bản v4 được đưa lên GitHub. Lịch sử repo hiện không có nguồn v1–v3 để đối chiếu từng cải tiến trước đó. |
| [27/11/2026 — bổ sung tài liệu và phụ thuộc](https://github.com/nghlaren/Smart-parcel-sorting/commit/a6be7f1) | README mô tả 7 lớp, tracker/voting, ánh xạ cổng gạt, dữ liệu đánh giá, cấu hình chân và cài đặt; thêm requirements.txt | Hoàn thiện hướng dẫn tái lập bản v4; không coi việc viết lại README là thay đổi thuật toán. |
| [08/12/2026 — bổ sung tư liệu](https://github.com/nghlaren/Smart-parcel-sorting/commit/e89c5a0) | Thêm ba ảnh trong `docs/images/` | Bổ sung tư liệu hình ảnh; không thay mã ứng dụng v4 hoặc firmware Arduino. |

[README ban đầu](https://github.com/nghlaren/Smart-parcel-sorting/blob/46cef65/README.md) vẫn lưu mô tả nền tảng và cách chạy. Nội dung hướng dẫn đó được giữ trong phần **Cài đặt và vận hành** hiện tại.

## Chức năng chính

- Nhận diện **7 loại bưu kiện** bằng YOLOv8 và phân thành ba luồng: lỗi hình dạng/chất liệu, lỗi màu sắc, hoặc đi thẳng.
- Theo dõi từng bưu kiện bằng centroid tracker. Nhãn được xác nhận khi xuất hiện ít nhất **4 lần trong 6 khung hình gần nhất**; mỗi ID chỉ được đếm và xử lý một lần.
- Điều khiển băng chuyền và hai servo bằng Arduino Uno. Ba nút **START / STOP / RESET** điều khiển trạng thái vận hành; OLED SSD1306 hiển thị số lượng theo từng luồng.
- Phát luồng video MJPEG qua Flask để quan sát khung bao, nhãn dự đoán, độ tin cậy và thống kê.

## Kiến trúc

```mermaid
flowchart LR
    C[Camera USB] --> P[Raspberry Pi 5]
    P --> Y[YOLOv8]
    Y --> T[Centroid tracker + voting]
    T --> M[Ánh xạ lớp sang Gate 1 / Gate 2 / Pass]
    M -->|USB Serial 9600 baud| A[Arduino Uno]
    A --> L[Động cơ băng chuyền qua L298N]
    A --> S[Hai servo gạt]
    B[START / STOP / RESET] --> P
    P --> O[OLED SSD1306]
    P --> F[Flask MJPEG stream]
```

| Luồng | Lớp YOLOv8 | Hành động |
| --- | --- | --- |
| Gate 1 | `damaged_box`, `transparent_box`, `white_zip_bag` | Gạt bưu kiện lỗi hình dạng hoặc chất liệu |
| Gate 2 | `red_box`, `yellow_box` | Gạt bưu kiện lỗi màu sắc |
| Pass | `square_box`, `long_rect_box` | Cho đi thẳng |

Băng chuyền chạy liên tục khi hệ thống ở trạng thái `RUNNING`. Raspberry Pi xác nhận lớp qua nhiều khung hình trước khi gửi lệnh `GATE1` hoặc `GATE2`; Arduino đưa servo về vị trí nghỉ sau khi gạt.

## Dữ liệu và huấn luyện

Tôi chụp ảnh từ các vật mẫu trên băng chuyền. Script `collect_data.py` lọc ảnh mờ bằng phương sai Laplacian và bỏ ảnh gần trùng bằng độ tương đồng histogram. Sau khi gán nhãn trên Roboflow, bộ dữ liệu có hơn **1.200 khung bao** thuộc 7 lớp và được chia train/validation/test theo tỷ lệ **70/20/10**. Tôi huấn luyện YOLOv8 trong **30 epoch**; ứng dụng hiện tại tải [`best_v2.pt`](best_v2.pt).

## Kết quả đánh giá

Trên tập đánh giá gồm 118 bưu kiện, mô hình phân lớp đúng **117 mẫu (99,15%)**. Một mẫu `long_rect_box` bị nhầm thành `square_box`; cả hai cùng thuộc luồng Pass nên **không có mẫu bưu kiện nào bị chuyển sai luồng trong tập đánh giá đó**. Ma trận nhầm lẫn cũng ghi nhận một dự đoán nhầm từ nền sang `damaged_box`, được tính riêng với 118 bưu kiện.

## Cấu hình phần cứng

| Thành phần | Cấu hình trong mã |
| --- | --- |
| Camera USB | `CAMERA_INDEX = 0`, 640 × 480 |
| Arduino Uno | `/dev/ttyACM0`, 9600 baud qua USB |
| OLED SSD1306 | I²C bus 1, địa chỉ `0x3C`, 128 × 64 |
| Nút START / STOP / RESET | GPIO BCM 17 / 27 / 22, nối về GND |
| Servo Gate 1 / Gate 2 | Chân Arduino 9 / 10 |
| L298N điều khiển băng chuyền | Chân Arduino 6 / 7 |

Các giá trị phía Raspberry Pi nằm trong [`code v4/config.py`](code%20v4/config.py); chân servo, L298N và thời gian gạt nằm trong [firmware Arduino](code%20v4/gate_controller/gate_controller.ino).

## Cài đặt và vận hành

1. Nạp firmware `code v4/gate_controller/gate_controller.ino` cho Arduino Uno, sau đó nối Arduino, camera, OLED và ba nút với Raspberry Pi 5.
2. Trên Raspberry Pi, bật I²C và cài các thư viện Python trong `requirements.txt`. Nên dùng môi trường ảo:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

3. Kiểm tra `CAMERA_INDEX`, `SERIAL_PORT`, địa chỉ OLED và chân GPIO trong `code v4/config.py` theo phần cứng đang dùng.
4. Chạy từ **thư mục gốc của repo** để chương trình tìm thấy `best_v2.pt`:

   ```bash
   python "code v4/main.py"
   ```

5. Nhấn **START** để băng chuyền và nhận diện bắt đầu hoạt động. **STOP** giữ nguyên thống kê; **RESET** xóa bộ đếm và đưa hệ thống về `READY`. Xem video tại `http://<IP-của-Raspberry-Pi>:5000` trên cùng mạng.

## Cấu trúc mã nguồn

- [`code v4/main.py`](code%20v4/main.py): điều phối camera, nhận diện, theo dõi, thống kê, nút nhấn và video stream.
- [`code v4/detector.py`](code%20v4/detector.py), [`tracker.py`](code%20v4/tracker.py): suy luận YOLOv8 và ổn định quyết định theo từng đối tượng.
- [`code v4/arduino_controller.py`](code%20v4/arduino_controller.py), [firmware Arduino](code%20v4/gate_controller/gate_controller.ino): giao tiếp Serial và điều khiển cơ cấu chấp hành.
- [`code v4/display_controller.py`](code%20v4/display_controller.py): cập nhật OLED.
- [`code v4/collect_data.py`](code%20v4/collect_data.py): thu thập ảnh và lọc ảnh mờ, gần trùng.
- [`code v4/stream_yolo.py`](code%20v4/stream_yolo.py): luồng nhận diện độc lập để xem nhanh kết quả YOLOv8.
- [`docs/images/`](docs/images/): ảnh thực tế của mô hình.
