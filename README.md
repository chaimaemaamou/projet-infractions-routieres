# M1 — Acquisition vidéo et prétraitement

La branche d'intégration M3 fournit le suivi ByteTrack et les règles de contresens et de feu rouge dans `main.py`. Pour reproduire les essais ou reprendre les modules suivants, consulter le [démarrage M3](README_M3.md) et la [transmission M4, M5 et M6](TRANSMISSION_M4_M5_M6.md). Les sections suivantes documentent la livraison M1.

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

## Correction complémentaire du dataset contresens
Les très faibles dépassements de bord ont été bornés à [0,1], puis les centres et tailles recalculés. Images, classes et répartition conservées. Voir docs/corrections_contresens.json.
