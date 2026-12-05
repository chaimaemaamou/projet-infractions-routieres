"""Scène fixe : ligne configurée et état du feu par couleur, sans règle d'infraction."""
import copy
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

COLORS = ('red', 'yellow', 'green')
DEFAULTS = dict(min_saturation=90, min_value=100, min_fraction=.08,
                min_pixels=3, confirmation_frames=3, max_gap_ms=500)


def validate_scene(config):
    c = copy.deepcopy(config)
    if c.get('schema_version') not in ('scene-1.0', 'scene-1.1'):
        raise ValueError('Version de scène attendue : scene-1.0 ou scene-1.1')
    for key in ('scene_id', 'camera_id', 'source_sha256'):
        if not isinstance(c.get(key), str) or not c[key]:
            raise ValueError('Champ de scène invalide : '+key)
    if len(c['source_sha256']) != 64 or any(x not in '0123456789abcdef' for x in c['source_sha256']):
        raise ValueError('Empreinte source SHA256 invalide')
    w,h = c.get('image_size', (None,None))
    if any(type(v) is not int or v <= 0 for v in (w,h)):
        raise ValueError('image_size doit contenir largeur et hauteur positives')
    if type(c.get('association_reviewed')) is not bool:
        raise ValueError('association_reviewed doit être un booléen')
    lanes = c.get('lanes', [])
    if not lanes:
        raise ValueError('Configurer au moins une voie')
    ids=set()
    for lane in lanes:
        has_line = lane.get('stop_line') is not None
        if not has_line and c['schema_version'] == 'scene-1.0':
            raise ValueError('Une ligne est obligatoire pour scene-1.0')
        if not has_line and lane.get('stop_line_id') is not None:
            raise ValueError('Identifiant de ligne sans ligne')
        for key in (('lane_id','signal_id','stop_line_id') if has_line else ('lane_id','signal_id')):
            value=lane.get(key)
            if not isinstance(value,str) or not value or (key,value) in ids:
                raise ValueError('Identifiant manquant ou dupliqué : '+key)
            ids.add((key,value))
        if has_line:
            pts=lane.get('stop_line',[])
            if len(pts)!=2 or any(len(p)!=2 for p in pts):
                raise ValueError('La ligne doit avoir deux points')
            if any(not isinstance(v,(float,int)) or not math.isfinite(v) for p in pts for v in p):
                raise ValueError('Coordonnées non finies')
            if any(not (0<=x<w and 0<=y<h) for x,y in pts) or pts[0]==pts[1]:
                raise ValueError('Ligne invalide ou hors image')
        rois=lane.get('lamp_rois',{})
        if set(rois)!=set(COLORS):
            raise ValueError('Configurer les trois lampes red/yellow/green')
        for b in rois.values():
            if len(b)!=4 or any(type(v) is not int for v in b):
                raise ValueError('ROI attendue : quatre pixels entiers')
            x1,y1,x2,y2=b
            if not (0<=x1<x2<=w and 0<=y1<y2<=h) or (x2-x1)*(y2-y1)<9:
                raise ValueError('ROI trop petite ou hors image')
        boxes=list(rois.values())
        for i,a in enumerate(boxes):
            for b in boxes[i+1:]:
                if min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1]):
                    raise ValueError('Les ROI des lampes ne doivent pas se chevaucher')
    settings=DEFAULTS | c.get('color_settings',{})
    for key in ('min_saturation','min_value'):
        if type(settings[key]) is not int or not 0<=settings[key]<=255:
            raise ValueError('Seuil HSV invalide')
    for key in ('min_pixels','confirmation_frames'):
        if type(settings[key]) is not int or settings[key]<1:
            raise ValueError('Seuil entier positif attendu')
    if not 0<settings['min_fraction']<=1 or not 0<settings['max_gap_ms']<float('inf'):
        raise ValueError('Seuil de fraction ou de temps invalide')
    c['color_settings']=settings
    return c


def classify_lamps(frame, rois, settings):
    """Scores = proportions de pixels colorés ; ce ne sont pas des probabilités."""
    fractions={}; active=[]
    for color, b in rois.items():
        x1,y1,x2,y2=b
        hsv=cv2.cvtColor(frame[y1:y2,x1:x2],cv2.COLOR_BGR2HSV)
        hue,sat,value=cv2.split(hsv)
        band=((hue<=10)|(hue>=165)) if color=='red' else (
            (hue>=15)&(hue<=39) if color=='yellow' else (hue>=40)&(hue<=95))
        mask=(band&(sat>=settings['min_saturation'])&(value>=settings['min_value'])).astype('uint8')
        fractions[color]=float(mask.mean())
        _,_,stats,_=cv2.connectedComponentsWithStats(mask,8)
        largest=int(stats[1:,cv2.CC_STAT_AREA].max()) if len(stats)>1 else 0
        if fractions[color]>=settings['min_fraction'] and largest>=settings['min_pixels']:
            active.append(color)
    raw=active[0] if len(active)==1 else 'unknown'
    reason='single_color' if len(active)==1 else ('ambiguous_colors' if active else 'insufficient_color')
    return raw, fractions, reason


