from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

# Les 3 catégories normalisées imposées par la section 4.2 du cahier des charges
InfractionCategory = Literal["line_crossing", "wrong_way", "red_light"]

class InfractionCreate(BaseModel):
    schema_version: str = Field(default="1.0", example="1.0")
    event_id: str = Field(..., min_length=1, example="INF001")
    camera_id: str = Field(..., min_length=1, example="CAM01")
    track_id: int = Field(..., ge=0, example=12)
    infraction_type: InfractionCategory = Field(..., example="red_light")
    timestamp: datetime = Field(..., example="2026-11-08T14:30:00Z")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, example=0.95)
    # Champ optionnel si M3/M5 envoie une preuve image encodée en Base64
    evidence_image: Optional[str] = Field(
        None, 
        description="Image JPEG/PNG encodée en Base64 (avec ou sans préfixe data:image/...)"
    )

class InfractionResponse(BaseModel):
    id: int
    schema_version: str
    event_id: str
    camera_id: str
    track_id: int
    infraction_type: str
    timestamp: datetime
    confidence: Optional[float] = None
    evidence_url: Optional[str] = None
    received_at: datetime

    class Config:
        from_attributes = True