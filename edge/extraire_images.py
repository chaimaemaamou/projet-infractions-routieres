"""M4 : extrait 6 images autour d'un instant pour verifier visuellement une infraction."""
import sys

import cv2
import numpy as np

video = sys.argv[1]
centres = [float(s) for s in sys.argv[2:]]
if not centres:
    sys.exit("Usage : python edge\\extraire_images.py VIDEO SECONDE [SECONDE ...]")
cap = cv2.VideoCapture(video)
if not cap.isOpened():
    sys.exit("Video introuvable : " + video)
stem = video.replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]

for centre in centres:
    tuiles = []
    for decalage in (-1.0, -0.5, 0.0, 0.5, 1.0, 1.5):
        t = max(0.0, centre + decalage)
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, image = cap.read()
        if not ok:
            image = np.zeros((360, 640, 3), np.uint8)
        else:
            h, w = image.shape[:2]
            image = cv2.resize(image, (640, int(h * 640 / w)))
        cv2.putText(image, f"{t:.2f} s", (10, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
        tuiles.append(image)
    hmin = min(t.shape[0] for t in tuiles)
    tuiles = [t[:hmin] for t in tuiles]
    planche = np.vstack([np.hstack(tuiles[:3]), np.hstack(tuiles[3:])])
    sortie = f"docs/preuves/verif_{stem}_{int(centre * 1000)}ms.png"
    cv2.imwrite(sortie, planche)
    print("Image creee :", sortie)
cap.release()