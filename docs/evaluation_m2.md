# Évaluation exploratoire M2 — 16 novembre 2026

Modèle YOLO26n préentraîné COCO, CPU Apple Silicon, seuil 0,25 ; images M1
640 x 480 avec conservation des proportions et marges. Trois appels de
préchauffage exclus, puis 30 images régulièrement espacées par vidéo (180 au total).
Les données techniques, versions et SHA256 du modèle sont dans
`output/m2/evaluation-01/metrics.json`.

## Mesures

| Vidéo | Images | Détections cumulées | Temps moyen détecteur |
|---|---:|---:|---:|
| red_light_01.mp4 | 30 | 332 | 64.66 ms |
| red_light_02.mp4 | 30 | 196 | 70.00 ms |
| red_light_03.mp4 | 30 | 251 | 68.45 ms |
| wrong_way_01.mp4 | 30 | 54 | 61.41 ms |
| wrong_way_02.mp4 | 30 | 30 | 62.14 ms |
| wrong_way_03.mp4 | 30 | 0 | 67.19 ms |

Moyenne détecteur : **65.64 ms/image**, soit
**15.23 images/s** pour cette partie du traitement.
95e percentile : 88.32 ms.
Moyenne prétraitement M1 + détecteur : 66.26 ms/image.
Ces chiffres excluent lecture/déplacement dans la vidéo, affichage, sauvegarde et
chargement du modèle. Ils ne prouvent pas un débit temps réel de bout en bout.
Les détections cumulées ne sont PAS des véhicules uniques ni des infractions.

## Inspection visuelle de 18 images (trois par vidéo)

- red_light_01 : nombreux véhicules détectés, mais une moto visible à droite
  autour de 4,3 s n'est pas encadrée ; elle est détectée sur l'image de 6,3 s.
  La continuité des détections n'est donc pas garantie.
- red_light_02 : plusieurs voitures proches correctement encadrées ; les pickups
  sont classés car sur les exemples. Définir une convention d'annotation avant
  de compter les erreurs de classe car/truck.
- red_light_03 : plusieurs véhicules proches détectés, certains véhicules plus
  petits ou lointains restent sans rectangle. La couverture n'est pas complète.
- wrong_way_01 : à environ 14 s, aucun véhicule détecté malgré plusieurs véhicules
  visibles, dont un camion au premier plan. Détections partielles aux autres instants.
- wrong_way_02 : aucune détection sur les exemples de 14,1 s et 30,3 s alors que
  des véhicules sont visibles ; seulement deux détections à 44,4 s.
- wrong_way_03 : aucune détection sur les 30 images échantillonnées. Les trois
  exemples examinés sont nocturnes, sombres et éblouis ; les véhicules sont difficiles
  à délimiter. Aucun taux de rappel ne peut être calculé sans référence annotée.

Observations qualitatives, pas une annotation exhaustive ni une mesure de mAP.
Aucun pourcentage de précision n'est revendiqué.

## Reproduction

Depuis la racine, environnement M2 activé :

```bash
python -m detection.evaluate --samples 30 --output output/m2/evaluation-02
```

Choisir un nouveau dossier à chaque essai ; un dossier existant est refusé.
Le script produit mesures JSON, détections JSONL, 18 images originales, leurs
versions annotées, six planches comparatives et review.csv à compléter.
Les numéros sur les rectangles servent seulement à la revue d'une image,
ce ne sont pas des identifiants de suivi.

## Étape suivante avec l'équipe

Examiner les images originales et annoter les véhicules dans des zones convenues,
avec leurs rectangles et classes, y compris ceux manqués par le modèle. Clarifier
les objets trop petits ou trop occultés et la frontière car/truck. Remplir les
colonnes de review.csv après revue (elles sont volontairement vides).
Un vrai calcul de précision/rappel nécessite des correspondances entre boîtes
prédites et boîtes de référence, avec un seuil IoU et les classes définis.

Tester ensuite une seule modification à la fois sur les mêmes images de validation
(résolution de préparation ET résolution d'inférence, modèle, seuil). Une hausse
du nombre de rectangles n'est pas à elle seule une amélioration. Réserver un jeu
indépendant pour l'évaluation finale. Les datasets de M1 nécessitent un contrôle
des classes : les labels right-side/wrong-side ne sont pas des classes COCO.
Ne pas livrer cette version comme validée pour les scènes nocturnes.
