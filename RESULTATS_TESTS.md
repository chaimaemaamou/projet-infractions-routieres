# Résultats des tests M3

## Suites automatisées

| Suite | Avant correction | Après correction |
| --- | ---: | ---: |
| M2 de référence | 40 réussis | Livraison conservée |
| M3 historique | 85 réussis | Version conservée |
| M3 intégré | 104 réussis | 123 réussis, dont la vérification des étiquettes de suivi |

Le [journal unitaire](docs/validation_m3/tests_m3.txt) détaille les coordonnées du letterbox, les règles géométriques, les feux et leurs transitions, les empreintes, les interruptions vidéo et le format d'alerte. Un test emploie ByteTrack de la version Ultralytics installée pour vérifier quatre classes simultanées, une occultation, l'expiration et le redémarrage du suivi. Le [contrat M5/M6](docs/validation_m3/contract_m5_m6.json) a été vérifié sur deux événements synthétiques.

## Rejeu du type de véhicule

| Vidéo | Pistes | Changements entre classes connues avant → après | Observations de type incertain après correction |
| --- | ---: | ---: | ---: |
| `red_light_01` | 39 | 35 → 3, dont 32 → 3 pour voiture/camion | 174 sur 812 |
| `trafic` | 16 | 8 → 0 | 62 sur 410 |
| `wrong_way_01` avec inférence ciblée, 12 s | 13 | 14 → 0 | 64 sur 300 |

Le comptage ignore les sorties `unknown` entre deux classes connues. Les traces rejouées conservent les mêmes pistes, positions et franchissements. Dans `trafic`, le bus reçoit quatre prédictions brutes `truck` au départ, puis est confirmé comme `bus`. La comparaison porte sur les types enregistrés dans les traces. [Comparaison brute](docs/validation_m3/comparaison_classes.json)

## Matrice vidéo

Les 11 fichiers ont été ouverts et traités jusqu'à la fin, à la cadence d'analyse configurée. Les six empreintes M2 correspondent. Les colonnes de détections et de pistes comptent des observations ou des identifiants produits. Elles servent à diagnostiquer le pipeline. Les capacités de précision et de rappel demandent des annotations indépendantes.

| Vidéo | Résolution · FPS source · durée | Images analysées | Détections · pistes distinctes | Alertes et observations |
| --- | --- | ---: | ---: | --- |
| `red_light_01` | 1280 × 720 · 30 · 8,37 s | 83 | 938 · 39 | 1 alerte locale provisoire à l'image 53. M2 brut et observation protégée donnent 0. Calibration M3 historique donne 1. |
| `red_light_02` | 1280 × 720 · 30 · 17,87 s | 178 | 1174 · 36 | 0 en M2 et en M3 historique. Feu droit rouge sur 176 images. La seule ligne surveillée côté M2 est celle de `voie_3`. |
| `red_light_03` | 1280 × 720 · 30 · 95,63 s | 956 | 8059 · 122 | Observation. 670 vertes, 30 jaunes, 248 rouges et 8 inconnues. Aucune ligne suffisamment fiable. |
| `wrong_way_01` | 360 × 240 · 15 · 58,27 s | 874 | 2369 · 84 | Profil global, 0 alerte. Essai ciblé de 12 s, 1 hypothèse visuellement étayée à 6,067 s avec 180 images, 322 détections et 13 pistes. Prédiction brute erronée, type incertain après stabilisation et direction provisoire. |
| `wrong_way_02` | 360 × 240 · 15 · 58,67 s | 880 | 1657 · 62 | 0. Axes courbes examinés, directions M2 provisoires. Les incrustations et le plan lointain limitent les conclusions sur les cibles peu visibles. |
| `wrong_way_03` | 360 × 240 · 15 · 57,87 s | 868 | 0 · 0 | Observation nocturne. À confiance 0,05 sur 12 s, une détection isolée et aucune piste. Aucune calibration validable à partir du clip. |
| `nouvelle_video` | 816 × 464 · 30,01 · 109,58 s | 1643 | 207 · 33 | 0. Simulation 3D et suivi très fragmenté. Polygones de la scène héritée accessibles. |
| `wsd_2` | 1920 × 1080 · 10 · 9,70 s | 97 | 575 · 32 | Suivi uniquement. Séquence reconstituée avec variations de cadrage visibles. |
| `trafic` | 854 × 480 · 50 · 2,00 s | 60 | 453 · 16 | Suivi uniquement. Cadrage fixe, intersection non calibrée. |
| `test_video.avi` | 640 × 480 · 20 · 10,00 s | 200 | 0 · 0 | Contrôle de lecture et de fin de fichier sur un contenu synthétique. |
| `demo_6_videos` | 1280 × 720 · 30,00 · 296,73 s | 1483 | 5747 · 200 au rejeu | Suivi sur le montage. Le mode automatique a relevé un raccord sur cinq. Le rejeu a correctement réinitialisé le suivi aux cinq raccords renseignés. |

Les mesures détaillent le suivi et les classes par clip. Les essais ont inspecté les scènes, plusieurs images représentatives et les trajectoires des alertes ou des cas historiques divergents. Les voies et la position d'une ligne restent à confirmer lorsqu'elles sont proposées. Une vidéo sans alerte peut contenir un événement absent de la sortie.

## Journaux et preuves

- [Matrice et fichiers bruts](docs/validation_m3/matrix/)
- [Vérification des médias, des images décodées et de l'unicité des alertes](docs/validation_m3/verification_medias.json)

L'alerte M2 locale au feu rouge est inscrite dans `red_light_01.alerts.jsonl`. Le contresens ciblé figure dans `wrong_way_01_targeted.alerts.jsonl`. Les rejouages de l'ancienne calibration sont des comparaisons effectuées dans des exécutions distinctes.

Les commandes du [guide d'utilisation](GUIDE_UTILISATION.md) régénèrent les vidéos annotées, les captures et les traces d'alerte.
