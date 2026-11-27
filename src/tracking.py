
import cv2
import numpy as np

from collections import defaultdict, deque
from types import SimpleNamespace
from ultralytics.trackers.byte_tracker import BYTETracker
from ultralytics.engine.results import Boxes


class VehicleTracker:

    def __init__(
        self,
        track_high_thresh=0.25,
        track_low_thresh=0.10,
        new_track_thresh=0.25,
        track_buffer=30,
        match_thresh=0.80,
        fuse_score=True
    ):

        if not 0 <= track_low_thresh < track_high_thresh <= 1:
            raise ValueError("Seuils de tracking invalides")

        if not 0 <= new_track_thresh <= 1:
            raise ValueError("Seuil de nouvelle piste invalide")

        if track_buffer < 1:
            raise ValueError("Buffer de tracking invalide")

        if not 0 < match_thresh <= 1:
            raise ValueError("Seuil d'association invalide")

        args = SimpleNamespace(
            track_high_thresh=track_high_thresh,
            track_low_thresh=track_low_thresh,
            new_track_thresh=new_track_thresh,
            track_buffer=track_buffer,
            match_thresh=match_thresh,
            fuse_score=fuse_score
        )

        self.tracker = BYTETracker(args)

        self.trajectoires = defaultdict(
            lambda: deque(maxlen=30)
        )

    def process_frame(self, frame, result):

        # Recuperer les detections de M2
        detections = result["detections"]

        # Convertir les detections au format ByteTrack
        rows = []

        for detection in detections:

            x1, y1, x2, y2 = detection["bbox"]

            rows.append([
                x1, y1, x2, y2,
                detection["confidence"],
                detection["class_id"]
            ])

        boxes_array = np.array(
            rows,
            dtype=np.float32
        ).reshape(-1, 6)

        boxes = Boxes(
            boxes_array,
            orig_shape=frame.shape[:2]
        )

        # Tracking sans nouvelle detection YOLO
        tracks = self.tracker.update(
            boxes,
            frame
        )

        annotated_frame = frame.copy()

        tracked_vehicles = []

        for track in tracks:

            x1, y1, x2, y2 = map(
                int,
                track[:4]
            )

            track_id = int(track[4])
            confidence = float(track[5])
            class_id = int(track[6])
            detection_index = int(track[7])

            class_name = detections[
                detection_index
            ]["class_name"]

            # Centre inferieur du vehicule
            cx = int((x1 + x2) / 2)
            cy = y2

            # Historique des positions
            self.trajectoires[track_id].append(
                (cx, cy)
            )

            # Dessiner le rectangle
            cv2.rectangle(
                annotated_frame,
                (x1, y1),
                (x2, y2),
                (255, 0, 0),
                2
            )

            # Afficher ID et classe
            label = (
                f"ID:{track_id} "
                f"{class_name} {confidence:.2f}"
            )

            cv2.putText(
                annotated_frame,
                label,
                (x1, max(15, y1 - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 0, 0),
                1
            )

            # Dessiner la trajectoire
            points = list(
                self.trajectoires[track_id]
            )

            for i in range(1, len(points)):

                cv2.line(
                    annotated_frame,
                    points[i - 1],
                    points[i],
                    (0, 255, 0),
                    2
                )

            # Informations pour les infractions
            tracked_vehicles.append({
                "track_id": track_id,
                "class_id": class_id,
                "class_name": class_name,
                "confidence": confidence,
                "bbox": [x1, y1, x2, y2],
                "position": [cx, cy],
                "trajectory": [
                    list(p) for p in points
                ]
            })

        return annotated_frame, tracked_vehicles
