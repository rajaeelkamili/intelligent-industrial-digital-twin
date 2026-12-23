import asyncio
import json
import os
import time
from collections import deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional, Dict

from backend.config import API_HOST, API_PORT
from backend.config import (
    INFLUX_URL,
    INFLUX_TOKEN,
    INFLUX_ORG,
    INFLUX_BUCKET,
    KAFKA_BOOTSTRAP_SERVERS,
    KAFKA_TOPIC,
    NEXUS_STORE_BACKEND,
    NEXUS_STORE_MAXLEN,
    NEXUS_EVENT_BUS,
)
from backend.data.generator import (
    EQUIPMENT,
    TEMPERATURE_LIMIT,
    VIBRATION_LIMIT,
    TelemetryGenerator,
    healthy_readings,
)
from backend.ml.models import ModelManager
from backend.ml.fault_diagnosis import diagnose
from backend.sensor_health import SensorHealthMonitor
from backend.replay import ReplayController
from backend.model_registry import register_model, list_models
from backend.drift import DriftMonitor
from backend.security import check_key, role_allowed, API_KEY
from backend.report import generate_report
from backend.datasets.generic import load_csv, evaluate_dataset
from backend.datasets.cwru import evaluate as eval_cwru
from backend.datasets.ims import evaluate_rul as eval_ims_rul
from backend.iot.mqtt_ingestion import start_ingestion
from backend.audit import log, recent
from backend.evaluation import classification_metrics, regression_metrics
from backend.datasets.cmapss import load_cmapss, evaluate_rul
from backend.services.recommender import generate_recommendations
from backend.alerting import AlertGate
from backend.db.store import create_store
from backend.streaming.event_bus import create_bus
from backend.quality import assess_history
from backend.imputation import Imputer
from backend.health_index import compute_health_index

# ---------- state ----------
gen = TelemetryGenerator(fault_rate=float(os.getenv("NEXUS_SIM_FAULT_RATE", "0")))
models = ModelManager()
history: Dict[str, deque] = {e: deque(maxlen=300) for e in EQUIPMENT}
raw_history: Dict[str, deque] = {e: deque(maxlen=300) for e in EQUIPMENT}
imputer = Imputer()
latest: Dict[str, dict] = {}
predictions: Dict[str, dict] = {}
diagnoses: Dict[str, list] = {}
sensor_health = SensorHealthMonitor()
replay = ReplayController(history)
drift = DriftMonitor()
clients: List[WebSocket] = []
alerts: deque = deque(maxlen=100)
alert_gate = AlertGate(cooldown_seconds=120.0)
start_time = time.time()

store = create_store(
    backend=NEXUS_STORE_BACKEND,
    maxlen=NEXUS_STORE_MAXLEN,
    influx_config={
        "url": INFLUX_URL,
        "token": INFLUX_TOKEN,
        "org": INFLUX_ORG,
        "bucket": INFLUX_BUCKET,
    },
)
bus = create_bus(
    backend=NEXUS_EVENT_BUS,
    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
    topic=KAFKA_TOPIC,
)

SCENARIOS = {
    "overheat": {"temperature_delta": 18, "vibration_delta": 0.5, "pressure_delta": 0, "degradation_delta": 0.05},
    "bearing_wear": {"temperature_delta": 4, "vibration_delta": 3.0, "pressure_delta": -0.5, "degradation_delta": 0.15},
    "energy_spike": {"temperature_delta": 2, "vibration_delta": 0.2, "pressure_delta": 0, "degradation_delta": 0, "energy note": "load"},
    "cooling_failure": {"temperature_delta": 22, "vibration_delta": 1.0, "pressure_delta": -1.0, "degradation_delta": 0.1},
}


def compute_predictions(reading):
    is_anom, score, ae_err = models.anomaly_score(reading)
    fp = models.failure_probability(reading)
    equipment_id = reading["equipment_id"]
    rul = models.rul(equipment_id, reading.get("degradation", 0.0))
    margin = models.rul_margin(equipment_id)
    lo, hi = max(rul - margin, 0.0), rul + margin
    # End of life means crossing an operating limit: past one, no life is left.
    limit_exceeded = reading["temperature"] > TEMPERATURE_LIMIT or reading["vibration"] > VIBRATION_LIMIT
    if limit_exceeded:
        rul = lo = hi = 0.0
    return {
        "equipment_id": reading["equipment_id"],
        "is_anomaly": is_anom,
        "anomaly_score": score,
        "autoencoder_error": ae_err,
        "failure_probability": round(fp, 4),
        "remaining_useful_life_hours": round(rul, 1),
        "limit_exceeded": limit_exceeded,
        "rul_interval": [round(lo, 1), round(hi, 1)],
        "degradation": reading.get("degradation", 0.0),
    }


