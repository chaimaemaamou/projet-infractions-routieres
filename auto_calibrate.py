import argparse
import json
from pathlib import Path
from src.auto_calibration.estimator import TrajectoryCollector, estimate_lanes
from src.scene_config import load_scene_config


def build_config(scene_id, width, height, lanes, confidence=.15, image_size=960, fps=15):
    return {'scene_id':scene_id,'camera_id':'camera_01','resolution':{'width':width,'height':height},'detection':{'confidence':confidence,'image_size':image_size,'max_fps':fps,'tracking_profile':'sensitive'},'wrong_way':{'enabled':True,'min_displacement':None,'min_points':3,'confirmation_frames':1,'direction_threshold':-.60,'lanes':lanes},'red_light':{'enabled':False}}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source',required=True); p.add_argument('--output',required=True)
    p.add_argument('--seconds',type=float,default=60); p.add_argument('--min-tracks',type=int,default=4)
    a=p.parse_args()
    if a.seconds <= 0 or a.min_tracks < 3: p.error('Parametres invalides')
    output=Path(a.output)
    if output.exists(): p.error('Le fichier existe deja : choisir un nouveau nom')
    from main import prepare_for_m2
    from src.video_reader import VideoReader
    from detection.detector import VehicleDetector
    from src.tracking import VehicleTracker
    detector=VehicleDetector('yolo26n.pt',confidence=.15,device='cpu',image_size=960)
    tracker=VehicleTracker(track_high_thresh=.15,track_low_thresh=.10,new_track_thresh=.15,match_thresh=.85,fuse_score=False)
    collector=TrajectoryCollector(); shape=None; count=0
    with VideoReader(a.source,max_fps=15) as reader:
        while True:
            data=reader.read()
            if data is None or data['video_timestamp_ms'] >= a.seconds*1000: break
            frame=data['frame']; current=frame.shape[:2]
            if shape is not None and current != shape: raise ValueError('Resolution variable')
            shape=current
            _, vehicles=tracker.process_frame(frame,detector.detect(prepare_for_m2(data,640,480)))
            collector.update(vehicles); count+=1
            if count%100==0: print(f'{count} images, {len(collector.tracks)} pistes',flush=True)
    if shape is None: p.error('Aucune image')
    h,w=shape
    try: lanes=estimate_lanes(collector.tracks,w,h,a.min_tracks)
    except ValueError as e: p.error(str(e))
    config=build_config(Path(a.source).stem+'_auto',w,h,lanes)
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as f: json.dump(config,f,indent=2)
    try: load_scene_config(output)
    except Exception:
        output.unlink(); raise
    print(f'Configuration candidate : {output} ({len(lanes)} corridors). Verification visuelle obligatoire.')

if __name__=='__main__': main()
