
import numpy as np


class WrongWayDetector:

    def __init__(
        self,
        allowed_direction=(0, -1),
        min_displacement=20,
        min_points=5,
        confirmation_frames=3,
        roi=None
    ):

        direction = np.array(
            allowed_direction, dtype=float
        )

        norm = np.linalg.norm(direction)

        if norm == 0:
            raise ValueError("Direction invalide")

        self.allowed_direction = direction / norm

        self.min_displacement = min_displacement
        self.min_points = min_points
        self.confirmation_frames = confirmation_frames
        self.roi = roi

        self.counters = {}
        self.reported_ids = set()

    def detect(self, tracked_vehicles):

        infractions = []
        active_ids = set()

        for vehicle in tracked_vehicles:

            track_id = vehicle["track_id"]
            active_ids.add(track_id)

            if track_id in self.reported_ids:
                continue

            trajectory = vehicle["trajectory"]

            # Verifier la zone de circulation
            if self.roi is not None:

                x, y = vehicle["position"]
                x1, y1, x2, y2 = self.roi

                if not (x1 <= x <= x2 and y1 <= y <= y2):
                    self.counters[track_id] = 0
                    continue

            # Verifier le nombre de positions
            if len(trajectory) < self.min_points:
                self.counters[track_id] = 0
                continue

            # Calculer le vecteur de deplacement
            start = np.array(
                trajectory[-self.min_points],
                dtype=float
            )

            end = np.array(
                trajectory[-1],
                dtype=float
            )

            movement = end - start

            distance = np.linalg.norm(movement)

            # Ignorer les petits deplacements
            if distance < self.min_displacement:
                self.counters[track_id] = 0
                continue

            movement_direction = movement / distance

            # Comparer avec la direction autorisee
            similarity = float(
                np.dot(
                    movement_direction,
                    self.allowed_direction
                )
            )

            # Detecter une direction opposee
            if similarity < -0.75:

                self.counters[track_id] = (
                    self.counters.get(track_id, 0) + 1
                )

            else:

                self.counters[track_id] = 0

            # Confirmer l'infraction
            if (
                self.counters[track_id]
                >= self.confirmation_frames
            ):

                infraction = {
                    "type": "wrong_way",
                    "track_id": track_id,
                    "class_name": vehicle["class_name"],
                    "bbox": vehicle["bbox"],
                    "position": vehicle["position"],
                    "direction_score": similarity,
                    "displacement_pixels": float(distance)
                }

                infractions.append(infraction)

                # Eviter les alertes en double
                self.reported_ids.add(track_id)

        # Nettoyer les compteurs des pistes absentes
        for track_id in list(self.counters):

            if track_id not in active_ids:
                del self.counters[track_id]

        return infractions
