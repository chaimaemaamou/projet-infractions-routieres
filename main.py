
import argparse
import json
import cv2

from src.video_reader import VideoReader
from src.preprocessing import letterbox_frame
from detection.detector import VehicleDetector
from src.tracking import VehicleTracker
from src.infractions.wrong_way import WrongWayDetector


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
        "--width", type=int, default=640
    )

    parser.add_argument(
        "--height", type=int, default=480
    )

    parser.add_argument(
        "--max-fps", type=float, default=30
    )

    parser.add_argument(
        "--wrong-way", action="store_true"
    )

    parser.add_argument(
        "--direction",
        nargs=2,
        type=float,
        default=[0, -1]
    )

    parser.add_argument(
        "--roi",
        nargs=4,
        type=int,
        default=None
    )

    args = parser.parse_args()

    # ==========================================
    # M2 : Detection des vehicules avec YOLO26n
    # ==========================================

    detector = VehicleDetector(
        "yolo26n.pt",
        confidence=0.25,
        device="cpu",
        image_size=640
    )

    # ==========================================
    # M3 : Tracking ByteTrack
    # ==========================================

    tracker = VehicleTracker()

    # ==========================================
    # M3 : Detection du sens interdit
    # ==========================================

    wrong_way_detector = WrongWayDetector(
        allowed_direction=args.direction,
        min_displacement=50,
        min_points=10,
        confirmation_frames=5,
        roi=args.roi
    ) if args.wrong_way else None

    wrong_way_ids = set()

    total_infractions = 0

    window_name = "M1 + M2 + M3 - Infractions"

    print("Demarrage du pipeline M1 + M2 + M3")

    try:

        # Creation d'une fenetre redimensionnable
        cv2.namedWindow(
            window_name,
            cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO
        )

        cv2.resizeWindow(
            window_name,
            960,
            540
        )

        with VideoReader(
            source=args.source,
            max_fps=args.max_fps
        ) as reader:

            while True:

                # ==============================
                # M1 : Acquisition video
                # ==============================

                data = reader.read()

                if data is None:
                    print("Fin de la video")
                    break

                # ==============================
                # M1 : Pretraitement
                # ==============================

                packet = prepare_for_m2(
                    data,
                    args.width,
                    args.height
                )

                # ==============================
                # M2 : Detection YOLO26n
                # ==============================

                result = detector.detect(packet)

                # ==============================
                # M3 : Tracking ByteTrack
                # ==============================

                annotated_frame, tracked_vehicles = (
                    tracker.process_frame(
                        data["frame"],
                        result
                    )
                )

                # ==============================
                # M3 : Detection des infractions
                # ==============================

                infractions = []

                if wrong_way_detector is not None:

                    infractions = (
                        wrong_way_detector.detect(
                            tracked_vehicles
                        )
                    )

                # Traitement des nouvelles infractions

                for infraction in infractions:

                    track_id = infraction["track_id"]

                    wrong_way_ids.add(track_id)

                    total_infractions += 1

                    # Informations temporelles

                    infraction["camera_id"] = (
                        result["camera_id"]
                    )

                    infraction["frame_id"] = (
                        result["frame_id"]
                    )

                    infraction["timestamp"] = (
                        result["timestamp"]
                    )

                    infraction["video_timestamp_ms"] = (
                        result["video_timestamp_ms"]
                    )

                    print(
                        "INFRACTION POTENTIELLE :",
                        json.dumps(infraction)
                    )

                # ==============================
                # Affichage des vehicules signales
                # ==============================

                for vehicle in tracked_vehicles:

                    track_id = vehicle["track_id"]

                    if track_id in wrong_way_ids:

                        x1, y1, x2, y2 = vehicle["bbox"]

                        cv2.rectangle(
                            annotated_frame,
                            (x1, y1),
                            (x2, y2),
                            (0, 0, 255),
                            4
                        )

                        cv2.putText(
                            annotated_frame,
                            f"ID:{track_id} WRONG WAY",
                            (x1, max(25, y1 - 25)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.8,
                            (0, 0, 255),
                            2
                        )

                # ==============================
                # Affichage de la zone ROI
                # ==============================

                if args.wrong_way and args.roi is not None:

                    x1, y1, x2, y2 = args.roi

                    cv2.rectangle(
                        annotated_frame,
                        (x1, y1),
                        (x2, y2),
                        (0, 255, 255),
                        3
                    )

                    cv2.putText(
                        annotated_frame,
                        "ZONE SURVEILLEE",
                        (x1, max(25, y1 - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 255, 255),
                        2
                    )

                # ==============================
                # Informations dans le terminal
                # ==============================

                print(
                    f"Frame: {result['frame_id']} "
                    f"| Detections M2: "
                    f"{len(result['detections'])} "
                    f"| Vehicules suivis M3: "
                    f"{len(tracked_vehicles)} "
                    f"| Nouvelles infractions: "
                    f"{len(infractions)} "
                    f"| Total: {total_infractions}"
                )

                # ==============================
                # Redimensionnement de l'affichage
                # ==============================

                h, w = annotated_frame.shape[:2]

                scale = min(
                    960 / w,
                    540 / h,
                    1.0
                )

                display_frame = cv2.resize(
                    annotated_frame,
                    (
                        max(1, int(w * scale)),
                        max(1, int(h * scale))
                    ),
                    interpolation=cv2.INTER_AREA
                )

                # ==============================
                # Affichage du compteur
                # ==============================

                cv2.putText(
                    display_frame,
                    f"Infractions: {total_infractions}",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 0, 255),
                    2
                )

                # Affichage de la video

                cv2.imshow(
                    window_name,
                    display_frame
                )

                # Appuyer sur Q pour quitter

                if cv2.waitKey(100) & 0xFF == ord("q"):
                    print("Arret manuel")
                    break

    finally:

        cv2.destroyAllWindows()

        print("Pipeline termine")

        print(
            "Total des infractions potentielles :",
            total_infractions
        )


if __name__ == "__main__":
    main()
