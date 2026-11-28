import logging
from datetime import datetime, timezone

# Valeurs du champ "type" produites par les détecteurs de M3
# -> valeurs du contrat JSON v1.0
TYPES_M3 = {
    "red_light": "red_light",
    "wrong_way": "wrong_way",
    "line_crossing": "line_crossing",
}
PREFIXES = {"red_light": "RL", "wrong_way": "WW", "line_crossing": "LC"}


def _instant_utc(instant=None):
    """Retourne un datetime UTC (maintenant si instant est None)."""
    if instant is None:
        return datetime.now(timezone.utc)
    if instant.tzinfo is None:
        return instant.replace(tzinfo=timezone.utc)
    return instant.astimezone(timezone.utc)


class AlertAdapter:
    """Convertit les infractions de M3 en alertes du contrat JSON v1.0
    et les envoie avec AlertSender."""

    def __init__(self, sender, camera_id="CAM01"):
        self.sender = sender
        self.camera_id = camera_id

    def convertir(self, infraction, instant=None):
        type_m3 = infraction.get("type")
        infraction_type = TYPES_M3.get(type_m3)
        if infraction_type is None:
            raise ValueError(f"Type M3 inconnu : {type_m3}")

        instant = _instant_utc(instant)
        track_id = int(infraction["track_id"])  # KeyError si absent

        event_id = (f"{PREFIXES[infraction_type]}-{self.camera_id}-"
                    f"{instant.strftime('%Y%m%dT%H%M%S%f')}-{track_id}")

        alerte = {
            "event_id": event_id,
            "camera_id": self.camera_id,
            "track_id": track_id,
            "infraction_type": infraction_type,
            "timestamp": instant.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if infraction.get("confidence") is not None:
            alerte["confidence"] = float(infraction["confidence"])
        return alerte

    def publier(self, infractions, instant=None):
        """Envoie une liste d'infractions (retour de detect()).
        Retourne le nombre d'alertes envoyées."""
        envoyees = 0
        for infraction in infractions:
            try:
                alerte = self.convertir(infraction, instant)
            except (ValueError, KeyError, TypeError) as e:
                logging.error("Infraction ignorée : %s", e)
                continue
            if self.sender.envoyer(alerte) is not None:
                envoyees += 1
        return envoyees