> État au 5 décembre 2026 : traitement complet des six clips vérifié (2 963 images). Voir [le bilan et les limites de livraison](configurations_dataset_m2.md#vérification-du-traitement-complet--5-décembre-2026). Configurations provisoires ; aucune détection sur le clip nocturne ; règles d'infraction non implémentées dans M2.

> Complément local : [configuration des voies et des sens autorisés](voies_et_sens_m2.md). Cette extension prépare les données pour le suivi M3, sans détecter le contresens.

> Extension locale du 5 décembre 2026 : les feux et les lignes configurées sont décrits dans [feux_et_lignes_m2.md](feux_et_lignes_m2.md). Le guide ci-dessous décrit la livraison véhicule du 17 novembre ; ses mentions « état du feu non traité » concernent cette version antérieure. L’extension n’est pas encore poussée sur GitHub.

# Transmission M2 vers M3

Projet Edge-AI multi-infractions | Livraison M2 v1 | 17 novembre 2026

## Statut de la livraison

Module de détection prêt pour une intégration expérimentale avec M3. La qualité n’est pas validée pour toutes les scènes. 26 tests réussis ; pipeline M1 + M2 vérifié sur vidéo locale.

## Ce que M2 apporte

M1 lit la vidéo et prépare les images. M2 détecte les voitures, motos, bus et camions avec YOLO26n préentraîné. M3 reçoit une liste de rectangles, classes et scores pour chaque image, avec les métadonnées nécessaires au suivi.

M3 reste responsable des identifiants track_id, des trajectoires et des règles d’infraction. Le module M2 ne détecte pas la couleur du feu : cette contribution reste à définir ensemble. Aucune décision d’infraction ni alerte réseau n’est produite par M2.

## Ajouts à récupérer sur GitHub

| Élément | Rôle |
| --- | --- |
| detection/ | Détecteur, lanceur, évaluation et comparaison des réglages. |
| requirements-m2.txt | Dépendances directes M2 ; réutilise requirements.txt de M1. |
| requirements-m2-working.txt | Versions exactes relevées sur le Mac de développement. |
| tests/test_m2.py, tests/test_metrics.py | Tests complémentaires ; les tests M1 restent présents. |
| docs/ et docs/exemples/ | Guide, rapports, références annotées, exemple réel de sortie. |
| tools/annotation/ | Outil local facultatif pour poursuivre les annotations. |

Les fichiers M1 déjà suivis ne sont pas dupliqués. Seules les règles de .gitignore sont complétées pour exclure les téléchargements, modèles et résultats locaux. Aucun dataset ni poids de modèle n’est inclus dans le commit.

## Référence de livraison

Dépôt : chaimaemaamou/projet-infractions-routieres. Branche de livraison : codex/m2-transmission. Les changements sont isolés sur cette branche ; ils ne remplacent pas main.


---

# 1. Installer et lancer

## Préparer la copie du dépôt

Pour une nouvelle copie, utiliser un compte autorisé au dépôt privé :

```
git clone --branch codex/m2-transmission \
  https://github.com/chaimaemaamou/projet-infractions-routieres.git
cd projet-infractions-routieres
```

Si le dépôt est déjà cloné et que le répertoire de travail est propre : git fetch origin, puis git switch codex/m2-transmission. Sauvegarder les modifications personnelles avant de changer de branche ; ne pas les écraser.

## Environnement Python

Environnement effectivement testé : macOS 14.6.1 ARM64, Python 3.14.7, Ultralytics 8.4.215, PyTorch 2.15.0, OpenCV 5.0.0.93 et NumPy 2.5.4. La compatibilité sur le PC de M3 doit être vérifiée ; Windows et Linux n’ont pas été testés ici.

```
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-m2.txt
python -m pip check
python -m unittest discover -s tests -v
```

Sous Windows PowerShell, l’activation est : .venv\Scripts\Activate.ps1. Si une version de dépendance n’est pas disponible pour le système ou Python choisi, transmettre l’erreur exacte et résoudre l’environnement avant de poursuivre.

requirements-m2-working.txt permet de tenter une reproduction plus stricte de l’environnement testé avec pip install -r requirements-m2-working.txt. Ce relevé ne garantit pas la disponibilité des mêmes distributions sur tous les systèmes.

## Premier essai sans fenêtre

```
python -m detection.run --source video/test_video.avi \
  --no-display --limit 10 --output output/m2/test-m3.jsonl
```

Résultat attendu : un message indiquant le nombre d’images traitées et un JSONL contenant une ligne par image. Une liste de détections vide est un résultat valide ; ne pas exiger un nombre précis de véhicules.

## Essai visuel sur un clip routier

```
python -m detection.run \
  --source dataset/red_light/videos/red_light_01.mp4 \
  --output output/m2/essai-m3.jsonl
```

Les vidéos et datasets se récupèrent séparément dans la Release m1-v1. Conserver dataset/ et datasets/ distincts. Appuyer sur q pour quitter. Chaque essai doit utiliser un nouveau nom de sortie : un fichier existant n’est pas écrasé.


---

# 2. Brancher M3 sur M2

## Exemple Python minimal

```
from src.video_reader import VideoReader
from main import prepare_for_m2
from detection.detector import VehicleDetector

detector = VehicleDetector(
    "yolo26n.pt", confidence=0.25,
    device="cpu", image_size=640
)
with VideoReader("video/test_video.avi", max_fps=10) as reader:
    while True:
        data = reader.read()
        if data is None:
            break
        packet = prepare_for_m2(data, 640, 480)
        result = detector.detect(packet)
        # M3 : utiliser result["detections"] pour le suivi.
        # L’image source correspondante est data["frame"].
```

Charger le détecteur une seule fois, avant la boucle. Ne pas redimensionner dans VideoReader : prepare_for_m2 réalise la préparation. L’entrée du détecteur est un tableau NumPy BGR uint8 à trois canaux.

## Repère de coordonnées : point essentiel

La sortie bbox suit [x1, y1, x2, y2], en pixels flottants dans l’image SOURCE, avant les marges et la mise à l’échelle M1. width et height désignent cette image source. Les lignes et zones configurées par M3 doivent utiliser exactement ce repère.

M2 retire les marges de M1 et remet les coordonnées à l’échelle. Les boîtes sont bornées à [0, width] × [0, height]. Une boîte entièrement dans une marge ou de surface nulle est éliminée. Il ne faut pas appliquer une seconde conversion dans M3.

## Modèle et paramètres

Le premier lancement télécharge yolo26n.pt si le fichier est absent. Une connexion Internet est donc nécessaire à ce moment ; ensuite l’inférence est locale. Pour une machine hors ligne, transférer le même fichier de poids séparément.

SHA256 du modèle testé :

```
9b09cc8bf347f0fc8a5f7657480587f25db
09b34bf33b0652110fb03a8ad4fef
```

L’empreinte ci-dessus est coupée visuellement sur deux lignes ; concaténer les deux lignes. Réglage conservé : préparation 640 × 480, image_size=640, confidence=0.25, CPU. --max-fps 10 sélectionne les images source ; ce paramètre ne garantit pas 10 images traitées par seconde.


---

# 3. Comprendre les résultats

Un exemple réel complet est disponible dans docs/exemples/sortie_m2.json. Le lanceur écrit le même type d’objet dans un fichier JSONL, un objet par ligne. L’API renvoie directement un dictionnaire Python sérialisable.

| Champ | Signification |
| --- | --- |
| schema_version | m2-1.0 : version du contrat. |
| camera_id | Identifiant caméra fourni par M1 ; à configurer par source. |
| frame_id / source_frame_id | Image traitée / indice de l’image source ; peuvent différer après sélection de fréquence. |
| timestamp | Heure UTC de lecture/préparation, pas la date historique de la vidéo. |
| video_timestamp_ms | Temps dans la vidéo. À utiliser pour les déplacements temporels sur un clip. |
| fps | Cadence source, pas le débit réel de calcul. |
| coordinate_space | source_image ; width/height = dimensions de l’image source. |
| detections | Liste, éventuellement vide, de véhicules détectés. |
| class_id / class_name | Identifiant et nom de classe du modèle COCO. |
| confidence | Score du modèle entre 0 et 1 ; pas une preuve d’infraction. |
| bbox | [x1, y1, x2, y2] en pixels flottants dans le repère source. |
| detection_ms | Appel YOLO + formatage ; hors lecture M1, affichage et écriture. Le premier appel inclut des initialisations. |

## Classes conservées

2 = car ; 3 = motorcycle ; 5 = bus ; 7 = truck. Ne pas réutiliser les identifiants des datasets feux/véhicules ou right-side/wrong-side : ce sont d’autres nomenclatures. Aucun track_id n’est créé par M2.

## Règles d’intégration M3

Associer la sortie à la même image source ; accepter detections=[] ; utiliser le temps vidéo pour les écarts entre observations. Réinitialiser le suivi à chaque nouveau clip ou changement de scène. Les changements internes à un clip ne sont pas détectés automatiquement. Les erreurs de lecture ou d’inférence se propagent : l’intégrateur doit les journaliser et définir le comportement d’arrêt/reprise.


---

# 4. Résultats et réception

## Ce qui a été vérifié

26 tests : 17 tests M1, 4 tests M2 et 5 tests des métriques. Essais réels sur vidéo et première mesure sur 180 images (30 par clip). Comparaison de cinq réglages sur une référence visuelle provisoire : 9 images de réglage et 6 images de vérification issues d’autres scènes. Trois images de nuit ont été exclues, sans être assimilées à des images négatives.

| Sur 6 images réservées | Initial 640 / 0,25 | Candidat 960 / 0,25 |
| --- | --- | --- |
| Instances correctement appariées | 15 sur 22 | 14 sur 22 |
| Détections non appariées (FP) | 2 | 6 |
| Instances manquées (FN) | 7 | 8 |
| Temps détecteur moyen CPU | 66,4 ms/image | 120,0 ms/image |

Le candidat 960 ne confirme pas son gain : le réglage initial est conservé. Les durées excluent lecture, affichage, disque et chargement du modèle ; la charge du Mac n’était pas contrôlée. Références produites par l’assistant, petit échantillon corrélé, régions ambiguës exclues : aucune précision générale ni mAP ne peut être revendiquée.

## Limites à transmettre explicitement

Les vidéos de contresens sont en 360 × 240 et plusieurs véhicules sont manqués. Sur wrong_way_02, le réglage initial retrouve 2 instances sur les 7 évaluées. La nuit n’est pas validée. Aucun bus et seulement deux instances de moto figurent dans la référence. La couleur du feu n’est pas traitée. Le modèle n’a pas été entraîné sur les datasets M1.

## Réception à effectuer sur le PC de M3

1. Installer les dépendances et obtenir les 26 tests réussis.
2. Exécuter le test vidéo et lire une ligne JSONL.
3. Vérifier visuellement un rectangle dans le repère source.
4. Appeler VehicleDetector depuis le module de suivi et gérer une liste vide.
5. Noter le système, les versions et les éventuelles erreurs rencontrées.

## Dépannage rapide

Fichier vidéo absent : vérifier le chemin et récupérer les données m1-v1. FileExistsError : changer --output. Aucune fenêtre : enlever --no-display, ou garder ce mode sur une machine sans affichage. Aucun véhicule : examiner la scène et la qualité vidéo ; une liste vide ne signifie pas absence d’infraction. Ne pas changer les seuils sans consigner un nouvel essai.

## Documents de référence et suite

docs/evaluation_m2.md : exploration initiale. docs/comparaison_reglages_m2.md : protocole et comparaison. docs/annotations/ : référence et résultats structurés. Pour relancer le benchmark, récupérer les images locales originales ; leurs empreintes sont contrôlées. Avant validation finale : revue indépendante des annotations, davantage de scènes et coordination M2/M3 sur l’état du feu.

Documentation officielle de l’API : https://docs.ultralytics.com/modes/predict/

## Catalogue des vidéos

Voir [les configurations du dataset](configurations_dataset_m2.md) : sélection automatique des réglages par vidéo, couverture partielle de cinq clips diurnes et statut indisponible pour les voies de nuit.
