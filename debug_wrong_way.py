
import cv2
import numpy as np

from src.adaptive_thresholds import adaptive_displacement
from src.video_reader import VideoReader
from detection.detector import VehicleDetector
from src.tracking import VehicleTracker
from main import prepare_for_m2


SOURCE = (
    "../datasets_download/videos_test/"
    "dataset/wrong_way/videos/wrong_way_01.mp4"
)

POLYGON = np.array([
    [122, 88],
    [170, 97],
    [190, 234],
    [12, 210]
], dtype=np.float32)

ALLOWED_DIRECTION = np.array(
    [0, 1],
    dtype=float
)

MIN_POINTS = 3
MIN_DISPLACEMENT = adaptive_displacement(360, 240)
DIRECTION_THRESHOLD = -0.60


detector = VehicleDetector(
    "yolo26n.pt",
    confidence=0.15,
    device="cpu",
    image_size=960
)

# Nouvelle configuration ByteTrack
tracker = VehicleTracker(
    track_high_thresh=0.15,
    track_low_thresh=0.10,
    new_track_thresh=0.15,
    track_buffer=30,
    match_thresh=0.85,
    fuse_score=False
)

print("\n===== NOUVELLE CONFIGURATION BYTETRACK =====")
print("High threshold : 0.15")
print("Low threshold : 0.10")
print("New track threshold : 0.15")
print("Track buffer : 30")
print("Match threshold : 0.85")
print("Fuse score : False")


with VideoReader(
    source=SOURCE,
    max_fps=15
) as reader:

    while True:

        data = reader.read()

        if data is None:
            break

        video_ms = data["video_timestamp_ms"]

        if video_ms >= 10000:
            break

        frame = data["frame"]

        packet = prepare_for_m2(
            data, 640, 480
        )

        result = detector.detect(packet)

        # Diagnostic M2
        if 5000 <= video_ms <= 7000:

            for detection in result["detections"]:

                x1, y1, x2, y2 = detection["bbox"]

                cx = (x1 + x2) / 2
                cy = y2

                inside = cv2.pointPolygonTest(
                    POLYGON,
                    (float(cx), float(cy)),
                    False
                ) >= 0

                print(
                    f"DEBUG_M2 | "
                    f"Temps={video_ms / 1000:.2f} | "
                    f"Classe={detection['class_name']} | "
                    f"Confiance={detection['confidence']:.3f} | "
                    f"Position=({cx:.1f},{cy:.1f}) | "
                    f"ROI={inside}"
                )

        # Tracking M3
        annotated_frame, vehicles = (
            tracker.process_frame(frame, result)
        )

        print(
            f"\nFRAME {result['frame_id']} | "
            f"Temps: {video_ms / 1000:.2f}s | "
            f"M2: {len(result['detections'])} | "
            f"M3: {len(vehicles)}"
        )

        for vehicle in vehicles:

            track_id = vehicle["track_id"]

            x, y = vehicle["position"]

            trajectory = vehicle["trajectory"]

            inside = cv2.pointPolygonTest(
                POLYGON,
                (float(x), float(y)),
                False
            ) >= 0

            print(
                f"ID={track_id} | "
                f"Classe={vehicle['class_name']} | "
                f"Position=({x},{y}) | "
                f"ROI={inside} | "
                f"Points={len(trajectory)}"
            )

            if not inside:

                print("  BLOCAGE: Hors ROI")
                continue

            if len(trajectory) < MIN_POINTS:

                print("  BLOCAGE: Trajectoire trop courte")
                continue

            recent = trajectory[-MIN_POINTS:]

            all_inside = all(
                cv2.pointPolygonTest(
                    POLYGON,
                    (float(p[0]), float(p[1])),
                    False
                ) >= 0
                for p in recent
            )

            start = np.array(
                recent[0],
                dtype=float
            )

            end = np.array(
                recent[-1],
                dtype=float
            )

            movement = end - start

            distance = np.linalg.norm(movement)

            if distance > 0:

                score = float(
                    np.dot(
                        movement / distance,
                        ALLOWED_DIRECTION
                    )
                )

            else:

                score = 0.0

            print(
                f"  dx={movement[0]:.2f} | "
                f"dy={movement[1]:.2f} | "
                f"Distance={distance:.2f} | "
                f"Score={score:.3f} | "
                f"Tous_points_ROI={all_inside}"
            )

            if not all_inside:

                print("  BLOCAGE: Trajectoire hors ROI")

            elif distance < MIN_DISPLACEMENT:

                print("  BLOCAGE: Deplacement insuffisant")

            elif score >= DIRECTION_THRESHOLD:

                print("  BLOCAGE: Direction non suspecte")

            else:

                print("  CANDIDAT CONTRESENS")

                x1, y1, x2, y2 = vehicle["bbox"]

                cv2.rectangle(
                    annotated_frame,
                    (x1, y1),
                    (x2, y2),
                    (0, 0, 255),
                    2
                )

                cv2.putText(
                    annotated_frame,
                    f"CANDIDAT ID:{track_id}",
                    (x1, max(15, y1 - 5)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (0, 0, 255),
                    1
                )

        cv2.polylines(
            annotated_frame,
            [POLYGON.astype(np.int32)],
            True,
            (0, 255, 255),
            2
        )

        display = cv2.resize(
            annotated_frame,
            (810, 540)
        )

        cv2.imshow(
            "Diagnostic M3 - Nouveau ByteTrack",
            display
        )

        if cv2.waitKey(100) & 0xFF == ord("q"):
            break


cv2.destroyAllWindows()

print("\n===== FIN DU DIAGNOSTIC =====")
