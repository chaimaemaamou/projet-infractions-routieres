# Comparaison des réglages M2

Rapport finalisé le 17 novembre 2026. Modèle préentraîné YOLO26n, CPU du Mac.

## Décision

Conserver le réglage initial : préparation M1 **640 × 480**, résolution d'inférence
YOLO **640**, confiance **0,25**. Le candidat 960 remporte la sélection sur le petit
ensemble de réglage, mais échoue à améliorer le résultat sur les scènes réservées.
Il n'est donc pas adopté. Aucun autre candidat n'a été choisi après consultation
des résultats réservés ; ils ne servent pas à relancer une recherche de paramètres.
Cette décision conserve une base fonctionnelle, sans valider sa qualité pour tous
les scénarios. Aucune régression n'a été introduite dans les valeurs par défaut.

## Référence et séparation

18 images examinées : 15 annotées et 3 images nocturnes exclues (non annotables
avec confiance, et NON assimilées à des images sans véhicules).
Les 15 images comportent **79 instances évaluées** : 69 voitures, 8 camions et
2 motos ; aucun bus. 35 régions ambiguës sont exclues du calcul. Les instances
sur des images successives ne sont pas des véhicules uniques.

- Réglage : 9 images, red_light_01/02 et wrong_way_01 ; 57 instances évaluées.
- Vérification : 6 images, red_light_03 et wrong_way_02 ; 22 instances évaluées.
- red_light_01 et red_light_02 montrent la même caméra : elles restent ensemble.
- Les images avaient déjà été examinées qualitativement, mais aucune recherche
  de paramètres n'a utilisé le score des six images réservées.

Les annotations sont une **référence visuelle provisoire produite par l'assistant**,
pas une vérité terrain certifiée ni une validation humaine indépendante. La première
image reprend les annotations de l'utilisatrice, corrigées par l'assistant.
Les groupes lointains, certaines occultations et les pickups/vans dont la classe
est incertaine sont exclus : les scores ne couvrent pas ces situations difficiles.
Les annotations et SHA256 des images sont dans
`docs/annotations/reference-exploratoire-v1.json` ; les résultats et le protocole
sont dans `docs/annotations/resultats-comparaison-v1.json`.

## Méthode

Prédictions classées par confiance décroissante, même classe et intersection sur
union (IoU) au moins 0,5. Une prédiction ne peut valider qu'une annotation et
inversement. Une prédiction restante est ignorée si au moins 50 % de sa surface
recouvre une région ignore, sauf si elle recouvre un objet de référence à IoU ≥ 0,5.
Les autres prédictions non appariées sont des FP ; les références non appariées
des FN (y compris erreur de classe ou mauvaise localisation).
Précision = TP/(TP+FP), rappel = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN).
Il ne s'agit pas de mAP. Les scores sont calculés sur les objets non exclus.

Pour chaque configuration : trois appels de préchauffage, puis trois appels par
image. Les métriques de qualité comptent chaque image une fois ; les durées
utilisent tous les appels mesurés. Temps hors lecture, sauvegarde, affichage et
chargement du modèle. Prétraitement M1 mesuré séparément dans les résultats JSON.
La charge du Mac n'a pas été contrôlée ; les variations de temps ne constituent
pas une comparaison matérielle stable. Aucun seuil FPS n'a été validé avec l'encadrant.

## Recherche sur les neuf images de réglage

| Réglage | Précision | Rappel | F1 | Temps détecteur moyen |
|---|---:|---:|---:|---:|
| base_640_c025 | 84.9 % | 78.9 % | 81.8 % | 53.7 ms |
| 640_c015 | 83.3 % | 87.7 % | 85.5 % | 59.5 ms |
| 640_c040 | 92.7 % | 66.7 % | 77.6 % | 52.0 ms |
| 960_c025 | 86.0 % | 86.0 % | 86.0 % | 208.5 ms |
| 1280_c025 | 85.2 % | 80.7 % | 82.9 % | 236.2 ms |

La sélection prévue avant essai était le F1 maximal, puis le temps minimal en cas
d'égalité. Le 960 gagne de peu face au seuil 0,15 ; ce petit écart ne démontre pas
une supériorité statistique. Le 1280 n'améliore pas systématiquement les détections.
La résolution de préparation M1 ET celle de YOLO ont été augmentées ensemble,
pour éviter de simplement agrandir une image déjà réduite en 640.

## Vérification sur les six images réservées

| Réglage | Correctes | Non appariées (FP) | Manquées (FN) | Précision | Rappel | Temps moyen |
|---|---:|---:|---:|---:|---:|---:|
| base_640_c025 | 15 | 2 | 7 | 88.2 % | 68.2 % | 66.4 ms |
| 960_c025 | 14 | 6 | 8 | 70.0 % | 63.6 % | 120.0 ms |

Le réglage initial obtient un F1 de **76,9 %** contre **66,7 %** pour le candidat.
Sur wrong_way_02, il ne retrouve que **2 instances sur les 7 évaluées**, contre
1 pour le candidat. La faiblesse sur cette scène est donc toujours présente.
Ces résultats limités ne justifient pas d'annoncer une précision générale de 88,2 %.
Le nombre de motos est insuffisant, aucun bus n'a été évalué, et la nuit est exclue.
Les régions ignore ont également un effet sur ces chiffres.

## Utilisation et reproduction

Configuration conservée :

```bash
python -m detection.run --width 640 --height 480 --image-size 640 --conf 0.25 --output output/m2/essai-baseline.jsonl
```

Comparer à nouveau les mêmes réglages (choisir un dossier qui n'existe pas) :

```bash
python -m detection.benchmark --output output/m2/benchmark-02
```

Les images de `output/m2/evaluation-01` et les poids locaux `yolo26n.pt` doivent
être présents pour reproduire le benchmark. Celui-ci vérifie le SHA256 de chaque
image avant exécution. Les sorties complètes, les détections par image, les exclusions
et les temps bruts sont dans `output/m2/benchmark-01/`.

## Travail restant pour M2

Cette étape d'évaluation exploratoire est terminée. La version est transmissible
pour une intégration M3 expérimentale, mais pas comme détecteur validé sur toutes
les scènes. Avant validation finale : revue indépendante des annotations et des
classes ambiguës, échantillon plus large incluant motos/bus et meilleures images
nocturnes, puis éventuelle adaptation du modèle sur un jeu distinct. Prévoir de
nouvelles scènes réservées si l'équipe poursuit les réglages. Définir avec M3
la contribution M2 à la couleur du feu, absente du module actuel.
