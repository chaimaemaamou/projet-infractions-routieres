from pathlib import Path
from datetime import datetime
from collections import Counter
import math
import shutil
import json

base = Path.home() / "M1_Acquisition_Video/datasets_608_20261114_102642"
source = base / "red_light_corrige_20261114_103355"
destination = base / (
    "red_light_detection_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)
names = [
    "bicycle", "bus", "car", "green_light", "motobike",
    "red_light", "stop_line", "truck", "yellow_light"
]
extensions = {".jpg", ".jpeg", ".png", ".webp"}
records = []
counts = Counter()
split_counts = Counter()

# Tout vérifier avant la création du nouveau dossier.
for split in ("train", "valid", "test"):
    for image in sorted((source / split / "images").glob("*")):
        if image.suffix.lower() not in extensions:
            continue

        label = source / split / "labels" / (image.stem + ".txt")
        if not label.is_file():
            raise RuntimeError(f"Annotation absente : {label}")

        converted = []
        for number, line in enumerate(label.read_text().splitlines(), 1):
            if not line.strip():
                continue

            fields = line.split()
            cls = int(fields[0])
            coords = list(map(float, fields[1:]))

            if not 0 <= cls < len(names):
                raise RuntimeError(f"Classe invalide : {label}:{number}")
            if len(coords) < 6 or len(coords) % 2:
                raise RuntimeError(f"Polygone invalide : {label}:{number}")
            if not all(math.isfinite(v) and 0 <= v <= 1 for v in coords):
                raise RuntimeError(f"Coordonnées invalides : {label}:{number}")

            xs, ys = coords[::2], coords[1::2]
            xmin, xmax = min(xs), max(xs)
            ymin, ymax = min(ys), max(ys)
            width, height = xmax - xmin, ymax - ymin

            if width <= 0 or height <= 0:
                raise RuntimeError(f"Rectangle vide : {label}:{number}")

            box = ((xmin+xmax)/2, (ymin+ymax)/2, width, height)
            text = str(cls) + " " + " ".join(f"{v:.12f}" for v in box)

            # Vérifier aussi les valeurs après sérialisation.
            values = list(map(float, text.split()[1:]))
            if values[2] <= 0 or values[3] <= 0:
                raise RuntimeError("Rectangle trop petit après arrondi.")

            converted.append(text)
            counts[names[cls]] += 1

        records.append((split, image, label.name, converted))
        split_counts[split] += 1

if len(records) != 608:
    raise RuntimeError(f"Nombre inattendu d’images : {len(records)}")

destination.mkdir(exist_ok=False)

for split, image, label_name, lines in records:
    image_dir = destination / split / "images"
    label_dir = destination / split / "labels"
    image_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(image, image_dir / image.name)
    (label_dir / label_name).write_text(
        "\n".join(lines) + ("\n" if lines else ""),
        encoding="utf-8"
    )

(destination / "data.yaml").write_text(
    f"path: {json.dumps(str(destination))}\n"
    "train: train/images\nval: valid/images\ntest: test/images\n"
    f"nc: 9\nnames: {json.dumps(names)}\n",
    encoding="utf-8"
)

if (source / "source_documents").exists():
    shutil.copytree(source / "source_documents",
                    destination / "source_documents")

report = {
    "source": str(source),
    "destination": str(destination),
    "images_par_ensemble": dict(split_counts),
    "objets_par_classe": dict(counts),
    "objets_convertis": sum(counts.values()),
    "methode": "Rectangle englobant de chaque polygone normalisé",
    "limite": "Scènes similaires présentes entre les ensembles ; "
              "répartition conservée à la demande de l’utilisateur."
}
(destination / "conversion.json").write_text(
    json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
)

print("Dataset détection créé :", destination)
print("Images par ensemble :", dict(split_counts))
print("TOTAL IMAGES :", len(records))
print("Objets convertis :", sum(counts.values()))
print("Objets par classe :", dict(counts))
print("Annotations vides :", sum(not r[3] for r in records))
print("Polygones et images sources conservés.")
