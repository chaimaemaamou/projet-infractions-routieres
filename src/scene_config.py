import json
import math
from pathlib import Path

import cv2
import numpy as np
from detection.lanes import validate_simple_polygon


# ==========================================
# VALIDATION DES POLYGONES
# ==========================================

def validate_points(points, width, height, minimum):
    if not isinstance(points, list) or len(points) < minimum:
        raise ValueError(f"{minimum} points au minimum")
    for point in points:
        if (not isinstance(point, (list, tuple)) or len(point) != 2
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in point)):
            raise ValueError("Coordonnées de point invalides")
        x, y = point
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError(f"Point hors image : {point}")


def validate_polygon(polygon, width, height):
    validate_points(polygon, width, height, 3)
    validate_simple_polygon(polygon)


# ==========================================
# VALIDATION DES DIRECTIONS
# ==========================================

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


# ==========================================
# VALIDATION DES DEPLACEMENTS
# ==========================================

def validate_displacement(value, allow_none=False):

    if value is None and allow_none:
        return

    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError("Deplacement minimal invalide")


# ==========================================
# VALIDATION DES RECTANGLES DES FEUX
# ==========================================

def validate_light_roi(roi, width, height):

    if (
        not isinstance(roi, list)
        or len(roi) != 4
        or any(type(value) is not int for value in roi)
    ):
        raise ValueError("Rectangle de feu invalide")

    x1, y1, x2, y2 = roi

    if not (
        0 <= x1 < x2 <= width
        and 0 <= y1 < y2 <= height
    ):
        raise ValueError(
            f"Rectangle de feu hors image : {roi}"
        )


# ==========================================
# VALIDATION DES LIGNES D'ARRET
# ==========================================

def validate_stop_line(line, width, height):

    if not isinstance(line, list) or len(line) != 2:
        raise ValueError("Ligne d'arret invalide")

    validate_points(line, width, height, 2)
    if math.dist(*line) < 1e-6:
        raise ValueError("Ligne d'arret nulle")


# ==========================================
# VALIDATION DES IDENTIFIANTS DE VOIES
# ==========================================

def validate_lane_id(lane, lane_ids):

    if not isinstance(lane, dict):
        raise ValueError("Configuration de voie invalide")

    lane_id = lane.get("id")

    if not isinstance(lane_id, str) or not lane_id.strip():
        raise ValueError("Identifiant de voie invalide")

    if lane_id in lane_ids:
        raise ValueError(
            f"Voie dupliquee : {lane_id}"
        )

    lane_ids.add(lane_id)


# ==========================================
# VALIDATION DU CONTRESENS
# ==========================================

def validate_wrong_way(wrong_way, width, height):

    if not isinstance(wrong_way, dict):
        raise ValueError("Configuration contresens invalide")

    if type(wrong_way.get("enabled")) is not bool:
        raise ValueError("Activation contresens invalide")

    if not wrong_way["enabled"]:
        return

    lanes = wrong_way.get("lanes", [])

    if not isinstance(lanes, list) or not lanes:
        raise ValueError("Aucune voie configuree")

    global_displacement = wrong_way.get(
        "min_displacement"
    )

    validate_displacement(
        global_displacement,
        allow_none=True
    )

    global_min_points = wrong_way.get("min_points")

    if (
        type(global_min_points) is not int
        or not 2 <= global_min_points <= 30
    ):
        raise ValueError("Nombre de points invalide")

    global_confirmation = wrong_way.get(
        "confirmation_frames"
    )

    if (
        type(global_confirmation) is not int
        or global_confirmation < 1
    ):
        raise ValueError("Confirmation invalide")

    global_threshold = wrong_way.get(
        "direction_threshold"
    )

    if (
        type(global_threshold) not in (int, float)
        or not math.isfinite(global_threshold)
        or not -1 < global_threshold < 0
    ):
        raise ValueError("Seuil de direction invalide")

    lane_ids = set()

    for lane in lanes:

        validate_lane_id(lane, lane_ids)

        validate_polygon(
            lane.get("polygon"),
            width,
            height
        )

        validate_direction(
            lane.get("direction")
        )
        direction_path = lane.get("direction_path")
        if direction_path is not None:
            validate_points(direction_path, width, height, 2)
            contour = np.asarray(lane["polygon"], dtype=np.float32)
            if any(cv2.pointPolygonTest(contour, tuple(map(float, point)), False) < 0
                   for point in direction_path):
                raise ValueError("La trajectoire de référence doit suivre le polygone")
            if any(math.dist(a, b) < 1e-6 for a, b in zip(direction_path, direction_path[1:])):
                raise ValueError("Trajectoire de référence avec deux points consécutifs identiques")

        displacement = lane.get(
            "min_displacement",
            global_displacement
        )

        validate_displacement(
            displacement,
            allow_none=True
        )

        min_points = lane.get(
            "min_points",
            global_min_points
        )

        if (
            type(min_points) is not int
            or not 2 <= min_points <= 30
        ):
            raise ValueError(
                "Nombre de points invalide"
            )

        confirmation_frames = lane.get(
            "confirmation_frames",
            global_confirmation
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
            global_threshold
        )

        if (
            type(threshold) not in (int, float)
            or not math.isfinite(threshold)
            or not -1 < threshold < 0
        ):
            raise ValueError(
                "Seuil de direction invalide"
            )