class SceneAnalyzer:
    def __init__(self, config):
        self.config=validate_scene(config)
        self.history={}
        self.last_time=None
        self.last_frame=None

    @classmethod
    def from_file(cls,path):
        return cls(json.loads(Path(path).read_text()))

    def verify_source(self,path):
        digest=hashlib.sha256()
        with Path(path).open('rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''):
                digest.update(block)
        if digest.hexdigest()!=self.config['source_sha256']:
            raise ValueError('Cette scène est configurée pour une autre vidéo. Reconfigurer la caméra/vidéo.')

    def reset(self):
        self.history.clear();self.last_time=None;self.last_frame=None

    def analyze(self,data):
        start=perf_counter();frame=data['frame'];c=self.config
        if not isinstance(frame,np.ndarray) or frame.dtype!=np.uint8 or frame.ndim!=3 or frame.shape[2]!=3:
            raise ValueError('Image source BGR uint8 attendue')
        if [frame.shape[1],frame.shape[0]]!=c['image_size']:
            raise ValueError('Dimensions différentes de la scène ; ne pas redimensionner avant analyse')
        if data['camera_id']!=c['camera_id']:
            raise ValueError('camera_id ne correspond pas à la scène')
        time_ms=float(data['video_timestamp_ms']);frame_id=int(data['source_frame_id'])
        if not math.isfinite(time_ms) or time_ms<0:
            raise ValueError('Temps vidéo invalide')
        if self.last_time is not None and (time_ms<=self.last_time or frame_id<=self.last_frame
                or time_ms-self.last_time>c['color_settings']['max_gap_ms']):
            self.reset()
        self.last_time=time_ms;self.last_frame=frame_id
        signals=[];lines=[]
        for lane in c['lanes']:
            raw,scores,reason=classify_lamps(frame,lane['lamp_rois'],c['color_settings'])
            key=lane['signal_id'];prev=self.history.get(key)
            if raw=='unknown':
                self.history.pop(key,None);state='unknown';since=None
            else:
                if prev is None or prev['raw']!=raw:
                    prev=dict(raw=raw,count=0,since=time_ms)
                prev['count']+=1;self.history[key]=prev
                state=raw if prev['count']>=c['color_settings']['confirmation_frames'] else 'unknown'
                since=prev['since'] if state!='unknown' else None
                if state=='unknown':reason='awaiting_confirmation'
            signals.append(dict(signal_id=key,lane_id=lane['lane_id'],state=state,
                                raw_state=raw,color_fractions=scores,reason=reason,
                                observed_video_timestamp_ms=time_ms,
                                state_since_video_timestamp_ms=since,
                                lamp_rois=copy.deepcopy(lane['lamp_rois']),
                                method='hsv_in_manually_configured_lamps',
                                usable_for_rules=bool(c['association_reviewed'] and state!='unknown')))
            if lane.get('stop_line') is not None:
                lines.append(dict(stop_line_id=lane['stop_line_id'],lane_id=lane['lane_id'],
                                  signal_id=key,points=copy.deepcopy(lane['stop_line']),
                                  method='manual_configuration',association_reviewed=c['association_reviewed']))
        return dict(scene_id=c['scene_id'],coordinate_space='source_image',
                    association_reviewed=c['association_reviewed'],traffic_lights=signals,
                    stop_lines=lines,scene_analysis_ms=(perf_counter()-start)*1000)


def draw_scene(image,result):
    """Dessine sur une copie fournie par l'appelant, dans le repère source."""
    colors={'red':(0,0,255),'yellow':(0,230,255),'green':(0,220,0),'unknown':(160,160,160)}
    for signal in result['traffic_lights']:
        for box in signal['lamp_rois'].values():
            x1,y1,x2,y2=box;cv2.rectangle(image,(x1,y1),(x2,y2),colors[signal['state']],1)
        x,y,*_=signal['lamp_rois']['red']
        cv2.putText(image,signal['signal_id']+': '+signal['state'],(max(0,x-80),max(20,y-10)),cv2.FONT_HERSHEY_SIMPLEX,.5,colors[signal['state']],2)
    for line in result['stop_lines']:
        a,b=[tuple(map(round,p)) for p in line['points']]
        cv2.line(image,a,b,(0,165,255),3)
        label=line['stop_line_id']+(' [configured]' if line['association_reviewed'] else ' [TO REVIEW]')
        cv2.putText(image,label,(a[0],max(20,a[1]-10)),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,165,255),2)
