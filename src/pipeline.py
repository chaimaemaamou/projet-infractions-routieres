"""Assemblage de M1, M2 et M3. Mesures et diagnostics dans le repère source."""

from collections import Counter, defaultdict
from contextlib import ExitStack
import json
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import cv2
import numpy as np
import psutil

from detection.detector import VehicleDetector
from src.adaptive_thresholds import adaptive_displacement
from src.alerts import create_alert, mqtt_payload
from src.display import annotate
from src.infractions.multi_lane import MultiLaneDetector
from src.infractions.multi_red_light import MultiRedLightDetector
from src.infractions.red_light import RedLightDetector
from src.infractions.traffic_light import TrafficLightDetector
from src.infractions.wrong_way import WrongWayDetector
from src.m2_adapter import M2Lights
from src.preprocessing import letterbox_frame
from src.roi_detection import ROIDetector
from src.scene_config import validate_frame_resolution, validate_light_roi, validate_polygon, validate_stop_line
from src.video_reader import VideoReader

WINDOW = "M3 | Suivi et infractions"
SENSITIVE = dict(track_high_thresh=.15, track_low_thresh=.10, new_track_thresh=.15,
                 track_buffer=30, match_thresh=.85, fuse_score=False)


def prepare_for_m2(data, width, height):
    frame, metadata = letterbox_frame(data["frame"], width, height)
    return dict(data, frame=frame, width=width, height=height, preprocessing=metadata)


class Rules:
    def __init__(self, args, config, width, height, enabled=True):
        self.status = config.get("calibration_status", "legacy_unreviewed") if config else "manual_unreviewed"
        self.m2_lanes = self.m2_lights = self.legacy_lights = self.wrong_way = self.red_light = None
        self.light_states = {}
        self.light_details = []
        self.legacy_counts = {}
        self.last_light_time = None
        self.polygons = {}
        if not enabled:
            self.status = "observation"
            return

        displacement = adaptive_displacement(width, height)
        if config:
            lane_config = config.get("m2_lanes")
            context = lane_config["lanes"] if lane_config else ()
            if lane_config:
                paths = {lane["id"]: lane.get("direction_path") for lane in config["wrong_way"]["lanes"]}
                self.m2_lanes = dict(lane_config, lanes=[
                    dict(lane, usable_for_rules=lane["direction_reviewed"], direction_path=paths.get(lane["lane_id"]))
                    for lane in context
                ])
                self.polygons = {lane["lane_id"]: np.asarray(lane["polygon"], np.float32) for lane in context}
            if config.get("m2_scene"):
                self.m2_lights = M2Lights(config["m2_scene"])
            wrong = config["wrong_way"]
            if wrong["enabled"]:
                self.wrong_way = MultiLaneDetector(
                    wrong["lanes"], wrong["min_displacement"] or displacement, wrong["min_points"],
                    wrong["confirmation_frames"], wrong["direction_threshold"], context_lanes=context,
                )
            red = config["red_light"]
            if red["enabled"]:
                if not self.m2_lights:
                    self.legacy_lights = TrafficLightDetector(red["lights"])
                enforced = [lane for lane in red["lanes"] if lane.get("enforce_on_red", True)]
                if enforced:
                    other_lanes = [dict(lane_id=lane["id"], polygon=lane["polygon"])
                                   for lane in red["lanes"] if not lane.get("enforce_on_red", True)]
                    self.red_light = MultiRedLightDetector(
                        enforced, red.get("min_displacement", 3), context_lanes=[*context, *other_lanes],
                    )
            return

        if args.wrong_way:
            polygon = args.roi_polygon
            if polygon:
                validate_polygon(polygon, width, height)
            if args.roi:
                x1, y1, x2, y2 = args.roi
                if not (0 <= x1 < x2 < width and 0 <= y1 < y2 < height):
                    raise ValueError("ROI invalide")
            self.wrong_way = WrongWayDetector(
                args.direction, args.min_displacement or displacement, args.min_points,
                args.confirmation_frames, args.roi, polygon, args.direction_threshold,
            )
        if args.red_light:
            rois = dict(zip(("Feu A", "Feu B"), (args.light_a, args.light_b)))
            for roi in rois.values():
                validate_light_roi(roi, width, height)
            line = [args.stop_line[:2], args.stop_line[2:]]
            validate_stop_line(line, width, height)
            self.legacy_lights = TrafficLightDetector(rois)
            self.red_light = RedLightDetector(line)

    def observe_lights(self, packet):
        if self.m2_lights:
            self.light_states = self.m2_lights.observe(packet)
            self.light_details = self.m2_lights.result["traffic_lights"]
            return
        if not self.legacy_lights:
            return
        now = packet["video_timestamp_ms"]
        if self.last_light_time is not None and not 0 < now - self.last_light_time <= 500:
            self.legacy_counts.clear()
        self.last_light_time = now
        raw = self.legacy_lights.detect(packet["frame"])
        self.light_details = []
        for key, color in raw.items():
            previous, count = self.legacy_counts.get(key, (None, 0))
            count = 0 if color == "unknown" else count + 1 if color == previous else 1
            self.legacy_counts[key] = color, count
            state = color if count >= 3 else "unknown"
            self.light_states[key] = state
            self.light_details.append(dict(signal_id=key, raw_state=color, state=state,
                                           confirmations=count, required_confirmations=3))

    def detect(self, vehicles, expired_ids):
        events = []
        for rule in (self.wrong_way, self.red_light):
            if not rule:
                continue
            if hasattr(rule, "discard"):
                rule.discard(expired_ids)
            else:
                rule.reported_ids.difference_update(expired_ids)
        if self.wrong_way:
            events.extend(self.wrong_way.detect(vehicles))
        if self.red_light:
            events.extend(self.red_light.detect(vehicles, self.light_states))
        return events

    def trace(self, vehicle):
        track_id = vehicle["track_id"]
        point = tuple(map(float, vehicle["position"]))
        matches = [lane_id for lane_id, polygon in self.polygons.items()
                   if cv2.pointPolygonTest(polygon, point, False) >= 0]
        return dict(vehicle,
                    observed_lane_candidates=matches,
                    wrong_way=self.wrong_way.diagnostics.get(track_id) if self.wrong_way else None,
                    red_light=self.red_light.diagnostics.get(track_id) if self.red_light else None)


