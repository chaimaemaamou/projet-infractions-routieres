import cv2
import numpy as np

from src.infractions.wrong_way import WrongWayDetector


class MultiLaneDetector:
    def __init__(self, lanes, min_displacement=20, min_points=5, confirmation_frames=3,
                 direction_threshold=-0.75, *, context_lanes=()):
        if not lanes:
            raise ValueError("Aucune voie configurée")
        self.lanes = []
        self.detectors = {}
        self.reported_ids = set()
        self.diagnostics = {}
        self.memberships = {}
        self.context_polygons = {
            lane["lane_id"]: np.asarray(lane["polygon"], dtype=np.float32) for lane in context_lanes
        }
        for lane in lanes:
            lane_id = lane["id"]
            if lane_id in self.detectors:
                raise ValueError(f"Identifiant de voie dupliqué : {lane_id}")
            displacement = lane.get("min_displacement")
            detector = WrongWayDetector(
                allowed_direction=lane["direction"],
                min_displacement=min_displacement if displacement is None else displacement,
                min_points=lane.get("min_points", min_points),
                confirmation_frames=lane.get("confirmation_frames", confirmation_frames),
                roi_polygon=lane["polygon"],
                direction_threshold=lane.get("direction_threshold", direction_threshold),
                direction_path=lane.get("direction_path"),
            )
            self.detectors[lane_id] = detector
            self.context_polygons[lane_id] = detector.roi_polygon
            self.lanes.append(dict(lane, polygon=np.asarray(lane["polygon"], dtype=np.int32)))

    def detect(self, tracked_vehicles):
        infractions = []
        self.diagnostics = {}
        previous_memberships, self.memberships = self.memberships, {}
        lane_vehicles = {lane_id: [] for lane_id in self.detectors}
        for vehicle in tracked_vehicles:
            track_id = vehicle["track_id"]
            position = tuple(map(float, vehicle["position"]))
            matches = [lane_id for lane_id, polygon in self.context_polygons.items()
                       if cv2.pointPolygonTest(polygon, position, False) >= 0]
            lane_id = matches[0] if len(matches) == 1 else None
            trace = dict(lane_id=lane_id, lane_candidates=matches, confirmations=0)
            self.diagnostics[track_id] = trace
            if lane_id not in lane_vehicles:
                self.memberships[track_id] = None, 0
                trace["reason"] = ("ambiguous_lane" if len(matches) > 1 else
                                   "lane_without_direction" if lane_id else "outside_lanes")
                continue
            last_lane, length = previous_memberships.get(track_id, (None, 0))
            # Avec un historique complet fourni d'un coup, le détecteur vérifie
            # lui-même le polygone. En suivi live, une réattribution borne le suffixe.
            if last_lane == lane_id:
                length += 1
            elif track_id in previous_memberships:
                length = 1
            else:
                length = len(vehicle["trajectory"])
            self.memberships[track_id] = lane_id, length
            lane_vehicles[lane_id].append(dict(vehicle, trajectory=vehicle["trajectory"][-max(1, length):]))

        for lane in self.lanes:
            lane_id = lane["id"]
            detector = self.detectors[lane_id]
            candidates = detector.detect(lane_vehicles[lane_id])
            for track_id, trace in detector.diagnostics.items():
                self.diagnostics[track_id].update(trace)
            for event in candidates:
                track_id = event["track_id"]
                if track_id in self.reported_ids:
                    self.diagnostics[track_id]["reason"] = "already_reported"
                    continue
                event["lane_id"] = lane_id
                if lane.get("calibration_status"):
                    event["calibration_status"] = lane["calibration_status"]
                self.reported_ids.add(track_id)
                infractions.append(event)
        return infractions

    def discard(self, expired_ids):
        self.reported_ids.difference_update(expired_ids)
        for detector in self.detectors.values():
            detector.reported_ids.difference_update(expired_ids)

    def draw(self, frame):
        colors = [(85, 205, 95), (243, 188, 54), (50, 223, 255), (195, 124, 233)]
        for index, lane in enumerate(self.lanes):
            polygon = lane["polygon"]
            color = colors[index % len(colors)]
            cv2.polylines(frame, [polygon], True, color, 1, cv2.LINE_AA)
            if lane.get("direction_path"):
                path = np.asarray(lane["direction_path"], dtype=np.int32)
                cv2.polylines(frame, [path], False, color, 2, cv2.LINE_AA)
                cv2.arrowedLine(frame, tuple(path[-2]), tuple(path[-1]), color, 2, cv2.LINE_AA)
            else:
                center = polygon.mean(axis=0)
                direction = self.detectors[lane["id"]].direction_at(center)
                a, b = (tuple(point.astype(int)) for point in (center - 15 * direction, center + 20 * direction))
                cv2.arrowedLine(frame, a, b, color, 2, cv2.LINE_AA)
        return frame
