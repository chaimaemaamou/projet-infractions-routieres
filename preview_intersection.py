import json

import cv2

from src.infractions.multi_red_light import MultiRedLightDetector
from src.infractions.traffic_light import TrafficLightDetector


with open(
    "configs/red_light_01.json",
    encoding="utf-8"
) as file:
    config = json.load(file)

red_config = config["red_light"]

source = (
    "../datasets_download/videos_test/"
    "dataset/red_light/videos/red_light_01.mp4"
)

cap = cv2.VideoCapture(source)

success, frame = cap.read()

cap.release()

if not success:
    raise RuntimeError("Impossible de lire la video")

traffic_detector = TrafficLightDetector(
    rois=red_config["lights"]
)

lane_detector = MultiRedLightDetector(
    lanes=red_config["lanes"],
    min_displacement=red_config["min_displacement"]
)

states = traffic_detector.detect(frame)

annotated = frame.copy()

lane_detector.draw(annotated, states)

traffic_detector.draw(annotated, states)

print("Resolution :", frame.shape[1], frame.shape[0])
print("Etats des feux :", states)

cv2.namedWindow(
    "Verification configuration",
    cv2.WINDOW_NORMAL
)

cv2.resizeWindow(
    "Verification configuration",
    1100,
    620
)

cv2.imshow(
    "Verification configuration",
    annotated
)

cv2.waitKey(0)

cv2.destroyAllWindows()