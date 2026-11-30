from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter()


class SensorReading(BaseModel):
    equipment_id: str
    temperature: Optional[float] = None
    vibration: Optional[float] = None
    pressure: Optional[float] = None
    energy: Optional[float] = None
    timestamp: Optional[str] = None


@router.get("/", response_model=List[SensorReading])
def list_readings():
    return []


@router.post("/")
def ingest(reading: SensorReading):
    return {"received": reading.model_dump()}
