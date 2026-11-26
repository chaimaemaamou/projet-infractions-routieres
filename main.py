from src.tracking import VehicleTracker
import argparse
import cv2

from src.video_reader import VideoReader
from src.preprocessing import letterbox_frame


def prepare_for_m2(data, width, height):
    """Prépare le paquet M2 en conservant les proportions."""
    result = dict(data)
    result["frame"], result["preprocessing"] = letterbox_frame(
        data["frame"], width, height
    )
    result["height"], result["width"] = result["frame"].shape[:2]
    return result


def main():
    parser = argparse.ArgumentParser(description="M1 - Acquisition vidéo")
    parser.add_argument("--source", default="video/test_video.avi")
    parser.add_argument("--camera", type=int,
                        help="Index caméra ; remplace --source si fourni")
    parser.add_argument("--camera-id", default="camera_01")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--max-fps", type=float, default=10)
    parser.add_argument("--no-display", action="store_true")
    args = parser.parse_args()
    tracker = VehicleTracker("../yolo11n.pt")

    source = args.camera if args.camera is not None else args.source

    try:
        with VideoReader(source, camera_id=args.camera_id,
                         max_fps=args.max_fps) as reader:
            while True:
                data = reader.read()
                if data is None:
                    if not args.no_display:
                        print("Fin de la vidéo. Appuie sur une touche pour fermer.")
                        cv2.waitKey(0)
                    break

                packet = prepare_for_m2(data, args.width, args.height)
                annotated_frame = tracker.process_frame(packet["frame"])
                # M2 recevra ce paquet ; aucun modèle IA n'est lancé ici.
                print(
                    "Frame:", packet["frame_id"],
                    "| Source:", packet["source_frame_id"],
                    "| Camera:", packet["camera_id"],
                    "| UTC:", packet["timestamp"],
                    "| Size:", packet["width"], "x", packet["height"]
                )

                if not args.no_display:
                    cv2.imshow("M1 + M3 - Tracking", annotated_frame)
                    if cv2.waitKey(100) & 0xFF == ord("q"):
                        break
    finally:
        if not args.no_display:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
