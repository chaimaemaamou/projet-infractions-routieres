"""Évaluation exploratoire reproductible sur des images réparties dans les clips."""
import argparse
import csv
import hashlib
import json
import platform
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from main import prepare_for_m2
from src.preprocessing import letterbox_frame
from detection.detector import VehicleDetector


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=int, default=30)
    parser.add_argument('--output', default='output/m2/evaluation-01')
    args = parser.parse_args()
    if args.samples < 3:
        parser.error('--samples doit être au moins 3')
    sources = sorted(Path('dataset').glob('*/videos/*.mp4'))
    if not sources:
        raise RuntimeError('Aucune vidéo trouvée dans dataset/*/videos/')
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    detector = VehicleDetector('yolo26n.pt', confidence=.25, device='cpu')
    # Préchauffage sur une image réelle ; aucun appel n'entre dans les mesures.
    cap = cv2.VideoCapture(str(sources[0]))
    try:
        ok, warm_frame = cap.read()
    finally:
        cap.release()
    if not ok:
        raise RuntimeError('Impossible de lire la vidéo de préchauffage')
    def packet(frame, source_id, fps, camera):
        return dict(frame=frame, frame_id=source_id, source_frame_id=source_id,
                    camera_id=camera, timestamp=datetime.now(timezone.utc).isoformat(),
                    video_timestamp_ms=source_id/fps*1000, fps=fps)
    for _ in range(3):
        detector.detect(prepare_for_m2(packet(warm_frame, 0, 30., 'warmup'), 640, 480))
    summaries, all_times, all_pipeline, review = [], [], [], []
    with (output/'detections.jsonl').open('w') as log:
        for source in sources:
            cap = cv2.VideoCapture(str(source))
            try:
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                fps = cap.get(cv2.CAP_PROP_FPS)
                if not cap.isOpened() or total < 3 or fps <= 0:
                    raise RuntimeError(f'Métadonnées invalides : {source}')
                ids = np.unique(np.linspace(0, total-1, min(args.samples, total)).astype(int))
                show = {len(ids)//4, len(ids)//2, 3*len(ids)//4}
                times, pipeline, counts, panels = [], [], [], []
                for index, frame_id in enumerate(ids):
                    cap.set(cv2.CAP_PROP_POS_FRAMES, int(frame_id))
                    ok, frame = cap.read()
                    if not ok:
                        raise RuntimeError(f'Image illisible : {source}, {frame_id}')
                    start = perf_counter()
                    prepared = prepare_for_m2(packet(frame, int(frame_id), fps, source.stem), 640, 480)
                    result = detector.detect(prepared)
                    pipeline.append((perf_counter()-start)*1000)
                    times.append(result['detection_ms'])
                    counts.append(len(result['detections']))
                    result['source'] = str(source)
                    log.write(json.dumps(result, allow_nan=False)+'\n')
                    if index in show:
                        # Conserver aussi l'image native pour une annotation manuelle ultérieure.
                        stem = f'{source.stem}_frame-{frame_id:06d}'
                        if not cv2.imwrite(str(output/f'{stem}_original.jpg'), frame):
                            raise RuntimeError('Échec écriture image')
                        annotated = frame.copy()
                        for number, d in enumerate(result['detections'], 1):
                            x1,y1,x2,y2 = map(round, d['bbox'])
                            cv2.rectangle(annotated, (x1,y1), (x2,y2), (0,255,0), 2)
                            cv2.putText(annotated, f'{number}:{d["class_name"]} {d["confidence"]:.2f}',
                                        (x1,max(15,y1-4)), cv2.FONT_HERSHEY_SIMPLEX,.5,(0,255,0),1)
                        cv2.imwrite(str(output/f'{stem}_detections.jpg'), annotated)
                        pair=[]
                        for image, label in [(frame,'ORIGINAL'), (annotated,'DETECTIONS')]:
                            tile,_ = letterbox_frame(image,640,360)
                            tile=cv2.copyMakeBorder(tile,32,0,0,0,cv2.BORDER_CONSTANT,value=(20,20,20))
                            cv2.putText(tile,f'{label} | {source.stem} | {frame_id/fps:.1f}s',
                                        (8,22),cv2.FONT_HERSHEY_SIMPLEX,.5,(255,255,255),1)
                            pair.append(tile)
                        panels.append(np.hstack(pair))
                        review.append(dict(image=stem, source=str(source), frame_id=int(frame_id),
                                           seconds=round(frame_id/fps,3), predicted=len(result['detections']),
                                           true_positives='', false_positives='', false_negatives='', notes=''))
                cv2.imwrite(str(output/f'{source.stem}_review.jpg'),np.vstack(panels))
                row=dict(video=source.name, samples=len(ids), detections=sum(counts),
                         mean_detector_ms=round(float(np.mean(times)),2),
                         p95_detector_ms=round(float(np.percentile(times,95)),2),
                         mean_m1_m2_ms=round(float(np.mean(pipeline)),2),
                         detector_fps=round(1000/float(np.mean(times)),2))
                summaries.append(row)
                all_times.extend(times);all_pipeline.extend(pipeline)
                print(json.dumps(row),flush=True)
            finally:
                cap.release()
    report=dict(model='yolo26n.pt', model_sha256=hashlib.sha256(Path('yolo26n.pt').read_bytes()).hexdigest(),
                device='cpu', confidence=.25, m1_size=[640,480], warmup_calls=3,
                platform=platform.platform(),machine=platform.machine(),python=platform.python_version(),
                versions={name:version(name) for name in ['ultralytics','torch','numpy','opencv-python']},
                videos=summaries, images=len(all_times),
                mean_detector_ms=float(np.mean(all_times)), p95_detector_ms=float(np.percentile(all_times,95)),
                mean_m1_m2_ms=float(np.mean(all_pipeline)), detector_fps=1000/float(np.mean(all_times)),
                limitations='Échantillonnage réparti dans les clips, pas un flux continu. Temps hors lecture/seek, affichage, disque et chargement modèle. Précision non mesurée : annotations de référence manquantes.')
    (output/'metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    with (output/'review.csv').open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(review[0]));writer.writeheader();writer.writerows(review)
    print('Rapport :', output/'metrics.json')


if __name__ == '__main__':
    main()
