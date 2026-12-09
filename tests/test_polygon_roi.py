
import unittest

from src.infractions.wrong_way import WrongWayDetector


class TestPolygonROI(unittest.TestCase):

    def setUp(self):

        self.detector = WrongWayDetector(
            allowed_direction=(0, 1),
            min_displacement=5,
            min_points=3,
            confirmation_frames=1,
            roi_polygon=[
                (10, 10),
                (90, 10),
                (70, 90),
                (30, 90)
            ]
        )

    def make_vehicle(self, trajectory):

        return {
            "track_id": 1,
            "class_name": "car",
            "bbox": [30, 30, 60, 60],
            "position": trajectory[-1],
            "trajectory": trajectory
        }

    def test_inside_polygon(self):

        self.assertTrue(
            self.detector.is_inside_roi((50, 50))
        )

    def test_outside_polygon(self):

        self.assertFalse(
            self.detector.is_inside_roi((5, 5))
        )

    def test_polygon_boundary(self):

        self.assertTrue(
            self.detector.is_inside_roi((10, 10))
        )

    def test_wrong_way_inside_polygon(self):

        vehicle = self.make_vehicle([
            [50, 70],
            [50, 60],
            [50, 50]
        ])

        events = self.detector.detect([vehicle])

        self.assertEqual(len(events), 1)

        self.assertEqual(
            events[0]["type"],
            "wrong_way"
        )

    def test_correct_direction_inside_polygon(self):

        vehicle = self.make_vehicle([
            [50, 30],
            [50, 40],
            [50, 50]
        ])

        events = self.detector.detect([vehicle])

        self.assertEqual(len(events), 0)

    def test_wrong_way_outside_polygon(self):

        vehicle = self.make_vehicle([
            [100, 70],
            [100, 60],
            [100, 50]
        ])

        events = self.detector.detect([vehicle])

        self.assertEqual(len(events), 0)

    def test_trajectory_entering_polygon(self):

        vehicle = self.make_vehicle([
            [50, 110],
            [50, 80],
            [50, 50]
        ])

        events = self.detector.detect([vehicle])

        self.assertEqual(len(events), 0)

    def test_invalid_polygon(self):

        with self.assertRaises(ValueError):

            WrongWayDetector(
                roi_polygon=[
                    (10, 10),
                    (20, 20)
                ]
            )


if __name__ == "__main__":
    unittest.main()
