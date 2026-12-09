
import unittest

from src.infractions.wrong_way import WrongWayDetector


class TestWrongWay(unittest.TestCase):

    def setUp(self):

        self.detector = WrongWayDetector(
            allowed_direction=(0, -1),
            min_displacement=20,
            min_points=5,
            confirmation_frames=3
        )

    def create_vehicle(self, trajectory):

        return {
            "track_id": 1,
            "class_name": "car",
            "bbox": [80, 80, 120, 150],
            "position": trajectory[-1],
            "trajectory": trajectory
        }

    # Test 1 : circulation dans le bon sens
    def test_correct_direction(self):

        vehicle = self.create_vehicle([
            [100, 200],
            [100, 190],
            [100, 180],
            [100, 170],
            [100, 160]
        ])

        for _ in range(3):

            result = self.detector.detect([vehicle])

            self.assertEqual(len(result), 0)

    # Test 2 : circulation en sens interdit
    def test_wrong_direction(self):

        result = []

        for offset in range(3):

            vehicle = self.create_vehicle([
                [100, 100 + (i + offset) * 10]
                for i in range(5)
            ])

            result = self.detector.detect([vehicle])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["type"], "wrong_way")
        self.assertEqual(result[0]["track_id"], 1)

    # Test 3 : vehicule immobile
    def test_stationary_vehicle(self):

        vehicle = self.create_vehicle([
            [100, 100],
            [100, 100],
            [100, 100],
            [100, 100],
            [100, 100]
        ])

        for _ in range(3):

            result = self.detector.detect([vehicle])

            self.assertEqual(len(result), 0)

    # Test 4 : aucune detection
    def test_empty_vehicles(self):

        result = self.detector.detect([])

        self.assertEqual(len(result), 0)

    # Test 5 : trajectoire trop courte
    def test_short_trajectory(self):

        vehicle = self.create_vehicle([
            [100, 100],
            [100, 110]
        ])

        result = self.detector.detect([vehicle])

        self.assertEqual(len(result), 0)

    # Test 6 : eviter les alertes en double
    def test_no_duplicate_alert(self):

        alerts = []

        for offset in range(6):

            vehicle = self.create_vehicle([
                [100, 100 + (i + offset) * 10]
                for i in range(5)
            ])

            alerts.extend(
                self.detector.detect([vehicle])
            )

        self.assertEqual(len(alerts), 1)

    # Test 7 : vehicule hors de la zone surveillee
    def test_outside_roi(self):

        self.detector.roi = (0, 0, 50, 50)

        for offset in range(3):

            vehicle = self.create_vehicle([
                [100, 100 + (i + offset) * 10]
                for i in range(5)
            ])

            result = self.detector.detect([vehicle])

            self.assertEqual(len(result), 0)


if __name__ == "__main__":
    unittest.main()
