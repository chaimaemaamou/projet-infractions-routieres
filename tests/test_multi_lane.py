import unittest
import numpy as np

from src.infractions.multi_lane import MultiLaneDetector


class TestMultiLane(unittest.TestCase):

    def setUp(self):

        self.lanes = [
            {
                "id": "voie_1",
                "polygon": [
                    (10, 10),
                    (90, 10),
                    (90, 190),
                    (10, 190)
                ],
                "direction": (0, 1)
            },
            {
                "id": "voie_2",
                "polygon": [
                    (110, 10),
                    (190, 10),
                    (190, 190),
                    (110, 190)
                ],
                "direction": (0, -1)
            }
        ]

        self.detector = MultiLaneDetector(
            lanes=self.lanes,
            min_displacement=5,
            min_points=3,
            confirmation_frames=1,
            direction_threshold=-0.75
        )

    def make_vehicle(self, track_id, trajectory):

        x, y = trajectory[-1]

        return {
            "track_id": track_id,
            "class_id": 2,
            "class_name": "car",
            "confidence": 0.90,
            "bbox": [x - 5, y - 10, x + 5, y],
            "position": [x, y],
            "trajectory": [
                list(point)
                for point in trajectory
            ]
        }

    # Test 1 : circulation normale voie 1
    def test_correct_direction_lane_1(self):

        vehicle = self.make_vehicle(
            1,
            [(50, 30), (50, 50), (50, 70)]
        )

        result = self.detector.detect([vehicle])

        self.assertEqual(len(result), 0)

    # Test 2 : circulation normale voie 2
    def test_correct_direction_lane_2(self):

        vehicle = self.make_vehicle(
            2,
            [(150, 90), (150, 70), (150, 50)]
        )

        result = self.detector.detect([vehicle])

        self.assertEqual(len(result), 0)

    # Test 3 : contresens voie 1
    def test_wrong_way_lane_1(self):

        vehicle = self.make_vehicle(
            3,
            [(50, 90), (50, 70), (50, 50)]
        )

        result = self.detector.detect([vehicle])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["lane_id"], "voie_1")
        self.assertEqual(result[0]["type"], "wrong_way")

    # Test 4 : contresens voie 2
    def test_wrong_way_lane_2(self):

        vehicle = self.make_vehicle(
            4,
            [(150, 30), (150, 50), (150, 70)]
        )

        result = self.detector.detect([vehicle])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["lane_id"], "voie_2")

    # Test 5 : deux infractions simultanees
    def test_two_simultaneous_infractions(self):

        vehicle_1 = self.make_vehicle(
            5,
            [(50, 90), (50, 70), (50, 50)]
        )

        vehicle_2 = self.make_vehicle(
            6,
            [(150, 30), (150, 50), (150, 70)]
        )

        result = self.detector.detect([
            vehicle_1,
            vehicle_2
        ])

        self.assertEqual(len(result), 2)

        self.assertEqual(
            {item["lane_id"] for item in result},
            {"voie_1", "voie_2"}
        )

    # Test 6 : vehicule hors des voies
    def test_outside_all_lanes(self):

        vehicle = self.make_vehicle(
            7,
            [(100, 90), (100, 70), (100, 50)]
        )

        result = self.detector.detect([vehicle])

        self.assertEqual(len(result), 0)

    # Test 7 : aucune alerte dupliquee
    def test_no_duplicate_alert(self):

        vehicle = self.make_vehicle(
            8,
            [(50, 90), (50, 70), (50, 50)]
        )

        first = self.detector.detect([vehicle])
        second = self.detector.detect([vehicle])

        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 0)

    # Test 8 : aucun vehicule
    def test_empty_vehicles(self):

        result = self.detector.detect([])

        self.assertEqual(len(result), 0)

    # Test 9 : aucune voie configuree
    def test_empty_lanes(self):

        with self.assertRaises(ValueError):
            MultiLaneDetector(lanes=[])

    # Test 10 : identifiants dupliques
    def test_duplicate_lane_id(self):

        lanes = [
            self.lanes[0],
            self.lanes[0]
        ]

        with self.assertRaises(ValueError):
            MultiLaneDetector(lanes=lanes)

    # Test 11 : changement de voie
    def test_lane_change(self):

        vehicle = self.make_vehicle(
            9,
            [(50, 30), (100, 50), (150, 70)]
        )

        result = self.detector.detect([vehicle])

        self.assertEqual(len(result), 0)

    # Test 12 : affichage des voies
    def test_draw_lanes(self):

        frame = np.zeros(
            (200, 200, 3),
            dtype=np.uint8
        )

        result = self.detector.draw(frame)

        self.assertEqual(
            result.shape,
            (200, 200, 3)
        )

        self.assertTrue(np.any(result != 0))


if __name__ == "__main__":
    unittest.main()