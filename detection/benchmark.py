"""Compare les réglages sur une référence figée, puis vérifie le choix sur d'autres scènes."""
import argparse
import hashlib
import json
import platform
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from main import prepare_for_m2
from detection.detector import VehicleDetector
from detection.metrics import compare, summarize

CONFIGS = [
    dict(name='base_640_c025', width=640, height=480, image_size=640, confidence=.25),
    dict(name='640_c015', width=640, height=480, image_size=640, confidence=.15),
    dict(name='640_c040', width=640, height=480, image_size=640, confidence=.40),
    dict(name='960_c025', width=960, height=720, image_size=960, confidence=.25),
    dict(name='1280_c025', width=1280, height=960, image_size=1280, confidence=.25),
]


def run_config(config, records, image_dir, repeats):
    detector = VehicleDetector('yolo26n.pt', config['confidence'], 'cpu', config['image_size'])
    rows, timings, pipeline_times = [], [], []
    def packet(frame):
        return dict(frame=frame, camera_id='benchmark', frame_id=0, source_frame_id=0,
                    timestamp=datetime.now(timezone.utc).isoformat(), video_timestamp_ms=0., fps=0.)
    first = cv2.imread(str(image_dir/records[0]['file_name']))
    warm = prepare_for_m2(packet(first), config['width'], config['height'])
    for _ in range(3):
        detector.detect(warm)
    for rec in records:
        frame = cv2.imread(str(image_dir/rec['file_name']))
        per_image, full_image = [], []
        for _ in range(repeats):
            start = perf_counter()
            prepared = prepare_for_m2(packet(frame), config['width'], config['height'])
            result = detector.detect(prepared)
            full_image.append((perf_counter()-start)*1000)
            per_image.append(result['detection_ms'])
        assessment = compare(rec['boxes'], result['detections'])
        rows.append(dict(file_name=rec['file_name'], **assessment,
                         detections=result['detections'], detector_ms=per_image,
                         m1_m2_ms=full_image))
        timings.extend(per_image); pipeline_times.extend(full_image)
    aggregate = summarize(rows)
    aggregate.update(mean_detector_ms=float(np.mean(timings)),
                     p95_detector_ms=float(np.percentile(timings,95)),
                     mean_m1_m2_ms=float(np.mean(pipeline_times)))
    by_scene = {}
    for scene in sorted({r['file_name'].split('_frame-')[0] for r in rows}):
        by_scene[scene] = summarize([r for r in rows if r['file_name'].startswith(scene+'_frame-')])
    return dict(config=config, metrics=aggregate, by_scene=by_scene, images=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', default='docs/annotations/reference-exploratoire-v1.json')
    parser.add_argument('--images', default='output/m2/evaluation-01')
    parser.add_argument('--output', default='output/m2/benchmark-01')
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('--repeats doit être positif')
    path, image_dir = Path(args.reference), Path(args.images)
    raw = path.read_bytes(); reference = json.loads(raw)
    for rec in reference['images']:
        actual = hashlib.sha256((image_dir/rec['file_name']).read_bytes()).hexdigest()
        if actual != rec['sha256']:
            raise ValueError('Image changée : '+rec['file_name'])
    tuning = [r for r in reference['images'] if r['split']=='reglage']
    holdout = [r for r in reference['images'] if r['split']=='verification']
    if not tuning or not holdout:
        raise ValueError('Les deux ensembles sont nécessaires')
    out = Path(args.output);out.mkdir(parents=True,exist_ok=False)
    manifest=dict(reference_sha256=hashlib.sha256(raw).hexdigest(),
                  model_sha256=hashlib.sha256(Path('yolo26n.pt').read_bytes()).hexdigest(),
                  configs=CONFIGS, repeats=args.repeats, warmup_calls=3,
                  selection='F1 micro maximal sur reglage uniquement, puis temps moyen minimal en cas d’égalité exacte.',
                  matching='Confiance décroissante, classe identique, IoU >= 0.5, une correspondance par véhicule. Ignore par couverture de la prédiction >=0.5 après association.',
                  exclusions=[r['file_name'] for r in reference['images'] if r['split']=='excluded'],
                  versions={p:version(p) for p in ['ultralytics','torch','opencv-python','numpy']},
                  platform=platform.platform(), python=platform.python_version(), device='cpu',
                  limitations='Référence visuelle provisoire de l’assistant. Petit échantillon corrélé, pas un test indépendant. Images déjà inspectées auparavant. Temps hors chargement modèle, lecture, affichage, écriture. Aucun score de nuit/bus. Ne mesure ni tracking ni infractions.')
    (out/'protocol.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False))
    trials=[]
    for config in CONFIGS:
        trial = run_config(config,tuning,image_dir,args.repeats)
        trials.append(trial)
        (out/(config['name']+'_reglage.json')).write_text(json.dumps(trial,indent=2))
        print('REGLAGE',config['name'],json.dumps(trial['metrics']),flush=True)
    winner = max(trials,key=lambda t:(t['metrics']['f1'] or 0.,-t['metrics']['mean_detector_ms']))
    # Figer la sélection AVANT l'inférence sur les scènes réservées.
    (out/'selection.json').write_text(json.dumps(winner['config'],indent=2))
    verification=[]
    for config in [CONFIGS[0]] + ([] if winner['config']==CONFIGS[0] else [winner['config']]):
        trial=run_config(config,holdout,image_dir,args.repeats)
        verification.append(trial)
        (out/(config['name']+'_verification.json')).write_text(json.dumps(trial,indent=2))
        print('VERIFICATION',config['name'],json.dumps(trial['metrics']),flush=True)
    summary=dict(protocol=manifest,selection=winner['config'],
                 reference_counts={s:dict(images=len(rs),classes=dict(Counter(b['class_name'] for r in rs for b in r['boxes'] if not b['ignore'])),ignore_regions=sum(b['ignore'] for r in rs for b in r['boxes'])) for s,rs in [('reglage',tuning),('verification',holdout)]},
                 reglage=[{k:t[k] for k in ['config','metrics','by_scene']} for t in trials],
                 verification=[{k:t[k] for k in ['config','metrics','by_scene']} for t in verification])
    (out/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False))
    print('Résultats :',out/'summary.json')


if __name__=='__main__':
    main()
