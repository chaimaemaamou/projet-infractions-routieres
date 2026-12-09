import json
import unittest
from unittest.mock import Mock
from types import SimpleNamespace
import numpy as np
from main import prepare_for_m2
from detection.detector import VehicleDetector, source_bbox


class TestM2(unittest.TestCase):
    def packet(self, width=1280, height=720):
        return prepare_for_m2({"frame": np.zeros((height, width, 3), np.uint8),
            "camera_id": "test", "frame_id": 4, "source_frame_id": 12,
            "timestamp": "2026-11-16T12:00:00Z", "video_timestamp_ms": 400.,
            "fps": 30.}, 640, 480)

    def test_source_coordinates_landscape_and_portrait(self):
        for width, height in [(1280, 720), (719, 1281)]:
            t = self.packet(width, height)["preprocessing"]
            expected = [10., 20., width-10., height-20.]
            prepared = [expected[0]*t["scale_x"]+t["pad_left"],
                        expected[1]*t["scale_y"]+t["pad_top"],
                        expected[2]*t["scale_x"]+t["pad_left"],
                        expected[3]*t["scale_y"]+t["pad_top"]]
            np.testing.assert_allclose(source_bbox(prepared, t), expected)

    def test_padding_excluded_and_partial_box_clipped(self):
        t = self.packet()["preprocessing"]
        self.assertIsNone(source_bbox([10, 0, 100, 50], t))
        self.assertEqual(source_bbox([10, 50, 100, 100], t), [20., 0., 200., 80.])

    def test_contract_and_empty_detections(self):
        detector = VehicleDetector.__new__(VehicleDetector)
        detector.model = Mock()
        detector.model.names = {2: "car"}
        detector.class_ids, detector.confidence, detector.device = [2], .25, "cpu"
        detector.image_size = 640
        boxes = Mock()
        boxes.cpu.return_value = boxes
        boxes.xyxy = np.array([[10, 60, 100, 100]])
        boxes.conf = np.array([.9])
        boxes.cls = np.array([2])
        detector.model.predict.return_value = [SimpleNamespace(boxes=boxes)]
        output = detector.detect(self.packet())
        self.assertEqual(detector.model.predict.call_args.kwargs['imgsz'], 640)
        self.assertEqual(output["detections"][0]["bbox"], [20., 0., 200., 80.])
        self.assertEqual(output["source_frame_id"], 12)
        self.assertEqual(output["coordinate_space"], "source_image")
        json.dumps(output, allow_nan=False)
        boxes.xyxy, boxes.conf, boxes.cls = np.empty((0,4)), np.array([]), np.array([])
        detector.image_size = 960
        self.assertEqual(detector.detect(self.packet())["detections"], [])
        self.assertEqual(detector.model.predict.call_args.kwargs['imgsz'], 960)

    def test_invalid_inference_resolution(self):
        for size in [0, -32, 641, 640.0]:
            with self.assertRaises(ValueError):
                VehicleDetector(image_size=size)
