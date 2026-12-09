
import unittest

from src.infractions.red_light import RedLightDetector


class TestRedLightDetector(unittest.TestCase):

    def setUp(self):

        self.detector = RedLightDetector(
            stop_line=((0, 100), (200, 100))
        )

        self.red = {
            "Feu A": "red",
            "Feu B": "red"
        }

        self.green = {
            "Feu A": "green",
            "Feu B": "green"
        }

    def vehicle(self, x, y, track_id=1):

        return {
            "track_id": track_id,
            "class_name": "car",
            "bbox": [x - 10, y - 30, x + 10, y],
            "position": [x, y]
        }

    def test_red_light_violation(self):

        self.detector.detect(
            [self.vehicle(100, 120)], self.red
        )

        result = self.detector.detect(
            [self.vehicle(100, 80)], self.red
        )

        self.assertEqual(len(result), 1)

    def test_green_light(self):

        self.detector.detect(
            [self.vehicle(100, 120)], self.green
        )

        result = self.detector.detect(
            [self.vehicle(100, 80)], self.green
        )

        self.assertEqual(len(result), 0)

    def test_no_crossing(self):

        self.detector.detect(
            [self.vehicle(100, 150)], self.red
        )

        result = self.detector.detect(
            [self.vehicle(100, 120)], self.red
        )

        self.assertEqual(len(result), 0)

    def test_opposite_direction(self):

        self.detector.detect(
            [self.vehicle(100, 80)], self.red
        )

        result = self.detector.detect(
            [self.vehicle(100, 120)], self.red
        )

        self.assertEqual(len(result), 0)

    def test_outside_stop_line(self):

        self.detector.detect(
            [self.vehicle(250, 120)], self.red
        )

        result = self.detector.detect(
            [self.vehicle(250, 80)], self.red
        )

        self.assertEqual(len(result), 0)

    def test_no_duplicate(self):

        self.detector.detect(
            [self.vehicle(100, 120)], self.red
        )

        first = self.detector.detect(
            [self.vehicle(100, 80)], self.red
        )

        self.detector.detect(
            [self.vehicle(100, 120)], self.red
        )

        second = self.detector.detect(
            [self.vehicle(100, 80)], self.red
        )

        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 0)

    def test_unknown_light(self):

        states = {
            "Feu A": "unknown",
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(100, 120)], states
        )

        result = self.detector.detect(
            [self.vehicle(100, 80)], states
        )

        self.assertEqual(len(result), 0)

    def test_different_light_states(self):

        states = {
            "Feu A": "red",
            "Feu B": "green"
        }

        self.detector.detect(
            [self.vehicle(100, 120)], states
        )

        result = self.detector.detect(
            [self.vehicle(100, 80)], states
        )

        self.assertEqual(len(result), 0)

    def test_light_transition(self):

        self.detector.detect(
            [self.vehicle(100, 120)], self.green
        )

        result = self.detector.detect(
            [self.vehicle(100, 80)], self.red
        )

        self.assertEqual(len(result), 0)


if __name__ == "__main__":
    unittest.main()
