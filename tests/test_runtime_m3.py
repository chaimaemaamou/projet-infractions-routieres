import json
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from uuid import UUID

import cv2
import numpy as np

from detection.scene import SceneAnalyzer
from main import parse_options
from src.alerts import create_alert, mqtt_payload
from src.infractions.multi_lane import MultiLaneDetector
from src.infractions.multi_red_light import MultiRedLightDetector
from src.infractions.red_light import RedLightDetector
from src.infractions.wrong_way import WrongWayDetector
from src.m2_adapter import build_config
from src.pipeline import SceneContinuity
from src.scene_config import validate_frame_resolution, validate_polygon
from src.tracking import VehicleTracker
from src.vehicle_class import VehicleClass
from tools.propose_directions import propose


def vehicle(x, y, points=None, track_id=1):
    return dict(track_id=track_id, position=[x, y], bbox=[x - 5, y - 12, x + 5, y],
                trajectory=points or [[x, y]], class_name="car", class_id=2, confidence=.9)


class RedCrossingTests(unittest.TestCase):
    def setUp(self):
        self.rule = RedLightDetector([[10, 50], [90, 50]], ("signal",))

    def pass_point(self, y, state="red", x=45):
        return self.rule.detect([vehicle(x, y)], {"signal": state})

    def test_contact_jitter_and_slow_crossing(self):
        for y in (54, 52, 51, 50, 51, 50, 49):
            self.assertEqual(self.pass_point(y), [])
        [alert] = self.pass_point(48)
        self.assertEqual(alert["crossing_point"], [45, 50])
        self.assertEqual(self.pass_point(47), [])

    def test_lateral_movement_near_line_is_not_enough(self):
        self.assertEqual(self.pass_point(51, x=20), [])
        self.assertEqual(self.pass_point(49, x=70), [])
        self.assertEqual(self.rule.diagnostics[1]["reason"], "awaiting_downstream_position")

    def test_yellow_or_occlusion_breaks_crossing(self):
        self.assertEqual(self.pass_point(55), [])
        self.assertEqual(self.pass_point(50, "yellow"), [])
        self.assertEqual(self.pass_point(46), [])
        self.assertEqual(self.pass_point(55), [])
        self.assertEqual(self.rule.detect([], {"signal": "red"}), [])
        self.assertEqual(self.pass_point(40), [])

    def test_outside_step_keeps_approach_lane_unless_ambiguous(self):
        approach = dict(id="a", polygon=[[20, 50], [70, 50], [70, 95], [20, 95]],
                        stop_line=[[20, 50], [70, 50]], light_id="signal", allow_exit_crossing=True)
        context = [dict(lane_id="other", polygon=[[60, 30], [95, 30], [95, 95], [60, 95]])]
        rule = MultiRedLightDetector([approach], context_lanes=context)
        self.assertEqual(rule.detect([vehicle(65, 60)], {"signal": "red"}), [])
        self.assertEqual(rule.detect([vehicle(65, 45)], {"signal": "red"}), [])
        self.assertEqual(rule.detect([vehicle(45, 55)], {"signal": "red"}), [])
        self.assertEqual(len(rule.detect([vehicle(45, 45)], {"signal": "red"})), 1)


class DirectionTests(unittest.TestCase):
    def test_curve_uses_local_tangent_and_tracking_uses_unique_lane(self):
        detector = WrongWayDetector((1, 0), min_displacement=3, min_points=3, confirmation_frames=1,
                                     direction_path=[[20, 10], [20, 35], [65, 35]])
        self.assertEqual(detector.detect([vehicle(20, 29, [[20, 17], [20, 23], [20, 29]])]), [])
        [alert] = detector.detect([vehicle(20, 17, [[20, 29], [20, 23], [20, 17]])])
        self.assertEqual(alert["direction_score"], -1)
        lanes = [
            dict(id="a", polygon=[[0, 0], [60, 0], [60, 90], [0, 90]], direction=[0, -1]),
            dict(id="b", polygon=[[50, 0], [95, 0], [95, 90], [50, 90]], direction=[0, -1]),
        ]
        detector = MultiLaneDetector(lanes, min_displacement=3, min_points=3, confirmation_frames=1)
        self.assertEqual(detector.detect([vehicle(55, 42, [[55, 30], [55, 37], [55, 42]])]), [])
        self.assertEqual(detector.diagnostics[1]["reason"], "ambiguous_lane")
        self.assertEqual(detector.detect([vehicle(45, 47, [[55, 37], [55, 42], [45, 47]])]), [])
        self.assertEqual(detector.diagnostics[1]["reason"], "insufficient_positions")

    def test_validation_polygon_and_resolution(self):
        with self.assertRaisesRegex(ValueError, "croise"):
            validate_polygon([[10, 10], [90, 80], [20, 80], [90, 10]], 100, 100)
        validate_polygon([[10.5, 10.5], [90, 10], [55, 90]], 100, 100)
        with self.assertRaisesRegex(ValueError, "attendue"):
            validate_frame_resolution({"resolution": {"width": 100, "height": 80}},
                                      np.zeros((81, 100, 3), np.uint8))

    def test_proposed_direction_requires_multiple_independent_tracks(self):
        config = build_config("wrong_way_01")
        points = [(90 + index * 4, 100 + index * 3) for index in range(12)]
        segments = {("retour_1", track_id): [points] for track_id in range(4)}
        results = propose(config, segments, 4)
        self.assertEqual(results[0]["status"], "review_required")
        self.assertFalse(results[0]["direction_reviewed"])
        self.assertEqual(results[1]["status"], "insufficient_support")

