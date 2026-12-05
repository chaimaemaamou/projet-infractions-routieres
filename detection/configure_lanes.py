"""Dessiner les voies puis leurs sens autorisés sur une image de référence."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from detection.lanes import LaneMap, draw_lanes, source_digest, validate_lanes


def select_points(frame, title, count=None, background=None):
    h, w = frame.shape[:2]
    scale = min(1., 1100/w, 650/h)
    display = cv2.resize(frame, (round(w*scale), round(h*scale)))
    sx, sy = w/display.shape[1], h/display.shape[0]
    points = []
    cv2.namedWindow(title)
    def click(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and (count is None or len(points)<count):
            points.append([max(0,min(w-1,round(x*sx))), max(0,min(h-1,round(y*sy)))])
        elif event == cv2.EVENT_RBUTTONDOWN and points:
            points.pop()
    cv2.setMouseCallback(title, click)
    print(title + ' : clic gauche ajoute, clic droit annule le dernier, R efface, ENTREE valide, ECHAP annule.')
    try:
        while True:
            canvas = display.copy()
            def converted(pts):
                return np.array([[round(x/sx),round(y/sy)] for x,y in pts], np.int32)
            if background:
                cv2.polylines(canvas, [converted(background)], True, (255,180,0), 2)
            pts = converted(points)
            for p in pts:
                cv2.circle(canvas, tuple(p), 4, (0,230,255), -1)
            if len(points)>1:
                if count==2:
                    cv2.arrowedLine(canvas, tuple(pts[0]), tuple(pts[1]), (0,230,255), 2, tipLength=.25)
                else:
                    cv2.polylines(canvas, [pts], len(points)>=3, (0,230,255), 2)
            cv2.imshow(title, canvas)
            key = cv2.waitKey(30)&255
            if key in (10,13) and (len(points)==count if count else len(points)>=3):
                return points
            if key in (ord('r'),ord('R')): points.clear()
            if key==27 or cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE)<1:
                raise ValueError('Configuration annulée, aucun fichier enregistré')
    finally:
        cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--camera-id', default='camera_01')
    parser.add_argument('--view-id', default='view_01')
    parser.add_argument('--count', type=int, required=True, help='Nombre de voies à configurer')
    parser.add_argument('--frame', type=int, default=0)
    args = parser.parse_args()
    target = Path(args.output)
    preview = target.with_suffix('.preview.jpg')
    if target.exists() or preview.exists(): parser.error('Choisir un nouveau nom de sortie')
    if args.count<1 or args.frame<0: parser.error('Nombre de voies positif et image positive ou nulle requis')
    cap = cv2.VideoCapture(args.source)
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, args.frame)
        ok, frame = cap.read()
        if not ok: parser.error('Impossible de lire cette image de la vidéo')
    finally:
        cap.release()
    config = dict(schema_version='lanes-1.0', camera_id=args.camera_id, view_id=args.view_id,
                  image_size=[frame.shape[1],frame.shape[0]], reference_source=args.source,
                  reference_source_sha256=source_digest(args.source), lanes=[])
    canvas = frame.copy()
    try:
        for index in range(args.count):
            name = 'voie_' + str(index+1)
            while True:
                polygon = select_points(canvas, name+' - contour dans l ordre - ENTREE')
                direction = select_points(canvas, name+' - sens autorise DEPART puis ARRIVEE', 2, polygon)
                lane = dict(lane_id=name, polygon=polygon, allowed_direction=direction, direction_reviewed=False)
                try:
                    validate_lanes(dict(config, lanes=config['lanes']+[lane]))
                    break
                except ValueError as error:
                    print('À recommencer :', error)
            answer = input('Confirmer que cette flèche représente le sens AUTORISÉ de '+name+' (oui/non) : ')
            lane['direction_reviewed'] = answer.strip().lower() == 'oui'
            config['lanes'].append(lane)
            draw_lanes(canvas, {'lanes':[dict(lane, usable_for_rules=lane['direction_reviewed'])]})
        config = validate_lanes(config)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('x', encoding='utf-8') as stream:
            json.dump(config, stream, ensure_ascii=False, indent=2)
        if not cv2.imwrite(str(preview), canvas): raise RuntimeError('Configuration enregistrée, mais échec de sauvegarde de l’aperçu')
        print('Configuration enregistrée :', target)
        print('Aperçu :', preview)
    except (ValueError, EOFError, KeyboardInterrupt) as error:
        parser.exit(1, str(error)+'\n')


if __name__ == '__main__':
    main()
