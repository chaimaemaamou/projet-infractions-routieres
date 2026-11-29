import json
import logging
import threading
from datetime import datetime

import paho.mqtt.client as mqtt

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

TYPES_VALIDES = {"line_crossing", "wrong_way", "red_light"}
CHAMPS_OBLIGATOIRES = {"event_id", "camera_id", "track_id",
                       "infraction_type", "timestamp"}


class AlertSender:
    def __init__(self, broker="localhost", port=1883,
                 topic="edge/infractions/alerts"):
        self.topic = topic
        self._en_attente = {}          # mid -> event_id
        self._lock = threading.Lock()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_publish = self._on_publish
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.client.connect_async(broker, port)
        self.client.loop_start()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        logging.info("Connecté au broker : %s", reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        logging.warning("Déconnecté du broker : %s (reconnexion auto)",
                        reason_code)

    def _on_publish(self, client, userdata, mid, reason_code, properties):
        with self._lock:
            event_id = self._en_attente.pop(mid, "?")
        logging.info("Alerte %s LIVRÉE au broker", event_id)

    @staticmethod
    def valider(alerte):
        """Lève ValueError si l'alerte ne respecte pas le contrat JSON v1.0."""
        manquants = CHAMPS_OBLIGATOIRES - alerte.keys()
        if manquants:
            raise ValueError(f"Champs manquants : {sorted(manquants)}")

        for champ in ("event_id", "camera_id"):
            valeur = alerte[champ]
            if not isinstance(valeur, str) or not valeur.strip():
                raise ValueError(f"{champ} doit être un texte non vide")

        track_id = alerte["track_id"]
        if (isinstance(track_id, bool) or not isinstance(track_id, int)
                or track_id < 0):
            raise ValueError("track_id doit être un entier >= 0")

        if alerte["infraction_type"] not in TYPES_VALIDES:
            raise ValueError(
                f"Type d'infraction invalide : {alerte['infraction_type']}")

        ts = alerte["timestamp"]
        if not isinstance(ts, str) or not ts.endswith("Z"):
            raise ValueError(
                "timestamp doit être un texte UTC se terminant par Z "
                "(ex. 2026-11-17T18:17:27Z)")
        try:
            datetime.fromisoformat(ts[:-1] + "+00:00")
        except ValueError:
            raise ValueError(f"timestamp mal formé : {ts}")

        confidence = alerte.get("confidence")
        if confidence is not None:
            if (isinstance(confidence, bool)
                    or not isinstance(confidence, (int, float))
                    or not 0.0 <= confidence <= 1.0):
                raise ValueError("confidence doit être un nombre entre 0 et 1")

        evidence = alerte.get("evidence_image")
        if evidence is not None and not isinstance(evidence, str):
            raise ValueError("evidence_image doit être un texte (Base64)")

    def envoyer(self, alerte):
        try:
            self.valider(alerte)
            alerte.setdefault("schema_version", "1.0")
            with self._lock:
                info = self.client.publish(
                    self.topic, json.dumps(alerte), qos=1)
                self._en_attente[info.mid] = alerte["event_id"]
            logging.info("Alerte %s en attente d'envoi", alerte["event_id"])
            return info
        except ValueError as e:
            logging.error("Alerte rejetée : %s", e)
            return None

    def fermer(self):
        self.client.loop_stop()
        self.client.disconnect()