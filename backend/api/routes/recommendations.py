from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class RecommendationRequest(BaseModel):
    equipment_id: str
    context: dict = {}


@router.post("/")
def recommend(req: RecommendationRequest):
    return {"equipment_id": req.equipment_id, "recommendations": []}
