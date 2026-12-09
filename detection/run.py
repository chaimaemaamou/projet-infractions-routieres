"""Lancer depuis la racine : python -m detection.run --source video.mp4."""
import argparse
import json
from pathlib import Path
import cv2
from main import prepare_for_m2
from src.video_reader import VideoReader
from detection.detector import VehicleDetector
from detection.scene import SceneAnalyzer, draw_scene
from detection.lanes import LaneMap, draw_lanes


def main():
    parser = argparse.ArgumentParser(description="M1 + M2 : détection de véhicules")
    parser.add_argument("--source", default="dataset/red_light/videos/red_light_01.mp4")
    parser.add_argument("--model", default="yolo26n.pt")
    parser.add_argument("--camera-id", default=None)
    parser.add_argument("--scene", help="Configuration JSON du feu et de la ligne d'arrêt")
    parser.add_argument("--lanes", help="Configuration JSON des voies et de leurs sens autorisés")
    parser.add_argument("--confirm-same-view", action="store_true", help="Confirmer que la nouvelle vidéo garde la caméra, le cadrage et le sens des voies configurés")
    parser.add_argument("--preview", help="Enregistrer la dernière image annotée (nouveau fichier)")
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
    scene = SceneAnalyzer.from_file(args.scene) if args.scene else None
    if scene:
        scene.verify_source(args.source)
    lanes = LaneMap.from_file(args.lanes) if args.lanes else None
    if args.confirm_same_view and not lanes:
        parser.error('--confirm-same-view nécessite --lanes')
    if lanes:
        lanes.verify_source(args.source, args.confirm_same_view)
    camera_id = args.camera_id or (scene.config['camera_id'] if scene else lanes.config['camera_id'] if lanes else 'camera_01')
    if lanes and camera_id != lanes.config['camera_id']:
        parser.error('--camera-id différent de la configuration des voies')
    if lanes and scene and lanes.config['image_size'] != scene.config['image_size']:
        parser.error('Dimensions différentes entre les voies et la scène')
    if scene and camera_id != scene.config['camera_id']:
        parser.error("--camera-id différent de la configuration de scène")
    destination = Path(args.output)
    if destination.exists():
        parser.error("La sortie existe déjà ; choisir un nouveau --output")
    if args.preview and Path(args.preview).exists():
        parser.error("L'aperçu existe déjà ; choisir un nouveau --preview")
    destination.parent.mkdir(parents=True, exist_ok=True)
    detector = VehicleDetector(args.model, args.conf, args.device, args.image_size)
    count, elapsed = 0, 0.
    last_image = None
    # Mode x : ne pas écraser un résultat d'essai précédent.
    try:
        with destination.open("x", encoding="utf-8") as output, VideoReader(
                args.source, camera_id=camera_id, max_fps=args.max_fps) as reader:
            while not args.limit or count < args.limit:
                data = reader.read()
                if data is None:
                    break
                result = detector.detect(prepare_for_m2(data, args.width, args.height))
                if scene:
                    result.update(scene.analyze(data))
                    result['schema_version'] = 'm2-1.1'
                if lanes:
                    result.update(lanes.analyze(data, result['detections']))
                    result['schema_version'] = 'm2-1.2'
                output.write(json.dumps(result, allow_nan=False) + "\n")
                count += 1
                elapsed += result["detection_ms"]
                if not args.no_display or args.preview:
                    image = data["frame"].copy()
                    for item in result["detections"]:
                        x1, y1, x2, y2 = map(round, item["bbox"])
                        cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 0), 2)
                        cv2.putText(image, f'{item["class_name"]} {item["confidence"]:.2f}',
                                    (x1, max(15, y1-5)), cv2.FONT_HERSHEY_SIMPLEX,
                                    0.5, (0, 255, 0), 1)
                    if scene:
                        draw_scene(image, result)
                    if lanes:
                        draw_lanes(image, result)
                    last_image = image
                if not args.no_display:
                    cv2.imshow("M1 + M2 - Vehicules (q pour quitter)", image)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
    finally:
        if not args.no_display:
            cv2.destroyAllWindows()
    print(f"{count} images traitées. Résultats : {destination}")
    if args.preview and last_image is not None:
        Path(args.preview).parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(args.preview, last_image):
            raise RuntimeError("Échec de sauvegarde de l'aperçu")
    if count:
        print(f"Temps moyen détecteur : {elapsed/count:.1f} ms/image (premier appel inclus)")


if __name__ == "__main__":
    main()
