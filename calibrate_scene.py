
import argparse
import cv2
import numpy as np


parser = argparse.ArgumentParser()

parser.add_argument(
    "--source",
    required=True
)

parser.add_argument(
    "--seconds",
    type=float,
    default=0
)

args = parser.parse_args()

cap = cv2.VideoCapture(args.source)

if not cap.isOpened():
    raise RuntimeError("Impossible d'ouvrir la video")

cap.set(
    cv2.CAP_PROP_POS_MSEC,
    args.seconds * 1000
)

ret, frame = cap.read()
cap.release()

if not ret:
    raise RuntimeError("Impossible de lire la frame")

height, width = frame.shape[:2]

scale = min(
    1100 / width,
    650 / height
)

display_width = int(width * scale)
display_height = int(height * scale)

base = cv2.resize(
    frame,
    (display_width, display_height)
)

points = []

window_name = "Calibration ROI polygonale"


def to_display(point):

    x, y = point

    return (
        int(x * display_width / width),
        int(y * display_height / height)
    )


def mouse_callback(event, x, y, flags, param):

    if event == cv2.EVENT_LBUTTONDOWN:

        original_x = min(
            width - 1,
            int(x * width / display_width)
        )

        original_y = min(
            height - 1,
            int(y * height / display_height)
        )

        points.append(
            (original_x, original_y)
        )

        print(
            f"Point {len(points)} :",
            original_x,
            original_y
        )

    elif event == cv2.EVENT_RBUTTONDOWN:

        if points:
            removed = points.pop()
            print("Point supprime :", removed)


print("\n===== CALIBRATION =====")
print("Resolution :", width, "x", height)
print("Clic gauche : ajouter un point")
print("Clic droit : supprimer le dernier point")
print("R : recommencer")
print("S : valider le polygone")
print("Q : quitter")

cv2.namedWindow(
    window_name,
    cv2.WINDOW_AUTOSIZE
)

cv2.setMouseCallback(
    window_name,
    mouse_callback
)

while True:

    display = base.copy()

    display_points = [
        to_display(point)
        for point in points
    ]

    for index, point in enumerate(display_points):

        cv2.circle(
            display,
            point,
            5,
            (0, 255, 255),
            -1
        )

        cv2.putText(
            display,
            f"P{index + 1}",
            (point[0] + 8, point[1] - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2
        )

    if len(display_points) >= 2:

        polygon = np.array(
            display_points,
            dtype=np.int32
        )

        cv2.polylines(
            display,
            [polygon],
            len(display_points) >= 3,
            (0, 255, 0),
            2
        )

    cv2.imshow(window_name, display)

    key = cv2.waitKey(20) & 0xFF

    if key == ord("r"):

        points.clear()
        print("Calibration reinitialisee")

    elif key == ord("s"):

        if len(points) < 3:

            print("Ajouter au moins trois points")
            continue

        if cv2.contourArea(
            np.array(points, dtype=np.float32)
        ) <= 0:

            print("Polygone invalide")
            continue

        coordinates = " ".join(
            f"{x} {y}"
            for x, y in points
        )

        print("\n===== ROI VALIDEE =====")
        print("Points :", points)
        print("--roi-polygon", coordinates)

        break

    elif key == ord("q"):

        break

cv2.destroyAllWindows()
