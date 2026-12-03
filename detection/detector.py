"""Contrat M1 -> M2 -> M3. Coordonnées de sortie dans l'image source."""
from time import perf_counter
import numpy as np

VEHICLE_NAMES = {"car", "motorcycle", "bus", "truck"}


def source_bbox(xyxy, transform):
    """Retire les marges M1, remet à l'échelle et borne à l'image source."""
    x1, y1, x2, y2 = map(float, xyxy)
    w, h = transform["input_width"], transform["input_height"]
    sx, sy = transform["scale_x"], transform["scale_y"]
    left, top = transform["pad_left"], transform["pad_top"]
    box = [max(0., min(w, (x1-left)/sx)),
           max(0., min(h, (y1-top)/sy)),
           max(0., min(w, (x2-left)/sx)),
           max(0., min(h, (y2-top)/sy))]
    return box if box[2] > box[0] and box[3] > box[1] else None


class VehicleDetector:
    def __init__(self, model_path="yolo26n.pt", confidence=0.25, device="cpu", image_size=640):
        if not 0 <= confidence <= 1:
            raise ValueError("confidence doit être comprise entre 0 et 1")
        if not isinstance(image_size, int) or image_size <= 0 or image_size % 32:
            raise ValueError("image_size doit être un multiple positif de 32")
        from ultralytics import YOLO
        self.model = YOLO(model_path)
        self.class_ids = [int(i) for i, name in self.model.names.items()
                          if name in VEHICLE_NAMES]
        if {self.model.names[i] for i in self.class_ids} != VEHICLE_NAMES:
            raise ValueError("Le modèle doit contenir car, motorcycle, bus et truck")
        self.confidence, self.device = confidence, device
        self.image_size = image_size

    def detect(self, packet):
        """Reçoit prepare_for_m2(...), renvoie un dictionnaire JSON sérialisable."""
        frame = packet["frame"]
        if (not isinstance(frame, np.ndarray) or frame.dtype != np.uint8
                or frame.ndim != 3 or frame.shape[2] != 3 or not frame.size):
            raise ValueError("Image attendue : NumPy BGR uint8 non vide")
        transform = packet["preprocessing"]
        start = perf_counter()
        result = self.model.predict(frame, conf=self.confidence,
                                    classes=self.class_ids, device=self.device,
                                    imgsz=self.image_size, verbose=False)[0]
        detections = []
        if result.boxes is not None:
            boxes = result.boxes.cpu()
            for xyxy, conf, cls in zip(boxes.xyxy.tolist(), boxes.conf.tolist(),
                                      boxes.cls.tolist()):
                box = source_bbox(xyxy, transform)
                if box is not None:
                    detections.append({"class_id": int(cls),
                                       "class_name": self.model.names[int(cls)],
                                       "confidence": float(conf), "bbox": box})
        return {
            "schema_version": "m2-1.0",
            **{key: packet[key] for key in ("camera_id", "frame_id", "source_frame_id",
                                            "timestamp", "video_timestamp_ms", "fps")},
            "coordinate_space": "source_image",
            "width": transform["input_width"], "height": transform["input_height"],
            "detections": detections,
            "detection_ms": (perf_counter() - start) * 1000,
        }
