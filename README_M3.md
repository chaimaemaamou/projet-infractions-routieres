# Intégration M3 · Suivi des véhicules et détection des infractions

La chaîne lit la vidéo avec M1, exploite la détection et les calibrations M2, puis suit les véhicules avec ByteTrack. Les règles M3 évaluent le contresens et le franchissement au rouge dans les coordonnées de la vidéo source. L'interface affiche la piste, la confiance et l'alerte éventuelle.

## Installer sous Windows

Ouvrir un terminal PowerShell à la racine du dépôt cloné.

```powershell
py -3.11 -m venv .venv
$pythonM3 = '.\.venv\Scripts\python.exe'
& $pythonM3 -m pip install -r requirements-integration.txt
& $pythonM3 -m pip check
```

Placer le fichier `yolo26n.pt` partagé par l'équipe à la racine, ou le sélectionner avec `--model CHEMIN`. Les médias de test s'installent dans `dataset/red_light/videos/` et `dataset/wrong_way/videos/`. Utiliser les clips d'origine pour les configurations M2, car leur contenu est vérifié par empreinte.

## Lancer

```powershell
& $pythonM3 main.py --source 'dataset/red_light/videos/red_light_01.mp4' --m2-video red_light_01 --experimental-m2
& $pythonM3 main.py --source 'dataset/wrong_way/videos/wrong_way_01.mp4' --m2-video wrong_way_01 --experimental-m2 --use-config-rois --end-seconds 12
```

`Q` ferme la fenêtre. Pour traiter sans fenêtre, ajouter `--headless`. `--alerts`, `--metrics`, `--diagnostics` et `--annotated` enregistrent les sorties localement. Les règles issues de calibrations provisoires demandent `--experimental-m2`. `--config` charge les calibrations historiques M3.

### Contrôles rapides

```powershell
& $pythonM3 -m unittest discover -s tests -p 'test_runtime_m3.py' -v
& $pythonM3 -m unittest discover -s tests -p 'test_vehicle_class.py' -v
& $pythonM3 -m unittest discover -s tests -p 'test_m2_adapter.py' -v
```

## Reprendre le projet

- [Guide d'utilisation](GUIDE_UTILISATION.md)
- [Guide de calibration](GUIDE_CALIBRATION.md) et [diagnostic](GUIDE_DIAGNOSTIC.md)
- [Résultats des essais](RESULTATS_TESTS.md) et [benchmarks CPU](RESULTATS_BENCHMARK.md)
- [Contrat et transmission M4, M5, M6](TRANSMISSION_M4_M5_M6.md)
- [Rapport final](RAPPORT_FINAL_M3.md) et [changements M3](CHANGELOG.md)
- [Pipeline Edge](edge/README.md) et [dashboard](dashboard/README.md)
