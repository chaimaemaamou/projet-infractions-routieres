import cv2
import numpy as np

from src.infractions.wrong_way import WrongWayDetector


class MultiLaneDetector:

    def __init__(
        self,
        lanes,
        min_displacement=20,
        min_points=5,
        confirmation_frames=3,
        direction_threshold=-0.75
    ):

        if not lanes:
            raise ValueError("Aucune voie configuree")

        self.lanes = []
        self.detectors = {}
        self.reported_ids = set()

        for lane in lanes:

            lane_id = lane["id"]

            if lane_id in self.detectors:
                raise ValueError(
                    f"Identifiant de voie duplique : {lane_id}"
                )

            polygon = lane["polygon"]
            direction = lane["direction"]

            detector = WrongWayDetector(
                allowed_direction=direction,
                min_displacement=lane.get(
                    "min_displacement",
                    min_displacement
                ),
                min_points=lane.get(
                    "min_points",
                    min_points
                ),
                confirmation_frames=lane.get(
                    "confirmation_frames",
                    confirmation_frames
                ),
                roi_polygon=polygon,
                direction_threshold=lane.get(
                    "direction_threshold",
                    direction_threshold
                )
            )

            self.detectors[lane_id] = detector

            self.lanes.append({
                "id": lane_id,
                "polygon": np.array(
                    polygon,
                    dtype=np.int32
                ),
                "direction": direction
            })

    def detect(self, tracked_vehicles):

        infractions = []

        for lane in self.lanes:

            lane_id = lane["id"]
            detector = self.detectors[lane_id]

            lane_vehicles = [
                vehicle
                for vehicle in tracked_vehicles
                if detector.is_inside_roi(
                    vehicle["position"]
                )
            ]

            lane_infractions = detector.detect(
                lane_vehicles
            )

            for infraction in lane_infractions:

                track_id = infraction["track_id"]

                if track_id in self.reported_ids:
                    continue

                infraction["lane_id"] = lane_id

                infractions.append(infraction)

                self.reported_ids.add(track_id)

        return infractions

    def draw(self, frame):

        colors = [
            (0, 255, 0),
            (255, 150, 0),
            (0, 255, 255),
            (255, 0, 255)
        ]

        for index, lane in enumerate(self.lanes):

            polygon = lane["polygon"]
            direction = np.array(
                lane["direction"],
                dtype=float
            )

            color = colors[index % len(colors)]

            cv2.polylines(
                frame,
                [polygon],
                True,
                color,
                2
            )

            center = np.mean(
                polygon,
                axis=0
            ).astype(int)

            direction = direction / np.linalg.norm(
                direction
            )

            start = tuple(
                (center - direction * 15).astype(int)
            )

            end = tuple(
                (center + direction * 15).astype(int)
            )

            cv2.arrowedLine(
                frame,
                start,
                end,
                color,
                2,
                tipLength=0.3
            )

            cv2.putText(
                frame,
                str(lane["id"]),
                (
                    int(center[0]),
                    max(15, int(center[1]) - 20)
                ),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                1
            )

        return frame