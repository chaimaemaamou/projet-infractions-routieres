from collections import deque
from types import SimpleNamespace

import cv2
import numpy as np
from ultralytics.engine.results import Boxes
from ultralytics.trackers.byte_tracker import BYTETracker

from src.vehicle_class import VehicleClass


class VehicleTracker:
    def __init__(self, track_high_thresh=0.25, track_low_thresh=0.10,
                 new_track_thresh=0.25, track_buffer=30, match_thresh=0.80,
                 fuse_score=True):
        if not 0 <= track_low_thresh < track_high_thresh <= 1:
            raise ValueError("Seuils de tracking invalides")
        if not 0 <= new_track_thresh <= 1:
            raise ValueError("Seuil de nouvelle piste invalide")
        if track_buffer < 1 or not 0 < match_thresh <= 1:
            raise ValueError("Buffer ou seuil d'association invalide")

        args = SimpleNamespace(track_high_thresh=track_high_thresh, track_low_thresh=track_low_thresh,
                               new_track_thresh=new_track_thresh, track_buffer=track_buffer,
                               match_thresh=match_thresh, fuse_score=fuse_score)
        self.tracker = BYTETracker(args)
        self.track_buffer = track_buffer
        self.trajectoires = {}
        self.last_seen = {}
        self.vehicle_classes = {}
        self.expired_ids = set()

    def reset(self):
        self.tracker.reset()
        self.trajectoires.clear()
        self.last_seen.clear()
        self.vehicle_classes.clear()
        self.expired_ids.clear()

    def process_frame(self, frame, result, *, annotate=True):
        detections = result["detections"]
        rows = [[*d["bbox"], d["confidence"], d["class_id"]] for d in detections]
        height, width = frame.shape[:2]
        boxes = Boxes(np.asarray(rows, dtype=np.float32).reshape(-1, 6), (height, width))
        tracks = self.tracker.update(boxes, frame)
        annotated_frame = frame.copy() if annotate else None
        step = self.tracker.frame_id
        vehicles = []

        for track in tracks:
            x1, y1, x2, y2 = map(int, track[:4])
            track_id, detection_index = map(int, (track[4], track[7]))
            detection = detections[detection_index]
            cx = min(width - 1, max(0, (x1 + x2) // 2))
            cy = min(height - 1, max(0, y2))
            # L'identité peut revenir après une occultation. Une règle exige
            # des points consécutifs et ne relie pas les deux extrémités du trou.
            gap = step - self.last_seen.get(track_id, step)
            if track_id not in self.trajectoires or gap > 1:
                self.trajectoires[track_id] = deque(maxlen=30)
            self.last_seen[track_id] = step
            self.trajectoires[track_id].append((cx, cy))
            points = list(self.trajectoires[track_id])
            if track_id not in self.vehicle_classes:
                self.vehicle_classes[track_id] = VehicleClass()
            classification = self.vehicle_classes[track_id].observe(detection)
            if annotate and len(points) > 1:
                cv2.polylines(annotated_frame, [np.asarray(points, np.int32)],
                              False, (140, 210, 54), 2, cv2.LINE_AA)
            vehicles.append(dict(
                track_id=track_id, raw_class_id=detection["class_id"], raw_class_name=detection["class_name"],
                confidence=float(track[5]), bbox=[x1, y1, x2, y2], position=[cx, cy],
                trajectory=[list(point) for point in points], **classification,
            ))

        # Ultralytics tente une dernière réactivation avant de retirer la piste.
        self.expired_ids = {track_id for track_id, seen in self.last_seen.items()
                            if step - seen > self.track_buffer + 1}
        for track_id in self.expired_ids:
            del self.last_seen[track_id]
            del self.trajectoires[track_id]
            del self.vehicle_classes[track_id]
        return annotated_frame, vehicles
