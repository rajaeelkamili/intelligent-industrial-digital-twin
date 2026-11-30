from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class SimulationRequest(BaseModel):
    scenario: str
    parameters: dict = {}


@router.post("/")
def run_simulation(req: SimulationRequest):
    return {"scenario": req.scenario, "result": {}, "status": "simulated"}
