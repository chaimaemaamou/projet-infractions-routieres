"""Adaptation du catalogue M2 et des révisions locales liées à une source."""

import json
from math import hypot
from pathlib import Path

from detection.lanes import source_digest, validate_lanes
from detection.scene import SceneAnalyzer, validate_scene
from src.scene_config import validate_red_light, validate_wrong_way

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "configs/videos/index.json"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def verify_video(path, expected):
    if source_digest(path) != expected:
        raise ValueError("SHA256 différent : calibration non applicable à cette vidéo")


def oriented_stop_line(line, direction):
    a, b = line
    dx, dy = direction
    cross = (b[0] - a[0]) * dy - (b[1] - a[1]) * dx
    if abs(cross) < 1e-6:
        raise ValueError("Direction de voie parallèle à la ligne d'arrêt")
    return [b, a] if cross > 0 else line


def build_config(video_id, experimental=False, *, raw=False):
    entry = next((v for v in read(CATALOG)["videos"] if v["video_id"] == video_id), None)
    if entry is None:
        raise ValueError(f"Vidéo absente du catalogue M2 : {video_id}")

    revision_document = ROOT / "configs/revisions" / f"{video_id}.json"
    revision = read(revision_document) if revision_document.is_file() and not raw else {}
    sha, camera_id = entry["source_sha256"], entry["camera_id"]
    if revision and revision["source_sha256"] != sha:
        raise ValueError("Révision locale liée à une autre vidéo")

    lane_path = revision.get("lanes", entry["lanes"])
    scene_path = revision.get("scene", entry["scene"])
    lane_document = read(lane_path) if lane_path else None
    scene_document = read(scene_path) if scene_path else None
    if lane_document and revision.get("polygons"):
        polygons = revision["polygons"]
        known_ids = {lane["lane_id"] for lane in lane_document["lanes"]}
        if polygons.keys() - known_ids:
            raise ValueError("Révision polygonale pour une voie inconnue")
        for lane in lane_document["lanes"]:
            lane["polygon"] = polygons.get(lane["lane_id"], lane["polygon"])
    if scene_document and revision.get("additional_associations"):
        scene_document["lanes"].extend(revision["additional_associations"])
        scene_document["association_reviewed"] = False
    lanes = validate_lanes(lane_document) if lane_document else None
    scene = validate_scene(scene_document) if scene_document else None
    size = revision.get("image_size", entry.get("image_size"))
    if size is not None and (not isinstance(size, list) or len(size) != 2
                             or any(type(value) is not int or value <= 0 for value in size)):
        raise ValueError("Dimensions vidéo invalides dans le catalogue")
    for obj, key in ((lanes, "reference_source_sha256"), (scene, "source_sha256")):
        if not obj:
            continue
        if obj[key] != sha or obj["camera_id"] != camera_id:
            raise ValueError("Catalogue M2 incohérent avec la calibration")
        if size and size != obj["image_size"]:
            raise ValueError("Résolutions M2 incohérentes")
        size = obj["image_size"]

    wrong = entry.get("enable_wrong_way", video_id.startswith("wrong_way") or (scene is None and lanes is not None))
    if type(wrong) is not bool:
        raise ValueError("enable_wrong_way doit être un booléen")
    wrong_way = dict(enabled=False, min_displacement=None, min_points=5,
                     confirmation_frames=3, direction_threshold=-.60, lanes=[])
    red_light = dict(enabled=False, min_displacement=3, lights={}, lanes=[])
    by_id = {lane["lane_id"]: lane for lane in lanes["lanes"]} if lanes else {}
    paths = revision.get("direction_paths", {})
    overrides = revision.get("wrong_way_overrides", {})
    if (paths.keys() | overrides.keys()) - by_id.keys():
        raise ValueError("Révision de contresens pour une voie inconnue")
    for lane_id, lane in by_id.items():
        a, b = lane["allowed_direction"]
        dx, dy = b[0] - a[0], b[1] - a[1]
        norm = hypot(dx, dy)
        lane["direction"] = [dx / norm, dy / norm]
        reviewed = lane["direction_reviewed"] and lane_id not in paths and lane_id not in overrides
        settings = overrides.get(lane_id, {})
        if settings.keys() - {"min_displacement", "min_points", "confirmation_frames", "direction_threshold"}:
            raise ValueError(f"Paramètre de contresens inconnu pour {lane_id}")
        if wrong and (experimental or reviewed):
            wrong_way["lanes"].append(dict(
                id=lane_id, polygon=lane["polygon"], direction=lane["direction"],
                direction_path=paths.get(lane_id),
                calibration_status="reviewed" if reviewed else "unreviewed",
                **settings,
            ))
    wrong_way["enabled"] = bool(wrong_way["lanes"])

    if scene:
        for association in scene["lanes"]:
            line = association.get("stop_line")
            lane_id = association["lane_id"]
            if line is None:
                continue
            if lane_id not in by_id:
                raise ValueError(f"Ligne d'arrêt sans polygone de voie : {lane_id}")
            lane = by_id[lane_id]
            reviewed = scene["association_reviewed"] and lane["direction_reviewed"] and lane_id not in paths
            if not (experimental or reviewed):
                continue
            key = association["signal_id"]
            boxes = list(association["lamp_rois"].values())
            red_light["lights"][key] = [
                min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes),
            ]
            red_light["lanes"].append(dict(
                id=lane_id, polygon=lane["polygon"], light_id=key,
                stop_line=oriented_stop_line(line, lane["direction"]),
                allow_exit_crossing=True,
                enforce_on_red=association.get("enforce_on_red", True),
                calibration_status="reviewed" if reviewed else "unreviewed",
            ))
    red_light["enabled"] = bool(red_light["lanes"])
    if size:
        validate_wrong_way(wrong_way, *size)
        validate_red_light(red_light, *size)

    detection = dict(confidence=.15 if wrong else .25, image_size=960 if wrong else 640,
                     max_fps=15 if wrong else 10, tracking_profile="sensitive" if wrong else "standard")
    return dict(
        scene_id=video_id, camera_id=camera_id,
        resolution=dict(width=size[0], height=size[1]) if size else None,
        detection=detection, wrong_way=wrong_way, red_light=red_light,
        m2_scene=scene, m2_lanes=lanes, source_sha256=sha,
        roi_detection=revision.get("roi_detection", {}),
        notes=revision.get("notes", entry["notes"]), calibration_status=entry["status"],
    )


class M2Lights:
    def __init__(self, scene):
        self.analyzer = SceneAnalyzer(scene)
        self.result = None

    def observe(self, data):
        packet = dict(data)
        packet.setdefault("camera_id", self.analyzer.config["camera_id"])
        self.result = self.analyzer.analyze(packet)
        return {signal["signal_id"]: signal["state"] for signal in self.result["traffic_lights"]}
