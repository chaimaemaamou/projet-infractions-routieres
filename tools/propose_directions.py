"""Estime les directions dominantes à examiner dans les voies M2 existantes."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

import cv2
import numpy as np

from src.m2_adapter import build_config, verify_video


def collect(trace, config):
    segments = defaultdict(list)
    active = {}
    ambiguous = 0
    matched = 0
    polygons = {lane["lane_id"]: np.asarray(lane["polygon"], np.float32)
                for lane in config["m2_lanes"]["lanes"]}
    for line in trace:
        row = json.loads(line)
        if (row["scene_id"], row["camera_id"], row.get("source_sha256")) != (
            config["scene_id"], config["camera_id"], config["source_sha256"]
        ):
            raise ValueError("La trace ne correspond pas à la calibration et à l'empreinte M2")
        if row["epoch"] != 0:
            break
        current = {}
        for vehicle in row["vehicles"]:
            track_id = vehicle["track_id"]
            point = tuple(map(float, vehicle["position"]))
            ids = [lane_id for lane_id, contour in polygons.items()
                   if cv2.pointPolygonTest(contour, point, False) >= 0]
            if len(ids) != 1:
                ambiguous += len(ids) > 1
                continue
            matched += 1
            lane_id = ids[0]
            previous = active.get(track_id)
            if previous and previous[0] == lane_id and previous[1] + 1 == row["frame_id"]:
                points = previous[2]
            else:
                points = []
                segments[lane_id, track_id].append(points)
            points.append(point)
            current[track_id] = lane_id, row["frame_id"], points
        active = current
    return segments, ambiguous, matched


def best_segment(segments, minimum):
    best = None
    for points in segments:
        if len(points) < 6:
            continue
        points = np.asarray(points)
        start, end = np.median(points[:3], axis=0), np.median(points[-3:], axis=0)
        length = float(np.linalg.norm(end - start))
        travel = float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())
        if length >= minimum and length >= .65 * travel and (best is None or length > best[0]):
            best = length, (end - start) / length, (start + end) / 2
    return best


def propose(config, segments, minimum_tracks):
    width, height = config["m2_lanes"]["image_size"]
    minimum = .035 * np.hypot(width, height)
    results = []
    for lane in config["m2_lanes"]["lanes"]:
        lane_id = lane["lane_id"]
        samples = [s for (key, _), runs in segments.items()
                   if key == lane_id and (s := best_segment(runs, minimum)) is not None]
        report = dict(lane_id=lane_id, independent_track_ids=len(samples), status="insufficient_support",
                      direction_reviewed=lane["direction_reviewed"])
        results.append(report)
        if len(samples) < minimum_tracks:
            continue
        vectors = np.asarray([s[1] for s in samples])
        anchor = vectors[np.argmax((vectors @ vectors.T > .8).sum(axis=1))]
        supporters = vectors @ anchor > .8
        fraction = float(supporters.mean())
        report["direction_agreement"] = fraction
        if fraction < .8 or int(supporters.sum()) < minimum_tracks:
            report["status"] = "mixed_directions"
            continue
        direction = vectors[supporters].mean(axis=0)
        direction /= np.linalg.norm(direction)
        anchors = np.asarray([s[2] for s in samples])[supporters]
        report.update(status="review_required", suggested_direction=direction.tolist(),
                      anchor_xy=np.median(anchors, axis=0).tolist(),
                      agreement_with_m2=float(np.dot(lane["direction"], direction)))
    return results


def preview_image(config, source, proposals, path):
    verify_video(source, config["source_sha256"])
    cap = cv2.VideoCapture(str(source))
    try:
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError("Impossible de décoder la première image")
    finally:
        cap.release()
    for lane, proposal in zip(config["m2_lanes"]["lanes"], proposals):
        polygon = np.rint(lane["polygon"]).astype(np.int32)
        cv2.polylines(frame, [polygon], True, (70, 210, 250), 1, cv2.LINE_AA)
        if "suggested_direction" in proposal:
            anchor = np.asarray(proposal["anchor_xy"])
            direction = np.asarray(proposal["suggested_direction"])
            a, b = (tuple(np.rint(p).astype(int)) for p in (anchor - 14 * direction, anchor + 20 * direction))
            cv2.arrowedLine(frame, a, b, (210, 215, 50), 2, cv2.LINE_AA)
    cv2.putText(frame, "Directions proposees / a verifier", (7, 18),
                cv2.FONT_HERSHEY_SIMPLEX, .46, (100, 234, 255), 1, cv2.LINE_AA)
    path.parent.mkdir(parents=True, exist_ok=True)
    success, data = cv2.imencode(".png", frame)
    if not success:
        raise RuntimeError("Écriture PNG impossible")
    data.tofile(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--m2-video", required=True)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--min-tracks", type=int, default=4)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    if args.min_tracks < 3 or bool(args.source) != bool(args.preview):
        parser.error("Trois pistes au minimum. --source et --preview s'utilisent ensemble.")
    inputs = {path.resolve() for path in (args.trace, args.source) if path}
    outputs = [path.resolve() for path in (args.output, args.preview) if path]
    if len(set(outputs)) != len(outputs) or set(outputs) & inputs:
        parser.error("Choisir des fichiers de sortie distincts")
    try:
        config = build_config(args.m2_video)
        if not config["m2_lanes"]:
            raise ValueError("Aucun polygone M2 disponible pour cette vidéo")
        with args.trace.open(encoding="utf-8") as trace:
            segments, ambiguous, matched = collect(trace, config)
        results = propose(config, segments, args.min_tracks)
        payload = dict(schema_version="m3-direction-proposals-1.0", scene_id=args.m2_video,
                       source_sha256=config["source_sha256"], observations_in_a_lane=matched,
                       ambiguous_observations=ambiguous, proposals=results)
        if args.preview:
            preview_image(config, args.source, results, args.preview)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        parser.exit(1, f"Calibration : {error}\n")


if __name__ == "__main__":
    main()
