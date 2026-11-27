# detector.py
from ultralytics import YOLO

class Detector:
    def __init__(self, model_path="best_v2.pt", confidence=0.5):
        print("Đang tải model YOLOv8...")
        self.model = YOLO(model_path)
        self.confidence = confidence
        print("Tải model xong!")

    def detect(self, frame):
        """
        Nhận vào 1 frame ảnh.
        Trả về list các hộp carton phát hiện được:
        [{"class": "box", "confidence": 0.92, "bbox": [x1, y1, x2, y2]}, ...]
        Nếu YOLO không nhận ra là hộp carton → trả về list rỗng.
        """
        results = self.model(frame, conf=self.confidence, verbose=False, imgsz=320)
        detections = []

        for result in results:
            for box in result.boxes:
                class_id   = int(box.cls[0])
                class_name = self.model.names[class_id]
                confidence = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])

                detections.append({
                    "class":      class_name,
                    "confidence": confidence,
                    "bbox":       [x1, y1, x2, y2]
                })

        return detections
