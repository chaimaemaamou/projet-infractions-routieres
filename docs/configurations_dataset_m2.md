# Configurations des six vidéos du dataset

Le catalogue `configs/videos/index.json` relie chaque vidéo à sa configuration propre et à son empreinte SHA256. Il couvre les six MP4 de `dataset/`. `video/test_video.avi` est une vidéo de test technique M1, hors de ce catalogue. Les dossiers `datasets/` contiennent les images d'entraînement, pas ces clips.

Les réglages sont des propositions manuelles : `direction_reviewed` et `association_reviewed` restent faux. Le programme ne déclare aucune infraction. Quatre instants répartis dans chaque clip ont été examinés pour le cadrage ; ce n'est pas une validation exhaustive de chaque image ou du sens légal de circulation.

| Vidéo | Voies proposées | Feu | Ligne d'arrêt |
|---|---|---|---|
| red_light_01 | 3 aller + 2 retour, zones partielles | Feu droit | Segment provisoire de voie_3 |
| red_light_02 | 3 aller + 2 retour, même cadrage vérifié visuellement | Feu droit | Segment provisoire de voie_3 |
| red_light_03 | 1 approche + 1 départ, segments en haut à droite | Feu droit | Non configurée : trop incertaine |
| wrong_way_01 | 2 par sens, segments centraux | Non visible | Non visible |
| wrong_way_02 | 2 par sens, segments centraux courbes | Non visible | Non visible |
| wrong_way_03 | Non configurées : nuit, marquages illisibles | Non visible | Non visible |

La couverture est partielle : le carrefour, le stationnement, les voies masquées ou incertaines et certaines parties lointaines restent exclus. Les véhicules hors des polygones conservent `outside`. Les flèches sont une direction locale approximative ; M3 doit adapter sa comparaison de trajectoire aux voies courbes, changements de voie et virages.

## Commandes

Depuis la racine du dépôt avec `.venv` activé, lister les vidéos et les limites :

```bash
python -m detection.run_dataset --list
```

Afficher une vidéo avec sa configuration automatiquement sélectionnée :

```bash
python -m detection.run_dataset --video wrong_way_01
```

Remplacer l'identifiant par un nom du tableau, sans `.mp4`. Q arrête la vidéo courante. Si toutes les vidéos sont sélectionnées, Q passe à la suivante ; Ctrl+C termine l'exécution.

Traiter les six vidéos sans fenêtre, en entier :

```bash
python -m detection.run_dataset --no-display
```

Faire un essai limité à 30 images traitées par vidéo :

```bash
python -m detection.run_dataset --no-display --limit 30
```

Chaque lancement crée un nouveau dossier horodaté dans `output/m2/`, avec un JSONL et un aperçu final par vidéo, ainsi qu'un `rapport.json` donnant le statut de configuration et le nombre d'images traitées. Les sorties ne sont pas écrasées. Un dossier personnalisé se donne avec `--output-dir`, et doit ne pas exister.

`wrong_way_03` est traitée en détection de véhicules uniquement, sans voies inventées. Le rapport précise `configuration_status: unavailable`. Les rectangles, flèches et mentions « Wrong way vehicle » présents dans certaines vidéos d'origine sont des incrustations de la source ; ils ne constituent pas des résultats de notre programme.

## Livraison et contrat M3

Livrer `configs/videos/`, `detection/run_dataset.py`, les modifications de `detection/scene.py` et `detection/lanes.py`, les tests et ce guide. Chaque fichier `.preview.jpg` présente les zones proposées. Bleu = éloignement, violet = retour, `TO REVIEW` (ou `?` sur les petites images) = à vérifier. La couleur ne certifie pas le sens.

Les configurations de feux du catalogue utilisent des identifiants de voie présents dans le fichier de voies correspondant. Cette correspondance technique reste une hypothèse non validée sur le feu qui contrôle réellement cette voie. Aucun feu n'est arbitrairement associé à toutes les voies.

Le schéma de configuration `scene-1.1` autorise un feu sans ligne : `stop_line` et `stop_line_id` valent `null`, la sortie `stop_lines` est vide. Le schéma précédent `scene-1.0` conserve son exigence de ligne. L'absence de ligne doit désactiver toute règle de franchissement. `red_light_03` utilise cette possibilité au lieu de réutiliser une ligne provenant d'un autre carrefour.

Pour changer la vidéo, le catalogue exige une empreinte exacte : ajouter une entrée et examiner la nouvelle scène. Les mêmes coordonnées ne sont réutilisables que si le cadrage est effectivement identique. Le mode manuel `detection.run --confirm-same-view` reste disponible séparément pour les voies seulement.

## Vérifications

40 tests automatisés passent. Un essai de 30 images par clip contrôle le pipeline sur les six vidéos (180 images au total), pas la précision de détection ou le bien-fondé des sens proposés. La nuit reste une limite de la livraison. Aucune mesure de qualité de détection du contresens n'est fournie.

## Vérification du traitement complet — 5 décembre 2026

Exécution examinée : `dataset-20261205-211119-470125`. Les six processus se sont terminés avec le code 0, pour 2 963 images traitées sur l'ensemble des clips (échantillonnage du lecteur M1, pas toutes les images natives).

| Vidéo | Images traitées | État de livraison |
|---|---:|---|
| red_light_01 | 83 | Voies partielles ; feu/ligne proposés, à valider |
| red_light_02 | 178 | Voies partielles ; feu/ligne proposés, à valider |
| red_light_03 | 956 | Deux segments seulement ; feu observé ; aucune ligne |
| wrong_way_01 | 582 | Voies partielles et flèches locales, à valider |
| wrong_way_02 | 586 | Voies courbes partielles ; certaines détections hors zones |
| wrong_way_03 | 578 | **Aucune détection de véhicule produite**, voies indisponibles |

Les 2 963 lignes JSONL ont été relues : nombre de résultats conforme au rapport, ordre croissant des images source et des temps vidéo, coordonnées finies, scores entre 0 et 1, correspondance entre détections et attributions de voie. Les six aperçus finaux ont été examinés. Les sens et associations restent non certifiés ; les indicateurs `usable_for_rules` restent faux. Le feu final apparaît rouge sur les deux premiers aperçus et vert sur le troisième. Cette observation ponctuelle ne valide pas toute la séquence ni l'association du feu à une voie.

Les comptes et empreintes des fichiers de résultats figurent dans [verification_livraison_dataset.json](verification_livraison_dataset.json). Les nombres de détections sont des boîtes cumulées entre images, pas des véhicules uniques ni une mesure de précision. Les sorties volumineuses restent dans `output/` et peuvent être régénérées avec la commande du guide.

Cette livraison convient à l'intégration expérimentale M3. Avant d'activer des règles, vérifier les limites et sens des voies ainsi que les associations feu/ligne sur une référence fiable, puis évaluer les trajectoires et infractions sur des exemples annotés indépendamment. La nuit reste non prise en charge de manière utile sur ce clip. Ne pas présenter les marques incrustées dans la vidéo source comme des détections de notre programme.
