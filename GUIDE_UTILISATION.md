# Guide d'utilisation M3 sous Windows

Depuis la racine du dépôt dans PowerShell.

```powershell
$pythonM3 = '.\.venv\Scripts\python.exe'
$dataset = 'dataset'
$red = "$dataset/red_light/videos/red_light_01.mp4"
$wrong = "$dataset/wrong_way/videos/wrong_way_01.mp4"
& $pythonM3 main.py --help
```

## Lancer un traitement

| Objectif | Commande PowerShell |
| --- | --- |
| Observer la vidéo et ses feux M2 | `& $pythonM3 main.py --source $red --m2-video red_light_01` |
| Démonstration du feu rouge | `& $pythonM3 main.py --source $red --m2-video red_light_01 --experimental-m2` |
| Rejouer la calibration M3 historique | `& $pythonM3 main.py --source $red --config configs/red_light_01.json --end-seconds 10` |
| Évaluer les données M2 d'origine | `& $pythonM3 main.py --source $red --m2-video red_light_01 --experimental-m2 --m2-raw --end-seconds 20` |
| Démonstration du contresens | `& $pythonM3 main.py --source $wrong --m2-video wrong_way_01 --experimental-m2 --use-config-rois --end-seconds 12` |
| Simulation 3D, si le clip est disponible localement | `& $pythonM3 main.py --source videos_test/nouvelle_video.mp4 --config configs/nouvelle_video.json` |
| Suivre les véhicules sur une source quelconque | `& $pythonM3 main.py --source trafic.mp4 --headless` |

En l'absence de `--end-seconds`, le traitement lit la source jusqu'à la fin. La limite est exclusive et exprimée sur l'horloge vidéo. Les options explicites `--image-size`, `--confidence`, `--max-fps` et `--tracking-profile` remplacent les valeurs du JSON. `--width` et `--height` règlent le letterbox M1, tandis que `--image-size` règle l'inférence YOLO.
## Enregistrer les résultats

```powershell
& $pythonM3 main.py --source $red --m2-video red_light_01 --experimental-m2 `
  --cpu-threads 4 --headless --annotated output/demo/red_light_01.mp4 `
  --snapshots output/demo/captures --alerts output/demo/alertes.jsonl `
  --diagnostics output/demo/trace.jsonl --metrics output/demo/mesures.json
```

| Option | Contenu |
| --- | --- |
| `--annotated` | MP4 en résolution source, encodé à la cadence cible. H.264 lorsque l'encodeur Media Foundation est disponible. |
| `--snapshots` | Première image traitée et images d'alerte en PNG. |
| `--alerts` | Une alerte enrichie par ligne JSON, fichier vide quand aucune alerte ne remplit les critères. |
| `--diagnostics` | Une ligne JSON par image analysée avec les feux et les véhicules. |
| `--metrics` | Bilan du clip, classes détectées, pistes et répartition du temps par étape. |
| `--mqtt-ready` | Projection locale au format 1.0 pour les calibrations revues. |

Une vidéo montée peut être suivie avec `--detect-cuts`. Ajouter `--scene-cut-ms` suivi des instants connus lorsque les raccords sont peu contrastés. Une coupure remet ByteTrack et les historiques à zéro. Les règles de la première vue sont ensuite mises en observation. Une résolution incompatible avec la calibration arrête l'exécution. En suivi sans calibration, la résolution peut changer si aucun fichier vidéo annoté n'est en cours d'écriture.

## Reproduire les validations

```powershell
& $pythonM3 -m unittest discover -s tests -p 'test_runtime_m3.py' -v
& $pythonM3 tools/validate_m3.py --group matrix --output output/validation/matrix
& $pythonM3 tools/validate_m3.py --group benchmark --output output/validation/benchmark
```

`--case` accepte un ou plusieurs noms de la matrice, par exemple `--case red_light_01 red_light_01_raw red_light_01_legacy`. En cas de nouvelle validation, un nouveau dossier `--output` permet de conserver les résultats précédents.

Les vidéos de test et les sorties se gèrent localement. Les mesures de référence sont disponibles dans les [résultats de validation](docs/validation_m3/).
