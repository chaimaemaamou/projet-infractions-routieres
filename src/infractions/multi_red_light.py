import cv2
import numpy as np

from src.infractions.red_light import RedLightDetector


class MultiRedLightDetector:

    def __init__(self, lanes, min_displacement=3):

        if not lanes:
            raise ValueError("Aucune voie configuree")

        self.lanes = []
        self.detectors = {}
        self.reported_ids = set()

        for lane in lanes:

            lane_id = lane["id"]

            if lane_id in self.detectors:
                raise ValueError(
                    f"Voie dupliquee : {lane_id}"
                )

            polygon = np.array(
                lane["polygon"],
                dtype=np.int32
            )

            if (
                polygon.ndim != 2
                or polygon.shape[1] != 2
                or len(polygon) < 3
                or cv2.contourArea(polygon) <= 0
            ):
                raise ValueError(
                    f"Polygone invalide : {lane_id}"
                )

            stop_line = lane["stop_line"]

            if len(stop_line) != 2:
                raise ValueError("Ligne d'arret invalide")

            start = np.array(
                stop_line[0],
                dtype=float
            )

            end = np.array(
                stop_line[1],
                dtype=float
            )

            if start.shape != (2,) or end.shape != (2,):
                raise ValueError("Coordonnees invalides")

            if np.linalg.norm(end - start) == 0:
                raise ValueError("Ligne d'arret nulle")

            light_id = lane["light_id"]

            if not isinstance(light_id, str) or not light_id.strip():
                raise ValueError("Identifiant de feu invalide")

            displacement = lane.get(
                "min_displacement",
                min_displacement
            )

            if displacement <= 0:
                raise ValueError(
                    "Deplacement minimal invalide"
                )

            detector = RedLightDetector(
                stop_line=stop_line,
                light_ids=(light_id,),
                min_displacement=displacement
            )

            self.detectors[lane_id] = detector

            self.lanes.append({
                "id": lane_id,
                "polygon": polygon,
                "stop_line": stop_line,
                "light_id": light_id
            })

    # ==========================================
    # VERIFICATION DE LA POSITION
    # ==========================================

    def is_inside_lane(self, position, polygon):

        x, y = position

        return cv2.pointPolygonTest(
            polygon,
            (float(x), float(y)),
            False
        ) >= 0

    # ==========================================
    # DETECTION DES INFRACTIONS
    # ==========================================

    def detect(self, tracked_vehicles, light_states):

        infractions = []

        lane_vehicles = {
            lane["id"]: []
            for lane in self.lanes
        }

        for vehicle in tracked_vehicles:

            matching_lanes = []

            for lane in self.lanes:

                if self.is_inside_lane(
                    vehicle["position"],
                    lane["polygon"]
                ):

                    matching_lanes.append(lane["id"])

            # Ignorer les positions ambigues
            if len(matching_lanes) != 1:
                continue

            lane_id = matching_lanes[0]

            lane_vehicles[lane_id].append(vehicle)

        for lane in self.lanes:

            lane_id = lane["id"]

            light_id = lane["light_id"]

            detector = self.detectors[lane_id]

            state = light_states.get(
                light_id,
                "unknown"
            )

            lane_infractions = detector.detect(
                lane_vehicles[lane_id],
                {light_id: state}
            )

            for infraction in lane_infractions:

                track_id = infraction["track_id"]

                if track_id in self.reported_ids:
                    continue

                infraction["lane_id"] = lane_id

                infraction["light_id"] = light_id

                infraction["light_state"] = state

                infractions.append(infraction)

                self.reported_ids.add(track_id)

        return infractions

    # ==========================================
    # AFFICHAGE DES VOIES ET LIGNES D'ARRET
    # ==========================================

    def draw(self, frame, light_states):

        colors = {
            "red": (0, 0, 255),
            "green": (0, 255, 0),
            "yellow": (0, 255, 255),
            "unknown": (180, 180, 180)
        }

        for lane in self.lanes:

            polygon = lane["polygon"]

            light_id = lane["light_id"]

            state = light_states.get(
                light_id,
                "unknown"
            )

            color = colors.get(
                state,
                (180, 180, 180)
            )

            # Dessiner le polygone de la voie
            cv2.polylines(
                frame,
                [polygon],
                True,
                color,
                2
            )

            # Dessiner la ligne d'arret
            start = tuple(
                map(int, lane["stop_line"][0])
            )

            end = tuple(
                map(int, lane["stop_line"][1])
            )

            cv2.line(
                frame,
                start,
                end,
                (0, 255, 255),
                3
            )

            # Position du texte
            center = np.mean(
                polygon,
                axis=0
            ).astype(int)

            label = (
                f"{lane['id']} | "
                f"{light_id}: {state.upper()}"
            )

            cv2.putText(
                frame,
                label,
                (
                    int(center[0]),
                    max(15, int(center[1]))
                ),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                1
            )

        return frame