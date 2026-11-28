"""Estimation conservatrice de corridors rectilignes depuis des pistes M3."""
import cv2
import numpy as np

class TrajectoryCollector:
    def __init__(self):
        self.tracks = {}
    def update(self, vehicles):
        for v in vehicles:
            p = tuple(v['position'])
            points = self.tracks.setdefault(v['track_id'], [])
            if not points or points[-1] != p:
                points.append(p)


def estimate_lanes(tracks, width, height, min_tracks=4):
    if min_tracks < 3:
        raise ValueError('Au moins trois pistes par corridor')
    diag = np.hypot(width, height)
    samples = []
    for points in tracks.values():
        p = np.asarray(points, dtype=float)
        if len(p) < 5 or not np.isfinite(p).all():
            continue
        d = p[-1]-p[0]
        length = np.linalg.norm(d)
        travel = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
        if length < .05*diag or length < .8*travel:
            continue
        samples.append((p, d/length))
    if len(samples) < min_tracks:
        raise ValueError('Calibration insuffisante : trop peu de trajectoires fiables')
    # Axe commun sans tenir compte du signe, pour séparer les chaussées spatialement.
    dirs = np.array([d for _,d in samples])
    _, vectors = np.linalg.eigh(dirs.T @ dirs)
    axis = vectors[:, -1]
    if np.mean(np.abs(dirs @ axis) > .8) < .8:
        raise ValueError('Scene complexe : directions non paralleles')
    normal = np.array([-axis[1], axis[0]])
    samples = [(p,d,float(np.median(p @ normal))) for p,d in samples if abs(d @ axis) > .8]
    samples.sort(key=lambda s:s[2])
    groups = []
    for s in samples:
        if not groups or s[2]-groups[-1][-1][2] > .045*diag:
            groups.append([])
        groups[-1].append(s)
    lanes = []
    for group in groups:
        if len(group) < min_tracks:
            continue
        signs = np.array([d @ axis > 0 for _,d,_ in group])
        majority = signs.mean() >= .5
        support = max(signs.mean(), 1-signs.mean())
        if support < .8:
            continue
        good = [s for s, sign in zip(group, signs) if sign == majority]
        if len(good) < min_tracks:
            continue
        pts = np.concatenate([p for p,_,_ in good])
        # Corridor observé, pas une frontière réglementaire de voie.
        a,b = np.percentile(pts @ axis,[2,98]); c,d = np.percentile(pts @ normal,[5,95])
        pad = .012*diag
        corners = np.array([a*axis+(c-pad)*normal,b*axis+(c-pad)*normal,b*axis+(d+pad)*normal,a*axis+(d+pad)*normal])
        corners = np.rint(np.clip(corners,[0,0],[width-1,height-1])).astype(np.int32)
        hull = cv2.convexHull(corners).reshape(-1,2)
        if len(hull)<3 or cv2.contourArea(hull)<1:
            continue
        direction = np.mean([s[1] for s in good],axis=0); direction /= np.linalg.norm(direction)
        lanes.append({'id':f'auto_{len(lanes)+1}','polygon':hull.tolist(),'direction':direction.tolist()})
    if not lanes:
        raise ValueError('Calibration insuffisante : aucun corridor avec sens dominant fiable')
    for i,l in enumerate(lanes):
        for r in lanes[i+1:]:
            area,_ = cv2.intersectConvexConvex(np.array(l['polygon'],np.float32),np.array(r['polygon'],np.float32))
            if area > 1:
                raise ValueError('Corridors superposes : calibration manuelle necessaire')
    return lanes
