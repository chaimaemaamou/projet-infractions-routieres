
import cv2

VIDEO_PATH = (
    "../datasets_download/videos_test/"
    "dataset/red_light/videos/red_light_01.mp4"
)

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError("Impossible d'ouvrir la video")

ret, frame = cap.read()
cap.release()

if not ret:
    raise RuntimeError("Impossible de lire la frame")

height, width = frame.shape[:2]

print("Resolution originale :", width, "x", height)

scale = min(1100 / width, 650 / height, 1.0)

display = cv2.resize(
    frame,
    (int(width * scale), int(height * scale))
)

points = []


def mouse_callback(event, x, y, flags, param):

    if event == cv2.EVENT_LBUTTONDOWN:

        original_x = int(x * width / display.shape[1])
        original_y = int(y * height / display.shape[0])

        points.append((original_x, original_y))

        print(
            f"Point {len(points)} : "
            f"({original_x}, {original_y})"
        )

        cv2.circle(display, (x, y), 4, (0, 255, 255), -1)

        cv2.putText(
            display,
            str(len(points)),
            (x + 5, y - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2
        )

        cv2.imshow("Calibration", display)


cv2.imshow("Calibration", display)

cv2.setMouseCallback("Calibration", mouse_callback)

print("Clique sur les points demandes.")
print("Appuie sur Q pour terminer.")

while True:
    if cv2.waitKey(20) & 0xFF == ord("q"):
        break

cv2.destroyAllWindows()

print("Coordonnees finales :", points)
