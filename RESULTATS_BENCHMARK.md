# Benchmark CPU M3

Mesuré le 9 décembre 2026 sous Windows sur Intel Core i7-13620H. L'environnement utilisait Python 3.11.9, PyTorch 2.15.0+cpu, Ultralytics 8.4.215, OpenCV 5.0.0.93 et lap 0.5.14. Les cas ci-dessous ont été lancés l'un après l'autre avec quatre threads PyTorch et le même fichier local `yolo26n.pt`. Il y a une exécution par cas et la première inférence est incluse.

```powershell
$pythonM3 = '.\.venv\Scripts\python.exe'
& $pythonM3 tools/validate_m3.py --group benchmark --output output/validation/benchmark
```

Les FPS mesurent le débit du processus, acquisition comprise. Les latences démarrent après la remise de l'image par M1. Le pic mémoire utilise le jeu de travail du processus. Le pourcentage CPU brut dans les JSON peut dépasser 100 % sur plusieurs cœurs. Les cas du tableau sont exécutés sans fenêtre et sans vidéo annotée.

| Clip · réglage | Images | Détections | Pistes | Débit i/s | YOLO médiane ms | Traitement médiane / P95 ms | Pic Mio | Alertes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Feu 01 · 640, confiance 0,25, 10 i/s | 83 | 938 | 39 | 12,49 | 33,85 | 36,42 / 42,18 | 478,95 | 1 |
| Feu 01 · 480 | 83 | 764 | 28 | 14,17 | 27,00 | 29,66 / 33,66 | 463,12 | 1 |
| Feu 01 · 320 | 83 | 583 | 23 | 15,25 | 17,72 | 20,07 / 25,76 | 454,67 | 1 |
| Feu 01 · 640, confiance 0,10 | 83 | 1267 | 36 | 13,12 | 34,39 | 37,24 / 41,17 | 478,67 | 1 |
| Feu 01 · 640, 5 i/s | 41 | 456 | 29 | 8,40 | 35,16 | 37,96 / 43,26 | 478,73 | 1 |
| Contresens 02 · 960, sensitive, 16 s | 240 | 610 | 25 | 12,55 | 62,95 | 64,54 / 73,69 | 456,07 | 0 |
| Contresens 02 · 960, standard, 16 s | 240 | 610 | 14 | 12,48 | 63,96 | 65,35 / 83,40 | 455,75 | 0 |
| Contresens 02 · 640, sensitive, 16 s | 240 | 579 | 24 | 19,28 | 36,18 | 37,77 / 49,70 | 418,49 | 0 |
| Contresens 03 · 960, confiance 0,05, 12 s | 180 | 1 | 0 | 11,21 | 66,01 | 66,85 / 100,36 | 441,91 | 0 |

Pour le feu 01 à 640, les médianes sont de 5,77 ms pour l'acquisition, 0,45 ms pour le prétraitement, 33,85 ms pour YOLO, 1,48 ms pour ByteTrack, 0,35 ms pour les feux, 0,13 ms pour les règles et 0,001 ms pour l'écriture JSONL sans trace complète. L'alerte est construite 37,02 ms après la lecture de l'image 53. À 5 i/s, elle arrive sur l'image 59. À 320, la boîte place le franchissement sur l'image 50 et 37,8 % des détections observées à 640 disparaissent. La taille 640 et la cadence 10 sont maintenues pour ce clip.

Pour le contresens 02, passer de 960 à 640 réduit le temps médian de traitement de 64,54 à 37,77 ms et diminue de 5,1 % le nombre de détections dans l'échantillon. Le profil standard crée 14 pistes contre 25 pour sensitive, avec les mêmes détections à 960. Ces chiffres ne mesurent pas la précision du suivi et le profil 960 reste la référence. À 960, le débit moyen de l'essai reste inférieur aux 15 i/s source.

L'inférence ciblée du contresens 01 est un surcoût pour un cas de démonstration. Dans la matrice avec annotation, les médianes mesurées sont de 221,02 ms pour l'inférence globale, 76,78 ms pour l'inférence ciblée, 1,00 ms pour l'annotation et 1,08 ms pour l'encodage. D'autres traitements tournaient durant cette passe, ce qui limite la comparaison avec le benchmark séquentiel. Le mode headless évite la copie et le rendu des images lorsqu'aucun fichier visuel n'est demandé.

OpenVINO est absent de l'environnement. Aucun écart de performance avec PyTorch n'a été mesuré ici. L'étape d'affichage interactif est instrumentée quand la fenêtre est utilisée. Les essais de cette livraison mesurent l'annotation et l'encodage hors fenêtre.

[Mesures JSONL et JSON par cas](docs/validation_m3/benchmark/) · [Performance et latence par clip annoté](docs/validation_m3/matrix/)
