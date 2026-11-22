import time
from src.alert_sender import AlertSender

sender = AlertSender()
time.sleep(1)  # laisser le temps de se connecter

sender.envoyer({
    "event_id": "INF002",
    "camera_id": "CAM01",
    "track_id": 7,
    "infraction_type": "wrong_way",
    "timestamp": "2026-11-15T15:00:00Z",
    "confidence": 0.88
})

# Alerte volontairement invalide, pour tester la validation
sender.envoyer({
    "event_id": "INF003",
    "camera_id": "CAM01",
    "track_id": 8,
    "infraction_type": "vitesse",
    "timestamp": "2026-11-15T15:01:00Z"
})

time.sleep(1)
sender.fermer()