import unittest

import numpy as np

from src.infractions.multi_red_light import MultiRedLightDetector


class TestMultiRedLight(unittest.TestCase):

    def setUp(self):

        self.lanes = [
            {
                "id": "voie_1",
                "polygon": [
                    [10, 10],
                    [90, 10],
                    [90, 190],
                    [10, 190]
                ],
                "stop_line": [
                    [10, 100],
                    [90, 100]
                ],
                "light_id": "Feu A"
            },
            {
                "id": "voie_2",
                "polygon": [
                    [110, 10],
                    [190, 10],
                    [190, 190],
                    [110, 190]
                ],
                "stop_line": [
                    [110, 100],
                    [190, 100]
                ],
                "light_id": "Feu B"
            }
        ]

        self.detector = MultiRedLightDetector(
            lanes=self.lanes,
            min_displacement=3
        )

    def vehicle(self, track_id, x, y):

        return {
            "track_id": track_id,
            "class_id": 2,
            "class_name": "car",
            "confidence": 0.90,
            "bbox": [
                x - 10,
                y - 20,
                x + 10,
                y
            ],
            "position": [x, y],
            "trajectory": [[x, y]]
        }

    # ==========================================
    # TEST 1 : INFRACTION VOIE 1
    # ==========================================

    def test_red_light_lane_1(self):

        states = {
            "Feu A": "red",
            "Feu B": "green"
        }

        self.detector.detect(
            [self.vehicle(1, 50, 120)],
            states
        )

        result = self.detector.detect(
            [self.vehicle(1, 50, 80)],
            states
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["lane_id"], "voie_1")
        self.assertEqual(result[0]["light_id"], "Feu A")
        self.assertEqual(result[0]["type"], "red_light")

    # ==========================================
    # TEST 2 : INFRACTION VOIE 2
    # ==========================================

    def test_red_light_lane_2(self):

        states = {
            "Feu A": "green",
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(2, 150, 120)],
            states
        )

        result = self.detector.detect(
            [self.vehicle(2, 150, 80)],
            states
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["lane_id"], "voie_2")
        self.assertEqual(result[0]["light_id"], "Feu B")

    # ==========================================
    # TEST 3 : PASSAGE AU VERT
    # ==========================================

    def test_green_light(self):

        states = {
            "Feu A": "green",
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(1, 50, 120)],
            states
        )

        result = self.detector.detect(
            [self.vehicle(1, 50, 80)],
            states
        )

        self.assertEqual(len(result), 0)

    # ==========================================
    # TEST 4 : DEUX INFRACTIONS SIMULTANEES
    # ==========================================

    def test_two_simultaneous_infractions(self):

        states = {
            "Feu A": "red",
            "Feu B": "red"
        }

        self.detector.detect(
            [
                self.vehicle(1, 50, 120),
                self.vehicle(2, 150, 120)
            ],
            states
        )

        result = self.detector.detect(
            [
                self.vehicle(1, 50, 80),
                self.vehicle(2, 150, 80)
            ],
            states
        )

        self.assertEqual(len(result), 2)

        lane_ids = {
            event["lane_id"]
            for event in result
        }

        self.assertEqual(
            lane_ids,
            {"voie_1", "voie_2"}
        )

    # ==========================================
    # TEST 5 : INDEPENDANCE DES FEUX
    # ==========================================

    def test_independent_light_states(self):

        states = {
            "Feu A": "red",
            "Feu B": "green"
        }

        self.detector.detect(
            [
                self.vehicle(1, 50, 120),
                self.vehicle(2, 150, 120)
            ],
            states
        )

        result = self.detector.detect(
            [
                self.vehicle(1, 50, 80),
                self.vehicle(2, 150, 80)
            ],
            states
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["track_id"], 1)
        self.assertEqual(result[0]["lane_id"], "voie_1")

    # ==========================================
    # TEST 6 : FEU INCONNU
    # ==========================================

    def test_unknown_light(self):

        states = {
            "Feu A": "unknown",
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(1, 50, 120)],
            states
        )

        result = self.detector.detect(
            [self.vehicle(1, 50, 80)],
            states
        )

        self.assertEqual(len(result), 0)

    # ==========================================
    # TEST 7 : FEU ABSENT
    # ==========================================

    def test_missing_light(self):

        states = {
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(1, 50, 120)],
            states
        )

        result = self.detector.detect(
            [self.vehicle(1, 50, 80)],
            states
        )

        self.assertEqual(len(result), 0)

    # ==========================================
    # TEST 8 : VEHICULE HORS DES VOIES
    # ==========================================

    def test_outside_lanes(self):

        states = {
            "Feu A": "red",
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(1, 100, 120)],
            states
        )

        result = self.detector.detect(
            [self.vehicle(1, 100, 80)],
            states
        )

        self.assertEqual(len(result), 0)

    # ==========================================
    # TEST 9 : ABSENCE DE FRANCHISSEMENT
    # ==========================================

    def test_no_crossing(self):

        states = {
            "Feu A": "red",
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(1, 50, 150)],
            states
        )

        result = self.detector.detect(
            [self.vehicle(1, 50, 120)],
            states
        )

        self.assertEqual(len(result), 0)

    # ==========================================
    # TEST 10 : SENS OPPOSE
    # ==========================================

    def test_opposite_direction(self):

        states = {
            "Feu A": "red",
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(1, 50, 80)],
            states
        )

        result = self.detector.detect(
            [self.vehicle(1, 50, 120)],
            states
        )

        self.assertEqual(len(result), 0)

    # ==========================================
    # TEST 11 : PREVENTION DES DOUBLONS
    # ==========================================

    def test_no_duplicate_alert(self):

        states = {
            "Feu A": "red",
            "Feu B": "red"
        }

        self.detector.detect(
            [self.vehicle(1, 50, 120)],
            states
        )

        first_result = self.detector.detect(
            [self.vehicle(1, 50, 80)],
            states
        )

        self.assertEqual(len(first_result), 1)

        self.detector.detect(
            [self.vehicle(1, 50, 120)],
            states
        )

        second_result = self.detector.detect(
            [self.vehicle(1, 50, 80)],
            states
        )

        self.assertEqual(len(second_result), 0)

    # ==========================================
    # TEST 12 : AUCUN VEHICULE
    # ==========================================

    def test_empty_vehicles(self):

        result = self.detector.detect(
            [],
            {
                "Feu A": "red",
                "Feu B": "red"
            }
        )

        self.assertEqual(result, [])

    # ==========================================
    # TEST 13 : AUCUNE VOIE CONFIGUREE
    # ==========================================

    def test_empty_lanes(self):

        with self.assertRaises(ValueError):

            MultiRedLightDetector(lanes=[])

    # ==========================================
    # TEST 14 : IDENTIFIANTS DUPLIQUES
    # ==========================================

    def test_duplicate_lane_id(self):

        duplicate = self.lanes[0].copy()

        with self.assertRaises(ValueError):

            MultiRedLightDetector(
                lanes=[
                    self.lanes[0],
                    duplicate
                ]
            )

    # ==========================================
    # TEST 15 : AFFICHAGE DES VOIES
    # ==========================================

    def test_draw_lanes(self):

        frame = np.zeros(
            (200, 200, 3),
            dtype=np.uint8
        )

        result = self.detector.draw(
            frame,
            {
                "Feu A": "red",
                "Feu B": "green"
            }
        )

        self.assertEqual(
            result.shape,
            (200, 200, 3)
        )

        self.assertGreater(
            np.count_nonzero(result),
            0
        )


if __name__ == "__main__":
    unittest.main()