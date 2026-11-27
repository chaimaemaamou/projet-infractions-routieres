

import cv2
import numpy as np


class WrongWayDetector:

    def __init__(
        self,
        allowed_direction=(0, -1),
        min_displacement=20,
        min_points=5,
        confirmation_frames=3,
        roi=None,
        roi_polygon=None,
        direction_threshold=-0.75
    ):

        direction = np.array(
            allowed_direction,
            dtype=float
        )

        norm = np.linalg.norm(direction)

        if norm == 0:
            raise ValueError("Direction invalide")

        self.allowed_direction = direction / norm

        if min_displacement <= 0:
            raise ValueError("Deplacement minimal invalide")

        if min_points < 2:
            raise ValueError("Il faut au moins deux points")

        if confirmation_frames < 1:
            raise ValueError("Confirmation invalide")

        if not -1 <= direction_threshold < 0:
            raise ValueError("Seuil de direction invalide")

        self.min_displacement = min_displacement
        self.min_points = min_points
        self.confirmation_frames = confirmation_frames
        self.direction_threshold = direction_threshold

        self.roi = roi
        self.roi_polygon = None

        if roi is not None and roi_polygon is not None:
            raise ValueError(
                "Utiliser une seule forme de ROI"
            )

        if roi_polygon is not None:

            polygon = np.array(
                roi_polygon,
                dtype=np.float32
            )

            if (
                polygon.ndim != 2
                or polygon.shape[1] != 2
                or len(polygon) < 3
            ):
                raise ValueError(
                    "Le polygone doit contenir "
                    "au moins trois points (x, y)"
                )

            if cv2.contourArea(polygon) <= 0:
                raise ValueError("Polygone invalide")

            self.roi_polygon = polygon

        self.counters = {}
        self.reported_ids = set()

    def is_inside_roi(self, position):

        x, y = position

        # Verification de la ROI polygonale
        if self.roi_polygon is not None:

            result = cv2.pointPolygonTest(
                self.roi_polygon,
                (float(x), float(y)),
                False
            )

            return result >= 0

        # Compatibilite avec la ROI rectangulaire
        if self.roi is not None:

            x1, y1, x2, y2 = self.roi

            return (
                x1 <= x <= x2
                and y1 <= y <= y2
            )

        return True

    def detect(self, tracked_vehicles):

        infractions = []
        active_ids = set()

        for vehicle in tracked_vehicles:

            track_id = vehicle["track_id"]

            active_ids.add(track_id)

            # Eviter les alertes en double
            if track_id in self.reported_ids:
                continue

            # Verification de la zone
            if not self.is_inside_roi(
                vehicle["position"]
            ):

                self.counters[track_id] = 0
                continue

            trajectory = vehicle["trajectory"]

            # Verification du nombre de points
            if len(trajectory) < self.min_points:

                self.counters[track_id] = 0
                continue

            recent_points = trajectory[-self.min_points:]

            # Tous les points recents doivent
            # appartenir a la zone surveillee
            if not all(
                self.is_inside_roi(point)
                for point in recent_points
            ):

                self.counters[track_id] = 0
                continue

            start = np.array(
                recent_points[0],
                dtype=float
            )

            end = np.array(
                recent_points[-1],
                dtype=float
            )

            movement = end - start

            distance = np.linalg.norm(movement)

            # Ignorer les vehicules immobiles
            if distance < self.min_displacement:

                self.counters[track_id] = 0
                continue

            movement_direction = movement / distance

            similarity = float(
                np.dot(
                    movement_direction,
                    self.allowed_direction
                )
            )

            # Verification du sens de circulation
            if similarity < self.direction_threshold:

                self.counters[track_id] = (
                    self.counters.get(track_id, 0) + 1
                )

            else:

                self.counters[track_id] = 0

            # Confirmation sur plusieurs frames
            if (
                self.counters[track_id]
                >= self.confirmation_frames
            ):

                infractions.append({
                    "type": "wrong_way",
                    "track_id": track_id,
                    "class_name": vehicle["class_name"],
                    "bbox": vehicle["bbox"],
                    "position": vehicle["position"],
                    "direction_score": similarity,
                    "displacement_pixels": float(distance)
                })

                self.reported_ids.add(track_id)

        # Nettoyage des compteurs inactifs
        for track_id in list(self.counters):

            if track_id not in active_ids:

                del self.counters[track_id]

        return infractions
