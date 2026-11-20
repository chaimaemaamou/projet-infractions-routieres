# Ce fichier assemble l'application FastAPI, initialise la base SQLite au démarrage,
# lance l'écouteur MQTT en arrière-plan, sert les images du dossier media/ et le dashboard frontend/,
# et expose les 4 endpoints (POST /alerts, GET /events, GET /events/{event_id}, GET /stats).
import logging
from contextlib import asynccontextmanager
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from . import crud, models, schemas
from .database import engine, get_db
from .mqtt_client import start_mqtt_listener

# Journalisation basique (ENF04)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Création automatique des tables SQLite au lancement
models.Base.metadata.create_all(bind=engine)

# Gestionnaire de démarrage/arrêt pour lancer le client MQTT en arrière-plan
@asynccontextmanager
async def lifespan(app: FastAPI):
    mqtt_client = start_mqtt_listener()
    yield
    if mqtt_client:
        mqtt_client.loop_stop()
        mqtt_client.disconnect()

app = FastAPI(
    title="Edge-AI Multi-Infractions API",
    description="API de réception (HTTP & MQTT), stockage et consultation des alertes routières (Module M6)",
    version="1.0.0",
    lifespan=lifespan
)

# Autoriser le frontend à interroger l'API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rendre les images de preuve et le frontend accessibles
app.mount("/media", StaticFiles(directory="media"), name="media")
app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/", include_in_schema=False)
def serve_dashboard():
    return FileResponse("frontend/index.html")

def format_response(item: models.Infraction) -> schemas.InfractionResponse:
    return schemas.InfractionResponse(
        id=item.id,
        schema_version=item.schema_version,
        event_id=item.event_id,
        camera_id=item.camera_id,
        track_id=item.track_id,
        infraction_type=item.infraction_type,
        timestamp=item.timestamp,
        confidence=item.confidence,
        evidence_url=item.evidence_path,
        received_at=item.received_at
    )

# 1. Réception d'une alerte depuis M5 / Edge (voie HTTP)
@app.post("/api/v1/alerts", response_model=schemas.InfractionResponse)
def receive_alert(
    alert: schemas.InfractionCreate,
    response: Response,
    db: Session = Depends(get_db)
):
    infraction, created = crud.create_infraction(db, alert)
    if created:
        logger.info(f"[HTTP -> BDD] Nouvelle alerte enregistrée : {alert.event_id} ({alert.infraction_type})")
        response.status_code = status.HTTP_201_CREATED
    else:
        logger.warning(f"[HTTP -> BDD] Doublon ignoré : {alert.event_id}")
        response.status_code = status.HTTP_200_OK
    return format_response(infraction)

# 2. Liste des infractions avec filtres
@app.get("/api/v1/events", response_model=List[schemas.InfractionResponse])
def list_events(
    infraction_type: Optional[str] = None,
    camera_id: Optional[str] = None,
    date: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    items = crud.get_infractions(db, infraction_type=infraction_type, camera_id=camera_id, date=date, limit=limit)
    return [format_response(item) for item in items]

# 3. Détails complets d'une infraction spécifique
@app.get("/api/v1/events/{event_id}", response_model=schemas.InfractionResponse)
def get_event_detail(event_id: str, db: Session = Depends(get_db)):
    item = crud.get_infraction_by_event_id(db, event_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Événement '{event_id}' introuvable")
    return format_response(item)

# 4. Statistiques globales et par catégorie
@app.get("/api/v1/stats")
def get_statistics(db: Session = Depends(get_db)):
    return crud.get_stats(db)