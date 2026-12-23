"""HTTP and WebSocket interface of the digital twin. The plant itself is in ``plant.py``."""

import asyncio
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import config
from backend.audit import log, recent
from backend.data.generator import BASELINES, EQUIPMENT, PULL, TEMPERATURE_LIMIT, VIBRATION_LIMIT, WEAR_EFFECT
from backend.datasets import cwru, ims
from backend.db import pg
from backend.db.store import create_store
from backend.health_index import compute_health_index
from backend.iot import mqtt_ingestion
from backend.model_registry import list_models, register_model
from backend.planning import STOP_HOURS
from backend.plant import Plant
from backend.quality import assess_history
from backend.report import generate_report
from backend.security import COOKIE, SESSION_SECONDS, Access, load_keys, require, same_origin
from backend.streaming.event_bus import create_bus

logger = logging.getLogger(__name__)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND = os.path.join(ROOT, "frontend")
REAL_DATA = os.path.join(ROOT, "data", "real")
OPEN_PATHS = {"/api/health", "/api/session"}  # everything else under /api needs a role

SCENARIOS = {
    "overheat": {"temperature_delta": 18, "vibration_delta": 0.5, "degradation_delta": 0.05},
    "bearing_wear": {"temperature_delta": 4, "vibration_delta": 3.0, "pressure_delta": -0.5, "degradation_delta": 0.15},
    "energy_spike": {"temperature_delta": 2, "vibration_delta": 0.2, "energy_delta": 12},
    "cooling_failure": {"temperature_delta": 22, "vibration_delta": 1.0, "pressure_delta": -1.0, "degradation_delta": 0.1},
}

# ---------- state ----------
store = create_store(
    backend=config.NEXUS_STORE_BACKEND,
    maxlen=config.NEXUS_STORE_MAXLEN,
    influx_config={
        "url": config.INFLUX_URL,
        "token": config.INFLUX_TOKEN,
        "org": config.INFLUX_ORG,
        "bucket": config.INFLUX_BUCKET,
    },
)
bus = create_bus(
    backend=config.NEXUS_EVENT_BUS,
    bootstrap_servers=config.KAFKA_BOOTSTRAP_SERVERS,
    topic=config.KAFKA_TOPIC,
)
plant = Plant(store, fault_rate=config.NEXUS_SIM_FAULT_RATE)
access = Access(load_keys())
clients = set()
start_time = time.time()


# ---------- live loop ----------
async def broadcast(payload):
    text = json.dumps(payload)
    for ws in list(clients):
        try:
            await ws.send_text(text)
        except Exception:  # the browser left: whatever the error, this client is gone
            clients.discard(ws)


