import cv2
import numpy as np

from src.infractions.red_light import RedLightDetector


class MultiRedLightDetector:
    def __init__(self, lanes, min_displacement=3, *, context_lanes=()):
        if not lanes:
            raise ValueError("Aucune voie configurée")
        self.lanes = []
        self.detectors = {}
        self.reported_ids = set()
        self.diagnostics = {}
        self.approach_lanes = {}
        self.context_polygons = {
            lane["lane_id"]: np.asarray(lane["polygon"], dtype=np.float32) for lane in context_lanes
        }
        for lane in lanes:
            lane_id, light_id = lane["id"], lane["light_id"]
            if lane_id in self.detectors:
                raise ValueError(f"Voie dupliquée : {lane_id}")
            polygon = np.asarray(lane["polygon"], dtype=np.float32)
            if polygon.ndim != 2 or polygon.shape[1] != 2 or len(polygon) < 3 or cv2.contourArea(polygon) <= 0:
                raise ValueError(f"Polygone invalide : {lane_id}")
            if not isinstance(light_id, str) or not light_id.strip():
                raise ValueError("Identifiant de feu invalide")
            self.detectors[lane_id] = RedLightDetector(
                lane["stop_line"], (light_id,), lane.get("min_displacement", min_displacement),
            )
            self.context_polygons[lane_id] = polygon
            self.lanes.append(dict(lane, polygon=polygon))
        self.by_id = {lane["id"]: lane for lane in self.lanes}

    def is_inside_lane(self, position, polygon):
        return cv2.pointPolygonTest(polygon, tuple(map(float, position)), False) >= 0

    def detect(self, tracked_vehicles, light_states):
        infractions = []
        lane_vehicles = {lane_id: [] for lane_id in self.detectors}
        previous_lanes, self.approach_lanes = self.approach_lanes, {}
        self.diagnostics = {}
        for vehicle in tracked_vehicles:
            track_id, point = vehicle["track_id"], vehicle["position"]
            matches = [lane_id for lane_id, polygon in self.context_polygons.items()
                       if self.is_inside_lane(point, polygon)]
            old_lane = previous_lanes.get(track_id)
            lane_id = matches[0] if len(matches) == 1 else None
            details = dict(lane_candidates=matches, previous_lane=old_lane)
            self.diagnostics[track_id] = details
            if len(matches) > 1:
                details["reason"] = "ambiguous_lane"
                continue

            # L'attribution à la voie d'approche survit au pas qui traverse la
            # ligne et à la confirmation juste au-delà du bord du polygone.
            if old_lane in self.by_id and old_lane != lane_id and self.by_id[old_lane].get("allow_exit_crossing"):
                detector = self.detectors[old_lane]
                previous = detector.previous_positions.get(track_id)
                if previous is not None and (
                    track_id in detector.pending or detector.crosses_segment(previous, point)
                ):
                    lane_id = old_lane

            details["lane_id"] = lane_id
            if lane_id not in lane_vehicles:
                details["reason"] = "lane_without_stop_line" if lane_id else "outside_lanes"
                continue
            self.approach_lanes[track_id] = lane_id
            lane_vehicles[lane_id].append(vehicle)

        for lane in self.lanes:
            lane_id, light_id = lane["id"], lane["light_id"]
            detector = self.detectors[lane_id]
            state = light_states.get(light_id, "unknown")
            candidates = detector.detect(lane_vehicles[lane_id], {light_id: state})
            for track_id, trace in detector.diagnostics.items():
                self.diagnostics[track_id].update(trace, light_id=light_id)
            for infraction in candidates:
                track_id = infraction["track_id"]
                if track_id in self.reported_ids:
                    self.diagnostics[track_id]["reason"] = "already_reported"
                    continue
                infraction.update(lane_id=lane_id, light_id=light_id, light_state=state)
                if lane.get("calibration_status"):
                    infraction["calibration_status"] = lane["calibration_status"]
                self.reported_ids.add(track_id)
                infractions.append(infraction)
        return infractions

    def discard(self, expired_ids):
        self.reported_ids.difference_update(expired_ids)
        for detector in self.detectors.values():
            detector.reported_ids.difference_update(expired_ids)

    def draw(self, frame, light_states):
        colors = dict(red=(54, 75, 235), green=(104, 216, 76), yellow=(35, 217, 255),
                      unknown=(180, 180, 180))
        for lane in self.lanes:
            state = light_states.get(lane["light_id"], "unknown")
            color = colors.get(state, colors["unknown"])
            cv2.polylines(frame, [np.rint(lane["polygon"]).astype(np.int32)], True, color, 1, cv2.LINE_AA)
            start, end = [tuple(map(int, point)) for point in lane["stop_line"]]
            cv2.line(frame, start, end, (35, 217, 255), 3, cv2.LINE_AA)
        return frame
