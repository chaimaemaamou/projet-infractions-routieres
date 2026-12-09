"""Voies configurées pour une caméra fixe ; aucune décision de contresens."""
import copy
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np


def source_digest(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _intersects(a, b, c, d):
    def on(a, b, p):
        return abs(_cross(a, b, p)) < 1e-8 and all(min(a[i], b[i]) <= p[i] <= max(a[i], b[i]) for i in (0, 1))
    x, y, z, t = _cross(a,b,c), _cross(a,b,d), _cross(c,d,a), _cross(c,d,b)
    return (x*y < 0 and z*t < 0) or on(a,b,c) or on(a,b,d) or on(c,d,a) or on(c,d,b)


def validate_simple_polygon(polygon):
    if len(set(map(tuple, polygon))) != len(polygon):
        raise ValueError("Sommets dupliqués")
    n = len(polygon)
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _intersects(polygon[i], polygon[(i + 1) % n], polygon[j], polygon[(j + 1) % n]):
                raise ValueError("Le polygone se croise lui-même")
    contour = np.asarray(polygon, dtype=np.float32)
    if cv2.contourArea(contour) < 1:
        raise ValueError("Voie sans surface")
    return contour


def validate_lanes(config):
    c = copy.deepcopy(config)
    if c.get('schema_version') != 'lanes-1.0':
        raise ValueError('Version attendue : lanes-1.0')
    for key in ('camera_id', 'view_id'):
        if not isinstance(c.get(key), str) or not c[key].strip():
            raise ValueError('Identifiant invalide : ' + key)
    size = c.get('image_size')
    if not isinstance(size, list) or len(size) != 2 or any(type(v) is not int or v <= 0 for v in size):
        raise ValueError('image_size : largeur et hauteur positives attendues')
    w, h = size
    sha = c.get('reference_source_sha256', '')
    if not isinstance(sha, str) or len(sha) != 64 or any(x not in '0123456789abcdef' for x in sha):
        raise ValueError('Empreinte de la vidéo de référence invalide')
    if not isinstance(c.get('lanes'), list) or not c['lanes']:
        raise ValueError('Configurer au moins une voie')
    def points(value, minimum, exact=False):
        if not isinstance(value, list) or len(value) < minimum or (exact and len(value) != minimum):
            raise ValueError('Nombre de points invalide')
        for p in value:
            if not isinstance(p, list) or len(p) != 2 or any(type(v) not in (int, float) or not math.isfinite(v) for v in p):
                raise ValueError('Points finis [x,y] attendus')
            if not (0 <= p[0] < w and 0 <= p[1] < h):
                raise ValueError('Point hors image')
    identifiers = set()
    for lane in c['lanes']:
        key = lane.get('lane_id')
        if not isinstance(key, str) or not key.strip() or key in identifiers:
            raise ValueError('lane_id manquant ou dupliqué')
        identifiers.add(key)
        if type(lane.get('direction_reviewed')) is not bool:
            raise ValueError('direction_reviewed doit être un booléen')
        if lane.get('traffic_flow', 'unspecified') not in ('outbound', 'inbound', 'unspecified'):
            raise ValueError('traffic_flow attendu : outbound, inbound ou unspecified')
        polygon, direction = lane.get('polygon'), lane.get('allowed_direction')
        points(polygon, 3); points(direction, 2, exact=True)
        contour = validate_simple_polygon(polygon)
        if math.dist(*direction) < 1:
            raise ValueError('La flèche doit avoir deux points distincts')
        if any(cv2.pointPolygonTest(contour, tuple(map(float, p)), False) < 0 for p in direction):
            raise ValueError('Placer les deux points de la flèche dans la voie')
    return c


class LaneMap:
    def __init__(self, config):
        self.config = validate_lanes(config)
        self.source_verified = False

    @classmethod
    def from_file(cls, path):
        return cls(json.loads(Path(path).read_text()))

    def verify_source(self, path, confirm_same_view=False):
        self.source_verified = False
        if source_digest(path) != self.config['reference_source_sha256'] and not confirm_same_view:
            raise ValueError('Nouvelle vidéo : vérifier la caméra, le cadrage et le sens des voies, puis utiliser --confirm-same-view. Sinon reconfigurer les voies.')
        self.source_verified = True

    def analyze(self, data, detections):
        c = self.config
        if data['camera_id'] != c['camera_id'] or list(data['frame'].shape[1::-1]) != c['image_size']:
            raise ValueError('Caméra ou dimensions différentes de la configuration des voies')
        lanes = copy.deepcopy(c['lanes'])
        assignments = []
        for index, detection in enumerate(detections):
            x1, y1, x2, y2 = detection['bbox']
            point = ((x1+x2)/2, y2)
            candidates, boundary = [], False
            for lane in lanes:
                relation = cv2.pointPolygonTest(np.array(lane['polygon'], np.float32), point, False)
                if relation >= 0:
                    candidates.append(lane['lane_id'])
                    boundary |= relation == 0
            status = 'outside' if not candidates else ('ambiguous' if boundary or len(candidates)>1 else 'assigned')
            selected = next((lane for lane in lanes if status=='assigned' and lane['lane_id']==candidates[0]), None)
            assignments.append(dict(detection_index=index, anchor=list(point), lane_id=selected['lane_id'] if selected else None,
                candidate_lane_ids=candidates, status=status,
                usable_for_rules=bool(selected and selected['direction_reviewed'] and self.source_verified)))
        for lane in lanes:
            lane['usable_for_rules'] = bool(lane['direction_reviewed'] and self.source_verified)
            lane['method'] = 'manual_configuration'
        return dict(view_id=c['view_id'], lanes=lanes, lane_assignments=assignments,
                    lane_coordinate_space='source_image', lane_anchor_method='bbox_bottom_center',
                    lane_source_verified=self.source_verified)


def lane_color(lane):
    # Couleur = sens affiché, pas validation ni infraction.
    return {'outbound': (255, 160, 30), 'inbound': (220, 80, 190)}.get(
        lane.get('traffic_flow'), (0, 165, 255))


def draw_lanes(image, result, *, compact=False):
    overlay = image.copy()
    for lane in result['lanes']:
        color = lane_color(lane)
        polygon = np.rint(lane['polygon']).astype(np.int32)
        cv2.fillPoly(overlay, [polygon], color)
    cv2.addWeighted(overlay, .15, image, .85, 0, image)
    for lane in result['lanes']:
        color = lane_color(lane)
        polygon = np.rint(lane['polygon']).astype(np.int32)
        cv2.polylines(image, [polygon], True, color, 2)
        path = lane.get("direction_path") or lane["allowed_direction"]
        points = np.rint(path).astype(np.int32)
        if len(points) > 2:
            cv2.polylines(image, [points], False, color, 2, cv2.LINE_AA)
        a, b = map(tuple, points[-2:])
        cv2.arrowedLine(image, a, b, color, 3, tipLength=.25)
        small = image.shape[1] < 600
        suffix = ' ?' if small else ' [TO REVIEW]'
        label = lane['lane_id'] + ('' if lane['usable_for_rules'] or compact else suffix)
        origin = tuple(points[0])
        cv2.putText(image, label, (origin[0], max(12, origin[1]-6)), cv2.FONT_HERSHEY_SIMPLEX,
                    .30 if small else .45, color, 1 if small or compact else 2, cv2.LINE_AA)
