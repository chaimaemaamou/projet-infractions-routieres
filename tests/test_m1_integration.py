import unittest
from datetime import datetime
from pathlib import Path
import numpy as np

from main import prepare_for_m2
from src.video_reader import VideoReader

VIDEO = str(Path(__file__).resolve().parents[1] / "video/test_video.avi")


class TestM1Integration(unittest.TestCase):
    def test_read_before_open(self):
        with self.assertRaises(RuntimeError):
            VideoReader(VIDEO).read()

    def test_reopen_resets_ids(self):
        reader = VideoReader(VIDEO)
        try:
            reader.open()
            first = reader.read()
            reader.read()
            reader.release()
            reader.open()
            reopened = reader.read()
            self.assertEqual(reopened["frame_id"], 0)
            self.assertEqual(reopened["source_frame_id"],
                             first["source_frame_id"])
            np.testing.assert_array_equal(
                reopened["frame"], first["frame"]
            )
        finally:
            reader.release()

    def test_packet_dimensions_and_utc(self):
        with VideoReader(VIDEO, camera_id="integration") as reader:
            original = reader.read()
            packet = prepare_for_m2(original, 320, 240)
            self.assertEqual(packet["frame"].shape, (240, 320, 3))
            self.assertEqual((packet["width"], packet["height"]), (320, 240))
            self.assertEqual(packet["camera_id"], "integration")
            self.assertEqual(packet["source_frame_id"],
                             original["source_frame_id"])
            self.assertEqual(
                (original["width"], original["height"]),
                (original["frame"].shape[1], original["frame"].shape[0])
            )
            self.assertIsNot(packet, original)
            timestamp = datetime.fromisoformat(
                packet["timestamp"].replace("Z", "+00:00")
            )
            self.assertEqual(timestamp.utcoffset().total_seconds(), 0)

    def test_context_releases_on_exception(self):
        reader = VideoReader(VIDEO)
        with self.assertRaisesRegex(RuntimeError, "test interruption"):
            with reader:
                raise RuntimeError("test interruption")
        self.assertIsNone(reader.capture)


if __name__ == "__main__":
    unittest.main()
