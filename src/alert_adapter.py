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


def _vers_utc(valeur):
    """datetime, texte ISO 8601 ou nombre (secondes epoch) -> datetime UTC.
    Retourne None si la valeur est absente ou illisible."""
    if valeur is None:
        return None
    try:
        if isinstance(valeur, datetime):
            dt = valeur
        elif isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
            return datetime.fromtimestamp(valeur, tz=timezone.utc)
        elif isinstance(valeur, str):
            dt = datetime.fromisoformat(valeur.strip().replace("Z", "+00:00"))
        else:
            return None
    except (ValueError, OverflowError, OSError):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class AlertAdapter:
    """Convertit les infractions de M3 en alertes du contrat JSON v1.0
    et les envoie avec AlertSender."""

    def __init__(self, sender, camera_id="CAM01"):
        self.sender = sender
        self.camera_id = camera_id          # valeur par défaut

    def convertir(self, infraction, instant=None):
        type_m3 = infraction.get("type")
        infraction_type = TYPES_M3.get(type_m3)
        if infraction_type is None:
            raise ValueError(f"Type M3 inconnu : {type_m3}")

        # Priorité : instant fourni > timestamp de l'infraction > heure actuelle
        instant = (_vers_utc(instant)
                   or _vers_utc(infraction.get("timestamp"))
                   or datetime.now(timezone.utc))
        camera_id = infraction.get("camera_id") or self.camera_id
        track_id = int(infraction["track_id"])  # KeyError si absent

        event_id = (f"{PREFIXES[infraction_type]}-{camera_id}-"
                    f"{instant.strftime('%Y%m%dT%H%M%S%f')}-{track_id}")

        alerte = {
            "event_id": event_id,
            "camera_id": str(camera_id),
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