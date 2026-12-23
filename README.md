# NEXUS — Intelligent Industrial Digital Twin Platform

[![CI](https://github.com/rajaeelkamili/intelligent-industrial-digital-twin/actions/workflows/ci.yml/badge.svg)](https://github.com/rajaeelkamili/intelligent-industrial-digital-twin/actions/workflows/ci.yml)

> **Status: work in progress.** The live telemetry is simulated and the live models are trained on simulated wear. It is a demonstration platform, not a deployed system.

Industrial AI · IoT · Applied Machine Learning

An intelligent digital twin platform that creates a virtual representation of an
industrial asset by combining real-time IoT data, machine learning models, and
predictive analytics. NEXUS continuously ingests telemetry, detects abnormal
behaviour, separates anomaly detection from fault diagnosis and failure
prediction, estimates remaining useful life with uncertainty, and turns all of
it into maintenance decisions.

Four rotating machines are followed: a pump, a turbine, a compressor and a
generator, each with its own models. The live
telemetry in this repository is **simulated** and labelled as such. No
real-world performance is claimed anywhere in the project.

![Four rotors in their casings; the pump is being tested with a hotter, shakier setting](docs/screenshots/clearance.webp)

*Each rotor grows towards its casing as its temperature or vibration nears the limit, and
takes the colour of heated steel. Pull one to ask "what if": the dashed circle is where the
real machine is. Simulated telemetry.*

![Four strips that tear at the estimated end of life, with the planned stops](docs/screenshots/stops.webp)

*Each strip tears where the life is expected to end; the hatching is the margin of error.
Drag a stop to plan it. When its time comes, the simulated machine is repaired and starts a
new life.*

## What is implemented

| Area | Module | Status |
| --- | --- | --- |
| Interface: clearance and stops | `frontend/`, plain JavaScript, WebSocket feed | live |
| Maintenance planning, one crew | `backend/planning.py` | live |
| Live state, one path for every reading | `backend/plant.py` | live |
| Telemetry simulator | `backend/data/generator.py` | labelled simulated |
| Anomaly detection | one detector per machine, `backend/ml/anomaly.py` | live |
| Fault diagnosis | rules relative to each machine, `backend/ml/fault_diagnosis.py` | live |
| Remaining life and 72 h risk | from the sensors only, `backend/ml/rul.py` | live |
| Early warning | first causal health-index crossing, lead time in days | benchmark |
| Sensor health | `backend/sensor_health.py` | live |
| Recommendations | `backend/services/recommender.py` | live |
| Energy | change against the healthy level, `/api/energy` | live |
| Scenario simulation | `/api/simulate` | live |
| Going back in time | last 300 readings, `/api/trace` | live |
| Model registry | `backend/model_registry.py` | live |
| Drift monitoring | PSI per asset and signal, `backend/drift.py` | live |
| Audit log | SQLite, `backend/audit.py` | live |
| Access keys and roles | `backend/security.py` | live |
| Engineering report | `/api/report` | live |
| Results on real recordings | CWRU and NASA/IMS, `backend/datasets/` | benchmark |
| MQTT ingestion | `backend/iot/mqtt_ingestion.py` | optional |
| Telemetry store | in-memory + optional InfluxDB | live |
| Event bus | optional Kafka, in-memory counters | live |
| Data quality | gaps/duplicates/missing/range/stale | live |
| Live health index | causal rolling median + slope | live |
| PostgreSQL audit/registry | `backend/db/pg.py` | optional |
| Kafka / InfluxDB / PostgreSQL | `docker-compose.yml` + env | optional |

## Results

On simulated lives the models never saw ([full report](reports/live-models.md)):

- **Sudden anomalies:** 0.2 to 2.6 % false alarms depending on the machine, and every
  injected anomaly seen.
- **Remaining life:** off by 68 to 92 hours on average, against 113 to 378 hours for a
  constant answer. The model reads the sensors, never the wear hidden in the simulator.

On real public recordings ([full report](reports/benchmark-report.md)):

- **NASA/IMS:** the bearing that failed raised an alarm about 70 hours before the end,
  whatever the settings tried. It is one failure, not a success rate.
- **CWRU:** 36 of 36 faults detected on fault types absent from training, but only four
  healthy recordings, which is too few to know the false-alarm rate.

## Quick start

```bash
python -m pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. The frontend is served by FastAPI — there is no
Node build step. Models are trained at startup, which takes about 15 seconds.

Without a key, the API only answers to this computer. To open it to others, set
`NEXUS_API_KEY` (and optionally `NEXUS_ENGINEER_KEY`, `NEXUS_VIEWER_KEY`): the page
then asks for a key, and each key gives its role.

## Tests

```bash
python -m pytest -q
```

The interface is tested in a real browser, accessibility included:

```bash
pip install -r requirements-browser.txt
playwright install chromium
python -m pytest -q -o addopts= tests/browser
```

## Key endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | liveness + uptime |
| `POST /api/session` | trade a key for a browser session |
| `GET /api/security/status` | current role |
| `GET /api/snapshot` | current state of every machine |
| `GET /api/trace` | recent hours of every machine |
| `GET /api/stops`, `PUT` and `DELETE /api/stops/{id}` | planned stops (engineer to change them) |
| `POST /api/stops/suggest` | plan every stop at the latest safe moment (engineer) |
| `POST /api/simulate` | what-if: a lasting change on one or all machines |
| `GET /api/drift` | PSI + drift status |
| `GET /api/audit` | audit trail |
| `GET /api/report` | markdown engineering report |
| `GET /api/benchmarks/cwru`, `/ims` | results on the committed real recordings |
| `GET /api/storage/status` | store / bus / PostgreSQL status |
| `GET /api/storage/history/{id}?limit=` | readings from the bounded store |
| `GET /api/data-quality` | missing, duplicates, gaps, range, staleness |
| `GET /api/health-index` | live causal health index, all assets |
| `GET /api/health-index/{id}` | live health index + series for one asset |
| `GET /api/sim/faults` | fault-injection rate + imputation counters |
| `POST /api/sim/faults` | set simulated sensor-defect rate (engineer) |
| `POST /api/reset` | reset simulator (admin) |
| `WS /ws` | live telemetry stream |

## Datasets and honesty policy

- `data/real/*.csv` are features derived from the real CWRU and NASA/IMS
  datasets; `data/real/provenance.json` records sources, citations, extraction
  method and SHA-256. Raw signals are not committed.
- To score the live models again: `python scripts/evaluate_live_models.py`.
- To refresh the real data and rescore:
  ```bash
  python scripts/fetch_real_datasets.py --all
  python scripts/prepare_real_datasets.py
  python scripts/run_benchmarks.py
  ```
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
- `reports/live-models.md`
- `reports/benchmark-report.md`

## Docker

```bash
docker compose up --build
```

Optional services (Kafka, InfluxDB, PostgreSQL, MQTT broker) are declared in
`docker-compose.yml`; the core app runs without them.
