"""Point d'entrée Windows du suivi et des règles M3."""

import argparse
import math
from pathlib import Path

from src.m2_adapter import build_config, verify_video
from src.pipeline import prepare_for_m2, run
from src.scene_config import load_scene_config

ROOT = Path(__file__).resolve().parent
DEFAULT_DETECTION = dict(confidence=.25, image_size=640, max_fps=30, tracking_profile="standard")


def parse_options(argv=None):
    parser = argparse.ArgumentParser(description="Suivi ByteTrack, contresens et franchissement au rouge")
    config = parser.add_mutually_exclusive_group()
    config.add_argument("--config", type=Path, help="Configuration de scène M3")
    config.add_argument("--m2-video", help="Identifiant du catalogue M2")
    parser.add_argument("--experimental-m2", action="store_true", help="Évaluer les règles M2 provisoires")
    parser.add_argument("--m2-raw", action="store_true", help="Lire la livraison M2 d'origine")
    parser.add_argument("--source", default=str(ROOT / "video/test_video.avi"), help="Vidéo ou index caméra")
    parser.add_argument("--model", type=Path, default=ROOT / "yolo26n.pt", help="Modèle local PyTorch ou OpenVINO")
    parser.add_argument("--width", type=int, default=640, help="Largeur du letterbox M1")
    parser.add_argument("--height", type=int, default=480, help="Hauteur du letterbox M1")
    parser.add_argument("--max-fps", type=int, help="Fréquence maximale des images analysées")
    parser.add_argument("--end-seconds", type=float, help="Fin exclusive dans la vidéo source")
    parser.add_argument("--confidence", type=float, help="Seuil de confiance YOLO")
    parser.add_argument("--image-size", type=int, help="Taille d'inférence YOLO")
    parser.add_argument("--tracking-profile", choices=("standard", "sensitive"))
    parser.add_argument("--cpu-threads", type=int, help="Nombre de threads PyTorch")
    parser.add_argument("--detection-roi", nargs=4, type=int, action="append",
                        help="Ajouter une zone d'inférence ciblée expérimentale")
    parser.add_argument("--use-config-rois", action="store_true", help="Activer les zones roi_detection du JSON M3")
    parser.add_argument("--roi-image-size", type=int, help="Taille d'inférence des zones ciblées")

    parser.add_argument("--wrong-way", action="store_true")
    parser.add_argument("--direction", nargs=2, type=float, default=[0, -1])
    zones = parser.add_mutually_exclusive_group()
    zones.add_argument("--roi", nargs=4, type=int)
    zones.add_argument("--roi-polygon", nargs="+", type=int)
    parser.add_argument("--min-displacement", type=float)
    parser.add_argument("--min-points", type=int, default=10)
    parser.add_argument("--confirmation-frames", type=int, default=5)
    parser.add_argument("--direction-threshold", type=float, default=-.75)
    parser.add_argument("--red-light", action="store_true")
    parser.add_argument("--light-a", nargs=4, type=int)
    parser.add_argument("--light-b", nargs=4, type=int)
    parser.add_argument("--stop-line", nargs=4, type=int)

    parser.add_argument("--headless", action="store_true", help="Désactiver la fenêtre OpenCV")
    parser.add_argument("--quiet", action="store_true", help="Afficher uniquement le bilan")
    parser.add_argument("--alerts", type=Path, help="Alertes enrichies JSONL")
    parser.add_argument("--mqtt-ready", type=Path, help="Événements revus au format M5, en local")
    parser.add_argument("--diagnostics", type=Path, help="Trace JSONL des règles et du suivi")
    parser.add_argument("--diagnostic-track", type=int, help="Limiter la trace à cet identifiant ByteTrack")
    parser.add_argument("--metrics", type=Path, help="Bilan et mesures par étape au format JSON")
    parser.add_argument("--annotated", type=Path, help="Écrire une vidéo annotée .mp4")
    parser.add_argument("--snapshots", type=Path, help="Dossier des captures de la première image et des alertes")
    parser.add_argument("--detect-cuts", action="store_true", help="Détecter les changements francs de plan")
    parser.add_argument("--scene-cut-ms", nargs="+", type=float, default=[],
                        help="Instants connus de changement de plan, en millisecondes")
    args = parser.parse_args(argv)

    if (args.experimental_m2 or args.m2_raw) and not args.m2_video:
        parser.error("--experimental-m2 et --m2-raw exigent --m2-video")
    if args.diagnostic_track is not None and (args.diagnostics is None or args.diagnostic_track < 0):
        parser.error("--diagnostic-track exige --diagnostics et un identifiant positif")
    if args.annotated and args.annotated.suffix.lower() != ".mp4":
        parser.error("--annotated attend un fichier .mp4")
    outputs = [path.resolve() for path in
               (args.alerts, args.mqtt_ready, args.diagnostics, args.metrics, args.annotated) if path]
    reserved = {Path(args.source).resolve(), args.model.resolve()}
    if args.config:
        reserved.add(args.config.resolve())
    if len(outputs) != len(set(outputs)) or reserved.intersection(outputs):
        parser.error("Les fichiers de sortie doivent être distincts des autres fichiers")

    try:
        scene = None
        if args.m2_video:
            scene = build_config(args.m2_video, args.experimental_m2, raw=args.m2_raw)
        elif args.config:
            scene = load_scene_config(args.config)
        if scene and scene.get("source_sha256"):
            verify_video(args.source, scene["source_sha256"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    if args.source.isdecimal() and not Path(args.source).is_file():
        args.source = int(args.source)

    configured_detection = scene["detection"] if scene else DEFAULT_DETECTION
    for key in DEFAULT_DETECTION:
        if getattr(args, key) is None:
            setattr(args, key, configured_detection[key])
    if args.use_config_rois and (not scene or not scene.get("roi_detection", {}).get("enabled")):
        parser.error("--use-config-rois exige une configuration roi_detection activée")
    if args.detection_roi and args.use_config_rois:
        parser.error("Choisir --detection-roi ou --use-config-rois")
    if args.roi_image_size is not None and (args.roi_image_size <= 0 or args.roi_image_size % 32):
        parser.error("La taille d'inférence ROI doit être un multiple positif de 32")
    if not 0 < args.confidence <= 1 or args.image_size <= 0 or args.image_size % 32:
        parser.error("Confiance YOLO ou taille d'inférence invalide")
    if min(args.width, args.height, args.max_fps) <= 0 or (args.cpu_threads is not None and args.cpu_threads < 1):
        parser.error("Dimensions, cadence ou nombre de threads invalide")
    for value in (args.end_seconds, args.min_displacement, *args.scene_cut_ms):
        if value is not None and (not math.isfinite(value) or value <= 0):
            parser.error("Durée, instant de coupure ou déplacement invalide")
    if (not 2 <= args.min_points <= 30 or args.confirmation_frames < 1
            or not -1 < args.direction_threshold < 0):
        parser.error("Paramètres de confirmation du contresens invalides")
    if args.roi_polygon is not None:
        if len(args.roi_polygon) < 6 or len(args.roi_polygon) % 2:
            parser.error("Le polygone doit contenir au moins trois couples de coordonnées")
        args.roi_polygon = list(zip(args.roi_polygon[::2], args.roi_polygon[1::2]))
    if args.red_light and not scene and not all((args.light_a, args.light_b, args.stop_line)):
        parser.error("--red-light exige --light-a, --light-b et --stop-line")
    return parser, args, scene


def main(argv=None):
    parser, args, scene = parse_options(argv)
    if args.m2_video and not args.quiet:
        print(scene["notes"])
    try:
        return run(args, scene)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"M3 : {error}\n")


if __name__ == "__main__":
    main()
