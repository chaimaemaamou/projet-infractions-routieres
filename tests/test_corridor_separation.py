import unittest
import copy

from src.auto_calibration.estimator import (
    separate_corridors,
    intersection_area
)


class TestCorridorSeparation(unittest.TestCase):

    def setUp(self):

        self.lanes = [
            {
                "id": "auto_1",
                "polygon": [
                    [100, 60],
                    [175, 60],
                    [210, 230],
                    [20, 230]
                ],
                "direction": [0, 1]
            },
            {
                "id": "auto_2",
                "polygon": [
                    [160, 60],
                    [200, 60],
                    [340, 230],
                    [170, 230]
                ],
                "direction": [0, -1]
            }
        ]

    def test_initial_overlap(self):

        area = intersection_area(
            self.lanes[0]["polygon"],
            self.lanes[1]["polygon"]
        )

        self.assertGreater(area, 0)

    def test_automatic_separation(self):

        result = separate_corridors(
            self.lanes, 360, 240
        )

        area = intersection_area(
            result[0]["polygon"],
            result[1]["polygon"]
        )

        self.assertEqual(area, 0)

    def test_directions_preserved(self):

        result = separate_corridors(
            self.lanes, 360, 240
        )

        self.assertEqual(
            result[0]["direction"], [0, 1]
        )

        self.assertEqual(
            result[1]["direction"], [0, -1]
        )

    def test_lane_count_preserved(self):

        result = separate_corridors(
            self.lanes, 360, 240
        )

        self.assertEqual(len(result), 2)

    def test_original_data_preserved(self):

        original = copy.deepcopy(self.lanes)

        separate_corridors(
            self.lanes, 360, 240
        )

        self.assertEqual(
            self.lanes, original
        )

    def test_no_overlap_unchanged(self):

        lanes = [
            {
                "id": "left",
                "polygon": [
                    [10, 10], [90, 10],
                    [90, 200], [10, 200]
                ],
                "direction": [0, 1]
            },
            {
                "id": "right",
                "polygon": [
                    [120, 10], [200, 10],
                    [200, 200], [120, 200]
                ],
                "direction": [0, -1]
            }
        ]

        result = separate_corridors(
            lanes, 360, 240
        )

        self.assertEqual(result, lanes)


if __name__ == "__main__":
    unittest.main()