
import cv2
from ultralytics import YOLO
from collections import defaultdict, deque


class VehicleTracker:
    def __init__(self, model_path):
        self.model = YOLO(model_path)
        self.trajectoires = defaultdict(lambda: deque(maxlen=30))

    def process_frame(self, frame):
        results = self.model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            classes=[2, 3, 5, 7],
            verbose=False
        )

        resultat = results[0]
        annotated_frame = resultat.plot()

        if resultat.boxes is not None and resultat.boxes.id is not None:
            boxes = resultat.boxes.xyxy.cpu().numpy()
            ids = resultat.boxes.id.int().cpu().tolist()

            for box, track_id in zip(boxes, ids):
                x1, y1, x2, y2 = box

                cx = int((x1 + x2) / 2)
                cy = int(y2)

                self.trajectoires[track_id].append((cx, cy))
                points = list(self.trajectoires[track_id])

                for i in range(1, len(points)):
                    cv2.line(
                        annotated_frame,
                        points[i - 1],
                        points[i],
                        (0, 255, 0),
                        2
                    )

        return annotated_frame
