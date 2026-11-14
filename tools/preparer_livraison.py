from pathlib import Path
from datetime import datetime
import shutil
import json
import importlib.metadata

root = Path(__file__).resolve().parents[1]
base = root / "datasets_608_20261114_102642"
destination = root.parent / (
    "LIVRAISON_M1_FINALE_" + datetime.now().strftime("%Y%m%d_%H%M%S")
)

datasets = {
    "feux_vehicules_detection":
        base / "red_light_detection_20261114_120110",
    "contresens":
        base / "wrong_way_par_video_20261114_112505"
}
classes = {
    "feux_vehicules_detection": [
        "bicycle", "bus", "car", "green_light", "motobike",
        "red_light", "stop_line", "truck", "yellow_light"
    ],
    "contresens": ["right-side", "wrong-side"]
}

required = [
    "main.py", "src/__init__.py", "src/video_reader.py",
    "src/preprocessing.py", "video/test_video.avi",
    "output/demo_6_videos.mp4", "docs/transitions_demo.csv"
]
for category in ("red_light", "wrong_way"):
    for i in range(1, 4):
        required.append(f"dataset/{category}/videos/{category}_{i:02d}.mp4")

for name in required:
    if not (root / name).is_file():
        raise RuntimeError(f"Fichier absent : {name}")
for source in datasets.values():
    if not source.is_dir():
        raise RuntimeError(f"Dataset absent : {source}")

destination.mkdir(exist_ok=False)

def copy(relative):
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(root / relative, target)

for name in required:
    copy(name)

for path in sorted((root / "tests").glob("test*.py")):
    copy(path.relative_to(root))

if (root / "tests/create_test_video.py").exists():
    copy("tests/create_test_video.py")

for name in ("convertir_feux_detection.py", "preparer_livraison.py"):
    if (root / "tools" / name).exists():
        copy("tools/" + name)

if (root / "output/verification_lecture_videos.json").exists():
    copy("output/verification_lecture_videos.json")

summary = {}
for name, source in datasets.items():
    target = destination / "datasets" / name
    shutil.copytree(source, target)

    # Sans chemin absolu vers le dossier de travail.
    (target / "data.yaml").write_text(
        "train: train/images\nval: valid/images\ntest: test/images\n"
        f"nc: {len(classes[name])}\n"
        f"names: {json.dumps(classes[name])}\n",
        encoding="utf-8"
    )
    summary[name] = {
        split: len([
            p for p in (target / split / "images").iterdir()
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        ])
        for split in ("train", "valid", "test")
    }
    if sum(summary[name].values()) != 608:
        raise RuntimeError(f"Nombre d’images incorrect : {name}")

# Versions exactes de l’environnement utilisé pour les vérifications.
requirements = "\n".join(
    f"{p}=={importlib.metadata.version(p)}"
    for p in ("opencv-python", "numpy")
) + "\n"
(destination / "requirements.txt").write_text(requirements)

