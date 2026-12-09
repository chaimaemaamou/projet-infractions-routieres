from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime
from .database import Base

class Infraction(Base):
    __tablename__ = "infractions"

    id = Column(Integer, primary_key=True, index=True)
    # Identifiant unique de l'événement (garantit l'absence de doublons - EF04)
    event_id = Column(String, unique=True, index=True, nullable=False)
    schema_version = Column(String, default="1.0", nullable=False)
    camera_id = Column(String, index=True, nullable=False)
    track_id = Column(Integer, nullable=False)
    # Valeurs attendues : line_crossing, wrong_way, red_light
    infraction_type = Column(String, index=True, nullable=False)
    # Horodatage de détection sur le nœud Edge (UTC)
    timestamp = Column(DateTime, index=True, nullable=False)
    confidence = Column(Float, nullable=True)
    # Chemin relatif vers l'image sauvegardée dans media/ (optionnel)
    evidence_path = Column(String, nullable=True)
    # Horodatage de réception par le backend (utile pour mesurer la latence réseau)
    received_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)