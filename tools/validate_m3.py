"""Exécute la matrice vidéo locale via le véritable point d'entrée M3."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
WORKSPACE = PROJECT.parent


def find_media(relative):
    for root in (PROJECT, WORKSPACE / "datasets_download/videos_test", WORKSPACE):
        candidate = root / relative
        if candidate.is_file():
            return candidate
    return PROJECT / relative


def dataset_video(video_id):
    category = video_id.rsplit("_", 1)[0]
    return find_media(Path("dataset") / category / "videos" / (video_id + ".mp4"))


def m2(video_id, *extra):
    return ("--m2-video", video_id, "--experimental-m2", *extra)


RED = "red_light_01"
WRONG = "wrong_way_02"
MATRIX = {
    "red_light_01": (dataset_video(RED), m2(RED), True),
    "red_light_01_raw": (dataset_video(RED), m2(RED, "--m2-raw"), False),
    "red_light_01_legacy": (dataset_video(RED), ("--config", "configs/red_light_01.json"), False),
    "red_light_01_safe": (dataset_video(RED), ("--m2-video", RED), False),
    "red_light_02": (dataset_video("red_light_02"), m2("red_light_02"), True),
    "red_light_02_legacy": (dataset_video("red_light_02"), ("--config", "configs/red_light_02.json"), False),
    "red_light_03": (dataset_video("red_light_03"), m2("red_light_03"), False),
    "wrong_way_01": (dataset_video("wrong_way_01"), m2("wrong_way_01"), True),
    "wrong_way_01_targeted": (dataset_video("wrong_way_01"), m2("wrong_way_01", "--use-config-rois",
                                                              "--end-seconds", "12"), True),
    "wrong_way_01_legacy": (dataset_video("wrong_way_01"), ("--config", "configs/wrong_way_01.json"), True),
    "wrong_way_02": (dataset_video(WRONG), m2(WRONG), True),
    "wrong_way_02_legacy": (dataset_video(WRONG), ("--config", "configs/wrong_way_02.json"), True),
    "wrong_way_03": (dataset_video("wrong_way_03"), ("--m2-video", "wrong_way_03"), True),
    "nouvelle_video": (find_media("videos_test/nouvelle_video.mp4"),
                       ("--config", "configs/nouvelle_video.json"), False),
    "wsd_2": (find_media("videos_reconstituees/wsd_2.mp4"), (), False),
    "trafic": (find_media("trafic.mp4"), (), True),
    "test_video": (PROJECT / "video/test_video.avi", (), False),
    "demo_6_videos": (find_media("output/demo_6_videos.mp4"),
                      ("--max-fps", "5", "--scene-cut-ms", "8360", "26230", "121930", "180190", "238860"),
                      False),
}
BENCHMARK = {
    "red_640": (dataset_video(RED), m2(RED), False),
    "red_480": (dataset_video(RED), m2(RED, "--image-size", "480"), False),
    "red_320": (dataset_video(RED), m2(RED, "--image-size", "320"), False),
    "red_conf10": (dataset_video(RED), m2(RED, "--confidence", ".10"), False),
    "red_5fps": (dataset_video(RED), m2(RED, "--max-fps", "5"), False),
    "wrong_960_sensitive": (dataset_video(WRONG), m2(WRONG, "--end-seconds", "16"), False),
    "wrong_960_standard": (dataset_video(WRONG), m2(WRONG, "--end-seconds", "16",
                                                    "--tracking-profile", "standard"), False),
    "wrong_640_sensitive": (dataset_video(WRONG), m2(WRONG, "--end-seconds", "16", "--image-size", "640"), False),
    "night_conf05": (dataset_video("wrong_way_03"), ("--m2-video", "wrong_way_03",
                                                    "--confidence", ".05", "--end-seconds", "12"), False),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", choices=("matrix", "benchmark"), default="matrix")
    parser.add_argument("--output", type=Path, default=PROJECT / "output/validation")
    parser.add_argument("--case", nargs="+")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()
    if args.threads < 1 or args.repeats < 1:
        parser.error("Threads et répétitions doivent être positifs")
    cases = MATRIX if args.group == "matrix" else BENCHMARK
    selected = args.case or tuple(cases)
    if set(selected) - cases.keys():
        parser.error("Cas inconnu : " + ", ".join(sorted(set(selected) - cases.keys())))
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ, PYTHONIOENCODING="utf-8")
    environment.setdefault("YOLO_CONFIG_DIR", str(root))
    failures = []
    for repeat in range(args.repeats):
        for name in selected:
            source, options, annotate = cases[name]
            prefix = name if args.repeats == 1 else f"{name}_{repeat + 1}"
            command = [sys.executable, "main.py", "--source", str(source),
                       "--cpu-threads", str(args.threads), "--headless", "--quiet",
                       "--metrics", str(root / (prefix + ".metrics.json")),
                       "--alerts", str(root / (prefix + ".alerts.jsonl")), *options]
            if args.group == "matrix":
                command.extend(["--detect-cuts", "--snapshots", str(root / (prefix + "_preuves")),
                                "--diagnostics", str(root / (prefix + ".trace.jsonl"))])
            if annotate:
                command.extend(["--annotated", str(root / (prefix + ".annotated.mp4"))])
            log = root / (prefix + ".log")
            with log.open("w", encoding="utf-8") as stream:
                result = subprocess.run(command, cwd=PROJECT, env=environment, stdout=stream,
                                        stderr=subprocess.STDOUT, check=False)
            if result.returncode:
                failures.append(prefix)
            print(f"{prefix} | code {result.returncode} | {log}", flush=True)
    if failures:
        sys.exit("Échecs : " + ", ".join(failures))


if __name__ == "__main__":
    main()
