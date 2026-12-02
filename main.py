import argparse
import json

import cv2
import numpy as np

from src.video_reader import VideoReader
from src.preprocessing import letterbox_frame
from src.adaptive_thresholds import adaptive_displacement

from detection.detector import VehicleDetector
from src.tracking import VehicleTracker

from src.infractions.wrong_way import WrongWayDetector
from src.infractions.red_light import RedLightDetector
from src.infractions.traffic_light import TrafficLightDetector
from src.infractions.multi_lane import MultiLaneDetector
from src.infractions.multi_red_light import MultiRedLightDetector

from src.scene_config import (
    load_scene_config,
    validate_frame_resolution
)


def prepare_for_m2(data, width, height):

    frame, metadata = letterbox_frame(
        data["frame"],
        width,
        height
    )

    packet = data.copy()

    packet["frame"] = frame
    packet["width"] = width
    packet["height"] = height
    packet["preprocessing"] = metadata

    return packet


def main():

    parser = argparse.ArgumentParser()

    # ==========================================
    # CONFIGURATION JSON
    # ==========================================

    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Fichier JSON de configuration de la scene"
    )

    # ==========================================
    # PARAMETRES GENERAUX
    # ==========================================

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
        type=int,
        default=30
    )

    parser.add_argument(
        "--end-seconds",
        type=float,
        default=None
    )

    # ==========================================
    # PARAMETRES YOLO
    # ==========================================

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
    parser.add_argument(
        "--model",
        default="yolo26n.pt",
        help="Modele YOLO (fichier .pt ou dossier OpenVINO)"
    )

    # ==========================================
    # PARAMETRES BYTETRACK
    # ==========================================

    parser.add_argument(
        "--tracking-profile",
        choices=["standard", "sensitive"],
        default="standard"
    )

    # ==========================================
    # PARAMETRES CONTRESENS
    # ==========================================

    parser.add_argument(
        "--wrong-way",
        action="store_true"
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

    parser.add_argument(
        "--roi-polygon",
        nargs="+",
        type=int,
        default=None
    )

    parser.add_argument(
        "--min-displacement",
        type=float,
        default=None
    )

    parser.add_argument(
        "--min-points",
        type=int,
        default=10
    )

    parser.add_argument(
        "--confirmation-frames",
        type=int,
        default=5
    )

    parser.add_argument(
        "--direction-threshold",
        type=float,
        default=-0.75
    )

    # ==========================================
    # PARAMETRES FEU ROUGE
    # ==========================================

    parser.add_argument(
        "--red-light",
        action="store_true"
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

    args = parser.parse_args()

    # ==========================================
    # CHARGEMENT DE LA CONFIGURATION JSON
    # ==========================================

    scene_config = None
    multi_lane_detector = None

    if args.config is not None:

        try:

            scene_config = load_scene_config(
                args.config
            )

        except (
            OSError,
            ValueError,
            KeyError,
            TypeError
        ) as error:

            parser.error(
                f"Configuration JSON invalide : {error}"
            )

        detection_config = scene_config["detection"]
        wrong_way_config = scene_config["wrong_way"]

        args.confidence = detection_config["confidence"]

        args.image_size = detection_config["image_size"]

        args.max_fps = detection_config["max_fps"]

        args.tracking_profile = (
            detection_config["tracking_profile"]
        )

        args.wrong_way = wrong_way_config["enabled"]

        args.red_light = scene_config["red_light"]["enabled"]

        args.roi = None
        args.roi_polygon = None

        print("\n===== CONFIGURATION JSON =====")

        print("Scene :", scene_config["scene_id"])

        print("Camera :", scene_config["camera_id"])

        print(
            "Nombre de voies :",
            len(wrong_way_config.get("lanes", [])) + len(scene_config["red_light"].get("lanes", []))
        )

        print("==============================\n")

    # ==========================================
    # VALIDATION DES PARAMETRES
    # ==========================================

    if not 0 < args.confidence <= 1:

        parser.error("Confiance YOLO invalide")

    if args.image_size <= 0 or args.image_size % 32 != 0:

        parser.error(
            "--image-size doit etre un multiple positif de 32"
        )

    if min(args.width, args.height, args.max_fps) <= 0:

        parser.error("Dimensions ou FPS invalides")

    if args.end_seconds is not None:

        if args.end_seconds <= 0:

            parser.error("Duree invalide")

    if args.min_displacement is not None:

        if args.min_displacement <= 0:

            parser.error("Deplacement minimal invalide")

    if not 2 <= args.min_points <= 30:

        parser.error(
            "--min-points doit etre entre 2 et 30"
        )

    if args.confirmation_frames < 1:

        parser.error("Confirmation invalide")

    if not -1 < args.direction_threshold < 0:

        parser.error("Seuil de direction invalide")

    if args.roi is not None and args.roi_polygon is not None:

        parser.error(
            "Utiliser --roi ou --roi-polygon"
        )

    # ==========================================
    # PREPARATION DU POLYGONE MANUEL
    # ==========================================

    roi_polygon = None

    if args.roi_polygon is not None:

        values = args.roi_polygon

        if len(values) < 6 or len(values) % 2 != 0:

            parser.error(
                "Le polygone doit contenir au moins "
                "trois couples de coordonnees"
            )

        roi_polygon = [
            (values[i], values[i + 1])
            for i in range(0, len(values), 2)
        ]

    # ==========================================
    # VALIDATION DU FEU ROUGE
    # ==========================================

    if args.red_light and args.end_seconds is None:
        parser.error("Le feu rouge necessite --end-seconds")

    if args.red_light and scene_config is None:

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

    # ==========================================
    # AFFICHAGE DE LA CONFIGURATION
    # ==========================================

    print("\n===== CONFIGURATION M3 =====")

    print("Source :", args.source)

    print("Confiance YOLO :", args.confidence)

    print("Taille inference :", args.image_size)

    print("FPS maximum :", args.max_fps)

    print("Profil ByteTrack :", args.tracking_profile)

    print("Contresens active :", args.wrong_way)

    print("Feu rouge active :", args.red_light)

    print("Mode JSON :", scene_config is not None)

    print("============================\n")

    # ==========================================
    # INITIALISATION M2
    # ==========================================

    detector = VehicleDetector(
        args.model,
        confidence=args.confidence,
        device="cpu",
        image_size=args.image_size
    )

    # ==========================================
    # INITIALISATION BYTETRACK
    # ==========================================

    if args.tracking_profile == "sensitive":

        tracker = VehicleTracker(
            track_high_thresh=0.15,
            track_low_thresh=0.10,
            new_track_thresh=0.15,
            track_buffer=30,
            match_thresh=0.85,
            fuse_score=False
        )

        print("\n===== BYTETRACK SENSITIVE =====")

        print("High threshold : 0.15")

        print("Low threshold : 0.10")

        print("New track threshold : 0.15")

        print("Track buffer : 30")

        print("Match threshold : 0.85")

        print("Fuse score : False")

        print("===============================\n")

    else:

        tracker = VehicleTracker()

        print("ByteTrack standard initialise")

    # ==========================================
    # INITIALISATION DES DETECTEURS
    # ==========================================

    wrong_way_detector = None

    traffic_light_detector = None

    red_light_detector = None
    multi_red_light_detector = None

    # ==========================================
    # INITIALISATION DU FEU ROUGE
    # ==========================================

    if args.red_light and scene_config is not None:

        red_config = scene_config["red_light"]

        traffic_light_detector = TrafficLightDetector(
            rois=red_config["lights"]
        )

        multi_red_light_detector = MultiRedLightDetector(
            lanes=red_config["lanes"],
            min_displacement=red_config.get(
                "min_displacement", 3
            )
        )

        print("Feu rouge multivoie initialise")
        print("Nombre de feux :", len(red_config["lights"]))
        print("Nombre de voies :", len(red_config["lanes"]))

    elif args.red_light:

        traffic_light_detector = TrafficLightDetector(
            rois={
                "Feu A": tuple(args.light_a),
                "Feu B": tuple(args.light_b)
            }
        )

        x1, y1, x2, y2 = args.stop_line

        red_light_detector = RedLightDetector(
            stop_line=((x1, y1), (x2, y2))
        )

    # ==========================================
    # COMPTEURS ET IDENTIFIANTS
    # ==========================================

    wrong_way_ids = set()

    red_light_ids = set()

    total_wrong_way = 0

    total_red_light = 0

    source_shape = None

    window_name = "M1 + M2 + M3 - Infractions"

    # ==========================================
    # TRAITEMENT VIDEO
    # ==========================================

    try:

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

                data = reader.read()

                if data is None:

                    break

                frame = data["frame"]

                # ==================================
                # LIMITATION DE LA DUREE
                # ==================================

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

                # ==================================
                # RESOLUTION ORIGINALE
                # ==================================

                height, width = frame.shape[:2]

                if source_shape is None:

                    source_shape = (height, width)

                    print(
                        "Resolution originale :",
                        width,
                        "x",
                        height
                    )

                elif source_shape != (height, width):

                    raise RuntimeError(
                        "Changement de resolution : "
                        "une nouvelle calibration est necessaire"
                    )

                # ==================================
                # VALIDATION DE LA SCENE JSON
                # ==================================

                if scene_config is not None:

                    validate_frame_resolution(
                        scene_config,
                        frame
                    )

                # ==================================
                # INITIALISATION MULTIVOIE
                # ==================================

                if (
                    scene_config is not None
                    and args.wrong_way
                    and multi_lane_detector is None
                ):

                    config = scene_config["wrong_way"]

                    min_displacement = config.get(
                        "min_displacement"
                    )

                    if min_displacement is None:

                        min_displacement = adaptive_displacement(
                            width,
                            height
                        )

                    lanes = []

                    for lane in config["lanes"]:

                        lane = lane.copy()

                        if lane.get("min_displacement") is None:

                            lane["min_displacement"] = (
                                min_displacement
                            )

                        lanes.append(lane)

                    multi_lane_detector = MultiLaneDetector(
                        lanes=lanes,
                        min_displacement=min_displacement,
                        min_points=config["min_points"],
                        confirmation_frames=config[
                            "confirmation_frames"
                        ],
                        direction_threshold=config[
                            "direction_threshold"
                        ]
                    )

                    print("\n===== CONFIGURATION MULTIVOIE =====")

                    print(
                        "Nombre de voies :",
                        len(lanes)
                    )

                    print(
                        "Deplacement minimal :",
                        round(min_displacement, 2),
                        "pixels"
                    )

                    for lane in lanes:

                        print(
                            "Voie :",
                            lane["id"],
                            "| Direction :",
                            lane["direction"]
                        )

                    print("====================================\n")

                # ==================================
                # INITIALISATION CONTRESENS MANUEL
                # ==================================

                if (
                    args.wrong_way
                    and wrong_way_detector is None
                    and scene_config is None
                ):

                    if args.min_displacement is None:

                        min_displacement = adaptive_displacement(
                            width,
                            height
                        )

                    else:

                        min_displacement = args.min_displacement

                    # Verification du polygone

                    if roi_polygon is not None:

                        for x, y in roi_polygon:

                            if not (
                                0 <= x < width
                                and 0 <= y < height
                            ):

                                raise ValueError(
                                    "Point du polygone hors image"
                                )

                    # Verification du rectangle

                    if args.roi is not None:

                        x1, y1, x2, y2 = args.roi

                        if not (
                            0 <= x1 < x2 < width
                            and 0 <= y1 < y2 < height
                        ):

                            raise ValueError("ROI invalide")

                    wrong_way_detector = WrongWayDetector(
                        allowed_direction=args.direction,
                        min_displacement=min_displacement,
                        min_points=args.min_points,
                        confirmation_frames=args.confirmation_frames,
                        roi=args.roi,
                        roi_polygon=roi_polygon,
                        direction_threshold=args.direction_threshold
                    )

                    print("\n===== CONFIGURATION CONTRESENS =====")

                    print(
                        "Deplacement minimal :",
                        round(min_displacement, 2),
                        "pixels"
                    )

                    print(
                        "Direction autorisee :",
                        args.direction
                    )

                    print(
                        "ROI polygonale :",
                        roi_polygon
                    )

                    print(
                        "Points minimum :",
                        args.min_points
                    )

                    print(
                        "Frames de confirmation :",
                        args.confirmation_frames
                    )

                    print(
                        "Seuil de direction :",
                        args.direction_threshold
                    )

                    print("====================================\n")

                # ==================================
                # PREPARATION M1 VERS M2
                # ==================================

                packet = prepare_for_m2(
                    data,
                    args.width,
                    args.height
                )

                # ==================================
                # DETECTION YOLO M2
                # ==================================

                result = detector.detect(packet)

                # ==================================
                # TRACKING M3
                # ==================================

                annotated_frame, tracked_vehicles = (
                    tracker.process_frame(
                        frame,
                        result
                    )
                )

                infractions = []

                light_states = {}

                # ==================================
                # DETECTION MULTIVOIE
                # ==================================

                if multi_lane_detector is not None:

                    infractions.extend(
                        multi_lane_detector.detect(
                            tracked_vehicles
                        )
                    )

                    multi_lane_detector.draw(
                        annotated_frame
                    )

                # ==================================
                # DETECTION CONTRESENS MANUEL
                # ==================================

                if wrong_way_detector is not None:

                    infractions.extend(
                        wrong_way_detector.detect(
                            tracked_vehicles
                        )
                    )

                # ==================================
                # DETECTION DU FEU ROUGE
                # ==================================

                if multi_red_light_detector is not None:

                    light_states = traffic_light_detector.detect(
                        frame
                    )

                    infractions.extend(
                        multi_red_light_detector.detect(
                            tracked_vehicles,
                            light_states
                        )
                    )

                    multi_red_light_detector.draw(
                        annotated_frame,
                        light_states
                    )

                    traffic_light_detector.draw(
                        annotated_frame,
                        light_states
                    )

                elif red_light_detector is not None:

                    light_states = (
                        traffic_light_detector.detect(
                            frame
                        )
                    )

                    infractions.extend(
                        red_light_detector.detect(
                            tracked_vehicles,
                            light_states
                        )
                    )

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

                # ==================================
                # TRAITEMENT DES INFRACTIONS
                # ==================================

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

                    infraction["video_timestamp_ms"] = result.get(
                        "video_timestamp_ms"
                    )

                    if scene_config is not None:

                        infraction["camera_id"] = (
                            scene_config["camera_id"]
                        )

                        infraction["scene_id"] = (
                            scene_config["scene_id"]
                        )

                    print(
                        "INFRACTION POTENTIELLE :",
                        json.dumps(infraction)
                    )

                               # ==================================
                # AFFICHAGE UNIQUE DES VEHICULES
                # ==================================

                for vehicle in tracked_vehicles:

                    track_id = vehicle["track_id"]

                    class_name = vehicle["class_name"]

                    confidence = vehicle["confidence"]

                    x1, y1, x2, y2 = vehicle["bbox"]

                    labels = []

                    if track_id in wrong_way_ids:

                        labels.append("WRONG WAY")

                    if track_id in red_light_ids:

                        labels.append("RED LIGHT")

                    # Vehicule en infraction
                    if labels:

                        color = (0, 0, 255)

                        thickness = 3

                        label = (
                            f"ID:{track_id} "
                            f"{class_name} | "
                            + " + ".join(labels)
                        )

                    # Vehicule normal
                    else:

                        color = (255, 0, 0)

                        thickness = 2

                        label = (
                            f"ID:{track_id} "
                            f"{class_name} "
                            f"{confidence:.2f}"
                        )

                    # Rectangle unique
                    cv2.rectangle(
                        annotated_frame,
                        (x1, y1),
                        (x2, y2),
                        color,
                        thickness
                    )

                    # Parametres du texte
                    font = cv2.FONT_HERSHEY_SIMPLEX
                    font_scale = 0.5
                    text_thickness = 1

                    (text_width, text_height), baseline = (
                        cv2.getTextSize(
                            label,
                            font,
                            font_scale,
                            text_thickness
                        )
                    )

                    # Dimensions de l'image
                    image_h, image_w = (
                        annotated_frame.shape[:2]
                    )

                    # Position du texte
                    label_x = max(
                        0,
                        min(
                            x1,
                            image_w - text_width - 8
                        )
                    )

                    label_y = max(
                        text_height + 6,
                        min(y1 - 5, image_h - baseline - 4)
                    )

                    # Fond colore pour la lisibilite
                    cv2.rectangle(
                        annotated_frame,
                        (
                            label_x,
                            label_y - text_height - 5
                        ),
                        (
                            label_x + text_width + 8,
                            label_y + baseline + 3
                        ),
                        color,
                        -1
                    )

                    # Texte blanc unique
                    cv2.putText(
                        annotated_frame,
                        label,
                        (label_x + 4, label_y),
                        font,
                        font_scale,
                        (255, 255, 255),
                        text_thickness,
                        cv2.LINE_AA
                    )

                # ==================================
                # AFFICHAGE ROI RECTANGULAIRE
                # ==================================

                if (
                    args.wrong_way
                    and args.roi is not None
                    and scene_config is None
                ):

                    x1, y1, x2, y2 = args.roi

                    cv2.rectangle(
                        annotated_frame,
                        (x1, y1),
                        (x2, y2),
                        (0, 255, 255),
                        2
                    )

                # ==================================
                # AFFICHAGE ROI POLYGONALE
                # ==================================

                if (
                    args.wrong_way
                    and roi_polygon is not None
                    and scene_config is None
                ):

                    polygon = np.array(
                        roi_polygon,
                        dtype=np.int32
                    )

                    cv2.polylines(
                        annotated_frame,
                        [polygon],
                        True,
                        (0, 255, 255),
                        2
                    )

                # ==================================
                # INFORMATIONS TERMINAL
                # ==================================

                print(
                    f"Frame {result.get('frame_id')} | "
                    f"M2: {len(result['detections'])} | "
                    f"M3: {len(tracked_vehicles)} | "
                    f"Feux: {light_states}"
                )

                # ==================================
                # REDIMENSIONNEMENT DE L'AFFICHAGE
                # ==================================

                h, w = annotated_frame.shape[:2]

                scale = min(
                    960 / w,
                    540 / h
                )

                interpolation = (
                    cv2.INTER_LINEAR
                    if scale > 1
                    else cv2.INTER_AREA
                )

                display = cv2.resize(
                    annotated_frame,
                    (
                        max(1, int(w * scale)),
                        max(1, int(h * scale))
                    ),
                    interpolation=interpolation
                )

                # ==================================
                # FOND DES COMPTEURS
                # ==================================

                cv2.rectangle(
                    display,
                    (5, 5),
                    (260, 105),
                    (0, 0, 0),
                    -1
                )

                # ==================================
                # COMPTEUR CONTRESENS
                # ==================================

                cv2.putText(
                    display,
                    f"Contresens: {total_wrong_way}",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2
                )

                # ==================================
                # COMPTEUR FEU ROUGE
                # ==================================

                cv2.putText(
                    display,
                    f"Feu rouge: {total_red_light}",
                    (15, 60),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2
                )

                # ==================================
                # COMPTEUR DES VOIES
                # ==================================

                if multi_lane_detector is not None:

                    number_of_lanes = len(
                        multi_lane_detector.lanes
                    )

                elif wrong_way_detector is not None:

                    number_of_lanes = 1

                else:

                    number_of_lanes = 0

                if multi_red_light_detector is not None:

                    number_of_lanes += len(
                        scene_config["red_light"]["lanes"]
                    )

                elif red_light_detector is not None:

                    number_of_lanes += 1

                cv2.putText(
                    display,
                    f"Voies: {number_of_lanes}",
                    (15, 90),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 255),
                    2
                )

                # ==================================
                # AFFICHAGE DE L'ETAT DES FEUX
                # ==================================

                colors = {
                    "red": (0, 0, 255),
                    "green": (0, 255, 0),
                    "yellow": (0, 255, 255),
                    "unknown": (180, 180, 180)
                }

                for index, (name, state) in enumerate(
                    light_states.items()
                ):

                    cv2.putText(
                        display,
                        f"{name}: {state.upper()}",
                        (15, 130 + index * 25),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        colors.get(
                            state,
                            (180, 180, 180)
                        ),
                        2
                    )

                # ==================================
                # AFFICHAGE FINAL
                # ==================================

                cv2.imshow(
                    window_name,
                    display
                )

                if cv2.waitKey(100) & 0xFF == ord("q"):

                    break

    finally:

        cv2.destroyAllWindows()

        print("\n===== BILAN M3 =====")

        print(
            "Contresens :",
            total_wrong_way
        )

        print(
            "Feux rouges :",
            total_red_light
        )

        print(
            "Total infractions :",
            total_wrong_way + total_red_light
        )


if __name__ == "__main__":

    main()