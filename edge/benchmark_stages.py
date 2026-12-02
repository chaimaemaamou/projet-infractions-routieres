"""M4 : mesure le temps de chaque étape M1 -> M2 -> M3, sans affichage."""
import argparse
import time

import numpy as np
import psutil

from src.video_reader import VideoReader
from main import prepare_for_m2
from detection.detector import VehicleDetector
from src.tracking import VehicleTracker


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", default="video/test_video.avi")
    p.add_argument("--limit", type=int, default=100, help="images mesurées")
    p.add_argument("--warmup", type=int, default=5, help="images ignorées")
    p.add_argument("--image-size", type=int, default=640,
                   help="résolution YOLO (multiple de 32)")
    p.add_argument("--max-fps", type=float, default=30,
                       help="cadence de sélection des images")
    p.add_argument("--model", default="yolo26n.pt",
                   help="fichier ou dossier du modèle")
    a = p.parse_args()

    detector = VehicleDetector(a.model, confidence=0.25,
                               device="cpu", image_size=a.image_size)
    
    tracker = VehicleTracker()
    proc = psutil.Process()
    proc.cpu_percent(None)

    stages = {"lecture": [], "preparation": [], "detection": [],
              "suivi": [], "total": []}
    counts = []
    n = 0
    with VideoReader(a.source, max_fps=a.max_fps) as reader:
        while n < a.warmup + a.limit:
            t0 = time.perf_counter()
            data = reader.read()
            if data is None:
                break
            t1 = time.perf_counter()
            packet = prepare_for_m2(data, 640, 480)
            t2 = time.perf_counter()
            result = detector.detect(packet)
            counts.append(len(result["detections"]))
            t3 = time.perf_counter()
            tracker.process_frame(data["frame"], result)
            t4 = time.perf_counter()
            if n >= a.warmup:
                for name, value in zip(stages, [t1-t0, t2-t1, t3-t2, t4-t3, t4-t0]):
                    stages[name].append(value * 1000)
            n += 1

    if not stages["total"]:
        print("Aucune image mesurée (vidéo trop courte ?)")
        return
    print(f"\nImages mesurées : {len(stages['total'])} (après {a.warmup} de préchauffage)")
    for name, values in stages.items():
        print(f"{name:12s} moyenne {np.mean(values):7.1f} ms | "
              f"p95 {np.percentile(values, 95):7.1f} ms")
    print(f"\nFPS de bout en bout : {1000 / np.mean(stages['total']):.1f}")
    print(f"Véhicules détectés / image : {np.mean(counts):.1f}")
    print(f"CPU du programme   : {proc.cpu_percent(None):.0f} % (100 % = un coeur)")
    print(f"RAM du programme   : {proc.memory_info().rss / 1e6:.0f} Mo")


if __name__ == "__main__":
    main()