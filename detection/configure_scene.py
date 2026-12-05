"""Configurer localement une ligne et les trois lampes d'un feu pour une vidéo fixe."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
from detection.scene import validate_scene


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--camera-id',default='camera_01')
    p.add_argument('--scene-id',default='scene_01')
    p.add_argument('--lane-id',default='lane_01')
    p.add_argument('--signal-id',default='signal_01')
    p.add_argument('--line-id',default='stop_01')
    p.add_argument('--frame',type=int,default=0)
    p.add_argument('--association-reviewed',action='store_true',
                   help='Confirmer que le feu choisi contrôle la voie et la ligne sélectionnées')
    args=p.parse_args()
    target=Path(args.output)
    if target.exists():p.error('Le fichier existe ; choisir un nouveau chemin')
    if args.frame<0:p.error('--frame doit être positif ou nul')
    cap=cv2.VideoCapture(args.source)
    try:
        if not cap.isOpened():raise ValueError('Vidéo impossible à ouvrir')
        cap.set(cv2.CAP_PROP_POS_FRAMES,args.frame)
        ok,frame=cap.read()
        if not ok:raise ValueError('Image impossible à lire')
    finally:cap.release()
    h,w=frame.shape[:2];ratio=min(1.,1100/w,650/h)
    display=cv2.resize(frame,(round(w*ratio),round(h*ratio)))
    sx,sy=w/display.shape[1],h/display.shape[0]
    rois={};points=[]
    try:
        # Première sélection : isoler le feu, puis agrandir pour cibler les lampes.
        print('Encadrer le feu complet puis ENTREE. ECHAP annule.')
        x,y,bw,bh=cv2.selectROI('1 - Encadrer le feu complet',display,False,False)
        cv2.destroyAllWindows()
        if bw==0 or bh==0:raise ValueError('Configuration annulée')
        ax,ay=max(0,round(x*sx)),max(0,round(y*sy))
        bx,by=min(w,round((x+bw)*sx)),min(h,round((y+bh)*sy))
        crop=frame[ay:by,ax:bx]
        ratio=min(12.,450/crop.shape[1],550/crop.shape[0])
        enlarged=cv2.resize(crop,(round(crop.shape[1]*ratio),round(crop.shape[0]*ratio)),interpolation=cv2.INTER_NEAREST)
        rx,ry=crop.shape[1]/enlarged.shape[1],crop.shape[0]/enlarged.shape[0]
        for color,label in [('red','rouge'),('yellow','jaune'),('green','verte')]:
            print('Encadrer la lentille '+label+', même éteinte, puis ENTREE.')
            x,y,bw,bh=cv2.selectROI('Lampe '+label,enlarged,False,False)
            cv2.destroyAllWindows()
            if bw==0 or bh==0:raise ValueError('Configuration annulée')
            rois[color]=[ax+round(x*rx),ay+round(y*ry),min(bx,ax+round((x+bw)*rx)),min(by,ay+round((y+bh)*ry))]
        window='2 - Cliquer les 2 extremites de la ligne - ENTREE confirme / R recommence'
        cv2.namedWindow(window)
        def click(event,x,y,flags,param):
            if event==cv2.EVENT_LBUTTONDOWN and len(points)<2:
                points.append([min(w-1,round(x*sx)),min(h-1,round(y*sy))])
        cv2.setMouseCallback(window,click)
        print('Cliquer deux extrémités de la ligne pour la voie choisie. ENTREE confirme, R efface, ECHAP annule.')
        while True:
            image=display.copy()
            for x,y in points:cv2.circle(image,(round(x/sx),round(y/sy)),5,(0,165,255),-1)
            if len(points)==2:
                cv2.line(image,tuple(round(v/s) for v,s in zip(points[0],(sx,sy))),tuple(round(v/s) for v,s in zip(points[1],(sx,sy))),(0,165,255),2)
            cv2.imshow(window,image)
            key=cv2.waitKey(30)&255
            if key in (13,10) and len(points)==2:break
            if key in (ord('r'),ord('R')):points.clear()
            if key==27 or cv2.getWindowProperty(window,cv2.WND_PROP_VISIBLE)<1:raise ValueError('Configuration annulée')
        digest=hashlib.sha256()
        with Path(args.source).open('rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''):digest.update(block)
        config=validate_scene(dict(schema_version='scene-1.0',scene_id=args.scene_id,
            camera_id=args.camera_id,image_size=[w,h],source_file=args.source,
            source_sha256=digest.hexdigest(),association_reviewed=args.association_reviewed,
            lanes=[dict(lane_id=args.lane_id,signal_id=args.signal_id,stop_line_id=args.line_id,
                        stop_line=points,lamp_rois=rois)]))
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('x') as f:json.dump(config,f,ensure_ascii=False,indent=2)
        print('Configuration enregistrée :',target)
        if not args.association_reviewed:print('Association voie/feu/ligne à confirmer avant les règles M3.')
    finally:cv2.destroyAllWindows()


if __name__=='__main__':main()
