# Diagnostiquer une alerte absente

Le journal JSONL rapporte ce que chaque règle a effectivement évalué sur chaque image. Les numéros d'images commencent à zéro. `frame_id` est l'index traité et `source_frame_id` est l'index dans le fichier d'origine.

```powershell
$pythonM3 = '.\.venv\Scripts\python.exe'
$source = 'dataset/red_light/videos/red_light_01.mp4'
& $pythonM3 main.py --source $source --m2-video red_light_01 --experimental-m2 `
  --headless --cpu-threads 4 --diagnostics output/diag/red_light_01.jsonl --diagnostic-track 13
$traceM3 = Get-Content output/diag/red_light_01.jsonl -Encoding utf8 | ForEach-Object { $_ | ConvertFrom-Json }
$traceM3 | Where-Object { $_.source_frame_id -in 47,50,53,56 } | ConvertTo-Json -Depth 12
```

| Observation | Champs et interprétation |
| --- | --- |
| Le véhicule disparaît | Comparer `track_id`, `bbox`, `confidence` et `trajectory`. ByteTrack peut reprendre le même identifiant après une absence. Le calcul d'infraction reprend avec les observations consécutives disponibles. |
| Le diagnostic indique un type inattendu | Comparer `raw_class_name` (prédiction de la boîte courante) et `class_name` (type retenu sur la piste). `class_status` vaut `pending`, `uncertain` ou `confirmed`. Le vote utilise les 12 dernières observations et demande au moins cinq observations dominantes, deux tiers du vote pondéré et un score moyen YOLO d'au moins 0,25 pour confirmer le type. |
| La voie manque | `observed_lane_candidates` montre les polygones M2. `outside_lanes`, `ambiguous_lane` et `lane_without_stop_line` expliquent les rejets par la règle. |
| Le sens est incertain | `movement_vector`, `direction_score`, `allowed_direction`, `displacement_px` et `confirmations` donnent la décision. Un score proche de –1 indique un mouvement opposé. |
| Le feu est indéterminé | `raw_state`, `state`, `color_fractions` et `confirmations` distinguent une lampe insuffisamment visible d'un état en cours de confirmation. |
| La boîte touche la ligne | `previous_signed_distance_px`, `signed_distance_px`, `normal_displacement_px` et `crossing_point` distinguent contact, passage inverse et traversée réelle du segment. |
| Le véhicule était déjà engagé | Chercher l'apparition d'une position positive en amont, suivie d'une traversée pendant des observations au rouge. Une première apparition au-delà de la ligne ne suffit pas. |
| L'alerte manque dans l'export M5 | Vérifier `calibration_status` dans `--alerts`. `--mqtt-ready` comprend les événements des calibrations revues. |

Sur `red_light_01`, le suivi de l'ID 13 avec les paramètres fournis traverse le segment local de `voie_1` à l'image source 53. Avec `--m2-raw`, la piste existe toujours. Le seul segment armé est alors celui de `voie_3`.

Pour le type retenu, `class_confidence` est la moyenne des scores YOLO qui soutiennent ce type. `class_agreement` décrit le poids du vote, et `confidence` reste le score de la boîte suivie sur cette image. Une alerte peut porter un `class_id` nul et un `class_name` à `unknown` si son type est incertain.
