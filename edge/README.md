# edge/ : M4, Edge-AI et intégration locale

Ce dossier exécute localement la chaîne M1 (lecture vidéo), M2 (détection YOLO) et M3 (suivi et règles d'infraction),
mesure ses performances (FPS, temps par image, CPU, RAM, latence par événement) et décrit comment la lancer.

## Prérequis

- Windows, Python 3.12 (versions testées : 3.12.10), Git.
- Environnement testé : Intel Core i5-8365U, 15,8 Go de RAM, CPU seul (aucun GPU utilisé).
- Vidéos : à télécharger dans la Release `m1-v1` (fichiers `videos_test.zip.part-*`), puis à placer dans `dataset/`.

## Installation

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-edge.txt
```

`requirements-edge.txt` ajoute `openvino==2026.5.0` à `requirements-m2.txt`. OpenVINO est optionnel : sans lui, utiliser PyTorch (`yolo26n.pt`).
Le premier lancement télécharge `yolo26n.pt` (connexion Internet nécessaire).

## Export du modèle OpenVINO (optionnel)

```
python -c "from ultralytics import YOLO; YOLO('yolo26n.pt').export(format='openvino')"
```

Crée `yolo26n_openvino_model/` (taille 640). Pour la configuration du contresens (taille 960) :

```
python -c "from ultralytics import YOLO; YOLO('yolo26n.pt').export(format='openvino', imgsz=960)"
```

Un modèle OpenVINO est fixé à la taille d'export. Ces dossiers et les fichiers `.pt` ne sont pas versionnés.

## Lancement

| Objectif | Commande |
|---|---|
| Mesurer la vitesse par étape | `python -m edge.benchmark_stages --source VIDEO [--model MODELE] [--image-size 640] [--max-fps 30] [--limit 100]` |
| Même mesure par script | `.\edge\lancer_benchmark.ps1 [-Source VIDEO] [-Model MODELE]` |
| Pipeline sans affichage avec latence par événement | `python -m edge.run_pipeline --source VIDEO --config configs/SCENE.json [--model MODELE] [--output FICHIER.csv]` |
| Pipeline avec affichage (code de M3) | `python main.py --source VIDEO --config configs/SCENE.json [--model MODELE]` (le feu rouge exige `--end-seconds`) |
| Extraire des images autour d'un instant | `python edge\extraire_images.py VIDEO SECONDE [SECONDE ...]` |

Exemples :

```
python -m edge.run_pipeline --source dataset/red_light/videos/red_light_01.mp4 --config configs/red_light_01.json --model yolo26n_openvino_model
python -m edge.run_pipeline --source dataset/wrong_way/videos/wrong_way_01.mp4 --config configs/wrong_way_01.json --model yolo26n.pt
```

`edge.run_pipeline` lit la taille d'image, la confiance, la cadence et les règles dans le JSON de scène. Il affiche chaque événement avec
sa latence de traitement (temps entre la lecture de l'image et la création de l'événement) et un résumé final.
L'option `--mqtt-broker ADRESSE` active l'envoi des événements vers M5 via `src/alert_adapter.py` ; elle n'a pas été testée avec un serveur MQTT.

## Tests

```
python -m unittest discover -s tests -p "test_m*.py" -v
```

40 tests, tous réussis. Les tests de M5 (`test_sender.py`, `test_reconnexion.py`) exigent un serveur MQTT et ne sont pas inclus.

## Résultats principaux (détails dans `docs/rapport_performances_m4.docx`)

- La détection représente 89 à 97 % du temps par image.
- Taille 640 conservée : 480 et 320 font perdre 22 % et 38 % des véhicules détectés sur red_light_01.
- OpenVINO (taille 640) : détection 25 à 39 % plus rapide, CPU du programme réduit de 49 à 59 %, RAM supérieure de 160 à 250 Mo.
- Contresens à 960 et 15 images/s : médiane de 138,5 ms (PyTorch) et 119,3 ms (OpenVINO) pour un budget de 66,7 ms.
- OpenVINO exporté à 960 ne détecte pas l'un des deux événements de contresens que PyTorch détecte.

## Limites

- Une seule machine (Intel, CPU seul) ; le gain d'OpenVINO n'est pas garanti ailleurs.
- La vitesse varie fortement selon l'état du PC : alterner les modèles et prendre la médiane.
- Le nombre de véhicules par image est un indicateur, pas une mesure de précision.
- Des configurations de scène n'existent que pour red_light_01 et wrong_way_01.