class SceneContinuity:
    """Coupures déclarées et détection optionnelle de transitions franches."""
    def __init__(self, cuts, automatic):
        self.cuts = iter(sorted(set(cuts)))
        self.next_cut = next(self.cuts, None)
        self.automatic = automatic
        self.previous = None
        self.clock = None

    def observe(self, packet):
        stamp = packet["video_timestamp_ms"]
        jump = self.clock is not None and (stamp < self.clock or stamp - self.clock > 1000)
        self.clock = stamp
        declared = False
        while self.next_cut is not None and stamp >= self.next_cut:
            declared = True
            self.next_cut = next(self.cuts, None)
        score = None
        if self.automatic:
            small = cv2.resize(packet["frame"], (64, 36), interpolation=cv2.INTER_AREA)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256])
            cv2.normalize(hist, hist, alpha=1, norm_type=cv2.NORM_L1)
            if self.previous is not None:
                old_frame, old_hist = self.previous
                difference = float(cv2.absdiff(old_frame, small).mean()) / 255
                color_distance = cv2.compareHist(old_hist, hist, cv2.HISTCMP_BHATTACHARYYA)
                score = dict(pixel_difference=difference, color_distance=color_distance)
            self.previous = small, hist
        detected = score and score["pixel_difference"] > .25 and score["color_distance"] > .40
        reason = "declared_cut" if declared else "clock_discontinuity" if jump else "visual_cut" if detected else None
        return reason, score


class Measurements:
    def __init__(self):
        self.times = defaultdict(list)
        self.process = psutil.Process()
        self.cpu_start = self.cpu_seconds()
        self.started = perf_counter()
        self.max_rss = self.process.memory_info().rss

    def cpu_seconds(self):
        times = self.process.cpu_times()
        return times.user + times.system

    def measure(self, name, function, *args, **kwargs):
        start = perf_counter()
        result = function(*args, **kwargs)
        self.times[name].append((perf_counter() - start) * 1000)
        return result

    def sample_memory(self):
        info = self.process.memory_info()
        self.max_rss = max(self.max_rss, info.rss, getattr(info, "peak_wset", 0))

    def summary(self, frames):
        self.sample_memory()
        elapsed = perf_counter() - self.started
        stats = {}
        for name, values in self.times.items():
            percentiles = np.percentile(values, (50, 95))
            stats[name] = dict(samples=len(values), mean=round(float(np.mean(values)), 3),
                               median=round(float(percentiles[0]), 3), p95=round(float(percentiles[1]), 3))
        return dict(elapsed_seconds=round(elapsed, 3), processing_fps=round(frames / elapsed, 3),
                    peak_rss_mib=round(self.max_rss / 2**20, 2),
                    mean_cpu_percent=round(100 * (self.cpu_seconds() - self.cpu_start) / elapsed, 2),
                    stage_ms=stats)


def emit_jsonl(stream, payload):
    if stream:
        stream.write(json.dumps(payload, ensure_ascii=False, allow_nan=False) + "\n")


def open_output(stack, path):
    if path is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    return stack.enter_context(path.open("w", encoding="utf-8"))


