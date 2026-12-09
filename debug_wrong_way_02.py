import main

from detection.detector import VehicleDetector
from src.tracking import VehicleTracker


original_detect = VehicleDetector.detect
original_tracking = VehicleTracker.process_frame


def debug_detect(self, packet):

    result = original_detect(self, packet)

    timestamp = result.get("video_timestamp_ms")

    if timestamp is not None and 4000 <= timestamp <= 8000:

        print(f"\n===== M2 | {timestamp / 1000:.2f}s =====")

        for detection in result["detections"]:

            x1, y1, x2, y2 = detection["bbox"]

            cx = (x1 + x2) / 2
            cy = y2

            print(
                f"YOLO | "
                f"Classe: {detection['class_name']} | "
                f"Confiance: {detection['confidence']:.3f} | "
                f"Position: ({cx:.1f}, {cy:.1f}) | "
                f"Taille: {x2-x1:.1f} x {y2-y1:.1f}"
            )

    return result


def debug_tracking(self, frame, result, **kwargs):

    annotated_frame, vehicles = original_tracking(
        self,
        frame,
        result,
        **kwargs
    )

    timestamp = result.get("video_timestamp_ms")

    if timestamp is not None and 4000 <= timestamp <= 8000:

        print(f"===== M3 | {timestamp / 1000:.2f}s =====")

        for vehicle in vehicles:

            print(
                f"TRACK | "
                f"ID: {vehicle['track_id']} | "
                f"Classe: {vehicle['class_name']} | "
                f"Position: {vehicle['position']} | "
                f"Trajectoire: {vehicle['trajectory']}"
            )

    return annotated_frame, vehicles


VehicleDetector.detect = debug_detect

VehicleTracker.process_frame = debug_tracking


if __name__ == "__main__":
    main.main()
