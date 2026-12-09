import math
from time import perf_counter

import cv2
from datetime import datetime, timezone


class VideoReader:
    """
    Module d'acquisition vidéo pour M1.
    Lit une vidéo ou une caméra et fournit des images BGR
    accompagnées de leurs métadonnées.
    """

    def __init__(
        self,
        source,
        camera_id="camera_01",
        width=None,
        height=None,
        max_fps=None
    ):
        self.source = source
        self.camera_id = camera_id
        self.width = width
        self.height = height
        self.max_fps = max_fps

        if (width is None) != (height is None):
            raise ValueError("width et height doivent être définis ensemble.")

        if width is not None and (width <= 0 or height <= 0):
            raise ValueError("La résolution doit être positive.")

        if max_fps is not None and max_fps <= 0:
            raise ValueError("max_fps doit être positif.")

        self.capture = None
        self.frame_id = 0
        self.source_frame_id = 0
        self.fps = 0.0
        self.original_width = 0
        self.original_height = 0
        self.frame_stride = 1
        self.fps_accumulator = 0.0
        self.total_frames = 0
        self.started = None

    def open(self):
        """Ouvre la vidéo ou la caméra."""

        if self.capture is not None:
            return self

        # Chaque nouvelle ouverture démarre une nouvelle acquisition.
        self.frame_id = 0
        self.source_frame_id = 0
        self.fps_accumulator = 0.0

        self.capture = cv2.VideoCapture(self.source)

        if not self.capture.isOpened():
            self.capture.release()
            self.capture = None
            raise RuntimeError(
                f"Impossible d'ouvrir la source vidéo : {self.source}"
            )

        self.fps = self.capture.get(cv2.CAP_PROP_FPS)
        self.original_width = int(
            self.capture.get(cv2.CAP_PROP_FRAME_WIDTH)
        )
        self.original_height = int(
            self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
        )
        self.total_frames = int(
            self.capture.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        if self.fps <= 0:
            self.fps = 0.0

        self.frame_stride = 1
        self.fps_accumulator = 0.0
        self.started = perf_counter()

        return self

    def get_info(self):
        """Retourne les informations de la source."""

        return {
            "camera_id": self.camera_id,
            "fps": self.fps,
            "width": self.original_width,
            "height": self.original_height
        }

    def read(self):
        """Lit la prochaine image sélectionnée."""

        if self.capture is None:
            raise RuntimeError("La source vidéo n'est pas ouverte.")

        while True:
            success, frame = self.capture.read()

            if not success:
                if (
                    isinstance(self.source, int)
                    or self.total_frames <= 0
                ):
                    raise RuntimeError(
                        "Échec de lecture du flux vidéo ou de la caméra."
                    )

                if self.source_frame_id >= self.total_frames:
                    return None

                raise RuntimeError(
                    "La lecture de la vidéo a échoué avant sa fin prévue."
                )

            current_source_id = self.source_frame_id
            self.source_frame_id += 1

            if (
                self.max_fps is not None
                and self.fps > 0
                and self.max_fps < self.fps
            ):
                self.fps_accumulator += self.max_fps

                if self.fps_accumulator < self.fps:
                    continue

                self.fps_accumulator -= self.fps

            video_timestamp_ms = self.capture.get(
                cv2.CAP_PROP_POS_MSEC
            )
            if isinstance(self.source, int):
                video_timestamp_ms = (perf_counter() - self.started) * 1000
            elif (not math.isfinite(video_timestamp_ms) or video_timestamp_ms < 0
                  or (video_timestamp_ms == 0 and current_source_id > 0)):
                if self.fps <= 0:
                    raise RuntimeError("Horodatage vidéo et fréquence source indisponibles.")
                video_timestamp_ms = current_source_id * 1000 / self.fps

            if self.width is not None:
                frame = cv2.resize(
                    frame, (self.width, self.height)
                )

            height, width = frame.shape[:2]

            timestamp = datetime.now(
                timezone.utc
            ).isoformat(timespec="milliseconds").replace(
                "+00:00", "Z"
            )

            result = {
                "frame": frame,
                "frame_id": self.frame_id,
                "source_frame_id": current_source_id,
                "camera_id": self.camera_id,
                "timestamp": timestamp,
                "video_timestamp_ms": video_timestamp_ms,
                "width": width,
                "height": height,
                "fps": self.fps
            }

            self.frame_id += 1
            return result

    def release(self):
        """Libère les ressources vidéo."""

        if self.capture is not None:
            self.capture.release()
            self.capture = None

    def __enter__(self):
        return self.open()

    def __exit__(self, exc_type, exc_value, traceback):
        self.release()
