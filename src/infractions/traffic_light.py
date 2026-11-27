
import cv2
import numpy as np


class TrafficLightDetector:

    def __init__(self, rois, min_pixels=5):

        self.rois = rois
        self.min_pixels = min_pixels

    def detect_color(self, frame, roi):

        x1, y1, x2, y2 = roi

        height, width = frame.shape[:2]

        if not (0 <= x1 < x2 <= width
                and 0 <= y1 < y2 <= height):
            return "unknown"

        crop = frame[y1:y2, x1:x2]

        if crop.size == 0:
            return "unknown"

        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)

        # Rouge : deux intervalles HSV
        red_mask1 = cv2.inRange(
            hsv,
            np.array([0, 90, 100]),
            np.array([12, 255, 255])
        )

        red_mask2 = cv2.inRange(
            hsv,
            np.array([165, 90, 100]),
            np.array([179, 255, 255])
        )

        red_mask = cv2.bitwise_or(
            red_mask1, red_mask2
        )

        # Orange / jaune
        yellow_mask = cv2.inRange(
            hsv,
            np.array([13, 100, 130]),
            np.array([35, 255, 255])
        )

        # Vert
        green_mask = cv2.inRange(
            hsv,
            np.array([36, 70, 100]),
            np.array([95, 255, 255])
        )

        scores = {
            "red": cv2.countNonZero(red_mask),
            "yellow": cv2.countNonZero(yellow_mask),
            "green": cv2.countNonZero(green_mask)
        }

        color = max(scores, key=scores.get)

        ranked = sorted(
            scores.values(), reverse=True
        )

        if ranked[0] < self.min_pixels:
            return "unknown"

        if ranked[0] < 1.3 * ranked[1]:
            return "unknown"

        return color

    def detect(self, frame):

        states = {}

        for light_id, roi in self.rois.items():

            states[light_id] = self.detect_color(
                frame, roi
            )

        return states

    def draw(self, frame, states):

        colors = {
            "red": (0, 0, 255),
            "yellow": (0, 255, 255),
            "green": (0, 255, 0),
            "unknown": (180, 180, 180)
        }

        for light_id, roi in self.rois.items():

            x1, y1, x2, y2 = roi

            state = states.get(light_id, "unknown")

            color = colors[state]

            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                color,
                2
            )

            cv2.putText(
                frame,
                f"{light_id}: {state.upper()}",
                (max(0, x1 - 30), y2 + 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                2
            )

        return frame
