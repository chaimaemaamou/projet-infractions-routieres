import random
import time
from datetime import datetime, timezone
from src.alert_sender import AlertSender

sender = AlertSender(
    broker="broker.hivemq.com",
    port=1883,
    topic="ensa/marrakech/ghita/alerts"
)
time.sleep(1)  # Laisse le temps à la connexion MQTT de s'établir

TYPES = ["line_crossing", "wrong_way", "red_light"]
CAMERAS = ["CAM01", "CAM02", "CAM03"]

print("Simulation M5 (AlertSender réel) démarrée -> Ctrl+C pour arrêter")
compteur = 1
try:
    while True:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        alerte = {
            "event_id": f"M5-SIM-{datetime.now().strftime('%H%M%S')}-{compteur:03d}",
            "camera_id": random.choice(CAMERAS),
            "track_id": random.randint(1, 50),
            "infraction_type": random.choice(TYPES),
            "timestamp": now,
            "confidence": round(random.uniform(0.75, 0.99), 2)
        }
        sender.envoyer(alerte)
        compteur += 1
        time.sleep(3)
except KeyboardInterrupt:
    sender.fermer()
    print("Simulation M5 arrêtée proprement.")