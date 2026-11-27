
import cv2

from src.infractions.traffic_light import (
    TrafficLightDetector
)

VIDEO_PATH = (
    "../datasets_download/videos_test/"
    "dataset/red_light/videos/red_light_01.mp4"
)

rois = {
    "Feu A": (749, 22, 764, 78),
    "Feu B": (896, 45, 912, 99)
}

detector = TrafficLightDetector(rois)

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError("Impossible d'ouvrir la video")

frame_id = 0
previous_states = {}

while True:

    ret, frame = cap.read()

    if not ret:
        break

    frame_id += 1

    states = detector.detect(frame)

    if states != previous_states:

        timestamp = cap.get(cv2.CAP_PROP_POS_MSEC)

        print(
            f"Frame {frame_id} | "
            f"Temps: {timestamp / 1000:.2f}s | "
            f"{states}"
        )

        previous_states = states.copy()

    annotated = detector.draw(frame.copy(), states)

    cv2.line(
        annotated,
        (94, 403),
        (1170, 469),
        (0, 255, 255),
        2
    )

    for index, (light_id, state) in enumerate(
        states.items()
    ):

        color = {
            "red": (0, 0, 255),
            "yellow": (0, 255, 255),
            "green": (0, 255, 0),
            "unknown": (180, 180, 180)
        }[state]

        cv2.putText(
            annotated,
            f"{light_id}: {state.upper()}",
            (20, 80 + index * 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            color,
            2
        )

    display = cv2.resize(annotated, (960, 540))

    cv2.imshow("Test detection feux", display)

    key = cv2.waitKey(40) & 0xFF

    if key == ord("q"):
        break

    if key == ord("p"):
        cv2.waitKey(0)

cap.release()
cv2.destroyAllWindows()
