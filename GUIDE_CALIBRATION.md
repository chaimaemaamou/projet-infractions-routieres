# Calibrer une scène M3

Dessiner dans le repère de la vidéo source. Le point suivi correspond au centre inférieur de la boîte, approximant le point de contact au sol. Utiliser des contours simples et suffisamment espacés. Une position dans plusieurs voies est ambiguë et suspend la confirmation.

## Réutiliser la livraison M2

`configs/videos/index.json` définit l'identifiant de vidéo, les fichiers de voies et de scène et l'empreinte. Les booléens `direction_reviewed` et `association_reviewed` gouvernent l'activation des règles. Les corrections locales documentées sont dans `configs/revisions/`, chacune avec l'empreinte du clip. `--m2-raw` reproduit le catalogue et ses fichiers d'origine.

Pour ajouter une nouvelle vidéo au catalogue depuis PowerShell.

```powershell
$pythonM3 = '.\.venv\Scripts\python.exe'
$source = 'dataset/red_light/videos/red_light_01.mp4'
& $pythonM3 -m detection.configure_lanes --source $source --output output/calibration/scene.lanes.json `
  --camera-id camera_red_light_01 --view-id red_light_01 --count 3 --frame 50
& $pythonM3 -m detection.configure_scene --source $source --output output/calibration/scene.scene.json `
  --camera-id camera_red_light_01 --scene-id red_light_01 --lane-id voie_1 `
  --signal-id signal_center --line-id stop_voie_1 --frame 50
```

Reporter les fichiers vérifiés dans le catalogue, en gardant les mêmes identifiants de caméra et de voie. Vérifier les trois zones de lampe à plusieurs moments, notamment lorsque la couleur change. Pour un signal commun à plusieurs voies, conserver les mêmes ROI et seuils pour le même `signal_id`, avec un identifiant de ligne propre à chaque voie. Un réglage local de `color_settings` sur une association peut corriger une lampe faiblement éclairée, comme le seuil de valeur du feu central de `red_light_01`.

La ligne doit recouvrir le marquage transversal visible et couper la trajectoire des véhicules de la voie. L'adaptateur oriente le segment à partir de la flèche M2. Dans une configuration M3 historique, la trajectoire autorisée passe du côté signé positif au côté négatif. `enforce_on_red: false` permet de désactiver la règle sur une voie dont le mouvement est autorisé au rouge. Sur une voie avec des mouvements mixtes, une association supervisée et une interprétation des mouvements restent nécessaires.

Pour les routes courbes, `direction_path` est une liste de points dans le polygone, ordonnés dans le sens autorisé. Le score utilise la tangente locale à chaque pas. Les axes de `wrong_way_02` sont des propositions provisoires liées à cette vidéo.

## Proposer des directions à partir du suivi

```powershell
$source = 'dataset/wrong_way/videos/wrong_way_02.mp4'
& $pythonM3 main.py --source $source --m2-video wrong_way_02 --headless `
  --cpu-threads 4 --diagnostics output/calibration/wrong_way_02.trace.jsonl
& $pythonM3 -m tools.propose_directions --m2-video wrong_way_02 `
  --trace output/calibration/wrong_way_02.trace.jsonl --output output/calibration/wrong_way_02.proposals.json `
  --source $source --preview output/calibration/wrong_way_02.proposals.png
```

L'outil exploite les polygones existants, exclut les positions ambiguës et les pistes fragmentaires, et mesure le désaccord entre pistes indépendantes. Le fichier de propositions est distinct d'une calibration d'exécution. Le polygone validé reste disponible même si le nombre de pistes est insuffisant pour proposer un sens fiable.

Les expérimentations V1 à V4 estimaient des corridors de circulation à partir des centres observés. Des points concentrés sur quelques véhicules produisent des corridors étroits et des trajectoires opposées dans des zones voisines rendent la séparation incertaine. Les emprises existantes et le contrôle du chevauchement sont donc privilégiés. L'estimation de trajectoires ne fournit pas les marquages d'une voie, la permission de tourner ou l'association à un feu.
