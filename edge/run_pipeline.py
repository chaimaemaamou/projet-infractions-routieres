"""M4 : pipeline M1 -> M2 -> M3 sans affichage, avec latence par evenement.

Reprend la logique de main.py (M3) sans fenetre ni attente, et mesure pour
chaque infraction le temps ecoule entre la lecture de l'image et la creation
de l'evenement. L'envoi vers M5 (MQTT) est optionnel (--mqtt-broker).

Exemple :
  python -m edge.run_pipeline --source dataset/red_light/videos/red_light_01.mp4 \
      --config configs/red_light_01.json --model yolo26n_openvino_model
"""
import argparse
import csv
import time
from pathlib import Path

import numpy as np
import psutil

from main import prepare_for_m2
from detection.detector import VehicleDetector
from src.adaptive_thresholds import adaptive_displacement
from src.scene_config import load_scene_config, validate_frame_resolution
from src.tracking import VehicleTracker
from src.video_reader import VideoReader
from src.infractions.multi_lane import MultiLaneDetector
from src.infractions.multi_red_light import MultiRedLightDetector
from src.infractions.traffic_light import TrafficLightDetector

COLONNES = ["type", "track_id", "frame_id", "video_s",
            "latence_traitement_ms", "latence_publication_ms"]


def build_tracker(profile):
    if profile == "sensitive":
        return VehicleTracker(track_high_thresh=0.15, track_low_thresh=0.10,
                              new_track_thresh=0.15, track_buffer=30,
                              match_thresh=0.85, fuse_score=False)
    return VehicleTracker()


def build_lane_detector(cfg, width, height):
    min_disp = cfg.get("min_displacement")
    if min_disp is None:
        min_disp = adaptive_displacement(width, height)
    lanes = []
    for lane in cfg["lanes"]:
        lane = lane.copy()
        if lane.get("min_displacement") is None:
            lane["min_displacement"] = min_disp
        lanes.append(lane)
    return MultiLaneDetector(
        lanes=lanes, min_displacement=min_disp, min_points=cfg["min_points"],
        confirmation_frames=cfg["confirmation_frames"],
        direction_threshold=cfg["direction_threshold"])


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--source", required=True, help="video a traiter")
    p.add_argument("--config", required=True, help="JSON de scene (configs/*.json)")
    p.add_argument("--model", default="yolo26n.pt", help="fichier .pt ou dossier OpenVINO")
    p.add_argument("--max-fps", type=float, default=None,
                   help="remplace la cadence de la scene")
    p.add_argument("--end-seconds", type=float, default=None)
    p.add_argument("--width", type=int, default=640)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--mqtt-broker", default=None,
                   help="adresse du broker MQTT (active l'envoi vers M5)")
    p.add_argument("--mqtt-port", type=int, default=1883)
    p.add_argument("--output", default=None, help="fichier CSV des latences")
    a = p.parse_args()

    scene = load_scene_config(a.config)
    det = scene["detection"]
    max_fps = a.max_fps if a.max_fps is not None else det["max_fps"]
    wrong_cfg, red_cfg = scene["wrong_way"], scene["red_light"]

    detector = VehicleDetector(a.model, confidence=det["confidence"], device="cpu",
                               image_size=det["image_size"])
    tracker = build_tracker(det["tracking_profile"])

    lane_detector = light_detector = red_detector = None
    if red_cfg["enabled"]:
        light_detector = TrafficLightDetector(rois=red_cfg["lights"])
        red_detector = MultiRedLightDetector(
            lanes=red_cfg["lanes"], min_displacement=red_cfg.get("min_displacement", 3))

    sender = adapter = None
    if a.mqtt_broker:
        from src.alert_sender import AlertSender
        from src.alert_adapter import AlertAdapter
        sender = AlertSender(broker=a.mqtt_broker, port=a.mqtt_port)
        adapter = AlertAdapter(sender, camera_id=scene["camera_id"])

    print(f"Scene {scene['scene_id']} | modele {a.model} | taille {det['image_size']} "
          f"| confiance {det['confidence']} | cadence {max_fps} images/s")

    proc = psutil.Process()
    proc.cpu_percent(None)
    frame_times, events = [], []
    t_debut = time.perf_counter()
    try:
        with VideoReader(source=a.source, max_fps=max_fps) as reader:
            while True:
                t0 = time.perf_counter()
                data = reader.read()
                if data is None:
                    break
                video_ms = data.get("video_timestamp_ms")
                if (a.end_seconds is not None and video_ms is not None
                        and video_ms >= a.end_seconds * 1000):
                    break
                frame = data["frame"]
                validate_frame_resolution(scene, frame)
                if lane_detector is None and wrong_cfg["enabled"]:
                    h, w = frame.shape[:2]
                    lane_detector = build_lane_detector(wrong_cfg, w, h)

                packet = prepare_for_m2(data, a.width, a.height)
                result = detector.detect(packet)
                _, vehicles = tracker.process_frame(frame, result)

                infractions = []
                if lane_detector is not None:
                    infractions.extend(lane_detector.detect(vehicles))
                if red_detector is not None:
                    states = light_detector.detect(frame)
                    infractions.extend(red_detector.detect(vehicles, states))
                t_event = time.perf_counter()
                frame_times.append((t_event - t0) * 1000)

                for inf in infractions:
                    inf["camera_id"] = scene["camera_id"]
                    inf["scene_id"] = scene["scene_id"]
                    inf["frame_id"] = result.get("frame_id")
                    inf["video_timestamp_ms"] = result.get("video_timestamp_ms")
                    inf["timestamp"] = result.get("timestamp")
                    latence = (t_event - t0) * 1000
                    publication = ""
                    if adapter is not None:
                        try:
                            adapter.publier([inf])
                            publication = round((time.perf_counter() - t0) * 1000, 1)
                        except Exception as erreur:
                            print("Envoi M5 en erreur :", erreur)
                    ligne = dict(type=inf["type"], track_id=inf["track_id"],
                                 frame_id=inf["frame_id"],
                                 video_s=round((video_ms or 0) / 1000, 2),
                                 latence_traitement_ms=round(latence, 1),
                                 latence_publication_ms=publication)
                    events.append(ligne)
                    print("EVENEMENT", ligne)
    finally:
        if sender is not None:
            sender.fermer()

    duree = time.perf_counter() - t_debut
    if not frame_times:
        print("Aucune image traitee.")
        return
    ft = np.array(frame_times)
    stable = ft[5:] if len(ft) > 10 else ft
    print("\n===== RESUME =====")
    print(f"Images traitees          : {len(ft)} en {duree:.1f} s ({len(ft) / duree:.1f} images/s)")
    print(f"Temps par image (hors 5 premieres) : moyenne {stable.mean():.1f} ms | p95 {np.percentile(stable, 95):.1f} ms")
    print(f"Evenements               : {len(events)}")
    if events:
        lat = [e["latence_traitement_ms"] for e in events]
        print(f"Latence de traitement par evenement : moyenne {np.mean(lat):.1f} ms | max {max(lat):.1f} ms")
    print(f"CPU du programme         : {proc.cpu_percent(None):.0f} %")
    print(f"RAM du programme         : {proc.memory_info().rss / 1e6:.0f} Mo")

    if a.output:
        sortie = Path(a.output)
        sortie.parent.mkdir(parents=True, exist_ok=True)
        with sortie.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLONNES)
            w.writeheader()
            w.writerows(events)
        print("CSV ecrit :", sortie)


if __name__ == "__main__":
    main()
