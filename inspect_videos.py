
import cv2
from pathlib import Path

folder = Path(
    "../datasets_download/videos_test/"
    "dataset/wrong_way/videos"
)

videos = sorted(folder.glob("*.mp4"))

print("Nombre de videos :", len(videos))

for video in videos:

    cap = cv2.VideoCapture(str(video))

    if not cap.isOpened():
        print("Impossible d'ouvrir :", video.name)
        continue

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    duration = round(frames / fps, 2) if fps > 0 else 0

    print("\n" + "=" * 40)
    print("Video :", video.name)
    print("Resolution :", width, "x", height)
    print("FPS :", fps)
    print("Nombre de frames :", frames)
    print("Duree :", duration, "secondes")

    cap.release()
