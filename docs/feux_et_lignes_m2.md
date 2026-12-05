# Extension M2 : état du feu et ligne d'arrêt

Version locale du 5 décembre 2026, contrat optionnel `m2-1.1`.

## Ce qui est ajouté

- La position de la ligne d'arrêt est configurée manuellement par deux points.
- Les trois lentilles du feu sont localisées manuellement une fois par scène fixe.
- L'état de ce feu est reconnu automatiquement par analyse de couleur HSV :
  `red`, `yellow`, `green` ou `unknown`.
- Chaque ligne et chaque feu portent un identifiant et un `lane_id` commun.
- M3 reçoit les positions en pixels dans l'image source, comme les véhicules.

Il ne s'agit pas d'une détection automatique de la position des feux ou du
marquage. YOLO continue à détecter les véhicules ; aucun modèle n'a été entraîné
pour les feux. Le dataset M1 contient red_light, yellow_light, green_light et
stop_line, mais ses annotations ne sont pas utilisées pour entraîner cette version.

## Essayer la scène de démonstration

Depuis la racine du projet, environnement activé :

```bash
python -m detection.run --scene configs/scenes/red_light_01.demo.json --output output/m2/essai-feu-01.jsonl
```

Ce fichier concerne uniquement `dataset/red_light/videos/red_light_01.mp4`
(source par défaut du lanceur). Il affiche les véhicules, le feu à droite et une
ligne orange provisoire. `association_reviewed=false` signifie que la ligne et
l'association feu/voie doivent encore être confirmées. Ce placement ne constitue
pas une configuration de règles validée. `usable_for_rules` reste donc faux.
Changer le nom de sortie pour chaque nouvel essai ; aucun fichier n'est écrasé.

Sans interface graphique et avec un aperçu :

```bash
python -m detection.run --scene configs/scenes/red_light_01.demo.json --no-display --limit 12 --output output/m2/essai-feu-02.jsonl --preview output/m2/essai-feu-02.jpg
```

## Configurer une autre vidéo, localement

```bash
python -m detection.configure_scene --source dataset/red_light/videos/red_light_01.mp4 --output configs/scenes/ma_scene.json
```

1. Encadrer le feu complet, puis appuyer sur Entrée.
2. Dans la vue agrandie, encadrer chaque lentille demandée : rouge, jaune, verte,
   même si elle est éteinte. Éviter le cadre jaune et les reflets de la carrosserie
   du feu. Les trois rectangles doivent être séparés.
3. Sur l'image entière, cliquer les deux extrémités de la ligne physique d'arrêt
   pour la voie surveillée. R recommence la ligne ; Entrée confirme ; Échap annule.
