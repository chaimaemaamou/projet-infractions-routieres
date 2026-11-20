#Ce fichier contient les fonctions qui interrogent SQLite : vérification anti-doublon (event_id), sauvegarde de l'image Base64 dans media/, filtrage des événements et calcul des statistiques.
import base64
import os
from datetime import datetime
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session
from . import models, schemas

MEDIA_DIR = "media"
os.makedirs(MEDIA_DIR, exist_ok=True)

def save_evidence_image(event_id: str, base64_str: Optional[str]) -> Optional[str]:
    """Décode une image Base64 et la sauvegarde dans media/<event_id>.jpg"""
    if not base64_str:
        return None
    try:
        # Supprimer le préfixe 'data:image/jpeg;base64,' s'il est présent
        if "," in base64_str:
            base64_str = base64_str.split(",", 1)[1]
        image_data = base64.b64decode(base64_str)
        filename = f"{event_id}.jpg"
        filepath = os.path.join(MEDIA_DIR, filename)
        with open(filepath, "wb") as f:
            f.write(image_data)
        return f"/media/{filename}"
    except Exception:
        return None

def get_infraction_by_event_id(db: Session, event_id: str):
    return db.query(models.Infraction).filter(models.Infraction.event_id == event_id).first()

def create_infraction(db: Session, alert: schemas.InfractionCreate):
    """Enregistre l'alerte en évitant les doublons (EF04)"""
    existing = get_infraction_by_event_id(db, alert.event_id)
    if existing:
        return existing, False  # False = déjà existant (pas de doublon créé)

    evidence_url = save_evidence_image(alert.event_id, alert.evidence_image)

    db_infraction = models.Infraction(
        schema_version=alert.schema_version,
        event_id=alert.event_id,
        camera_id=alert.camera_id,
        track_id=alert.track_id,
        infraction_type=alert.infraction_type,
        timestamp=alert.timestamp,
        confidence=alert.confidence,
        evidence_path=evidence_url
    )
    db.add(db_infraction)
    db.commit()
    db.refresh(db_infraction)
    return db_infraction, True  # True = nouvel enregistrement créé

def get_infractions(
    db: Session,
    infraction_type: Optional[str] = None,
    camera_id: Optional[str] = None,
    date: Optional[str] = None,
    limit: int = 100
):
    """Récupère la liste filtrée des infractions (EF06)"""
    query = db.query(models.Infraction)
    if infraction_type:
        query = query.filter(models.Infraction.infraction_type == infraction_type)
    if camera_id:
        query = query.filter(models.Infraction.camera_id == camera_id)
    if date:
        # Filtre sur le jour exact au format YYYY-MM-DD
        query = query.filter(func.date(models.Infraction.timestamp) == date)
    return query.order_by(models.Infraction.timestamp.desc()).limit(limit).all()

def get_stats(db: Session):
    """Calcule les totaux globaux et par catégorie"""
    total = db.query(models.Infraction).count()
    by_type_rows = (
        db.query(models.Infraction.infraction_type, func.count(models.Infraction.id))
        .group_by(models.Infraction.infraction_type)
        .all()
    )
    by_type = {"line_crossing": 0, "wrong_way": 0, "red_light": 0}
    for inf_type, count in by_type_rows:
        by_type[inf_type] = count

    by_camera_rows = (
        db.query(models.Infraction.camera_id, func.count(models.Infraction.id))
        .group_by(models.Infraction.camera_id)
        .all()
    )
    by_camera = {cam: count for cam, count in by_camera_rows}

    return {
        "total_infractions": total,
        "by_type": by_type,
        "by_camera": by_camera
    }