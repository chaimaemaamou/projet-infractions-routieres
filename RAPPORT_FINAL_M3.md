# Rapport final M3 — 9 décembre 2026

## État de départ

Le dossier intégré est une copie indépendante. Les dépôts Git de référence sont `projet_M2` sur `codex/m2-transmission` et `projet-infractions-routieres` sur `feature/ma-partie`. Les commits M2 `72136a9`, `9fd3fb9` et `f60227a` sont présents localement. La copie intégrée a été sauvegardée avant modification dans une archive locale. Son intégrité ZIP a été vérifiée. Les versions de référence et leurs fichiers de travail sont conservés.

Les configurations M2 et M3 utilisaient les mêmes coordonnées source, avec des différences de contrat. M2 livre deux points par flèche, une empreinte, des régions par lampe et des statuts de révision. M3 historique attend un vecteur, un rectangle par feu et une ligne orientée. L'adaptateur réutilise les validateurs et le classificateur M2. Il normalise le vecteur et relie chaque règle à sa voie. Les fichiers de la livraison M2 restent disponibles avec `--m2-raw`. Le [relevé des fichiers comparés](docs/validation_m3/audit_sources.json) conserve la comparaison locale.

## Red light 01

Le programme historique et le programme intégré avec la calibration M3 ont chacun reproduit l'alerte de l'ID 13. En M2 brut, YOLO et ByteTrack ont produit 938 observations de détection et 812 observations de suivi, identiques au rejeu M3. Le feu droit est inconnu pendant les deux premières images, puis rouge sur 81 images. Les trois images requises pour confirmer le rouge expliquent l'aperçu initial.

La cause principale est géométrique. M2 ne reliait qu'un seul feu, `signal_right`, au segment de `voie_3` `[(1070,459),(1278,478)]`. L'ID 13 passe de `(787,441)` à `(809,437)` sur les images source 50 et 53, près du marquage de `voie_1`. Il ne traverse pas le segment de `voie_3`. Les deux passages projetés sur le segment droit, aux images 20 et 116, n'ont pas d'approche attribuable à son polygone.

La révision locale de `red_light_01` suit le marquage visible avec `[(568,422),(812,440)]` et recale le bord de `voie_1` autour de la zone d'approche. Le feu central est visible en rouge sur la série inspectée. À l'image 53, environ 4,5 % des pixels de la ROI rouge resserrée passent le seuil de valeur 100, contre 11,4 % au seuil 90. Le seuil de fraction est 8 %. L'abaissement à 90 s'applique à ce signal seul. Le seuil collectif et la confirmation sur trois images restent en vigueur.

La révision produit une alerte **provisoire** à 1,767 s, au point interpolé `(798,13 ; 438,98)`. Le clip permet d'examiner la trajectoire et le feu visible. Il reste à confirmer sur site quel mouvement `signal_center` régit et si une exception s'applique. `voie_2` et les voies de retour restent sans association ajoutée. Sur les clips suivants, les données ne suffisent pas à transposer la correction ou à confirmer une nouvelle association.

## Contresens et suivi

Les réglages ByteTrack standard et sensitive sont conservés. Le suivi utilise le centre inférieur, conserve l'identité pendant les occultations courtes et purge les historiques lorsqu'une piste expire. Chaque règle utilise des observations consécutives. Une attribution ambiguë ou un changement de voie interrompt la confirmation. Sur une voie courbe, une ligne médiane orientée permet le calcul par tangente locale.

Sur `wrong_way_01`, le rejeu des anciennes règles sur les pistes produit deux alertes. À 6 s, les images montrent un véhicule qui remonte la chaussée de gauche et la détection globale perd sa boîte sur deux images. À 31,6 s, le véhicule visible est un camion qui descend dans le sens autorisé. La boîte se resserre brusquement, créant un déplacement fictif. Le contrôle de cohérence rejette ce second cas. ·

Le profil ciblé de `wrong_way_01` réemploie YOLO sur un recadrage. Il obtient deux fenêtres successives de cinq points à contre-courant sur `retour_1`. Avec l'option `--use-config-rois`, une seule hypothèse est émise à 6,067 s sur les 12 secondes examinées. La boîte de l'image 91 reçoit encore la prédiction brute « bus » avec un score de 0,18. Le véhicule visible est une voiture légère. Les prédictions successives divergent entre voiture, camion et bus. M3 stabilise le type par piste et signale que le type est incertain pour cet événement. L'inférence ciblée reste optionnelle.

Pour `wrong_way_02`, les axes provisoires suivent les quatre polygones M2 en courbe. L'estimation d'après les trajets donne 7 pistes indépendantes sur `retour_1` et 6 sur `retour_2`, avec un accord directionnel de 100 % selon le seuil de l'outil. L'échantillon des voies de départ est insuffisant. Les directions restent à vérifier. [Propositions et mesures](docs/validation_m3/directions_wrong_way_02.json)

## Limites de réception

- `red_light_03` observe un cycle rouge, jaune et vert. La ligne d'arrêt reste trop incertaine pour activer la règle.
- `wrong_way_03` est nocturne, ébloui et annoté dans la source. Le réglage standard du catalogue n'y fournit aucune détection véhicule. Le clip reste en observation.
- `nouvelle_video` est une simulation 3D. Le modèle généraliste y perd fréquemment les véhicules et la calibration M3 reste provisoire.
- Un identifiant ByteTrack expiré peut être recréé sous un nouvel identifiant. Les pistes ne sont pas associées entre plans ou caméras.
- Les clips contiennent des incrustations et, pour certains, du montage ou des variations de cadrage. Les fichiers ou échantillons examinés ne constituent pas une vérité terrain exhaustive. Le nombre de détections, le nombre de pistes et le nombre d'alertes ne mesurent pas à eux seuls précision, rappel ou IDF1.
- Les essais CPU couvrent les bibliothèques installées. OpenVINO, le broker MQTT et le dashboard n'ont pas fait l'objet d'un essai d'exécution sur cette machine. Le validateur de référence de M5 a été exercé sur les deux types d'événement.

Voir [la matrice vidéo](RESULTATS_TESTS.md), [les mesures](RESULTATS_BENCHMARK.md) et [la transmission](TRANSMISSION_M4_M5_M6.md).
