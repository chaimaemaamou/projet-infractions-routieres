import unittest
from unittest.mock import patch

import numpy as np

from src.display import draw_vehicle
from src.roi_detection import ROIDetector
from src.vehicle_class import VehicleClass


def detection(class_id, name, confidence, bbox=None):
    return dict(class_id=class_id, class_name=name, confidence=confidence, bbox=bbox or [10, 10, 30, 40])


CAR = detection(2, "car", .78)
TRUCK = detection(7, "truck", .82)
BUS = detection(5, "bus", .81)


class VehicleClassTests(unittest.TestCase):
    def test_vehicle_overlay_uses_detection_score_without_vehicle_type(self):
        frame = np.zeros((180, 240, 3), np.uint8)
        vehicle = dict(track_id=8, position=[45, 100], bbox=[20, 50, 70, 100],
                       class_name="truck", raw_class_name="car", confidence=.73,
                       class_status="confirmed", class_confidence=.84)
        with patch("src.display.label", return_value=(0, 0, 90, 20)) as draw_label:
            draw_vehicle(frame, vehicle, {}, [])
            draw_vehicle(frame, dict(vehicle, class_status="uncertain"), {8: {"wrong_way"}}, [])
        texts = [call.args[1] for call in draw_label.call_args_list]
        self.assertEqual(texts, ["#8 0.73", "#8 0.73 | CONTRESENS"])

    def test_isolated_truck_prediction_keeps_confirmed_car_and_its_score(self):
        history = VehicleClass()
        first = history.observe(CAR)
        self.assertEqual(first["class_status"], "pending")
        self.assertIsNone(first["class_id"])
        for _ in range(VehicleClass.MIN_OBSERVATIONS - 2):
            history.observe(CAR)
        self.assertEqual(history.observe(CAR)["class_name"], "car")
        observed = history.observe(TRUCK)
        self.assertEqual(observed["class_name"], "car")
        self.assertAlmostEqual(observed["class_confidence"], CAR["confidence"])

    def test_sustained_unambiguous_evidence_can_correct_a_type(self):
        history = VehicleClass()
        for _ in range(VehicleClass.MIN_OBSERVATIONS):
            history.observe(CAR)
        for _ in range(VehicleClass.WINDOW):
            result = history.observe(BUS)
        self.assertEqual(result["class_name"], "bus")
        self.assertEqual(result["class_id"], 5)

    def test_four_early_truck_predictions_do_not_label_the_bus(self):
        history = VehicleClass()
        predictions = [detection(7, "truck", score) for score in (.34, .38, .37, .34)]
        predictions.extend(detection(5, "bus", score) for score in (.36, .51, .48, .64, .63, .56))
        classes = [history.observe(prediction)["class_name"] for prediction in predictions]
        self.assertEqual(classes, ["unknown"] * 9 + ["bus"])

    def test_ambiguous_and_weak_predictions_preserve_unknown(self):
        history = VehicleClass()
        for prediction in [CAR, TRUCK, BUS] * 4:
            result = history.observe(prediction)
        self.assertEqual(result["class_status"], "uncertain")
        self.assertIsNone(result["class_id"])
        self.assertIsNone(result["class_confidence"])
        for _ in range(VehicleClass.WINDOW):
            result = history.observe(detection(7, "truck", .17))
        self.assertEqual(result["class_name"], "unknown")

    def test_roi_preserves_competing_type_for_same_box_and_never_changes_geometry(self):
        roi = ROIDetector(None, ())
        neighbor = detection(5, "bus", .76, [34, 10, 54, 40])
        [box, other] = roi.merge_detections([CAR, TRUCK, TRUCK, neighbor])
        self.assertEqual(box["bbox"], TRUCK["bbox"])
        self.assertEqual(box["confidence"], TRUCK["confidence"])
        self.assertEqual({d["class_name"] for d in box["class_evidence"]}, {"car", "truck"})
        self.assertEqual(len(other["class_evidence"]), 1)
        self.assertNotIn("class_evidence", TRUCK)
        history = VehicleClass()
        for _ in range(VehicleClass.MIN_OBSERVATIONS):
            result = history.observe(box)
        self.assertEqual(result["class_status"], "uncertain")