async def broadcast(payload):
    dead = []
    for ws in clients:
        try:
            await ws.send_text(json.dumps(payload))
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.remove(ws)


async def loop():
    last_drift_status = None
    while True:
        tick = gen.tick()
        snapshot = {}
        new_alerts = []
        for e, r in tick.items():
            raw_history[e].append(dict(r))
            store.write(r)
            r = imputer.impute(r)
            history[e].append(r)
            latest[e] = r
            drift.update(e, r)
            sensor_health.update(e, {"temperature": r.get("temperature"), "vibration": r.get("vibration"), "pressure": r.get("pressure"), "energy": r.get("energy")})
            pred = compute_predictions(r)
            predictions[e] = pred
            diag = diagnose({"temperature": r.get("temperature"), "vibration": r.get("vibration"), "pressure": r.get("pressure"), "energy": r.get("energy")}, pred)
            diagnoses[e] = diag
            snapshot[e] = {"reading": r, "prediction": pred, "diagnosis": diag, "sensor_health": sensor_health.assess(e, {"temperature": r.get("temperature"), "vibration": r.get("vibration"), "pressure": r.get("pressure"), "energy": r.get("energy")})}
            if pred["is_anomaly"] or pred["failure_probability"] > 0.6:
                kind = "ANOMALY" if pred["is_anomaly"] else "HIGH_RISK"
                now = time.time()
                # One alert per asset and kind per cooldown window. Emitting an
                # alert every second would bury the operator and inflate the log.
                if alert_gate.allow(e, kind, now=now):
                    a = {"ts": now, "equipment_id": e, "type": kind,
                         "message": f"{e}: failure prob {(pred['failure_probability']*100):.1f}%, anomaly score {pred['anomaly_score']}"}
                    alerts.appendleft(a)
                    new_alerts.append(a)
        # drift check
        drift_result = drift.check()
        # log status changes only, not every second
        if drift_result["status"] != last_drift_status and drift_result["status"] in ("warning", "drift"):
            log("system", "drift_detected", "plant", drift_result)
        last_drift_status = drift_result["status"]
        payload = {"type": "tick", "data": snapshot, "ts": time.time(), "alerts": new_alerts, "drift": drift_result}
        bus.publish({"type": "tick", "ts": payload["ts"], "data": snapshot, "alerts": new_alerts})
        await broadcast(payload)
        await asyncio.sleep(1.0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    models.train()
    register_model("anomaly_iforest", "1.0", "production", {"type": "isolation_forest"})
    register_model("failure_ensemble", "1.0", "production", {"rf": True, "xgb": models.capabilities()["xgboost"]})
    register_model("rul_linear", "1.0", "staging", {})
    # drift baseline and thresholds from healthy (wear-free) simulated telemetry
    drift.fit(healthy_readings(seed=1, ticks=6000), healthy_readings(seed=2, ticks=12000))

    def _on_reading(payload):
        try:
            aid = payload.get("asset_id")
            if aid in history:
                r = {
                    "equipment_id": aid,
                    "temperature": payload.get("temperature"),
                    "vibration": payload.get("vibration"),
                    "pressure": payload.get("pressure"),
                    "energy": payload.get("energy"),
                    "timestamp": payload.get("timestamp", time.time()),
                    "simulated": bool(payload.get("simulated", False)),
                }
                raw_history[aid].append(dict(r))
                store.write(r)
                cleaned = imputer.impute(r)
                history[aid].append(cleaned)
                latest[aid] = cleaned
                predictions[aid] = compute_predictions(cleaned)
        except Exception:
            pass

    start_ingestion(_on_reading)
    # seed history
    for _ in range(30):
        t = gen.tick()
        for e, r in t.items():
            raw_history[e].append(dict(r))
            store.write(r)
            cleaned = imputer.impute(r)
            history[e].append(cleaned)
            latest[e] = cleaned
            drift.update(e, cleaned)
            predictions[e] = compute_predictions(cleaned)
    task = asyncio.create_task(loop())
    yield
    task.cancel()
    bus.close()


app = FastAPI(title="NEXUS Industrial Digital Twin", version="1.0.0", lifespan=lifespan)

from fastapi import Request
from fastapi.responses import JSONResponse

@app.middleware("http")
async def security_middleware(request: Request, call_next):
    if API_KEY:
        # allow health and static
        if request.url.path.startswith("/api") and not request.url.path.startswith("/api/health"):
            key = request.headers.get("X-API-Key", "")
            if not check_key(key):
                return JSONResponse(status_code=401, content={"detail": "invalid api key"})
    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- REST ----------
@app.get("/api/health")
def health():
    return {"status": "healthy", "uptime": round(time.time() - start_time, 1)}


@app.get("/api/equipment")
def list_equipment():
    return EQUIPMENT


@app.get("/api/snapshot")
def snapshot():
    return {
        e: {"reading": latest.get(e), "prediction": predictions.get(e)}
        for e in EQUIPMENT
    }


@app.get("/api/history/{equipment_id}")
def get_history(equipment_id: str, limit: int = 120):
    if equipment_id not in history:
        return []
    data = list(history[equipment_id])
    return data[-limit:]


@app.get("/api/storage/history/{equipment_id}")
def get_stored_history(equipment_id: str, limit: int = 120):
    return {"equipment_id": equipment_id, "readings": store.query(equipment_id, limit)}


@app.get("/api/storage/status")
def storage_status():
    from backend.db import pg

    return {
        "store": store.status(),
        "event_bus": bus.status(),
        "postgres": pg.status(),
        "imputation": imputer.status(),
    }


@app.get("/api/data-quality")
def data_quality(expected_interval: float = 1.0):
    return assess_history(raw_history, expected_interval=expected_interval)


@app.get("/api/health-index/{equipment_id}")
def health_index(equipment_id: str, window: int = 15):
    if equipment_id not in history:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="unknown equipment")
    return compute_health_index(history[equipment_id], window=window)


