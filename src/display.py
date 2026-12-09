"""Annotations dans le repère source et bandeau de démonstration."""

import cv2
import numpy as np

from detection.lanes import draw_lanes
from detection.scene import draw_scene

COLORS = dict(red=(68, 94, 255), yellow=(70, 218, 255), green=(114, 226, 87),
              unknown=(186, 190, 200))
TEXT = (245, 246, 251)
PANEL = (28, 26, 23)
FONT = cv2.FONT_HERSHEY_SIMPLEX
EVENT_LABEL = dict(red_light="FEU ROUGE", wrong_way="CONTRESENS")


def label(frame, text, x, y, *, color=TEXT, scale=.48):
    height, width = frame.shape[:2]
    # À basse résolution, réduire toute l'étiquette pour préserver son contenu.
    (tw, th), baseline = cv2.getTextSize(text, FONT, scale, 1)
    if tw > width - 10:
        scale *= (width - 10) / tw
        (tw, th), baseline = cv2.getTextSize(text, FONT, scale, 1)
    x = max(0, min(int(x), width - tw - 8))
    y = max(th + 4, min(int(y), height - baseline - 3))
    cv2.rectangle(frame, (x, y - th - 4), (x + tw + 8, y + baseline + 2), PANEL, -1)
    cv2.putText(frame, text, (x + 4, y), FONT, scale, color, 1, cv2.LINE_AA)
    return x, y - th - 4, x + tw + 8, y + baseline + 2


def draw_vehicle(frame, vehicle, violations, occupied):
    x1, y1, x2, y2 = vehicle["bbox"]
    track_id = vehicle["track_id"]
    events = violations.get(track_id, ())
    color = COLORS["red"] if events else (235, 177, 77)
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2, cv2.LINE_AA)
    cv2.circle(frame, tuple(vehicle["position"]), 2, color, -1)
    text = f"#{track_id} {vehicle['confidence']:.2f}"
    if events:
        text += " | " + " + ".join(EVENT_LABEL[k] for k in sorted(events))
    (tw, th), _ = cv2.getTextSize(text, FONT, .44, 1)
    y = max(y1 - 5, 90)
    for displacement in (0, -19, 19, -38, 38, 57):
        candidate = max(90, min(frame.shape[0] - 6, y + displacement))
        if all(x1 + tw < left or x1 > right or candidate < top or candidate - th > bottom
               for left, top, right, bottom in occupied):
            y = candidate
            break
    occupied.append(label(frame, text, x1, y, color=color, scale=.44))


def annotate(frame, vehicles, rules, violations, counts, scene_id, epoch, fps):
    if rules.m2_lanes:
        draw_lanes(frame, rules.m2_lanes, compact=True)
    if rules.m2_lights and rules.m2_lights.result:
        draw_scene(frame, rules.m2_lights.result, labels=False)
    if rules.wrong_way and hasattr(rules.wrong_way, "draw") and not rules.m2_lanes:
        rules.wrong_way.draw(frame)
    if rules.wrong_way and getattr(rules.wrong_way, "roi_polygon", None) is not None:
        cv2.polylines(frame, [rules.wrong_way.roi_polygon.astype(np.int32)], True, (94, 185, 255), 2)
    elif rules.wrong_way and getattr(rules.wrong_way, "roi", None):
        x1, y1, x2, y2 = rules.wrong_way.roi
        cv2.rectangle(frame, (x1, y1), (x2, y2), (94, 185, 255), 2)
    if rules.red_light and not rules.m2_lights:
        if hasattr(rules.red_light, "draw"):
            rules.red_light.draw(frame, rules.light_states)
        else:
            start, end = (tuple(p.astype(int)) for p in (rules.red_light.start, rules.red_light.end))
            cv2.line(frame, start, end, COLORS["yellow"], 3, cv2.LINE_AA)
    if rules.legacy_lights:
        for signal, (x1, y1, x2, y2) in rules.legacy_lights.rois.items():
            cv2.rectangle(frame, (x1, y1), (x2, y2), COLORS[rules.light_states[signal]], 2)

    occupied = []
    for v in sorted(vehicles, key=lambda v: (v["track_id"] not in violations, -v["confidence"])):
        draw_vehicle(frame, v, violations, occupied)
    label(frame, f"{scene_id}  /  Plan {epoch + 1}  /  {fps:.1f} i/s", 8, 18, scale=.52)
    label(frame, f"Contresens {counts['wrong_way']}   Feu rouge {counts['red_light']}", 8, 42, scale=.48)
    if not (rules.red_light or rules.wrong_way):
        label(frame, "OBSERVATION", 8, 64, color=COLORS["yellow"], scale=.44)
    for index, (name, state) in enumerate(rules.light_states.items()):
        label(frame, f"{name} {state.upper()}", frame.shape[1] - 145, 19 + index * 21, color=COLORS[state])
    return frame
