import json
import logging
import os
import paho.mqtt.client as mqtt
from pydantic import ValidationError

from . import crud, schemas
from .database import SessionLocal

logger = logging.getLogger(__name__)

# Paramètres configurables via variables d'environnement ou valeurs par défaut
MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "edge/infractions/alerts")

def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        logger.info(f"[MQTT] Connecté au broker {MQTT_BROKER}:{MQTT_PORT} | Abonné au topic '{MQTT_TOPIC}'")
        client.subscribe(MQTT_TOPIC, qos=1)
    else:
        logger.warning(f"[MQTT] Échec de connexion (code {reason_code})")

def on_disconnect(client, userdata, flags, reason_code, properties=None):
    logger.warning("[MQTT] Déconnecté du broker. Reconnexion automatique en cours...")

def on_message(client, userdata, msg):
    """Réceptionne un message JSON MQTT et l'enregistre dans SQLite via la même logique que HTTP"""
    db = SessionLocal()
    try:
        payload_str = msg.payload.decode("utf-8")
        data = json.loads(payload_str)
        
        # Validation stricte selon le contrat JSON v1.0
        alert = schemas.InfractionCreate(**data)
        
        # Insertion en base avec protection anti-doublon (EF04)
        _, created = crud.create_infraction(db, alert)
        if created:
            logger.info(f"[MQTT -> BDD] Nouvelle alerte enregistrée : {alert.event_id} ({alert.infraction_type})")
        else:
            logger.warning(f"[MQTT -> BDD] Doublon ignoré : {alert.event_id}")

    except json.JSONDecodeError:
        logger.error("[MQTT] Payload reçu invalide (JSON malformé)")
    except ValidationError as e:
        logger.error(f"[MQTT] Contrat JSON non respecté : {e}")
    except Exception as e:
        logger.error(f"[MQTT] Erreur interne lors du traitement : {e}")
    finally:
        db.close()

def start_mqtt_listener():
    """Démarre l'écouteur MQTT dans un thread non bloquant"""
    # Compatibilité paho-mqtt v2.x
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="m6-dashboard-receiver")
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    try:
        client.connect_async(MQTT_BROKER, MQTT_PORT, keepalive=60)
        client.loop_start()  # Lance la boucle réseau en tâche de fond
        return client
    except Exception as e:
        logger.warning(f"[MQTT] Impossible d'initialiser le client ({e}). Mode HTTP uniquement actif.")
        return None