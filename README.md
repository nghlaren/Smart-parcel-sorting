# Smart Parcel Sorting System

Hệ thống phân loại bưu kiện trên băng chuyền bằng camera và YOLOv8. Raspberry Pi 5 xử lý ảnh, gửi lệnh qua Serial cho Arduino điều khiển băng chuyền và hai cổng gạt. Màn hình OLED hiển thị số bưu kiện đã xử lý.

## Mã nguồn

- `code v4/`: phiên bản cuối của ứng dụng Raspberry Pi và chương trình Arduino.
- `best_v2.pt`: model dùng trong `code v4/`.
- `docs/images/`: chỗ thêm ảnh thực tế của mô hình.

Để chạy phiên bản cuối, kết nối camera, Arduino và OLED với Raspberry Pi, rồi chỉnh cổng Serial và các chân GPIO trong `code v4/config.py` theo thiết bị. Chạy `python "code v4/main.py"` từ thư mục gốc để chương trình tìm thấy `best_v2.pt`.

