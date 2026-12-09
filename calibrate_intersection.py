import argparse

import cv2
import numpy as np


def main():

    parser = argparse.ArgumentParser(
        description="Calibration des intersections"
    )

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

    success, frame = cap.read()

    cap.release()

    if not success:
        raise RuntimeError("Impossible de lire l'image")

    height, width = frame.shape[:2]

    scale = min(
        1200 / width,
        650 / height,
        1.0
    )

    display_width = int(width * scale)
    display_height = int(height * scale)

    window = "Calibration intersection"

    points = []
    saved_elements = []

    mode = "polygon"

    print("\n===== CALIBRATION INTERSECTION =====")

    print(f"Resolution originale : {width} x {height}")

    print("\nCOMMANDES :")
    print("P : Polygone de voie")
    print("L : Ligne d'arret")
    print("F : Rectangle de feu")
    print("Clic gauche : Ajouter un point")
    print("Clic droit : Supprimer le dernier point")
    print("S : Sauvegarder les coordonnees")
    print("R : Effacer la selection actuelle")
    print("X : Effacer tous les elements")
    print("Q : Quitter")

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

            if mode in ("line", "light") and len(points) >= 2:
                print("Deux points deja selectionnes")
                return

            points.append(
                (original_x, original_y)
            )

            print(
                f"Point {len(points)} : "
                f"({original_x}, {original_y})"
            )

        elif event == cv2.EVENT_RBUTTONDOWN:

            if points:
                removed = points.pop()
                print("Point supprime :", removed)

    def draw_element(image, element_mode, element_points, color):

        for point in element_points:

            cv2.circle(
                image,
                tuple(point),
                5,
                color,
                -1
            )

        if element_mode == "polygon":

            if len(element_points) >= 2:

                polygon = np.array(
                    element_points,
                    dtype=np.int32
                )

                cv2.polylines(
                    image,
                    [polygon],
                    len(element_points) >= 3,
                    color,
                    2
                )

        elif element_mode == "line":

            if len(element_points) == 2:

                cv2.arrowedLine(
                    image,
                    tuple(element_points[0]),
                    tuple(element_points[1]),
                    color,
                    3,
                    tipLength=0.04
                )

        elif element_mode == "light":

            if len(element_points) == 2:

                cv2.rectangle(
                    image,
                    tuple(element_points[0]),
                    tuple(element_points[1]),
                    color,
                    2
                )

    cv2.namedWindow(
        window,
        cv2.WINDOW_AUTOSIZE
    )

    cv2.setMouseCallback(
        window,
        mouse_callback
    )

    try:

        while True:

            annotated = frame.copy()

            for element in saved_elements:

                draw_element(
                    annotated,
                    element["mode"],
                    element["points"],
                    element["color"]
                )

            colors = {
                "polygon": (0, 255, 0),
                "line": (0, 255, 255),
                "light": (255, 0, 255)
            }

            draw_element(
                annotated,
                mode,
                points,
                colors[mode]
            )

            for index, point in enumerate(points):

                cv2.putText(
                    annotated,
                    str(index + 1),
                    (point[0] + 7, point[1] - 7),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    colors[mode],
                    2
                )

            display = cv2.resize(
                annotated,
                (display_width, display_height)
            )

            cv2.rectangle(
                display,
                (5, 5),
                (min(500, display_width - 1), 70),
                (0, 0, 0),
                -1
            )

            cv2.putText(
                display,
                f"Mode : {mode.upper()}",
                (15, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (255, 255, 255),
                2
            )

            cv2.putText(
                display,
                "P: voie | L: ligne | F: feu | S: sauver",
                (15, 55),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )

            cv2.imshow(
                window,
                display
            )

            key = cv2.waitKey(20) & 0xFF

            if key == ord("q"):
                break

            elif key == ord("p"):
                mode = "polygon"
                points.clear()
                print("\nMode POLYGONE")

            elif key == ord("l"):
                mode = "line"
                points.clear()
                print("\nMode LIGNE D'ARRET")

            elif key == ord("f"):
                mode = "light"
                points.clear()
                print("\nMode FEU")

            elif key == ord("r"):
                points.clear()
                print("Selection effacee")

            elif key == ord("x"):
                points.clear()
                saved_elements.clear()
                print("Tous les elements effaces")

            elif key == ord("s"):

                if mode == "polygon":

                    if len(points) < 3:
                        print("Minimum trois points")
                        continue

                    polygon = np.array(
                        points,
                        dtype=np.int32
                    )

                    if cv2.contourArea(polygon) <= 0:
                        print("Polygone invalide")
                        continue

                    coordinates = [
                        list(point)
                        for point in points
                    ]

                    print("\nPOLYGON =", coordinates)

                elif mode == "line":

                    if len(points) != 2:
                        print("Deux points necessaires")
                        continue

                    if points[0] == points[1]:
                        print("Ligne invalide")
                        continue

                    coordinates = [
                        list(point)
                        for point in points
                    ]

                    print("\nSTOP_LINE =", coordinates)

                elif mode == "light":

                    if len(points) != 2:
                        print("Deux points necessaires")
                        continue

                    x1 = min(points[0][0], points[1][0])
                    y1 = min(points[0][1], points[1][1])

                    x2 = max(points[0][0], points[1][0])
                    y2 = max(points[0][1], points[1][1])

                    if x1 == x2 or y1 == y2:
                        print("Rectangle invalide")
                        continue

                    coordinates = [x1, y1, x2, y2]

                    print("\nLIGHT_ROI =", coordinates)

                saved_elements.append({
                    "mode": mode,
                    "points": points.copy(),
                    "color": colors[mode]
                })

                points.clear()

    finally:

        cv2.destroyAllWindows()

        print("\nCalibration terminee")


if __name__ == "__main__":
    main()
