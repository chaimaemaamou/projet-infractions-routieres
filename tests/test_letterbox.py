import unittest
import numpy as np

from main import prepare_for_m2
from src.preprocessing import letterbox_frame


class TestLetterbox(unittest.TestCase):
    def test_landscape_geometry_and_padding(self):
        frame = np.full((720, 1280, 3), 200, dtype=np.uint8)
        output, transform = letterbox_frame(frame, 640, 480)

        self.assertEqual(output.shape, (480, 640, 3))
        self.assertEqual(transform["resized_width"], 640)
        self.assertEqual(transform["resized_height"], 360)
        self.assertEqual(transform["pad_top"], 60)
        self.assertEqual(transform["pad_bottom"], 60)
        self.assertEqual(transform["pad_left"], 0)
        self.assertTrue(np.all(output[:60] == 114))
        self.assertTrue(np.all(output[60:420] == 200))
        self.assertTrue(np.all(output[420:] == 114))

    def test_portrait_and_coordinate_roundtrip(self):
        frame = np.zeros((600, 300, 3), dtype=np.uint8)
        output, t = letterbox_frame(frame, 640, 480)

        self.assertEqual(output.shape, (480, 640, 3))
        self.assertEqual(t["resized_width"], 240)
        self.assertEqual(t["resized_height"], 480)
        self.assertEqual(t["pad_left"], 200)

        x, y = 120.0, 250.0
        prepared_x = x * t["scale_x"] + t["pad_left"]
        prepared_y = y * t["scale_y"] + t["pad_top"]

        self.assertAlmostEqual(
            (prepared_x - t["pad_left"]) / t["scale_x"], x
        )
        self.assertAlmostEqual(
            (prepared_y - t["pad_top"]) / t["scale_y"], y
        )

    def test_packet_preserves_input_metadata(self):
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        data = {
            "frame": frame, "width": 1280, "height": 720,
            "camera_id": "test", "frame_id": 3
        }
        packet = prepare_for_m2(data, 640, 480)

        self.assertEqual((packet["width"], packet["height"]), (640, 480))
        self.assertEqual(packet["preprocessing"]["input_width"], 1280)
        self.assertEqual(packet["camera_id"], "test")
        self.assertEqual(data["width"], 1280)
        self.assertIs(data["frame"], frame)


if __name__ == "__main__":
    unittest.main()
