
import numpy as np


class RedLightDetector:

    def __init__(
        self,
        stop_line,
        light_ids=("Feu A", "Feu B"),
        min_displacement=3
    ):

        self.start = np.array(
            stop_line[0], dtype=float
        )

        self.end = np.array(
            stop_line[1], dtype=float
        )

        self.light_ids = light_ids
        self.min_displacement = min_displacement

        self.previous_positions = {}
        self.previous_states = {}
        self.reported_ids = set()

    def side_of_line(self, point):

        direction = self.end - self.start
        relative = point - self.start

        return (
            direction[0] * relative[1]
            - direction[1] * relative[0]
        )

    def crosses_segment(self, previous, current):

        side_before = self.side_of_line(previous)
        side_after = self.side_of_line(current)

        # Franchissement du bas vers le haut
        if not (side_before > 0 and side_after <= 0):
            return False

        # Calcul du point d'intersection
        ratio = side_before / (
            side_before - side_after
        )

        intersection = previous + ratio * (
            current - previous
        )

        line_vector = self.end - self.start

        length_squared = np.dot(
            line_vector, line_vector
        )

        if length_squared == 0:
            return False

        projection = np.dot(
            intersection - self.start,
            line_vector
        ) / length_squared

        return 0 <= projection <= 1

    def detect(self, tracked_vehicles, light_states):

        infractions = []
        active_ids = set()

        # Approche provisoire :
        # les deux feux doivent etre rouges
        all_red = all(
            light_states.get(light_id) == "red"
            for light_id in self.light_ids
        )

        previously_red = all(
            self.previous_states.get(light_id) == "red"
            for light_id in self.light_ids
        )

        for vehicle in tracked_vehicles:

            track_id = vehicle["track_id"]
            active_ids.add(track_id)

            current = np.array(
                vehicle["position"], dtype=float
            )

            previous = self.previous_positions.get(
                track_id
            )

            self.previous_positions[track_id] = current

            if previous is None:
                continue

            if track_id in self.reported_ids:
                continue

            if not (all_red and previously_red):
                continue

            displacement = np.linalg.norm(
                current - previous
            )

            if displacement < self.min_displacement:
                continue

            if not self.crosses_segment(
                previous, current
            ):
                continue

            infraction = {
                "type": "red_light",
                "track_id": track_id,
                "class_name": vehicle["class_name"],
                "bbox": vehicle["bbox"],
                "position": vehicle["position"],
                "light_states": light_states.copy(),
                "stop_line": [
                    self.start.tolist(),
                    self.end.tolist()
                ]
            }

            infractions.append(infraction)

            self.reported_ids.add(track_id)

        # Supprimer les positions des vehicules perdus
        for track_id in list(self.previous_positions):

            if track_id not in active_ids:

                del self.previous_positions[track_id]

        self.previous_states = light_states.copy()

        return infractions
