import math

import cv2
import numpy as np


class WrongWayDetector:
    def __init__(self, allowed_direction=(0, -1), min_displacement=20, min_points=5,
                 confirmation_frames=3, roi=None, roi_polygon=None, direction_threshold=-0.75,
                 direction_path=None):
        direction = np.asarray(allowed_direction, dtype=float)
        if direction.shape != (2,) or not np.isfinite(direction).all() or not np.any(direction):
            raise ValueError("Direction invalide")
        self.allowed_direction = direction / np.linalg.norm(direction)
        if not math.isfinite(min_displacement) or min_displacement <= 0 or min_points < 2:
            raise ValueError("Déplacement ou nombre de positions invalide")
        if confirmation_frames < 1 or not -1 <= direction_threshold < 0:
            raise ValueError("Seuil de direction ou confirmation invalide")
        if roi is not None and roi_polygon is not None:
            raise ValueError("Utiliser une seule forme de ROI")
        self.min_displacement = min_displacement
        self.min_points = min_points
        self.confirmation_frames = confirmation_frames
        self.direction_threshold = direction_threshold
        self.roi = roi
        self.roi_polygon = None
        if roi_polygon is not None:
            polygon = np.asarray(roi_polygon, dtype=np.float32)
            if (polygon.ndim != 2 or polygon.shape[1] != 2 or len(polygon) < 3
                    or not np.isfinite(polygon).all() or cv2.contourArea(polygon) <= 0):
                raise ValueError("Polygone invalide")
            self.roi_polygon = polygon
        self.path_starts = None
        if direction_path is not None:
            path = np.asarray(direction_path, dtype=float)
            if path.ndim != 2 or path.shape[1] != 2 or len(path) < 2 or not np.isfinite(path).all():
                raise ValueError("Trajectoire de référence invalide")
            segments = np.diff(path, axis=0)
            lengths = np.linalg.norm(segments, axis=1)
            if np.any(lengths <= 0):
                raise ValueError("Segments de référence de longueur nulle")
            self.path_starts = path[:-1]
            self.path_segments = segments
            self.path_lengths = lengths
        self.counters = {}
        self.reported_ids = set()
        self.diagnostics = {}

    def is_inside_roi(self, position):
        if self.roi_polygon is not None:
            return cv2.pointPolygonTest(self.roi_polygon, tuple(map(float, position)), False) >= 0
        if self.roi is not None:
            x, y = position
            x1, y1, x2, y2 = self.roi
            return x1 <= x <= x2 and y1 <= y <= y2
        return True

    def direction_at(self, point):
        if self.path_starts is None:
            return self.allowed_direction
        offsets = np.asarray(point) - self.path_starts
        fractions = np.clip(np.sum(offsets * self.path_segments, axis=1) / self.path_lengths**2, 0, 1)
        distances = np.sum((offsets - fractions[:, None] * self.path_segments)**2, axis=1)
        nearest = distances.argmin()
        return self.path_segments[nearest] / self.path_lengths[nearest]

    def detect(self, tracked_vehicles):
        infractions = []
        self.diagnostics = {}
        active_ids = set()
        for vehicle in tracked_vehicles:
            track_id = vehicle["track_id"]
            active_ids.add(track_id)
            diagnostic = {"required_confirmations": self.confirmation_frames, "confirmations": 0}
            self.diagnostics[track_id] = diagnostic
            self.counters[track_id] = count = self.counters.get(track_id, 0)
            if track_id in self.reported_ids:
                diagnostic["reason"] = "already_reported"
                continue
            points = vehicle["trajectory"][-self.min_points:]
            if not self.is_inside_roi(vehicle["position"]):
                reason = "outside_lane"
            elif len(points) < self.min_points:
                reason = "insufficient_positions"
            elif not all(self.is_inside_roi(point) for point in points):
                reason = "trajectory_crosses_lane_boundary"
            else:
                reason = self.assess_movement(np.asarray(points, dtype=float), diagnostic)
            count = count + 1 if reason == "opposite_direction" else 0
            self.counters[track_id] = count
            diagnostic.update(reason=reason, confirmations=count)
            if count < self.confirmation_frames:
                continue
            diagnostic["reason"] = "accepted"
            self.reported_ids.add(track_id)
            infractions.append(dict(
                type="wrong_way", track_id=track_id, class_name=vehicle["class_name"],
                bbox=vehicle["bbox"], position=vehicle["position"],
                direction_score=diagnostic["direction_score"],
                displacement_pixels=diagnostic["displacement_px"],
                movement_vector=diagnostic["movement_vector"],
                allowed_direction=diagnostic["allowed_direction"],
            ))
        for track_id in self.counters.keys() - active_ids:
            del self.counters[track_id]
        return infractions

    def assess_movement(self, points, diagnostic):
        movement = points[-1] - points[0]
        distance = float(np.linalg.norm(movement))
        allowed = self.direction_at((points[0] + points[-1]) / 2)
        diagnostic.update(movement_vector=movement.tolist(), displacement_px=distance,
                          allowed_direction=allowed.tolist())
        if distance < self.min_displacement:
            return "insufficient_displacement"
        steps = np.diff(points, axis=0)
        travel = float(np.linalg.norm(steps, axis=1).sum())
        if self.path_starts is None:
            score = float(np.dot(movement, allowed) / distance)
        else:
            midpoints = (points[:-1] + points[1:]) / 2
            score = sum(float(np.dot(step, self.direction_at(point)))
                        for step, point in zip(steps, midpoints)) / travel
        diagnostic["direction_score"] = score
        if self.path_starts is None and distance < .65 * travel:
            return "inconsistent_trajectory"
        return "opposite_direction" if score < self.direction_threshold else "allowed_direction"