@app.get("/api/health-index")
def health_index_all(window: int = 15):
    return {e: compute_health_index(history[e], window=window) for e in EQUIPMENT}


@app.get("/api/sim/faults")
def sim_faults():
    return {"fault_rate": gen.fault_rate, "imputation": imputer.status()}


class FaultRateRequest(BaseModel):
    rate: float = 0.0


@app.post("/api/sim/faults")
def set_sim_faults(request: FaultRateRequest, http_request: Request = None):
    role = http_request.headers.get("X-Role", "admin") if http_request else "admin"
    if not role_allowed(role, "simulate"):
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="forbidden")
    rate = gen.set_fault_rate(request.rate)
    log("operator", "set_fault_rate", "simulator", {"rate": rate})
    return {"fault_rate": rate}


@app.get("/api/predictions/{equipment_id}")
def get_prediction(equipment_id: str):
    return predictions.get(equipment_id, {})


@app.get("/api/recommendations/{equipment_id}")
def get_recommendations(equipment_id: str):
    r = latest.get(equipment_id, {})
    ctx = dict(r)
    ctx.update(predictions.get(equipment_id, {}))
    return {"equipment_id": equipment_id, "recommendations": generate_recommendations(equipment_id, ctx)}


@app.get("/api/energy")
def energy_summary():
    out = {}
    for e in EQUIPMENT:
        vals = [h["energy"] for h in history[e]]
        if not vals:
            out[e] = None
            continue
        import statistics
        out[e] = {
            "mean": round(statistics.mean(vals), 2),
            "peak": round(max(vals), 2),
            "latest": vals[-1],
        }
    return out


class SimRequest(BaseModel):
    equipment_id: Optional[str] = None
    temperature_delta: float = 0.0
    vibration_delta: float = 0.0
    pressure_delta: float = 0.0
    degradation_delta: float = 0.0