4. Le JSON est créé avec `association_reviewed=false` par défaut. Vérifier les
   positions sur plusieurs instants et confirmer avec M3 que ce feu contrôle
   bien cette voie et cette ligne. Passer ce champ à true seulement après cette
   vérification (ou fournir `--association-reviewed` lors d'une configuration
   dont l'association est déjà validée).

Le configurateur crée une voie ; le schéma JSON accepte plusieurs voies et feux
avec identifiants distincts. Les seuils de couleur sont réglables par scène dans
`color_settings` ; les valeurs par défaut sont dans `detection/scene.py`.
La taille source et l'empreinte SHA256 de la vidéo sont enregistrées. Une autre
résolution, une autre caméra ou un autre fichier sont refusés par le lanceur.
Pour réutiliser une scène sur un nouveau clip, vérifier à nouveau son cadrage
et son association et créer une configuration adaptée. Cette version vise les
vidéos enregistrées ; l'utilisation d'une caméra en direct n'est pas implémentée
par le configurateur. Le mouvement de caméra et les changements internes de scène
ne sont pas automatiquement détectés : il faut réinitialiser/reconfigurer.

## Fonctionnement et incertitude

Pour chaque lentille, le module compte les pixels suffisamment saturés et lumineux
dans sa plage de couleur HSV. Un petit amas de pixels connecté est également exigé.
Il renvoie `unknown` si aucune couleur ne ressort ou si plusieurs lampes semblent
allumées. Trois observations consécutives identiques sont nécessaires par défaut.
Lors d'un changement de couleur, le module renvoie temporairement `unknown`,
sans conserver l'ancien rouge. Une image obscure ou ambiguë annule la confirmation.
Un retour en arrière, un indice source non croissant ou un trou supérieur à 500 ms
réinitialise la mémoire. Le temps utilisé est celui de la vidéo, pas le temps CPU.

La méthode est basée sur les opérations HSV d'OpenCV :
https://docs.opencv.org/4.x/da/d97/tutorial_threshold_inRange.html

Les proportions `color_fractions` ne sont pas des probabilités de justesse.
Les couleurs restent sensibles aux reflets, à l'exposition, à l'occlusion, au
flou et à la compression. Les feux à flèches, clignotants, plusieurs aspects
simultanés et les règles spécifiques au pays ne sont pas interprétés.

## Contrat pour M3

Sans `--scene`, la sortie véhicule reste `m2-1.0`. Avec `--scene`, elle devient
`m2-1.1` et conserve tous les champs existants en ajoutant :

- `scene_id`, `association_reviewed`, `scene_analysis_ms`.
- `traffic_lights` : signal_id, lane_id, state, raw_state, reason, color_fractions,
  lamp_rois, observed_video_timestamp_ms, state_since_video_timestamp_ms,
  method et usable_for_rules.
- `stop_lines` : stop_line_id, lane_id, signal_id, points, method et
  association_reviewed. `method=manual_configuration` : ce n'est pas une
  observation automatique du marquage et il n'y a pas de score de confiance.

`state_since_video_timestamp_ms` désigne la première observation du candidat
ensuite confirmé. Ce n'est PAS l'instant exact du changement physique du feu.
M3 doit tenir compte des transitions `unknown` et du délai de confirmation, et
ne pas interpoler un rouge pendant une période inconnue. Un état rouge ne prouve
pas un franchissement. M3 doit toujours associer le véhicule à la bonne voie,
suivre sa trajectoire, déterminer le sens du franchissement et limiter les doublons.
`usable_for_rules=true` indique seulement une association déclarée revue et un
état confirmé ; ce n'est pas une certification de la justesse du feu.

Exemple réel : `docs/exemples/sortie_m2_scene.json`.

```python
from detection.scene import SceneAnalyzer
scene = SceneAnalyzer.from_file("configs/scenes/red_light_01.demo.json")
scene.verify_source("dataset/red_light/videos/red_light_01.mp4")
# Dans la boucle M1, après avoir obtenu data (image d'origine) :
# result = detector.detect(prepare_for_m2(data, 640, 480))
# result.update(scene.analyze(data))
# result["schema_version"] = "m2-1.1"
```

## Vérifications réalisées et limites

32 tests passent : les 26 précédents et 6 tests supplémentaires portant sur les
couleurs synthétiques, la confirmation, les ambiguïtés, les transitions, les
retours en arrière, les trous temporels, les mauvaises géométries et l'association
non validée. Le parcours graphique du configurateur est à essayer sur le Mac ;
il n'a pas fait l'objet d'un test UI automatisé.

Essai intégré sur 12 images de red_light_01 : deux états inconnus de confirmation,
puis dix rouges ; aperçu examiné, ligne provisoire signalée. Aucun changement
vert/jaune n'existe dans cet échantillon.

Contrôle supplémentaire de la couleur sur red_light_03 : 956 images sélectionnées
à environ 10 images/s. Le seuil de fraction par défaut 0,08 produit de nombreuses
ambiguïtés dues aux reflets. Avec un seuil de 0,20 réglé POUR CETTE scène :
661 états green, 30 yellow, 248 red et 17 unknown. Des exemples réels vert, jaune,
rouge et un cas ambigu ont été inspectés visuellement. Les transitions confirmées
principales sont vers 0,27 s (vert), 51,67 s (jaune), 54,87 s (rouge) et 79,87 s
(vert). Il s'agit d'un contrôle sur la scène utilisée pour ajuster le seuil,
pas d'une mesure indépendante de précision. Le nombre d'états non inconnus n'est
pas une mesure de justesse.

Les sorties de cet essai sont locales dans `output/m2/feux/`, notamment
`color-validation-03-calibree.json`. La configuration de cet essai ne sert qu'à
contrôler la couleur ; sa ligne n'est pas placée pour cette deuxième scène et
`association_reviewed` reste false. Ne pas la livrer comme configuration M3 prête.

Avant livraison finale : confirmer la ligne et l'association sur la scène cible,
annoter indépendamment des états de feu sur d'autres séquences, vérifier les
transitions et les cas masqués, puis partager le contrat m2-1.1 avec M3.

## Voies et sens autorisés

Voir [le complément voies M2](voies_et_sens_m2.md) pour configurer plusieurs voies et réutiliser une vue de caméra. Les associations entre les identifiants des voies et les feux doivent être vérifiées avant usage par M3.
