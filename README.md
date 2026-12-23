# NEXUS — Intelligent Industrial Digital Twin Platform

[![CI](https://github.com/rajaeelkamili/intelligent-industrial-digital-twin/actions/workflows/ci.yml/badge.svg)](https://github.com/rajaeelkamili/intelligent-industrial-digital-twin/actions/workflows/ci.yml)

> **Status: work in progress.** Telemetry is simulated, and the models are trained on generated or public benchmark data (C-MAPSS loader included). It is a platform skeleton, not a deployed system. `backend/data/generator.py` must be present for the backend to start.

Industrial AI · IoT · Applied Machine Learning

An intelligent digital twin platform that creates a virtual representation of an
industrial asset by combining real-time IoT data, machine learning models, and
predictive analytics. NEXUS continuously ingests telemetry, detects abnormal
behaviour, separates anomaly detection from fault diagnosis and failure
prediction, estimates remaining useful life with uncertainty, and turns all of
it into maintenance and energy decisions.

The reference asset is a **centrifugal pump** (rotating machinery). The live
telemetry in this repository is **simulated** and labelled as such. No
real-world performance is claimed anywhere in the project.

![NEXUS dashboard: 3D twin, vitals, predictions and scenario simulation](docs/screenshots/dashboard.webp)

*Simulated telemetry, captured shortly after a plant reset.*

## What is implemented

| Area | Module | Status |
| --- | --- | --- |
| Digital twin | `frontend/` + Three.js, WebSocket feed | live |
| Telemetry simulator | `backend/simulator.py` | labelled simulated |
| Anomaly detection | IsolationForest + PyTorch autoencoder | live |
| Fault diagnosis | `backend/ml/fault_diagnosis.py` | live |
| Failure prediction | RandomForest + XGBoost ensemble | live |
| RUL + uncertainty | `backend/ml/rul.py`, simulated run-to-failure lives | live |
| Early warning | first causal health-index crossing, lead time in days | benchmark |
| Sensor health | `backend/sensor_health.py` | live |
| Recommendations | rule + risk fusion | live |
| Energy analysis | `backend/main.py` energy endpoints | live |
| Scenario simulation | `/api/simulate` | live |
| Historical replay | `backend/replay.py` | live |
| Model registry | `backend/model_registry.py` | live |
| Drift monitoring | PSI per asset and signal, `backend/drift.py` | live |
| Audit log | SQLite, `backend/audit.py` | live |
| API-key security + roles | `backend/security.py` | optional |
| Engineering report | `/api/report` | live |
| Dataset benchmarks | CWRU + NASA IMS evaluators | live |
| MQTT ingestion | `backend/iot/mqtt_ingestion.py` | optional |
| Telemetry store | in-memory + optional InfluxDB | live |
| Event bus | optional Kafka, in-memory counters | live |
| Data quality | gaps/duplicates/missing/range/stale | live |
| Live health index | causal rolling median + slope | live |
| PostgreSQL audit/registry | `backend/db/pg.py` | optional |
| Kafka / InfluxDB / PostgreSQL | `docker-compose.yml` + env | optional |

## Quick start

```bash
python -m pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. The frontend is served by FastAPI — there is no
Node build step.

## Tests

```bash
python -m pytest -q
```

## Key endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | liveness + uptime |
| `GET /api/state` | current twin snapshot |
| `GET /api/drift` | PSI + drift status |
| `GET /api/evaluation/demo` | classification/regression metrics |
| `GET /api/audit` | audit trail |
| `GET /api/security/status` | API-key and roles |
| `GET /api/report` | markdown engineering report |
| `GET /api/benchmarks/cwru?path=...` | CWRU fault-detection baseline |
| `GET /api/benchmarks/ims?path=...` | NASA IMS RUL baseline |
| `GET /api/datasets/load?path=...` | generic CSV baseline |
| `GET /api/storage/status` | store / bus / PostgreSQL status |
| `GET /api/storage/history/{id}?limit=` | readings from the bounded store |
| `GET /api/data-quality` | missing, duplicates, gaps, range, staleness |
| `GET /api/health-index` | live causal health index, all assets |
| `GET /api/health-index/{id}` | live health index + series for one asset |
| `GET /api/sim/faults` | fault-injection rate + imputation counters |
| `POST /api/sim/faults` | set simulated sensor-defect rate |
| `POST /api/reset` | reset simulator (role-checked) |
| `WS /ws` | live telemetry stream |

## Datasets and honesty policy

- `data/samples/*.csv` are **synthetic fixtures** used only to exercise the
  pipelines. They are not the real CWRU/NASA IMS datasets.
- `data/real/*.csv` are features derived from the real CWRU and NASA/IMS
  datasets; `data/real/provenance.json` records sources, citations, extraction
  method and SHA-256. Raw signals are not committed.
- Real dataset instructions and licensing notes: `data/samples/README.md`.
- To refresh the real data and rescore:
  ```bash
  python scripts/fetch_real_datasets.py --all
  python scripts/prepare_real_datasets.py
  python scripts/run_benchmarks.py
  ```
  The generated report (`reports/benchmark-report.md`) records the exact file,
  split strategy, metrics, provenance, and limitations.
- Simulated and real data are never mixed without explicit labelling.
- No result from this repository should be presented as validated field
  performance without an approved pilot.

## Engineering documentation

- `docs/01-feasibility-study.md`
- `docs/02-architecture-blueprint.md`
- `docs/04-telemetry-schema.md`
- `docs/05-modeling-evaluation-plan.md`
- `docs/06-phased-implementation-plan.md`
- `docs/07-data-strategy.md`
- `docs/08-operations.md`
- `docs/09-model-card.md`
- `docs/10-security-threat-model.md`
- `docs/11-deployment.md`
- `reports/benchmark-report.md`

## Docker

```bash
docker compose up --build
```

Optional services (Kafka, InfluxDB, PostgreSQL, MQTT broker) are declared in
`docker-compose.yml`; the core app runs without them.