@app.post("/api/simulate")
def simulate(req: SimRequest):
    targets = [req.equipment_id] if req.equipment_id else EQUIPMENT
    results = {}
    for e in targets:
        r = dict(latest.get(e, {}))
        r["temperature"] = r.get("temperature", 0) + req.temperature_delta
        r["vibration"] = r.get("vibration", 0) + req.vibration_delta
        r["pressure"] = r.get("pressure", 0) + req.pressure_delta
        r["degradation"] = min(1.0, r.get("degradation", 0) + req.degradation_delta)
        pred = compute_predictions(r)
        recs = generate_recommendations(e, {**r, **pred})
        results[e] = {"reading": r, "prediction": pred, "recommendations": recs}
    return results


@app.get("/api/diagnosis/{equipment_id}")
def get_diagnosis(equipment_id: str):
    return diagnoses.get(equipment_id, [])


@app.get("/api/sensor-health/{equipment_id}")
def get_sensor_health(equipment_id: str):
    r = latest.get(equipment_id, {})
    signals = {"temperature": r.get("temperature"), "vibration": r.get("vibration"), "pressure": r.get("pressure"), "energy": r.get("energy")}
    return sensor_health.assess(equipment_id, signals)


@app.get("/api/capabilities")
def capabilities():
    return models.capabilities()


@app.post("/api/replay/load/{equipment_id}")
def replay_load(equipment_id: str):
    replay.load(equipment_id)
    return replay.progress()


@app.post("/api/replay/step")
def replay_step():
    r = replay.step()
    if r is None:
        return {"done": True}
    pred = compute_predictions(r)
    return {"reading": r, "prediction": pred, "progress": replay.progress()}


@app.post("/api/replay/reset")
def replay_reset():
    replay.reset()
    return replay.progress()


@app.get("/api/model-registry")
def get_registry():
    return list_models()


@app.post("/api/model-registry/register")
def register(name: str, version: str, stage: str = "staging"):
    register_model(name, version, stage, {})
    return {"status": "registered"}


@app.get("/api/evaluation/cmapss")
def cmapss_info():
    return {"status": "requires local dataset", "expected_columns": 26, "note": "Place train_FD001.txt and call /api/evaluation/cmapss/run?path=..."}


@app.get("/api/evaluation/cmapss/run")
def cmapss_run(path: str):
    try:
        df = load_cmapss(path)
        # simple baseline: predict RUL = cycle-based linear from last cycle
        # For demo, use a trivial model: rul_pred = rul (identity) placeholder baseline
        y_true = df["rul"].values
        y_pred = df["rul"].values * 0.95
        metrics = evaluate_rul(y_true, y_pred)
        return {"rows": len(df), "metrics": metrics, "note": "Baseline (identity*0.95). Replace with trained model."}
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/drift")
def get_drift():
    return drift.check()


@app.get("/api/audit")
def get_audit(limit: int = 50):
    return recent(limit)


@app.post("/api/audit/log")
def audit_log(actor: str, action: str, target: str):
    log(actor, action, target, {})
    return {"status": "logged"}


@app.get("/api/evaluation/demo")
def eval_demo():
    # demo metrics on synthetic labels
    y_true = [1, 0, 1, 0, 1, 0, 1, 0]
    y_pred = [1, 0, 1, 1, 1, 0, 0, 0]
    cm = classification_metrics(y_true, y_pred)
    rm = regression_metrics([10, 20, 30], [12, 18, 28])
    return {"classification": cm, "regression": rm}


@app.get("/api/security/status")
def security_status():
    return {"api_key_enabled": bool(API_KEY), "roles": ["viewer", "engineer", "admin"]}


@app.get("/api/report")
def get_report():
    snap = {e: {"reading": latest.get(e), "prediction": predictions.get(e)} for e in EQUIPMENT}
    maint = []  # placeholder
    try:
        maint = [] 
    except Exception:
        pass
    # build maintenance list
    mlist = []
    for e in EQUIPMENT:
        p = predictions.get(e, {})
        mlist.append({"equipment_id": e, "priority": "CRITICAL" if p.get("failure_probability", 0) > 0.7 else ("HIGH" if p.get("failure_probability", 0) > 0.4 else "NORMAL"), "failure_probability": p.get("failure_probability", 0), "remaining_useful_life_hours": p.get("remaining_useful_life_hours")})
    energy = {}
    for e in EQUIPMENT:
        vals = [h["energy"] for h in history[e]]
        if vals:
            import statistics
            energy[e] = {"mean": round(statistics.mean(vals), 2), "peak": round(max(vals), 2)}
    drift_result = drift.check()
    rep = generate_report(snap, predictions, list(alerts), drift_result, mlist, energy)
    return {"report": rep}


