import unittest
from unittest.mock import Mock, patch

from src.video_reader import VideoReader
from src.preprocessing import preprocess_frame


def fake_capture(total_frames):
    capture = Mock()
    capture.isOpened.return_value = True
    capture.read.return_value = (False, None)

    import cv2
    properties = {
        cv2.CAP_PROP_FPS: 30.0,
        cv2.CAP_PROP_FRAME_WIDTH: 640,
        cv2.CAP_PROP_FRAME_HEIGHT: 480,
        cv2.CAP_PROP_FRAME_COUNT: total_frames,
    }
    capture.get.side_effect = lambda prop: properties.get(prop, 0.0)
    return capture


class TestFlux(unittest.TestCase):
    def test_invalid_resolution(self):
        for kwargs in (
            {"width": 640},
            {"height": 480},
            {"width": 0, "height": 480},
            {"width": 640, "height": -1},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    VideoReader("unused", **kwargs)

    def test_invalid_fps(self):
        for fps in (0, -10):
            with self.subTest(fps=fps):
                with self.assertRaises(ValueError):
                    VideoReader("unused", max_fps=fps)

    def test_invalid_preprocessing(self):
        import numpy as np
        for frame in (None, np.zeros((0, 0, 3), dtype=np.uint8),
                      np.zeros((20, 20), dtype=np.uint8)):
            with self.subTest(shape=getattr(frame, "shape", None)):
                with self.assertRaises(ValueError):
                    preprocess_frame(frame)

    def test_camera_read_failure_releases_capture(self):
        capture = fake_capture(0)
        with patch("src.video_reader.cv2.VideoCapture",
                   return_value=capture):
            reader = VideoReader(0)
            with self.assertRaises(RuntimeError):
                with reader:
                    reader.read()
            self.assertIsNone(reader.capture)
            capture.release.assert_called_once()

    def test_file_failure_before_expected_end(self):
        capture = fake_capture(100)
        with patch("src.video_reader.cv2.VideoCapture",
                   return_value=capture):
            reader = VideoReader("simulated.mp4")
            with self.assertRaises(RuntimeError):
                with reader:
                    reader.read()
            self.assertIsNone(reader.capture)
            capture.release.assert_called_once()


if __name__ == "__main__":
    unittest.main()
