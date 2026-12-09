"""Lancer depuis la racine : python -m detection.run --source video.mp4."""
import argparse
import json
from pathlib import Path
import cv2
from main import prepare_for_m2
from src.video_reader import VideoReader
from detection.detector import VehicleDetector


def main():
    parser = argparse.ArgumentParser(description="M1 + M2 : détection de véhicules")
    parser.add_argument("--source", default="dataset/red_light/videos/red_light_01.mp4")
    parser.add_argument("--model", default="yolo26n.pt")
    parser.add_argument("--camera-id", default="camera_01")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--image-size", type=int, default=640, help="Résolution YOLO, multiple de 32")
    parser.add_argument("--width", type=int, default=640, help="Largeur de préparation M1")
    parser.add_argument("--height", type=int, default=480, help="Hauteur de préparation M1")
    parser.add_argument("--max-fps", type=float, default=10)
    parser.add_argument("--limit", type=int, default=0, help="0 : vidéo complète")
    parser.add_argument("--no-display", action="store_true")
    parser.add_argument("--output", default="output/m2/detections.jsonl")
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit doit être positif ou nul")
    if args.width <= 0 or args.height <= 0:
        parser.error("--width et --height doivent être positifs")
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    detector = VehicleDetector(args.model, args.conf, args.device, args.image_size)
    count, elapsed = 0, 0.
    # Mode x : ne pas écraser un résultat d'essai précédent.
    try:
        with destination.open("x", encoding="utf-8") as output, VideoReader(
                args.source, camera_id=args.camera_id, max_fps=args.max_fps) as reader:
            while not args.limit or count < args.limit:
                data = reader.read()
                if data is None:
                    break
                result = detector.detect(prepare_for_m2(data, args.width, args.height))
                output.write(json.dumps(result, allow_nan=False) + "\n")
                count += 1
                elapsed += result["detection_ms"]
                if not args.no_display:
                    image = data["frame"].copy()
                    for item in result["detections"]:
                        x1, y1, x2, y2 = map(round, item["bbox"])
                        cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 0), 2)
                        cv2.putText(image, f'{item["class_name"]} {item["confidence"]:.2f}',
                                    (x1, max(15, y1-5)), cv2.FONT_HERSHEY_SIMPLEX,
                                    0.5, (0, 255, 0), 1)
                    cv2.imshow("M1 + M2 - Vehicules (q pour quitter)", image)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
    finally:
        if not args.no_display:
            cv2.destroyAllWindows()
    print(f"{count} images traitées. Résultats : {destination}")
    if count:
        print(f"Temps moyen détecteur : {elapsed/count:.1f} ms/image (premier appel inclus)")


if __name__ == "__main__":
    main()