class RuntimeTests(unittest.TestCase):
    def test_installed_bytetrack_occlusion_expiry_reset_and_headless(self):
        tracker = VehicleTracker(track_buffer=3)
        frame = np.zeros((180, 240, 3), np.uint8)
        objects = [
            dict(bbox=[40, 30, 75, 60], class_id=2, class_name="car", confidence=.9),
            dict(bbox=[110, 45, 130, 70], class_id=3, class_name="motorcycle", confidence=.9),
            dict(bbox=[140, 75, 178, 120], class_id=5, class_name="bus", confidence=.9),
            dict(bbox=[20, 100, 64, 160], class_id=7, class_name="truck", confidence=.9),
        ]
        drawn, first = tracker.process_frame(frame, {"detections": objects}, annotate=False)
        self.assertIsNone(drawn)
        self.assertEqual({v["raw_class_name"] for v in first}, {"car", "motorcycle", "bus", "truck"})
        self.assertEqual({v["class_status"] for v in first}, {"pending"})
        self.assertEqual(first[0]["position"], [57, 60])
        for _ in range(VehicleClass.MIN_OBSERVATIONS - 1):
            _, classified = tracker.process_frame(frame, {"detections": objects}, annotate=False)
        self.assertEqual({v["class_name"] for v in classified}, {"car", "motorcycle", "bus", "truck"})
        tracker.process_frame(frame, {"detections": []}, annotate=False)
        _, returned = tracker.process_frame(frame, {"detections": objects}, annotate=False)
        self.assertEqual([v["track_id"] for v in returned], [v["track_id"] for v in first])
        self.assertEqual([len(v["trajectory"]) for v in returned], [1] * 4)
        self.assertEqual([v["class_name"] for v in returned], [v["class_name"] for v in classified])
        for _ in range(5):
            tracker.process_frame(frame, {"detections": []}, annotate=False)
        self.assertEqual(tracker.expired_ids, {v["track_id"] for v in first})
        self.assertEqual(tracker.trajectoires, {})
        self.assertEqual(tracker.vehicle_classes, {})
        tracker.reset()
        _, new = tracker.process_frame(frame, {"detections": objects}, annotate=False)
        self.assertEqual(new[0]["track_id"], first[0]["track_id"])
        self.assertEqual(len(new[0]["trajectory"]), 1)
        self.assertEqual(new[0]["class_status"], "pending")

    def test_detect_scene_cut_and_no_double_processing(self):
        guard = SceneContinuity([200], True)
        def frame(ms, color):
            return dict(frame=np.full((80, 100, 3), color, dtype=np.uint8), video_timestamp_ms=ms)
        self.assertIsNone(guard.observe(frame(0, (0, 0, 255)))[0])
        self.assertIsNone(guard.observe(frame(100, (0, 0, 255)))[0])
        self.assertEqual(guard.observe(frame(200, (255, 0, 0)))[0], "declared_cut")
        self.assertEqual(guard.observe(frame(300, (0, 255, 0)))[0], "visual_cut")
        self.assertEqual(guard.observe(frame(275, (0, 255, 0)))[0], "clock_discontinuity")

    def test_shared_light_confirmation_counts_frames_once(self):
        c = build_config("red_light_01")["m2_scene"]
        first = c["lanes"][0]
        c["lanes"] = [first, dict(first, lane_id="other", stop_line_id="other_stop")]
        analyzer = SceneAnalyzer(c)
        image = np.zeros((720, 1280, 3), np.uint8)
        x1, y1, x2, y2 = first["lamp_rois"]["red"]
        image[y1:y2, x1:x2] = (0, 0, 255)
        for frame in range(3):
            data = dict(camera_id=c["camera_id"], frame=image, source_frame_id=frame, video_timestamp_ms=100 * frame)
            signals = analyzer.analyze(data)["traffic_lights"]
            self.assertEqual({light["confirmations"] for light in signals}, {frame + 1})
            self.assertEqual({light["state"] for light in signals}, {"red" if frame == 2 else "unknown"})

    def test_m5_projection_and_event_identity(self):
        v = vehicle(20, 40)
        packet = dict(camera_id="cam", timestamp="2026-12-09T12:30:00.123Z", frame_id=10,
                      source_frame_id=25, video_timestamp_ms=1000.0)
        event = dict(type="red_light", lane_id="voie_1", bbox=v["bbox"], track_id=v["track_id"])
        provisional = create_alert(event, v, packet, "scene", "run", 0, "provisional")
        with self.assertRaises(ValueError):
            mqtt_payload(provisional)
        ready = create_alert(event, v, packet, "scene", "run", 0, "reviewed")
        self.assertEqual(ready["event_id"], provisional["event_id"])
        self.assertNotEqual(ready["event_id"], create_alert(event, v, packet, "scene", "run", 1, "reviewed")["event_id"])
        payload = json.loads(json.dumps(mqtt_payload(ready)))
        self.assertEqual(set(payload), {"schema_version", "event_id", "camera_id", "track_id",
                                        "timestamp", "confidence", "infraction_type"})
        self.assertEqual(UUID(payload["event_id"]).version, 5)
        self.assertEqual(ready["source_frame_id"], 25)
        self.assertEqual(ready["coordinate_space"], "source_image")

    def test_inference_cli_override_and_output_conflict(self):
        _, args, scene = parse_options(["--config", "configs/red_light_01.json", "--image-size", "480", "--headless"])
        self.assertEqual(args.image_size, 480)
        self.assertEqual(args.max_fps, 10)
        self.assertEqual(scene["resolution"]["width"], 1280)
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "a.jsonl")
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                parse_options(["--alerts", path, "--diagnostics", path])
