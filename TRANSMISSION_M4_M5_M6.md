# Transmission M4, M5 et M6

## M4 · Mesure et déploiement

L'entrée de traitement est `main.py`. `--headless --quiet --metrics <fichier>` instrumente l'acquisition, le prétraitement, YOLO, ByteTrack, les feux, les règles et l'écriture. `frame_to_alert_ms` mesure le délai entre la sortie du lecteur et la création de l'alerte. Voir les [conditions de benchmark](RESULTATS_BENCHMARK.md).

Le chemin `--model` accepte le fichier PyTorch local et un répertoire exporté compatible Ultralytics. Le dossier [edge](edge/README.md) contient le pipeline M4 et les commandes de mesure. Il prévoit une taille adaptée à chaque export et des tests de performance complémentaires. La configuration CPU et la résolution d'inférence restent modifiables pour comparer les profils.

## M5 et M6 · Contrat 1.0

Le sujet de référence est `edge/infractions/alerts`, avec QoS 1. `--alerts` enregistre le JSONL M3 enrichi. `--mqtt-ready` produit localement la projection destinée à M5 pour les calibrations revues. `src.alerts.mqtt_payload()` fournit la même projection en Python.

| Champ du contrat | Type |
| --- | --- |
| `schema_version` | Chaîne `1.0`. |
| `event_id` | Identifiant unique pour l'événement produit. Le même message peut être réémis avec le même identifiant. |
| `camera_id`, `track_id` | Identifiant caméra et entier de suivi. |
| `infraction_type` | `red_light` ou `wrong_way`, les deux types pris en charge par le validateur M5 actuel. |
| `timestamp` | Date et heure UTC d'acquisition ou de lecture, avec suffixe `Z`. |
| `confidence` | Confiance YOLO entre 0 et 1. |

Le JSONL enrichi contient aussi la scène, la voie, le plan, la classe, les index traité et source, la position et la boîte dans l'image source, ainsi que les éléments géométriques de justification. `video_timestamp_ms` est relatif au fichier. Une relecture ordinaire crée une nouvelle session d'analyse et de nouveaux identifiants d'événement.

Pour la classification enrichie, `class_name` vaut `unknown` et `class_id` est nul lorsque les observations ne permettent pas de déterminer le type. Les champs `raw_class_name` et `raw_class_id` conservent la prédiction de la boîte courante. La projection MQTT 1.0 reste celle du tableau.

Les projections synthétiques des deux types ont passé le validateur M5 du dépôt. Les champs ont été comparés à `InfractionCreate` dans le dashboard. Le résultat est dans [le journal du contrat](docs/validation_m3/contract_m5_m6.json). Pour vérifier le transport MQTT de bout en bout, relayer un message revu vers un broker de test, confirmer sa création dans M6 puis réémettre le même `event_id` et vérifier son unicité dans le dashboard.
