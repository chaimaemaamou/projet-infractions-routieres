import unittest
import cv2

from src.video_reader import VideoReader
from src.preprocessing import preprocess_frame


VIDEO_PATH = "video/test_video.avi"


class TestVideoReader(unittest.TestCase):

    def test_video_open_and_read(self):
        reader = VideoReader(
            VIDEO_PATH,
            camera_id="test_camera"
        )

        reader.open()

        try:
            result = reader.read()

            self.assertIsNotNone(result)
            self.assertEqual(result["camera_id"], "test_camera")
            self.assertEqual(result["width"], 640)
            self.assertEqual(result["height"], 480)
            self.assertIn("timestamp", result)
            self.assertEqual(result["frame"].shape[:2], (480, 640))

        finally:
            reader.release()

    def test_preprocessing(self):
        reader = VideoReader(VIDEO_PATH)
        reader.open()

        try:
            result = reader.read()
            processed = preprocess_frame(
                result["frame"],
                320,
                240
            )

            self.assertEqual(processed.shape[:2], (240, 320))

        finally:
            reader.release()

    def test_max_fps(self):
        capture = cv2.VideoCapture(VIDEO_PATH)
        source_fps = capture.get(cv2.CAP_PROP_FPS)
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        capture.release()

        reader = VideoReader(VIDEO_PATH, max_fps=10)
        reader.open()

        try:
            selected_frames = 0

            while reader.read() is not None:
                selected_frames += 1

            expected = round(total_frames * 10 / source_fps)

            self.assertLessEqual(abs(selected_frames - expected), 1)
            self.assertLessEqual(reader.max_fps, source_fps)

        finally:
            reader.release()

    def test_video_end_normally(self):
        reader = VideoReader(VIDEO_PATH)
        reader.open()

        try:
            frames_read = 0

            while reader.read() is not None:
                frames_read += 1

            self.assertEqual(frames_read, 200)
            self.assertIsNone(reader.read())

        finally:
            reader.release()

    def test_invalid_video(self):
        reader = VideoReader("video/inexistant.avi")

        with self.assertRaises(RuntimeError):
            reader.open()


if __name__ == "__main__":
    unittest.main()
