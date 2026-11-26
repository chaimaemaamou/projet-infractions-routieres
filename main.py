
import argparse
import cv2

from src.video_reader import VideoReader
from src.preprocessing import letterbox_frame
from detection.detector import VehicleDetector
from src.tracking import VehicleTracker


def prepare_for_m2(data, width, height):

    packet = data.copy()

    frame, transform = letterbox_frame(
        data["frame"], width, height
    )

    packet["frame"] = frame
    packet["width"] = width
    packet["height"] = height
    packet["preprocessing"] = transform

    return packet


def main():

    parser = argparse.ArgumentParser(
        description="Pipeline M1 + M2 + M3"
    )

    parser.add_argument(
        "--source",
        default="video/test_video.avi"
    )

    parser.add_argument(
        "--width",
        type=int,
        default=640
    )

    parser.add_argument(
        "--height",
        type=int,
        default=480
    )

    parser.add_argument(
        "--max-fps",
        type=float,
        default=30
    )

    args = parser.parse_args()

    # M2 : Initialisation du modele YOLO26n
    detector = VehicleDetector(
        "yolo26n.pt",
        confidence=0.25,
        device="cpu",
        image_size=640
    )

    # M3 : Initialisation de ByteTrack
    tracker = VehicleTracker()

    print("Demarrage du pipeline M1 + M2 + M3")

    try:

        # M1 : Acquisition video
        with VideoReader(
            source=args.source,
            max_fps=args.max_fps
        ) as reader:

            while True:

                # M1 : Lecture de l'image
                data = reader.read()

                if data is None:
                    print("Fin de la video")
                    break

                # M1 : Preparation pour M2
                packet = prepare_for_m2(
                    data,
                    args.width,
                    args.height
                )

                # M2 : Detection des vehicules
                result = detector.detect(packet)

                # M3 : Tracking et trajectoires
                annotated_frame, tracked_vehicles = (
                    tracker.process_frame(
                        data["frame"],
                        result
                    )
                )

                # Affichage des informations
                print(
                    f"Frame: {result['frame_id']} "
                    f"| Detections M2: "
                    f"{len(result['detections'])} "
                    f"| Vehicules suivis M3: "
                    f"{len(tracked_vehicles)} "
                    f"| Detection: "
                    f"{result['detection_ms']:.2f} ms"
                )

                # Affichage de la video
                cv2.imshow(
                    "M1 + M2 + M3 - Tracking",
                    annotated_frame
                )

                # Appuyer sur Q pour quitter
                if cv2.waitKey(100) & 0xFF == ord("q"):
                    print("Arret manuel")
                    break

    finally:

        cv2.destroyAllWindows()

        print("Pipeline termine")


if __name__ == "__main__":
    main()