async def live():
    last_drift = None
    last_alert = 0.0
    while True:
        try:
            plant.tick()
            drift = plant.drift.check()
            if drift["status"] != last_drift and drift["status"] in ("warning", "drift"):
                log("system", "drift_detected", "plant", drift)
            last_drift = drift["status"]
            new_alerts = [a for a in plant.alerts if a["ts"] > last_alert]
            if new_alerts:
                last_alert = new_alerts[0]["ts"]
            for alert in new_alerts:
                if alert["type"] in ("REPAIRED", "STOP_DUE"):
                    log("system", alert["type"].lower(), alert["equipment_id"])
            payload = {
                "type": "tick",
                "ts": time.time(),
                "data": plant.snapshot(),
                "stops": plant.planned_stops(),
                "alerts": new_alerts,
                "drift": drift,
            }
            bus.publish({k: payload[k] for k in ("type", "ts", "data", "alerts")})
            await broadcast(payload)
        except Exception:
            logger.exception("live tick failed")  # one bad tick must not stop the twin
        await asyncio.sleep(1.0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    plant.train()
    register_model("anomaly_per_machine", "2.0", "production", {
        "alert_level": {e: round(d.threshold, 3) for e, d in plant.models.anomaly.items()}
    })
    register_model("remaining_life_from_sensors", "2.0", "production", {
        "margin_hours": {e: round(m.margin, 1) for e, m in plant.models.life.items()}
    })
    for _ in range(30):
        plant.tick()

    # MQTT messages arrive on another thread; the plant only changes on this one
    event_loop = asyncio.get_running_loop()
    stop_mqtt = mqtt_ingestion.start_ingestion(
        lambda reading: event_loop.call_soon_threadsafe(plant.receive, reading),
        config.MQTT_BROKER, config.MQTT_PORT, config.MQTT_TOPIC,
    )
    task = asyncio.create_task(live())
    yield
    task.cancel()
    stop_mqtt()
    bus.close()


app = FastAPI(title="NEXUS Industrial Digital Twin", version="2.0.0", lifespan=lifespan)


# ---------- access ----------
@app.middleware("http")
async def check_access(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api"):
        if request.method not in ("GET", "HEAD") and not same_origin(request):
            return JSONResponse({"detail": "calls from another site are refused"}, status_code=403)
        if path not in OPEN_PATHS:
            role = access.role(request)
            if role is None and not access.keys:
                return JSONResponse(
                    {"detail": "no key is configured, so only this computer may call the API; set NEXUS_API_KEY"},
                    status_code=403,
                )
            if role is None:
                return JSONResponse({"detail": "a valid key is required"}, status_code=401)
            request.state.role = role
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    # the refused value is left out: it may be a key, or a NaN that JSON cannot carry
    return JSONResponse({"detail": [{k: e[k] for k in ("loc", "msg", "type")} for e in error.errors()]}, status_code=422)


class SessionRequest(BaseModel):
    key: str


# The routes that read or change the plant are ``async`` on purpose: they run on
# the same thread as the live loop, so nothing changes under them.
@app.post("/api/session")
async def open_session(body: SessionRequest, request: Request):
    """Trade a key for a session cookie, for the browser."""
    role = access.role_of_key(body.key)
    if role is None:
        raise HTTPException(status_code=401, detail="unknown key")
    response = JSONResponse({"role": role})
    response.set_cookie(
        COOKIE, access.open_session(role), max_age=SESSION_SECONDS,
        httponly=True, samesite="strict", secure=request.url.scheme == "https",
    )
    return response


@app.get("/api/security/status")
async def security_status(request: Request):
    return {"api_key_enabled": bool(access.keys), "role": request.state.role}


def known(equipment_id: str):
    if equipment_id not in EQUIPMENT:
        raise HTTPException(status_code=404, detail="unknown equipment")
    return equipment_id


# ---------- live state ----------
@app.get("/api/health")
async def health():
    return {"status": "healthy", "uptime": round(time.time() - start_time, 1)}


@app.get("/api/equipment")
async def list_equipment():
    return EQUIPMENT


@app.get("/api/machines")
async def machines():
    """What does not change: healthy levels, limits, and the error margin of each model."""
    return {
        "limits": {"temperature": TEMPERATURE_LIMIT, "vibration": VIBRATION_LIMIT},
        "machines": {
            e: {"healthy": BASELINES[e], "margin_hours": round(plant.models.life[e].margin)} for e in EQUIPMENT
        },
    }


@app.get("/api/trace")
async def trace():
    """Recent hours of every machine: the four signals, the hours left and the risk."""
    return {e: list(rows) for e, rows in plant.trace.items()}


@app.get("/api/snapshot")
async def snapshot():
    return plant.snapshot()


@app.get("/api/history/{equipment_id}")
async def get_history(equipment_id: str = Depends(known), limit: int = Query(120, ge=1, le=300)):
    return list(plant.history[equipment_id])[-limit:]


@app.get("/api/predictions/{equipment_id}")
async def get_prediction(equipment_id: str = Depends(known)):
    return (plant.state.get(equipment_id) or {}).get("prediction", {})


@app.get("/api/diagnosis/{equipment_id}")
async def get_diagnosis(equipment_id: str = Depends(known)):
    return (plant.state.get(equipment_id) or {}).get("diagnosis", [])


@app.get("/api/sensor-health/{equipment_id}")
async def get_sensor_health(equipment_id: str = Depends(known)):
    return (plant.state.get(equipment_id) or {}).get("sensor_health", {})


@app.get("/api/recommendations/{equipment_id}")
async def get_recommendations(equipment_id: str = Depends(known)):
    return {"equipment_id": equipment_id, "recommendations": plant.recommendations(equipment_id)}


@app.get("/api/health-index")
async def health_index_all(window: int = Query(15, ge=1, le=300)):
    return {e: compute_health_index(plant.history[e], window=window) for e in EQUIPMENT}


@app.get("/api/health-index/{equipment_id}")
async def health_index(equipment_id: str = Depends(known), window: int = Query(15, ge=1, le=300)):
    return compute_health_index(plant.history[equipment_id], window=window)


@app.get("/api/alerts")
async def get_alerts(limit: int = Query(40, ge=1, le=100)):
    return list(plant.alerts)[:limit]


@app.get("/api/maintenance")
async def maintenance():
    return plant.maintenance()


@app.get("/api/energy")
async def energy_summary():
    return plant.energy()


@app.get("/api/drift")
async def get_drift():
    return plant.drift.check()


@app.get("/api/data-quality")
async def data_quality(expected_interval: float = Query(1.0, gt=0)):
    return assess_history(plant.raw_history, expected_interval=expected_interval)


@app.get("/api/report")
async def get_report():
    return {"report": generate_report(plant.snapshot(), list(plant.alerts), plant.drift.check(),
                                      plant.maintenance(), plant.energy())}


@app.get("/api/storage/status")
async def storage_status():
    return {
        "store": store.status(),
        "event_bus": bus.status(),
        "postgres": pg.status(),
        "imputation": plant.imputer.status(),
        "mqtt": mqtt_ingestion.status,
        "sources": {e: plant.source(e) for e in EQUIPMENT},
    }


@app.get("/api/storage/history/{equipment_id}")
def get_stored_history(equipment_id: str = Depends(known), limit: int = Query(120, ge=1, le=20000)):
    return {"equipment_id": equipment_id, "readings": store.query(equipment_id, limit)}


# ---------- what-if ----------
class SimRequest(BaseModel):
    equipment_id: Optional[str] = None
    temperature_delta: float = Field(0.0, ge=-100, le=100, allow_inf_nan=False)
    vibration_delta: float = Field(0.0, ge=-20, le=20, allow_inf_nan=False)
    pressure_delta: float = Field(0.0, ge=-20, le=20, allow_inf_nan=False)
    energy_delta: float = Field(0.0, ge=-200, le=200, allow_inf_nan=False)
    degradation_delta: float = Field(0.0, ge=0, le=1, allow_inf_nan=False)


def shift_of(body: SimRequest):
    """The lasting change of each signal."""
    # extra wear is not a sensor: translate it into what the sensors would show
    wear = {s: body.degradation_delta * effect / PULL for s, effect in WEAR_EFFECT.items()}
    return {
        "temperature": body.temperature_delta + wear["temperature"],
        "vibration": body.vibration_delta + wear["vibration"],
        "pressure": body.pressure_delta,
        "energy": body.energy_delta,
    }


def simulated(body: SimRequest):
    targets = [known(body.equipment_id)] if body.equipment_id else EQUIPMENT
    results = {e: plant.what_if(e, shift_of(body)) for e in targets}
    return {e: r for e, r in results.items() if r}


@app.post("/api/simulate", dependencies=[Depends(require("simulate"))])
async def simulate(body: SimRequest):
    return simulated(body)


@app.get("/api/scenarios")
async def list_scenarios():
    return [
        {"name": name, "params": params, "shift": shift_of(SimRequest(**params))}
        for name, params in SCENARIOS.items()
    ]


@app.post("/api/scenarios/{name}/run", dependencies=[Depends(require("simulate"))])
async def run_scenario(name: str):
    if name not in SCENARIOS:
        raise HTTPException(status_code=404, detail="unknown scenario")
    return simulated(SimRequest(**SCENARIOS[name]))


@app.get("/api/sim/faults")
async def sim_faults():
    return {"fault_rate": plant.simulator.fault_rate, "imputation": plant.imputer.status()}


class FaultRateRequest(BaseModel):
    rate: float = Field(0.0, ge=0, le=1, allow_inf_nan=False)


@app.post("/api/sim/faults")
async def set_sim_faults(body: FaultRateRequest, role: str = Depends(require("simulate"))):
    rate = plant.simulator.set_fault_rate(body.rate)
    log(role, "set_fault_rate", "simulator", {"rate": rate})
    return {"fault_rate": rate}


# ---------- stops ----------
def stops():
    return {"stop_hours": STOP_HOURS, "stops": plant.planned_stops()}


@app.get("/api/stops")
async def get_stops():
    return stops()


class StopRequest(BaseModel):
    in_hours: int = Field(ge=0, le=20000)


@app.put("/api/stops/{equipment_id}")
async def plan_stop(body: StopRequest, equipment_id: str = Depends(known), role: str = Depends(require("plan"))):
    plant.plan_stop(equipment_id, body.in_hours)
    log(role, "plan_stop", equipment_id, {"in_hours": body.in_hours})
    return stops()


@app.delete("/api/stops/{equipment_id}")
async def cancel_stop(equipment_id: str = Depends(known), role: str = Depends(require("plan"))):
    plant.cancel_stop(equipment_id)
    log(role, "cancel_stop", equipment_id)
    return stops()


@app.post("/api/stops/suggest")
async def place_all_stops(role: str = Depends(require("plan"))):
    """Plan every stop at the latest safe moment, one machine at a time."""
    suggested = plant.suggested_stops()
    for equipment_id, in_hours in suggested.items():
        plant.plan_stop(equipment_id, in_hours)
    log(role, "plan_all_stops", "plant", suggested)
    return stops()


# ---------- administration ----------
@app.post("/api/reset")
async def reset(role: str = Depends(require("reset"))):
    plant.reset()
    log(role, "reset", "plant")
    return {"status": "reset"}


@app.get("/api/audit")
def get_audit(limit: int = Query(50, ge=1, le=500)):
    return recent(limit)


@app.get("/api/model-registry")
def get_registry():
    return list_models()


# ---------- results on real recordings ----------
@lru_cache(maxsize=None)
def _benchmark(name):
    evaluate, filename = {
        "cwru": (cwru.evaluate, "cwru_features.csv"),
        "ims": (ims.evaluate, "ims_features.csv"),
    }[name]
    return evaluate(os.path.join(REAL_DATA, filename))


@app.get("/api/benchmarks/cwru")
def benchmark_cwru():
    return _benchmark("cwru")


@app.get("/api/benchmarks/ims")
def benchmark_ims():
    return _benchmark("ims")


# ---------- WebSocket ----------
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    if access.role(ws) is None or not same_origin(ws):
        await ws.close(code=1008)  # policy violation
        return
    await ws.accept()
    try:
        await ws.send_text(json.dumps({"type": "snapshot", "data": plant.snapshot(), "stops": plant.planned_stops()}))
        clients.add(ws)
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)


# ---------- static frontend ----------
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/")
async def index():
    return FileResponse(os.path.join(FRONTEND, "index.html"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host=config.API_HOST, port=config.API_PORT)
