import cv2
import numpy as np

from src.infractions.multi_red_light import MultiRedLightDetector

import main


original_detect = MultiRedLightDetector.detect

previous_positions = {}


def debug_detect(self, tracked_vehicles, light_states):

    active_ids = set()

    for vehicle in tracked_vehicles:

        track_id = vehicle["track_id"]

        active_ids.add(track_id)

        current = np.array(
            vehicle["position"],
            dtype=float
        )

        previous = previous_positions.get(track_id)

        if track_id == 13:

            print("\n===== DIAGNOSTIC ID 13 =====")

            print("Position actuelle :", current.tolist())

            print("Feux :", light_states)

            for lane in self.lanes:

                lane_id = lane["id"]

                detector = self.detectors[lane_id]

                inside = self.is_inside_lane(
                    current,
                    lane["polygon"]
                )

                print("Voie :", lane_id)

                print("Dans polygone :", inside)

                print(
                    "Cote actuel :",
                    round(detector.side_of_line(current), 2)
                )

                print(
                    "Historique interne :",
                    detector.previous_positions.get(track_id)
                )

                if previous is not None:

                    previous_inside = self.is_inside_lane(
                        previous,
                        lane["polygon"]
                    )

                    print(
                        "Position precedente :",
                        previous.tolist()
                    )

                    print(
                        "Precedemment dans polygone :",
                        previous_inside
                    )

                    print(
                        "Cote precedent :",
                        round(
                            detector.side_of_line(previous),
                            2
                        )
                    )

                    print(
                        "Deplacement :",
                        round(
                            np.linalg.norm(current - previous),
                            2
                        )
                    )

                    print(
                        "Franchissement ligne :",
                        detector.crosses_segment(
                            previous,
                            current
                        )
                    )

            print("============================")

        previous_positions[track_id] = current

    for track_id in list(previous_positions):

        if track_id not in active_ids:

            del previous_positions[track_id]

    return original_detect(
        self,
        tracked_vehicles,
        light_states
    )


MultiRedLightDetector.detect = debug_detect


if __name__ == "__main__":

    main.main()