# ==========================================
# VALIDATION DU FEU ROUGE MULTIVOIE
# ==========================================

def validate_red_light(red_light, width, height):

    if not isinstance(red_light, dict):
        raise ValueError("Configuration feu rouge invalide")

    if type(red_light.get("enabled")) is not bool:
        raise ValueError("Activation feu rouge invalide")

    if not red_light["enabled"]:
        return

    lights = red_light.get("lights")

    if not isinstance(lights, dict) or not lights:
        raise ValueError("Aucun feu configure")

    lanes = red_light.get("lanes")

    if not isinstance(lanes, list) or not lanes:
        raise ValueError(
            "Aucune voie feu rouge configuree"
        )

    displacement = red_light.get(
        "min_displacement",
        3
    )

    validate_displacement(displacement)

    # Validation des feux

    for light_id, roi in lights.items():

        if (
            not isinstance(light_id, str)
            or not light_id.strip()
        ):
            raise ValueError(
                "Identifiant de feu invalide"
            )

        validate_light_roi(
            roi,
            width,
            height
        )

    # Validation des voies

    lane_ids = set()

    for lane in lanes:

        validate_lane_id(lane, lane_ids)

        validate_polygon(
            lane.get("polygon"),
            width,
            height
        )

        validate_stop_line(
            lane.get("stop_line"),
            width,
            height
        )

        light_id = lane.get("light_id")

        if type(lane.get("enforce_on_red", True)) is not bool:
            raise ValueError("enforce_on_red doit être un booléen")

        if (
            not isinstance(light_id, str)
            or light_id not in lights
        ):
            raise ValueError(
                f"Feu associe introuvable : {light_id}"
            )

        lane_displacement = lane.get(
            "min_displacement",
            displacement
        )

        validate_displacement(
            lane_displacement
        )


# ==========================================
# CHARGEMENT DE LA CONFIGURATION JSON
# ==========================================

def load_scene_config(config_path):

    path = Path(config_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Configuration introuvable : {path}"
        )

    with path.open(
        "r",
        encoding="utf-8-sig"
    ) as file:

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

        if (
            not isinstance(config[key], str)
            or not config[key].strip()
        ):
            raise ValueError(
                f"Identifiant invalide : {key}"
            )

    # ==========================================
    # VALIDATION DE LA RESOLUTION
    # ==========================================

    resolution = config["resolution"]

    if not isinstance(resolution, dict):
        raise ValueError("Resolution invalide")

    width = resolution.get("width")
    height = resolution.get("height")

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

    if not isinstance(detection, dict):
        raise ValueError("Configuration detection invalide")

    confidence = detection.get("confidence")
    image_size = detection.get("image_size")
    max_fps = detection.get("max_fps")

    if (
        type(confidence) not in (int, float)
        or not math.isfinite(confidence)
        or not 0 < confidence <= 1
    ):
        raise ValueError("Confiance YOLO invalide")

    if (
        type(image_size) is not int
        or image_size <= 0
        or image_size % 32 != 0
    ):
        raise ValueError("Taille inference invalide")

    if type(max_fps) is not int or max_fps <= 0:
        raise ValueError("FPS invalide")

    profile = detection.get("tracking_profile")

    if profile not in ["standard", "sensitive"]:
        raise ValueError("Profil ByteTrack invalide")

    # ==========================================
    # VALIDATION DES INFRACTIONS
    # ==========================================

    validate_wrong_way(
        config["wrong_way"],
        width,
        height
    )

    validate_red_light(
        config["red_light"],
        width,
        height
    )

    if config.get("calibration_status", "legacy_unreviewed") not in ("legacy_unreviewed", "provisional", "reviewed"):
        raise ValueError("Statut de calibration invalide")

    return config


# ==========================================
# VERIFICATION DE LA RESOLUTION VIDEO
# ==========================================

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
