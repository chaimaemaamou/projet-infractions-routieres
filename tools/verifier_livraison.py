from pathlib import Path
import subprocess
import sys
import math
import json
import cv2

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))

from src.video_reader import VideoReader
from main import prepare_for_m2

tests = subprocess.run(
    [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
    cwd=root
)
if tests.returncode:
    raise RuntimeError("Tests échoués : vérification arrêtée.")

summary = {"tests": "OK", "datasets": {}, "videos": []}
extensions = {".jpg", ".jpeg", ".png", ".webp"}

for name, class_count, expected_objects in (
    ("feux_vehicules_detection", 9, 3412),
    ("contresens", 2, 4955),
):
    folder = root / "datasets" / name
    image_count = object_count = 0

    for split in ("train", "valid", "test"):
        images = [
            p for p in (folder / split / "images").iterdir()
            if p.suffix.lower() in extensions
        ]
        labels = list((folder / split / "labels").glob("*.txt"))

        if {p.stem for p in images} != {p.stem for p in labels}:
            raise RuntimeError(f"Images/annotations non appariées : {name}/{split}")

        for image in images:
            if cv2.imread(str(image)) is None:
                raise RuntimeError(f"Image illisible : {image}")

        for label in labels:
            for number, line in enumerate(label.read_text().splitlines(), 1):
                if not line.strip():
                    continue
                fields = line.split()
                if len(fields) != 5:
                    raise RuntimeError(f"Format incorrect : {label}:{number}")

                cls = int(fields[0])
                x, y, w, h = map(float, fields[1:])
                if not 0 <= cls < class_count:
                    raise RuntimeError(f"Classe invalide : {label}:{number}")
                if not all(math.isfinite(v) for v in (x, y, w, h)):
                    raise RuntimeError(f"Valeur non finie : {label}:{number}")
                if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
                    raise RuntimeError(f"Rectangle invalide : {label}:{number}")
                if min(x-w/2, y-h/2) < -1e-6 or max(x+w/2, y+h/2) > 1+1e-6:
                    raise RuntimeError(f"Rectangle hors image : {label}:{number}")
                object_count += 1

        image_count += len(images)

    if image_count != 608 or object_count != expected_objects:
        raise RuntimeError(f"Comptage inattendu : {name}")

    summary["datasets"][name] = {
        "images": image_count, "objets": object_count, "statut": "OK"
    }
    print(name, ":", summary["datasets"][name], flush=True)

videos = sorted((root / "dataset").glob("*/videos/*.mp4"))
if len(videos) != 6:
    raise RuntimeError("Six vidéos individuelles attendues.")
videos.append(root / "output/demo_6_videos.mp4")

for video in videos:
    count = 0
    with VideoReader(str(video), max_fps=10) as reader:
        while True:
            data = reader.read()
            if data is None:
                break
            packet = prepare_for_m2(data, 640, 480)
            if packet["frame"].shape != (480, 640, 3):
                raise RuntimeError(f"Dimensions incorrectes : {video}")
            if (packet["width"], packet["height"]) != (640, 480):
                raise RuntimeError(f"Métadonnées incorrectes : {video}")
            if "preprocessing" not in packet:
                raise RuntimeError("Transformation manquante.")
            count += 1

    if not count or reader.capture is not None:
        raise RuntimeError(f"Lecture ou libération incorrecte : {video}")

    item = {
        "fichier": str(video.relative_to(root)),
        "images_fournies": count,
        "statut": "OK"
    }
    summary["videos"].append(item)
    print(item, flush=True)

report = root / "docs/verification_livraison.json"
report.write_text(
    json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("\nVÉRIFICATION TERMINÉE : OK")
print("Environnement utilisé :", sys.executable)
print("Rapport :", report)
