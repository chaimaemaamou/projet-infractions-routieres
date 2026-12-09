import numpy as np


class RedLightDetector:
    def __init__(self, stop_line, light_ids=("Feu A", "Feu B"), min_displacement=3,
                 line_margin=None):
        self.start, self.end = np.asarray(stop_line, dtype=float)
        self.line_vector = self.end - self.start
        self.line_length = float(np.linalg.norm(self.line_vector))
        if self.line_length <= 0 or not np.isfinite(self.line_length):
            raise ValueError("Ligne d'arrêt invalide")
        line_margin = min(.75, min_displacement / 4) if line_margin is None else line_margin
        if not light_ids or not 0 <= line_margin < min_displacement or not np.isfinite(min_displacement):
            raise ValueError("Feu, marge ou déplacement invalide")
        self.light_ids = light_ids
        self.min_displacement = min_displacement
        self.line_margin = line_margin
        self.previous_positions = {}
        self.previous_states = {}
        self.approaches = {}
        self.pending = {}
        self.reported_ids = set()
        self.diagnostics = {}

    def side_of_line(self, point):
        dx, dy = self.line_vector
        x, y = np.asarray(point) - self.start
        return dx * y - dy * x

    def intersection(self, previous, current):
        side_before = self.side_of_line(previous)
        side_after = self.side_of_line(current)
        if not side_before > 0 >= side_after:
            return None
        ratio = side_before / (side_before - side_after)
        point = previous + ratio * (current - previous)
        projection = np.dot(point - self.start, self.line_vector) / self.line_length**2
        return point if 0 <= projection <= 1 else None

    def crosses_segment(self, previous, current):
        return self.intersection(np.asarray(previous), np.asarray(current)) is not None

    def detect(self, tracked_vehicles, light_states):
        infractions = []
        active_ids = set()
        self.diagnostics = {}
        all_red = all(light_states.get(light_id) == "red" for light_id in self.light_ids)
        previously_red = all(self.previous_states.get(light_id) == "red" for light_id in self.light_ids)
        for vehicle in tracked_vehicles:
            track_id = vehicle["track_id"]
            active_ids.add(track_id)
            current = np.asarray(vehicle["position"], dtype=float)
            previous = self.previous_positions.get(track_id)
            previous_side = self.side_of_line(previous) / self.line_length if previous is not None else None
            side = self.side_of_line(current) / self.line_length
            self.previous_positions[track_id] = current
            crossing = self.intersection(previous, current) if previous is not None else None
            details = dict(
                signed_distance_px=float(side),
                previous_signed_distance_px=float(previous_side) if previous_side is not None else None,
                crossing_point=crossing.tolist() if crossing is not None else None,
                lights=dict(light_states), previously_red=previously_red, confirmed_red=all_red,
            )
            self.diagnostics[track_id] = details
            if not all_red or side > 0:
                self.pending.pop(track_id, None)
            if not all_red:
                self.approaches.pop(track_id, None)

            anchor = self.approaches.get(track_id)
            if all_red and side > self.line_margin:
                self.approaches[track_id] = current
            if track_id in self.reported_ids:
                details["reason"] = "already_reported"
                continue
            if not all_red or not previously_red:
                details["reason"] = "red_not_confirmed_at_crossing"
                continue
            if crossing is not None and anchor is not None:
                self.pending[track_id] = crossing
            pending = self.pending.get(track_id)
            if pending is None:
                details["reason"] = "no_forward_segment_crossing"
                continue
            displacement = float(np.linalg.norm(current - anchor))
            normal_displacement = self.side_of_line(anchor) / self.line_length - side
            details["crossing_point"] = pending.tolist()
            details["normal_displacement_px"] = float(normal_displacement)
            if side >= -self.line_margin or normal_displacement < self.min_displacement:
                details["reason"] = "awaiting_downstream_position"
                continue
            details["reason"] = "accepted"
            infractions.append(dict(
                type="red_light", track_id=track_id, class_name=vehicle["class_name"],
                bbox=vehicle["bbox"], position=vehicle["position"],
                light_states=dict(light_states), stop_line=[self.start.tolist(), self.end.tolist()],
                crossing_point=pending.tolist(), displacement_pixels=displacement,
                signed_distance_pixels=float(side),
            ))
            self.reported_ids.add(track_id)

        for memory in (self.previous_positions, self.approaches, self.pending):
            for track_id in memory.keys() - active_ids:
                del memory[track_id]
        self.previous_states = dict(light_states)
        return infractions
