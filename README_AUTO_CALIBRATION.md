# Calibration automatique M3 (prototype)
Aucun fichier existant modifié. Utiliser une branche expérimentale. Les corridors rectilignes sont estimés à partir de trajectoires majoritairement normales, caméra fixe. Les limites légales des voies ne sont pas reconnues. Une scène complexe, peu de pistes ou des sens ambigus peuvent entraîner un refus. Les feux restent en mode manuel en attendant M2.

Depuis la racine, environnement Python existant activé :

```powershell
python -m unittest discover -s tests -v
python auto_calibrate.py --source ../datasets_download/videos_test/dataset/wrong_way/videos/wrong_way_01.mp4 --output configs/auto_generated/wrong_way_01.json --seconds 58
python main.py --source ../datasets_download/videos_test/dataset/wrong_way/videos/wrong_way_01.mp4 --config configs/auto_generated/wrong_way_01.json
```
Le dernier test est exploratoire (même vidéo que l'apprentissage). Pour une validation indépendante, calibrer sur un enregistrement normal et tester sur une autre vidéo de la même caméra, sans changement de scène. Vérifier visuellement les polygones et les sens avant exploitation. Aucun fichier JSON existant n'est écrasé. Le modèle yolo26n.pt et les dépendances habituelles sont nécessaires. Aucun entraînement supplémentaire.
