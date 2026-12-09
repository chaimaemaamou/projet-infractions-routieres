# Changements de la version intégrée

## Stabilisation du type de véhicule

- `src/vehicle_class.py` confirme le type à partir des scores YOLO sur plusieurs observations d'une piste. `src/tracking.py` conserve l'historique le temps de vie du même identifiant ByteTrack.
- `src/roi_detection.py` conserve les classes concurrentes des boîtes qui se recouvrent fortement. `src/display.py`, `src/alerts.py` et `src/pipeline.py` utilisent le type stabilisé et conservent la classe brute pour le diagnostic.
- `tests/test_vehicle_class.py` et `tests/test_runtime_m3.py` couvrent les désaccords, la correction d'un type, l'incertitude et le comportement en cas d'occultation.

## 9 décembre 2026

| Fichiers modifiés | Changement |
| --- | --- |
| `main.py` | CLI, modes headless et annotation, diagnostics, désambiguïsation des paramètres et des sorties. |
| `src/m2_adapter.py`, `src/scene_config.py`, `detection/lanes.py`, `detection/scene.py` | Adaptation M2, contrôles géométriques, sources par empreinte, feux partagés et seuils locaux, révisions provisoires. |
| `src/tracking.py`, `src/video_reader.py`, `src/roi_detection.py` | Historique ByteTrack borné, reprises sans raccord artificiel, horodatage et option d'inférence ciblée. |
| `debug_wrong_way_02.py` | Compatibilité de l'ancien script de diagnostic avec le suivi headless. |
| `src/infractions/red_light.py`, `src/infractions/multi_red_light.py` | Franchissement orienté du segment, confirmation hors de la bande de contact, état du feu et voie d'approche. |
| `src/infractions/wrong_way.py`, `src/infractions/multi_lane.py` | Attribution non ambiguë, cohérence du mouvement et tangentes locales. |
| `requirements-integration.txt`, `tests/test_m2_adapter.py` | Dépendances ByteTrack et mesures, vérifications du vecteur unitaire et du catalogue local. |
| `README.md`, `INTEGRATION_M2_M3.md` | Installation, état actuel et renvois aux documents de validation. |

| Fichiers ajoutés | Rôle |
| --- | --- |
| `src/alerts.py`, `src/display.py`, `src/pipeline.py` | Contrat et projection, rendu, orchestration et mesures. |
| `configs/revisions/red_light_01.json`, `wrong_way_01.json`, `wrong_way_02.json`, `wrong_way_03.json` | Correctifs et propositions liés aux vidéos vérifiées. |
| `tests/test_runtime_m3.py` | Cas limites et intégration locale, dont ByteTrack réel. |
| `tools/validate_m3.py`, `tools/propose_directions.py` | Matrice vidéo, benchmarks et directions suggérées. |
| `GUIDE_UTILISATION.md`, `GUIDE_CALIBRATION.md`, `GUIDE_DIAGNOSTIC.md`, `TRANSMISSION_M4_M5_M6.md` | Guides d'utilisation, de calibration, de diagnostic et de transmission. |
| `RAPPORT_FINAL_M3.md`, `RESULTATS_TESTS.md`, `RESULTATS_BENCHMARK.md`, `CHANGELOG.md` | Résultats et traçabilité. |
| `output/validation/` | Journaux, traces, mesures, captures, vidéos annotées et résultats de contrat. |

Fichiers supprimés dans le projet intégré : aucun.
