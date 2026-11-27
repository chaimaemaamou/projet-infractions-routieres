
import argparse
import json
import cv2

from src.video_reader import VideoReader
from src.preprocessing import letterbox_frame

from detection.detector import VehicleDetector
from src.tracking import VehicleTracker

from src.infractions.wrong_way import WrongWayDetector
from src.infractions.red_light import RedLightDetector
from src.infractions.traffic_light import TrafficLightDetector


def prepare_for_m2(data, width, height):

    frame, metadata = letterbox_frame(
        data["frame"], width, height
    )

    packet = data.copy()

    packet["frame"] = frame
    packet["width"] = width
    packet["height"] = height
    packet["preprocessing"] = metadata

    return packet


def main():

    parser = argparse.ArgumentParser()

    # Parametres generaux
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
        "--max-fps", type=int, default=30
    )

    # Parametres YOLO configurables
    parser.add_argument(
        "--confidence",
        type=float,
        default=0.25
    )

    parser.add_argument(
        "--image-size",
        type=int,
        default=640
    )

    # Parametres du contresens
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

    # Parametres du feu rouge
    parser.add_argument(
        "--red-light", action="store_true"
    )

    parser.add_argument(
        "--light-a",
        nargs=4,
        type=int,
        default=None
    )

    parser.add_argument(
        "--light-b",
        nargs=4,
        type=int,
        default=None
    )

    parser.add_argument(
        "--stop-line",
        nargs=4,
        type=int,
        default=None
    )

    parser.add_argument(
        "--end-seconds",
        type=float,
        default=None
    )

    args = parser.parse_args()

    # Verification des parametres
    if not 0 < args.confidence <= 1:
        parser.error(
            "--confidence doit etre compris entre 0 et 1"
        )

    if args.image_size <= 0 or args.image_size % 32 != 0:
        parser.error(
            "--image-size doit etre un multiple positif de 32"
        )

    if args.end_seconds is not None:
        if args.end_seconds <= 0:
            parser.error(
                "--end-seconds doit etre positif"
            )

    if args.red_light:

        if not all([
            args.light_a,
            args.light_b,
            args.stop_line,
            args.end_seconds
        ]):
            parser.error(
                "Le feu rouge necessite --light-a, "
                "--light-b, --stop-line et --end-seconds"
            )

    print("\n===== CONFIGURATION M3 =====")
    print("Source :", args.source)
    print("Confiance YOLO :", args.confidence)
    print("Taille inference :", args.image_size)
    print("FPS maximum :", args.max_fps)
    print("Contresens active :", args.wrong_way)
    print("Feu rouge active :", args.red_light)
    print("============================\n")

    # Initialisation M2
    detector = VehicleDetector(
        "yolo26n.pt",
        confidence=args.confidence,
        device="cpu",
        image_size=args.image_size
    )

    # Initialisation M3
    tracker = VehicleTracker()

    wrong_way_detector = None
    traffic_light_detector = None
    red_light_detector = None

    # Initialisation du contresens
    if args.wrong_way:

        wrong_way_detector = WrongWayDetector(
            allowed_direction=args.direction,
            min_displacement=50,
            min_points=10,
            confirmation_frames=5,
            roi=args.roi
        )

    # Initialisation du feu rouge
    if args.red_light:

        traffic_light_detector = TrafficLightDetector(
            rois={
                "Feu A": tuple(args.light_a),
                "Feu B": tuple(args.light_b)
            }
        )

        x1, y1, x2, y2 = args.stop_line

        stop_line = (
            (x1, y1),
            (x2, y2)
        )

        red_light_detector = RedLightDetector(
            stop_line=stop_line
        )

    wrong_way_ids = set()
    red_light_ids = set()

    total_wrong_way = 0
    total_red_light = 0

    window_name = "M1 + M2 + M3 - Infractions"

    try:

        cv2.namedWindow(
            window_name,
            cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO
        )

        cv2.resizeWindow(window_name, 960, 540)

        with VideoReader(
            source=args.source,
            max_fps=args.max_fps
        ) as reader:

            while True:

                data = reader.read()

                if data is None:
                    break

                frame = data["frame"]

                # Limitation de la duree du test
                if args.end_seconds is not None:

                    video_ms = data.get(
                        "video_timestamp_ms"
                    )

                    if video_ms is None:
                        raise RuntimeError(
                            "Timestamp video indisponible"
                        )

                    if video_ms >= args.end_seconds * 1000:
                        break

                # Preparation M1 vers M2
                packet = prepare_for_m2(
                    data,
                    args.width,
                    args.height
                )

                # Detection des vehicules
                result = detector.detect(packet)

                # Tracking des vehicules
                annotated_frame, tracked_vehicles = (
                    tracker.process_frame(frame, result)
                )

                infractions = []
                light_states = {}

                # Detection du contresens
                if wrong_way_detector is not None:

                    wrong_way_events = (
                        wrong_way_detector.detect(
                            tracked_vehicles
                        )
                    )

                    infractions.extend(wrong_way_events)

                # Detection du feu rouge
                if red_light_detector is not None:

                    light_states = (
                        traffic_light_detector.detect(frame)
                    )

                    red_light_events = (
                        red_light_detector.detect(
                            tracked_vehicles,
                            light_states
                        )
                    )

                    infractions.extend(red_light_events)

                    traffic_light_detector.draw(
                        annotated_frame,
                        light_states
                    )

                    x1, y1, x2, y2 = args.stop_line

                    cv2.line(
                        annotated_frame,
                        (x1, y1),
                        (x2, y2),
                        (0, 255, 255),
                        2
                    )

                # Traitement des infractions
                for infraction in infractions:

                    track_id = infraction["track_id"]

                    if infraction["type"] == "wrong_way":

                        wrong_way_ids.add(track_id)
                        total_wrong_way += 1

                    elif infraction["type"] == "red_light":

                        red_light_ids.add(track_id)
                        total_red_light += 1

                    infraction["camera_id"] = result.get(
                        "camera_id"
                    )

                    infraction["frame_id"] = result.get(
                        "frame_id"
                    )

                    infraction["timestamp"] = result.get(
                        "timestamp"
                    )

                    infraction["video_timestamp_ms"] = (
                        result.get("video_timestamp_ms")
                    )

                    print(
                        "INFRACTION POTENTIELLE :",
                        json.dumps(infraction)
                    )

                # Affichage des vehicules en infraction
                for vehicle in tracked_vehicles:

                    track_id = vehicle["track_id"]

                    labels = []

                    if track_id in wrong_way_ids:
                        labels.append("WRONG WAY")

                    if track_id in red_light_ids:
                        labels.append("RED LIGHT")

                    if not labels:
                        continue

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
                        f"ID:{track_id} " + " + ".join(labels),
                        (x1, max(25, y1 - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 0, 255),
                        2
                    )

                # Affichage ROI du contresens
                if args.wrong_way and args.roi:

                    x1, y1, x2, y2 = args.roi

                    cv2.rectangle(
                        annotated_frame,
                        (x1, y1),
                        (x2, y2),
                        (0, 255, 255),
                        2
                    )

                # Informations dans le terminal
                print(
                    f"Frame {result.get('frame_id')} | "
                    f"M2: {len(result['detections'])} | "
                    f"M3: {len(tracked_vehicles)} | "
                    f"Feux: {light_states}"
                )

                # Redimensionnement de l'affichage
                h, w = annotated_frame.shape[:2]

                scale = min(
                    960 / w,
                    540 / h,
                    1.0
                )

                display = cv2.resize(
                    annotated_frame,
                    (int(w * scale), int(h * scale)),
                    interpolation=cv2.INTER_AREA
                )

                # Compteur du contresens
                cv2.putText(
                    display,
                    f"Contresens: {total_wrong_way}",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2
                )

                # Compteur du feu rouge
                cv2.putText(
                    display,
                    f"Feu rouge: {total_red_light}",
                    (15, 60),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2
                )

                # Affichage de l'etat des feux
                for index, (name, state) in enumerate(
                    light_states.items()
                ):

                    colors = {
                        "red": (0, 0, 255),
                        "green": (0, 255, 0),
                        "yellow": (0, 255, 255),
                        "unknown": (180, 180, 180)
                    }

                    cv2.putText(
                        display,
                        f"{name}: {state.upper()}",
                        (15, 90 + index * 25),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        colors[state],
                        2
                    )

                cv2.imshow(window_name, display)

                if cv2.waitKey(100) & 0xFF == ord("q"):
                    break

    finally:

        cv2.destroyAllWindows()

        print("\n===== BILAN M3 =====")
        print("Contresens :", total_wrong_way)
        print("Feux rouges :", total_red_light)
        print(
            "Total infractions :",
            total_wrong_way + total_red_light
        )


if __name__ == "__main__":
    main()
