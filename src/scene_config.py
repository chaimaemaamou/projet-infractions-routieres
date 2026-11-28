import json
import math
from pathlib import Path

import cv2
import numpy as np


def validate_polygon(polygon, width, height):

    if not isinstance(polygon, list) or len(polygon) < 3:
        raise ValueError(
            "Un polygone doit contenir au moins trois points"
        )

    for point in polygon:

        if not isinstance(point, list) or len(point) != 2:
            raise ValueError("Point du polygone invalide")

        x, y = point

        if type(x) is not int or type(y) is not int:
            raise ValueError("Coordonnees non entieres")

        if not (0 <= x < width and 0 <= y < height):
            raise ValueError(
                f"Point hors image : {point}"
            )

    contour = np.array(
        polygon,
        dtype=np.float32
    )

    if cv2.contourArea(contour) <= 0:
        raise ValueError("Surface du polygone invalide")


def validate_direction(direction):

    if not isinstance(direction, list) or len(direction) != 2:
        raise ValueError("Direction invalide")

    if not all(
        type(value) in (int, float)
        and math.isfinite(value)
        for value in direction
    ):
        raise ValueError("Direction non numerique")

    if math.hypot(*direction) == 0:
        raise ValueError("Direction nulle interdite")


def load_scene_config(config_path):

    path = Path(config_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Configuration introuvable : {path}"
        )

    with path.open("r", encoding="utf-8-sig") as file:
        config = json.load(file)

    if not isinstance(config, dict):
        raise ValueError("Configuration JSON invalide")

    required_keys = [
        "scene_id",
        "camera_id",
        "resolution",
        "detection",
        "wrong_way",
        "red_light"
    ]

    for key in required_keys:

        if key not in config:
            raise ValueError(
                f"Parametre manquant : {key}"
            )

    # ==========================================
    # VALIDATION DES IDENTIFIANTS
    # ==========================================

    for key in ("scene_id", "camera_id"):

        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError(f"Identifiant invalide : {key}")

    # ==========================================
    # VALIDATION DE LA RESOLUTION
    # ==========================================

    resolution = config["resolution"]

    width = resolution["width"]
    height = resolution["height"]

    if (
        type(width) is not int
        or type(height) is not int
        or width <= 0
        or height <= 0
    ):
        raise ValueError("Resolution invalide")

    # ==========================================
    # VALIDATION DE YOLO ET BYTETRACK
    # ==========================================

    detection = config["detection"]

    confidence = detection["confidence"]
    image_size = detection["image_size"]
    max_fps = detection["max_fps"]

    if not 0 < confidence <= 1:
        raise ValueError("Confiance YOLO invalide")

    if (
        type(image_size) is not int
        or image_size <= 0
        or image_size % 32 != 0
    ):
        raise ValueError("Taille inference invalide")

    if type(max_fps) is not int or max_fps <= 0:
        raise ValueError("FPS invalide")

    profile = detection["tracking_profile"]

    if profile not in ["standard", "sensitive"]:
        raise ValueError("Profil ByteTrack invalide")

    # ==========================================
    # VALIDATION DU CONTRESENS
    # ==========================================

    wrong_way = config["wrong_way"]

    if type(wrong_way["enabled"]) is not bool:
        raise ValueError("Activation contresens invalide")

    if wrong_way["enabled"]:

        lanes = wrong_way.get("lanes", [])

        if not isinstance(lanes, list) or not lanes:
            raise ValueError("Aucune voie configuree")

        lane_ids = set()

        for lane in lanes:

            lane_id = lane["id"]

            if not isinstance(lane_id, str) or not lane_id.strip():
                raise ValueError("Identifiant de voie invalide")

            if lane_id in lane_ids:
                raise ValueError(
                    f"Voie dupliquee : {lane_id}"
                )

            lane_ids.add(lane_id)

            validate_polygon(
                lane["polygon"],
                width,
                height
            )

            validate_direction(
                lane["direction"]
            )

            # Les seuils peuvent etre propres a chaque voie
            displacement = lane.get(
                "min_displacement",
                wrong_way.get("min_displacement")
            )

            if displacement is not None:

                if (
                    type(displacement) not in (int, float)
                    or not math.isfinite(displacement)
                    or displacement <= 0
                ):
                    raise ValueError(
                        "Deplacement minimal invalide"
                    )

            min_points = lane.get(
                "min_points",
                wrong_way["min_points"]
            )

            if type(min_points) is not int or not 2 <= min_points <= 30:
                raise ValueError(
                    "Nombre de points invalide"
                )

            confirmation_frames = lane.get(
                "confirmation_frames",
                wrong_way["confirmation_frames"]
            )

            if (
                type(confirmation_frames) is not int
                or confirmation_frames < 1
            ):
                raise ValueError(
                    "Confirmation invalide"
                )

            threshold = lane.get(
                "direction_threshold",
                wrong_way["direction_threshold"]
            )

            if not -1 < threshold < 0:
                raise ValueError(
                    "Seuil de direction invalide"
                )

    # ==========================================
    # VALIDATION DE L'ACTIVATION DU FEU ROUGE
    # ==========================================

    red_light = config["red_light"]

    if type(red_light["enabled"]) is not bool:
        raise ValueError("Activation feu rouge invalide")

    if red_light["enabled"]:
        raise ValueError(
            "Configuration JSON du feu rouge "
            "pas encore prise en charge"
        )

    return config


def validate_frame_resolution(config, frame):

    height, width = frame.shape[:2]

    expected_width = config["resolution"]["width"]
    expected_height = config["resolution"]["height"]

    if (
        width != expected_width
        or height != expected_height
    ):
        raise ValueError(
            f"Resolution video : {width}x{height}, "
            f"resolution attendue : "
            f"{expected_width}x{expected_height}"
        )

    return True