import time
from datetime import datetime, timezone
from src.alert_sender import AlertSender

sender = AlertSender(broker="192.168.1.7")
time.sleep(1)

compteur = 1
try:
    while True:
        sender.envoyer({
            "event_id": f"TEST{compteur:03d}",
            "camera_id": "CAM01",
            "track_id": compteur,
            "infraction_type": "line_crossing",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "confidence": 0.9
        })
        compteur += 1
        time.sleep(3)
except KeyboardInterrupt:
    sender.fermer()
    print("Arrêt")