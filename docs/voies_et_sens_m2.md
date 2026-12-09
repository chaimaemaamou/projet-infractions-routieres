# Voies et sens autorisés — complément M2 pour M3

Le module délimite manuellement les voies d'une caméra fixe et enregistre une flèche de sens autorisé pour chacune. Il ne détecte pas encore les infractions. Le modèle de véhicules reste inchangé.

## Configurer une caméra

Depuis la racine du dépôt, environnement virtuel activé :

```bash
python -m detection.configure_lanes --source dataset/red_light/videos/red_light_01.mp4 --camera-id camera_01 --view-id carrefour_01 --count 2 --output configs/voies_camera_01.json
```

Remplacer `--count 2` par le nombre de voies à configurer. Il n'est pas nécessaire de couvrir toutes les voies de l'image : les véhicules hors des zones définies restent sans attribution. Utiliser `--frame 100` si une autre image permet de mieux voir la chaussée.

Pour chaque voie :

1. Cliquer les sommets du contour dans l'ordre, avec au moins trois points, puis Entrée. Le dernier sommet se relie automatiquement au premier. Ne pas croiser les côtés du polygone.
2. Cliquer deux points dans la voie : départ puis arrivée, dans le sens **autorisé**. Entrée confirme.
3. Revenir au terminal et répondre `oui` uniquement si le sens est confirmé par la scène ou une information fiable. Sinon `non` conserve la voie à vérifier.

Clic droit retire le dernier point ; R efface les points de l'étape ; Échap annule la configuration sans l'enregistrer. Une géométrie invalide est à recommencer. Les voies sont nommées `voie_1`, `voie_2`, etc. Le fichier JSON et son aperçu `.preview.jpg` sont créés après la dernière voie, sans écraser de fichiers existants.

Une seule flèche donne une direction approximative dans le plan de l'image. Pour un virage prononcé ou un carrefour avec plusieurs mouvements autorisés, il faut une configuration plus détaillée et une règle M3 adaptée ; ne pas traiter le produit scalaire avec cette flèche comme une preuve universelle de contresens.

## Lire une vidéo avec les voies

```bash
python -m detection.run --source dataset/red_light/videos/red_light_01.mp4 --lanes configs/voies_camera_01.json --output "output/m2/voies-$(date +%Y%m%d-%H%M%S).jsonl"
```

Les contours et les flèches s'affichent sur la vidéo. Q termine la lecture. `TO REVIEW` indique un sens non confirmé. Le champ optionnel `traffic_flow` colore les voies : `outbound` en bleu, `inbound` en violet, `unspecified` (ou champ absent) en orange. Les couleurs ne valident pas le sens et ne désignent pas une infraction.

Pour utiliser également les feux, ajouter `--scene configs/scenes/red_light_01.demo.json` sur la vidéo correspondante. La démo feu/ligne reste provisoire. Les identifiants de voies de cette ancienne démo (`lane_demo`) ne sont **pas automatiquement associés** aux nouvelles voies (`voie_1`, etc.). M3 doit recevoir une association voie/feu/ligne explicitement vérifiée ; la simple proximité dans l'image ne suffit pas.

## Réutiliser une caméra sur un autre fichier vidéo

Le fichier mémorise `camera_id`, `view_id`, la taille de l'image et l'empreinte de la vidéo de référence. Pour une autre vidéo, vérifier visuellement que caméra, cadrage, résolution et sens autorisés sont identiques, puis utiliser :

```bash
python -m detection.run --source chemin/nouvelle_video.mp4 --lanes configs/voies_camera_01.json --confirm-same-view --output "output/m2/voies-$(date +%Y%m%d-%H%M%S).jsonl"
```

`--confirm-same-view` est une confirmation humaine, pas une vérification automatique du cadrage. Une taille d'image différente est toujours refusée. En cas de déplacement/zoom de la caméra, modification des voies, recadrage ou doute sur le sens : créer une nouvelle configuration. Cette option concerne seulement les voies ; la configuration des feux existante reste attachée à sa vidéo par empreinte et doit être reconfigurée séparément.

## Contrat pour M3

Avec `--lanes`, chaque ligne JSONL porte `schema_version: m2-1.2`. Sans voies, les sorties précédentes m2-1.0 et m2-1.1 sont conservées.

- `lanes` : liste des `lane_id`, `polygon` (sommets en pixels source), `allowed_direction` (départ puis arrivée), `direction_reviewed`, `usable_for_rules`, `method`.
- `view_id`, `lane_coordinate_space: source_image`, `lane_source_verified` : repère et confirmation de la vue utilisée.
- `lane_assignments` : pour chaque détection, `detection_index` désigne sa position dans la liste `detections` de **la même image**, pas un identifiant de suivi.
- Le point d'attribution `anchor` est le centre du bord inférieur de la boîte (`lane_anchor_method: bbox_bottom_center`). C'est une approximation de la position sur la chaussée, sensible aux occultations et erreurs de boîtes.
- `status` vaut `assigned`, `outside` ou `ambiguous`. Frontière exacte ou zones qui se chevauchent : `lane_id: null`, candidats conservés, `usable_for_rules: false`.
- Une voie non confirmée peut être affichée et attribuée, mais n'est pas utilisable pour les règles (`usable_for_rules: false`).

M3 doit suivre un même véhicule sur plusieurs images, stabiliser l'attribution à la voie, comparer sa trajectoire au sens autorisé et gérer les changements de voie, courbes, objets immobiles et occultations. Aucune alerte de contresens n'est produite par ce module M2.

## Vérification

```bash
python -m unittest discover -s tests -v
```

37 tests passent, dont les géométries invalides, deux sens opposés, frontières, chevauchements, nouvelle vidéo, dimensions/caméra incorrectes et sens non confirmé. Un essai court du pipeline réel vérifie l'export et le dessin avec des zones de test non validées. L'interaction graphique doit encore être essayée par l'utilisateur sur sa caméra ; aucune performance de détection d'infraction n'est revendiquée.

## Configuration préparée pour red_light_01

`configs/voies_camera_01.json` et son aperçu contiennent trois voies au premier plan (bleu) et deux voies de retour à gauche du terre-plein (violet), tracées après examen des images 0, 100 et 200. Les voies partielles, la zone de virage près du terre-plein, le carrefour et la chaussée lointaine à droite sont exclus. Tous les sens restent provisoires (`direction_reviewed: false`) : ne pas utiliser cette configuration pour déclarer une infraction avant vérification. Un essai de 30 images a vérifié la lecture, les attributions et l’export.

## Catalogue des vidéos

Voir [les configurations du dataset](configurations_dataset_m2.md) : sélection automatique des réglages par vidéo, couverture partielle de cinq clips diurnes et statut indisponible pour les voies de nuit.