@app.get("/api/datasets/load")
def datasets_load(path: str, label_col: str = "label", feature_col: str = None):
    try:
        df = load_csv(path)
        fc = [feature_col] if feature_col else [c for c in df.columns if c != label_col][:1]
        metrics = evaluate_dataset(df, fc, label_col)
        return {"rows": len(df), "columns": list(df.columns), "metrics": metrics}
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/benchmarks/cwru")
def benchmark_cwru(path: str):
    try:
        return eval_cwru(path)
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/benchmarks/ims")
def benchmark_ims(path: str):
    try:
        return eval_ims_rul(path)
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/reset")
def reset(request: Request = None):
    # role check via header
    from backend.security import role_allowed
    role = request.headers.get("X-Role", "admin") if request else "admin"
    if not role_allowed(role, "reset"):
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="forbidden")
    gen.reset()
    for e in EQUIPMENT:
        history[e].clear()
        raw_history[e].clear()
    imputer.clear()
    drift.reset()
    store.clear()
    alerts.clear()
    alert_gate.clear()
    return {"status": "reset"}


@app.get("/api/alerts")
def get_alerts(limit: int = 40):
    return list(alerts)[:limit]


@app.get("/api/maintenance")
def maintenance():
    rows = []
    for e in EQUIPMENT:
        p = predictions.get(e, {})
        r = latest.get(e, {})
        rows.append({
            "equipment_id": e,
            "failure_probability": p.get("failure_probability", 0),
            "remaining_useful_life_hours": p.get("remaining_useful_life_hours"),
            "is_anomaly": p.get("is_anomaly", False),
            "degradation": r.get("degradation", 0),
            "priority": "CRITICAL" if p.get("failure_probability", 0) > 0.7 else ("HIGH" if p.get("failure_probability", 0) > 0.4 else "NORMAL"),
        })
    rows.sort(key=lambda x: x["failure_probability"], reverse=True)
    return rows


@app.get("/api/energy/suggestions")
def energy_suggestions():
    out = []
    for e in EQUIPMENT:
        vals = [h["energy"] for h in history[e]]
        if not vals:
            continue
        import statistics
        mean = statistics.mean(vals)
        peak = max(vals)
        if peak > mean * 1.25:
            out.append({"equipment_id": e, "suggestion": "Peak load detected — shift non-critical operations to off-peak hours.", "saving_estimate_pct": 8})
        if mean > (BASELINES if False else 0) or True:
            pass
    if not out:
        out.append({"equipment_id": "plant", "suggestion": "Consumption within nominal band. No action required.", "saving_estimate_pct": 0})
    # add a global tip
    out.append({"equipment_id": "plant", "suggestion": "Enable predictive load balancing across pumps to reduce idle energy.", "saving_estimate_pct": 5})
    return out


@app.get("/api/scenarios")
def list_scenarios():
    return [{"name": k, "params": v} for k, v in SCENARIOS.items()]


@app.post("/api/scenarios/{name}/run")
def run_scenario(name: str):
    if name not in SCENARIOS:
        return {"error": "unknown scenario"}
    params = SCENARIOS[name]
    body = {"temperature_delta": params.get("temperature_delta", 0),
            "vibration_delta": params.get("vibration_delta", 0),
            "pressure_delta": params.get("pressure_delta", 0),
            "degradation_delta": params.get("degradation_delta", 0)}
    # reuse simulate logic
    from pydantic import BaseModel
    req = SimRequest(**body)
    return simulate(req)


# ---------- WebSocket ----------
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.append(ws)
    # send initial snapshot
    await ws.send_text(json.dumps({"type": "snapshot", "data": {
        e: {"reading": latest.get(e), "prediction": predictions.get(e)} for e in EQUIPMENT
    }}))
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        if ws in clients:
            clients.remove(ws)


# ---------- static frontend ----------
import os
FRONTEND = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(FRONTEND, "index.html"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host=API_HOST, port=API_PORT)