readme = """# M1 — Acquisition vidéo et prétraitement

## Périmètre
Lecture de fichiers vidéo et de caméras via OpenCV, sélection des images,
horodatage UTC, prétraitement et fourniture de jeux d’essai.
La détection IA, le suivi et la décision d’infraction ne sont pas implémentés.

## Installation
Environnement de développement utilisé : Python 3.14.4 sous Ubuntu.
Depuis la racine de cette livraison :

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt

## Utilisation

    python main.py --source video/test_video.avi
    python main.py --source dataset/red_light/videos/red_light_01.mp4
    python main.py --camera 0 --camera-id camera_01
    python main.py --source video/test_video.avi --no-display

Options : --width, --height, --max-fps, --camera-id.
Appuyer sur q dans la fenêtre pour quitter.

--max-fps sélectionne des images selon les FPS annoncés par la source.
Il ne cadence pas l’affichage en temps réel. Si les FPS sont inconnus,
la réduction de fréquence n’est pas appliquée.

## Interface avec M2
Utiliser VideoReader puis prepare_for_m2(data, width, height), importable
depuis main.py. main.py affiche les paquets mais ne les envoie pas par réseau.

Champs : frame (BGR), frame_id, source_frame_id, camera_id, timestamp UTC,
video_timestamp_ms, width, height, fps (FPS source).
timestamp représente l’heure de préparation par le lecteur, pas la date
historique d’enregistrement de la vidéo.

prepare_for_m2 conserve les proportions avec des marges grises.
Le champ preprocessing contient dimensions d’entrée, facteurs scale_x/scale_y
et marges pad_left/pad_top/pad_right/pad_bottom.
Pour retrouver un point dans l’image d’entrée :
x_entree = (x_prepare - pad_left) / scale_x
y_entree = (y_prepare - pad_top) / scale_y
Les points dans les marges sont à exclure ou à borner à l’image.
Éviter un redimensionnement préalable dans VideoReader avec ce pipeline.

read() retourne None à la fin attendue d’un fichier dont le nombre d’images
est connu. Les erreurs d’ouverture et de lecture déclenchent RuntimeError.
La distinction fin/erreur dépend des métadonnées fournies par OpenCV :
les fichiers sans nombre d’images connu peuvent nécessiter une adaptation.
La réouverture réinitialise les compteurs ; le gestionnaire with libère
les ressources.

## Vérifications
Depuis la racine :

    python -m unittest discover -s tests -v

17 tests passaient dans le dossier de travail avant assemblage.
Les tests couvrent notamment lecture, fin, réouverture, métadonnées,
géométrie avec marges et interruptions simulées.
Lecture complète des six vidéos et de la démonstration vérifiée avant
l’ajout des marges ; rendu avec marges contrôlé sur la première vidéo.
Caméra physique non vérifiée. Les tests ne valident pas les infractions.

## Vidéos
dataset/red_light/videos : trois clips prévus pour le scénario feu rouge.
dataset/wrong_way/videos : trois clips prévus pour le scénario contresens.
output/demo_6_videos.mp4 : montage des six clips.
docs/transitions_demo.csv : transitions estimées depuis les clips normalisés.
Réinitialiser suivi et configuration à chaque changement de scène,
y compris un changement interne à un clip.
Les infractions, leur chronologie, les droits de redistribution des vidéos
et les correspondances exactes avec les voies restent à documenter.
Certaines vidéos contiennent textes et interface de lecteur incrustés.

tests/create_test_video.py génère quatre vidéos synthétiques et douze images.
Ces exemples sont distincts des six clips réels et du fichier de test
video/test_video.avi.

## Datasets
Deux datasets séparés de 608 images chacun. Ne pas fusionner les identifiants.

feux_vehicules_detection : neuf classes, polygones convertis en rectangles
englobants ; 27 lignes de coordonnées légèrement négatives corrigées,
une annotation yellow_light ajoutée manuellement ; 3412 objets.
Répartition conservée : 426/91/91.
Des scènes très similaires existent entre les ensembles : scores potentiellement
optimistes, sans garantie de généralisation à de nouvelles caméras.

contresens : classes originales right-side et wrong-side.
Répartition par vidéo : 414/97/97, validation wsd_16, test wsd_2.
Pas de mélange des identifiants vidéo entre ensembles ; séparation par lieu
non garantie. Signification opérationnelle des classes à confirmer.
Ces classes ne remplacent pas le suivi temporel et le sens autorisé par caméra.

Les data.yaml ne contiennent pas de chemin absolu ; M2 doit utiliser
le chemin du fichier data.yaml du dataset concerné.

## Sources et attribution
Exports Roboflow affichant la licence CC BY 4.0 :
- sidsoid — Red light violation :
  https://universe.roboflow.com/sidsoid/red-light-violation-xsiyy-pz7co
- Kumar — Wrong Way Driving Detection :
  https://universe.roboflow.com/kumar-h9lns/wrong-way-driving-detection-runks

Conserver les documents source présents dans chaque dataset et vérifier
leurs attributions. Modifications décrites ci-dessus.
Les ZIP téléchargés, polygones corrigés, sauvegardes et rapports de travail
restent dans le projet principal, hors de cette livraison compacte.

## Travail attendu de M2 et de l’intégration
Entraîner/adapter la détection, vérifier ses résultats sur les scènes cibles,
associer les feux aux voies, configurer les lignes d’arrêt et sens autorisés,
puis intégrer le suivi et les règles d’infraction selon la répartition du projet.
"""
(destination / "README.md").write_text(readme, encoding="utf-8")
(destination / "docs/resume_datasets.json").write_text(
    json.dumps(summary, indent=2), encoding="utf-8"
)

print("LIVRAISON CRÉÉE :", destination)
print("Datasets :", summary)
print("Les dossiers de travail sont conservés.")
print("La livraison reste à tester avant de créer le ZIP.")
