#script Python indépendant qui génère des alertes aléatoires conformes au contrat JSON (avec des event_id uniques, des track_id, les 3 types d'infractions, l'heure UTC actuelle et une image de test quelconque) et les envoie toutes les 3 secondes à ton API POST /api/v1/alerts.
#Ce script remplace temporairement les membres M1, M2, M3 et M5 sur ton ordinateur.
import base64
import random
import time
import uuid
from datetime import datetime, timezone
import requests

API_URL = "http://127.0.0.1:8000/api/v1/alerts"

# Données simulées conformes au contrat d'interface (Section 4.2)
CAMERAS = ["CAM01", "CAM02", "CAM03"]
INFRACTIONS = ["line_crossing", "wrong_way", "red_light"]

# Petite image JPEG valide minimale encodée en Base64 (pour tester l'affichage des preuves)
SAMPLE_BASE64_IMAGE = (
    "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////"
    "////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/"
    "aAAgBAQABPxA="
)

def generate_mock_alert(event_num: int) -> dict:
    """Génère un payload JSON identique à celui que produiront M3 et M5."""
    return {
        "schema_version": "1.0",
        "event_id": f"INF-{datetime.now().strftime('%H%M%S')}-{event_num:03d}",
        "camera_id": random.choice(CAMERAS),
        "track_id": random.randint(1, 50),
        "infraction_type": random.choice(INFRACTIONS),
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "confidence": round(random.uniform(0.75, 0.99), 2),
        # Envoie une preuve image 80% du temps pour tester les deux cas dans le Dashboard
        "evidence_image": SAMPLE_BASE64_IMAGE if random.random() > 0.2 else None
    }

def run_simulation(interval_seconds: int = 3):
    print(f"Démarrage du simulateur Edge -> Envoi vers {API_URL} toutes les {interval_seconds}s")
    print("Appuie sur Ctrl + C pour arrêter.\n")
    
    counter = 1
    try:
        while True:
            payload = generate_mock_alert(counter)
            try:
                response = requests.post(API_URL, json=payload, timeout=5)
                if response.status_code == 201:
                    print(f"[201 CREATED] Alerte envoyée : {payload['event_id']} | {payload['infraction_type']} | {payload['camera_id']}")
                elif response.status_code == 200:
                    print(f"[200 OK - DOUBLON] Ignorée : {payload['event_id']}")
                else:
                    print(f"[ERREUR {response.status_code}] {response.text}")
            except requests.exceptions.ConnectionError:
                print("[ERREUR RÉSEAU] Impossible de joindre le serveur FastAPI. Est-il bien démarré ?")
            
            counter += 1
            time.sleep(interval_seconds)
    except KeyboardInterrupt:
        print("\nSimulation arrêtée proprement.")

if __name__ == "__main__":
    run_simulation(interval_seconds=3)