from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

router = APIRouter()


class PredictionRequest(BaseModel):
    equipment_id: str
    features: dict = {}


@router.post("/failure")
def predict_failure(req: PredictionRequest):
    return {"equipment_id": req.equipment_id, "failure_probability": 0.0, "status": "ok"}


@router.post("/rul")
def estimate_rul(req: PredictionRequest):
    return {"equipment_id": req.equipment_id, "remaining_useful_life_hours": None}


@router.post("/anomaly")
def detect_anomaly(req: PredictionRequest):
    return {"equipment_id": req.equipment_id, "is_anomaly": False, "score": 0.0}