def write_snapshot(directory, frame, name):
    success, data = cv2.imencode(".png", frame)
    if not success:
        raise RuntimeError("Capture PNG impossible")
    data.tofile(directory / (name + ".png"))


def run(args, config):
    from src.tracking import VehicleTracker
    if args.cpu_threads:
        import torch
        torch.set_num_threads(args.cpu_threads)
    if isinstance(args.source, str) and not Path(args.source).is_file():
        raise FileNotFoundError(f"Vidéo introuvable : {args.source}")
    if not args.model.exists():
        raise FileNotFoundError(f"Modèle introuvable : {args.model}")

    detector = VehicleDetector(str(args.model), args.confidence, "cpu", args.image_size)
    roi_options = config["roi_detection"] if args.use_config_rois else {}
    rois = args.detection_roi or roi_options.get("rois")
    roi_detector = ROIDetector(
        detector, rois, roi_options.get("confidence", args.confidence),
        args.roi_image_size or roi_options.get("image_size", 320), roi_options.get("iou_threshold", .45),
    ) if rois else None
    tracker = VehicleTracker(**(SENSITIVE if args.tracking_profile == "sensitive" else {}))
    scene_id = config["scene_id"] if config else Path(str(args.source)).stem
    camera_id = config["camera_id"] if config else "camera_01"
    counts, detected_classes, track_classes = Counter(), Counter(), Counter()
    raw_track_classes = Counter()
    light_counts = defaultdict(Counter)
    violations, identities = defaultdict(set), set()
    continuity = SceneContinuity(args.scene_cut_ms, args.detect_cuts)
    stats = Measurements()
    frames, epoch, last_stamp = 0, 0, None
    cuts = []
    run_id = str(uuid4())
    rules = writer = shape = None
    annotation_needed = bool(not args.headless or args.annotated or args.snapshots)

    with ExitStack() as stack:
        reader = stack.enter_context(VideoReader(args.source, camera_id=camera_id, max_fps=args.max_fps))
        alerts_out = open_output(stack, args.alerts)
        diagnostic_out = open_output(stack, args.diagnostics)
        mqtt_out = open_output(stack, args.mqtt_ready)
        if args.snapshots:
            args.snapshots.mkdir(parents=True, exist_ok=True)
        if not args.headless:
            cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
            stack.callback(cv2.destroyAllWindows)
            cv2.resizeWindow(WINDOW, 960, 540)

        while True:
            packet = stats.measure("acquisition", reader.read)
            if packet is None:
                break
            stamp = packet["video_timestamp_ms"]
            if args.end_seconds is not None and stamp >= args.end_seconds * 1000:
                break
            start = perf_counter()
            frame = packet["frame"]
            height, width = frame.shape[:2]
            if config and config["resolution"]:
                validate_frame_resolution(config, frame)
            if writer is not None and shape != (height, width):
                raise ValueError("La vidéo annotée exige une résolution constante")
            reason, cut_score = stats.measure("scene_continuity", continuity.observe, packet)
            if shape and shape != (height, width):
                reason = "resolution_change"
            if reason:
                epoch += 1
                tracker.reset()
                violations.clear()
                cuts.append(dict(video_timestamp_ms=stamp, source_frame_id=packet["source_frame_id"],
                                 reason=reason, score=cut_score))
            if rules is None or reason:
                shape = height, width
                rules = Rules(args, config, width, height, enabled=(epoch == 0))
            if writer is None and args.annotated:
                args.annotated.parent.mkdir(parents=True, exist_ok=True)
                video_fps = min(reader.fps or args.max_fps, args.max_fps)
                output_path = str(args.annotated)
                output_size = (width, height)
                # Windows lit le H.264 via Media Foundation, notamment dans
                # l'aperçu de l'Explorateur et les lecteurs intégrés.
                if cv2.videoio_registry.hasBackend(cv2.CAP_MSMF):
                    writer = cv2.VideoWriter(output_path, cv2.CAP_MSMF, cv2.VideoWriter_fourcc(*"H264"),
                                             video_fps, output_size)
                    if not writer.isOpened():
                        writer.release()
                        writer = None
                if writer is None:
                    writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"mp4v"),
                                             video_fps, output_size)
                stack.callback(writer.release)
                if not writer.isOpened():
                    raise RuntimeError(f"Écriture vidéo impossible : {args.annotated}")

            prepared = stats.measure("preprocessing", prepare_for_m2, packet, args.width, args.height)
            result = stats.measure("yolo", detector.detect, prepared)
            if roi_detector and epoch == 0:
                result = stats.measure("yolo_roi", roi_detector.detect, frame, result)
            _, vehicles = stats.measure("bytetrack", tracker.process_frame, frame, result, annotate=False)
            stats.measure("lights", rules.observe_lights, packet)
            candidates = stats.measure("rules", rules.detect, vehicles, tracker.expired_ids)
            detected_classes.update(d["class_name"] for d in result["detections"])
            track_classes.update(v["class_name"] for v in vehicles)
            raw_track_classes.update(v["raw_class_name"] for v in vehicles)
            identities.update((epoch, v["track_id"]) for v in vehicles)
            for signal, state in rules.light_states.items():
                light_counts[signal][state] += 1
            for track_id in tracker.expired_ids:
                violations.pop(track_id, None)
            by_id = {v["track_id"]: v for v in vehicles}
            alerts = []
            for candidate in candidates:
                track_id, kind = candidate["track_id"], candidate["type"]
                event = create_alert(candidate, by_id[track_id], packet, scene_id, run_id, epoch, rules.status)
                event["frame_to_alert_ms"] = round((perf_counter() - start) * 1000, 3)
                counts[kind] += 1
                violations[track_id].add(kind)
                alerts.append(event)

            def write_results():
                for event in alerts:
                    emit_jsonl(alerts_out, event)
                    if mqtt_out and event["calibration_status"] == "reviewed":
                        emit_jsonl(mqtt_out, mqtt_payload(event))
                    if not args.quiet:
                        print("ALERTE", json.dumps(event, ensure_ascii=False))
                if diagnostic_out:
                    trace = [rules.trace(v) for v in vehicles
                             if args.diagnostic_track is None or v["track_id"] == args.diagnostic_track]
                    emit_jsonl(diagnostic_out, dict(
                        frame_id=packet["frame_id"], source_frame_id=packet["source_frame_id"],
                        video_timestamp_ms=stamp, epoch=epoch, calibration_status=rules.status,
                        scene_id=scene_id, camera_id=camera_id,
                        source_sha256=config.get("source_sha256") if config else None,
                        lights=rules.light_details, vehicles=trace, alerts=alerts, scene_cut=reason,
                    ))

            stats.measure("result_writing", write_results)
            if annotation_needed and (not args.headless or writer or not frames or alerts):
                def render():
                    annotated = frame.copy()
                    for vehicle in vehicles:
                        if len(vehicle["trajectory"]) > 1:
                            path = np.asarray(vehicle["trajectory"], np.int32)
                            cv2.polylines(annotated, [path], False, (140, 210, 54), 2, cv2.LINE_AA)
                    fps = (frames + 1) / (perf_counter() - stats.started)
                    return annotate(annotated, vehicles, rules, violations, counts, scene_id, epoch, fps)

                annotated = stats.measure("annotation", render)
                if writer:
                    stats.measure("video_writing", writer.write, annotated)
                if args.snapshots and (not frames or alerts):
                    stats.measure("snapshot_writing", write_snapshot, args.snapshots, annotated,
                                  f"frame_{packet['source_frame_id']:06d}")
                if not args.headless:
                    def show():
                        cv2.imshow(WINDOW, annotated)
                        return cv2.waitKey(1) & 0xFF == ord("q")

                    stop = stats.measure("display", show)
                else:
                    stop = False
            else:
                stop = False
            last_stamp = stamp
            frames += 1
            if frames % 30 == 1:
                stats.sample_memory()
            stats.times["frame_processing"].append((perf_counter() - start) * 1000)
            if stop:
                break

    if not frames:
        raise RuntimeError("Aucune image traitée")
    summary = dict(
        scene_id=scene_id, source=str(args.source), camera_id=camera_id,
        frames_processed=frames, source_frames=reader.total_frames, source_fps=reader.fps,
        source_width=reader.original_width, source_height=reader.original_height,
        duration_seconds=reader.total_frames / reader.fps if reader.fps > 0 else None,
        last_video_timestamp_ms=last_stamp, cuts=cuts, alerts=dict(counts),
        detections_by_class=dict(detected_classes), tracks_by_class=dict(track_classes),
        raw_tracks_by_class=dict(raw_track_classes),
        unique_track_ids=len(identities), light_states=dict(light_counts),
        settings=dict(model=str(args.model), confidence=args.confidence, image_size=args.image_size,
                      max_fps=args.max_fps, tracking_profile=args.tracking_profile, cpu_threads=args.cpu_threads,
                      detection_rois=rois, roi_image_size=roi_detector.image_size if roi_detector else None,
                      headless=args.headless),
        **stats.summary(frames),
    )
    if args.metrics:
        args.metrics.parent.mkdir(parents=True, exist_ok=True)
        args.metrics.write_text(json.dumps(summary, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                                encoding="utf-8")
    print(f"{scene_id} | {frames} images | {summary['processing_fps']} i/s | "
          f"Contresens {counts['wrong_way']} | Feu rouge {counts['red_light']}")
    return summary
