import cv2
import numpy as np
from pathlib import Path

WIDTH, HEIGHT = 640, 480
FPS = 20
DURATION = 6
TOTAL_FRAMES = FPS * DURATION
ROOT = Path("dataset")


def draw_car(frame, x, y):
    x, y = int(x), int(y)
    cv2.rectangle(frame, (x, y), (x + 90, y + 45), (255, 120, 0), -1)
    cv2.rectangle(frame, (x + 15, y + 5), (x + 70, y + 22), (180, 220, 255), -1)
    cv2.circle(frame, (x + 20, y + 45), 9, (20, 20, 20), -1)
    cv2.circle(frame, (x + 70, y + 45), 9, (20, 20, 20), -1)


def draw_road(frame):
    cv2.rectangle(frame, (0, 100), (WIDTH, 430), (85, 85, 85), -1)
    cv2.line(frame, (0, 265), (WIDTH, 265), (255, 255, 255), 2)
    cv2.line(frame, (0, 100), (WIDTH, 100), (255, 255, 255), 3)
    cv2.line(frame, (0, 430), (WIDTH, 430), (255, 255, 255), 3)


def draw_traffic_light(frame, color):
    cv2.rectangle(frame, (535, 25), (600, 155), (25, 25, 25), -1)
    red = (0, 0, 255) if color == "red" else (70, 70, 70)
    green = (0, 255, 0) if color == "green" else (70, 70, 70)
    cv2.circle(frame, (567, 55), 17, red, -1)
    cv2.circle(frame, (567, 120), 17, green, -1)


def create_video(category, positive):
    folder = ROOT / category
    video_folder = folder / "videos"
    image_folder = folder / "images"
    video_folder.mkdir(parents=True, exist_ok=True)
    image_folder.mkdir(parents=True, exist_ok=True)

    filename = f"{category}_{'positive' if positive else 'normal'}.avi"
    output = video_folder / filename

    writer = cv2.VideoWriter(
        str(output),
        cv2.VideoWriter_fourcc(*"MJPG"),
        FPS,
        (WIDTH, HEIGHT)
    )

    if not writer.isOpened():
        raise RuntimeError(f"Impossible de créer {output}")

    selected_frames = {0, TOTAL_FRAMES // 2, TOTAL_FRAMES - 1}

    for i in range(TOTAL_FRAMES):
        frame = np.full((HEIGHT, WIDTH, 3), 220, dtype=np.uint8)
        draw_road(frame)
        progress = i / (TOTAL_FRAMES - 1)

        if category == "wrong_way":
            cv2.arrowedLine(frame, (80, 190), (550, 190),
                            (0, 255, 0), 5, tipLength=0.04)
            x = 500 - progress * 400 if positive else 30 + progress * 400
            draw_car(frame, x, 220)

        elif category == "red_light":
            draw_traffic_light(frame, "red" if positive else "green")
            y = 155 + progress * 200 if positive else 155 + progress * 100
            draw_car(frame, 270, y)

        label = f"{category} - {'POSITIVE' if positive else 'NORMAL'}"
        cv2.putText(frame, label, (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)

        writer.write(frame)

        if i in selected_frames:
            image_name = f"{category}_{'positive' if positive else 'normal'}_{i:03d}.jpg"
            cv2.imwrite(str(image_folder / image_name), frame)

    writer.release()
    print(f"Vidéo créée : {output}")


if __name__ == "__main__":
    for category in ("wrong_way", "red_light"):
        create_video(category, True)
        create_video(category, False)

    print("\nGénération terminée : 4 vidéos et 12 images.")
