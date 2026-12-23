# NEXUS — Architecture Blueprint

## 1. System Overview
NEXUS is a layered industrial intelligence platform:
1. **Equipment & Domain Layer** — ontology, asset hierarchy, physics constraints.
2. **Ingestion Layer** — MQTT subscriber, REST ingestion API, validation, dedup, buffering.
3. **Streaming/Processing Layer** — normalization, feature engineering, windowing, state synchronization.
4. **Storage Layer** — InfluxDB (time-series telemetry), PostgreSQL (metadata, models, audit).
5. **Analytics Layer** — baselines, ML models (anomaly, fault diagnosis, RUL), energy analytics, simulation.
6. **Decision Layer** — recommendations, uncertainty, human approval.
7. **Presentation Layer** — plain JavaScript interface (rotors and stops), APIs.

## 2. Services (separated)
- `ingestion-service` (MQTT + REST)
- `stream-processor` (validation, features, state)
- `twin-service` (state sync, 3D model state)
- `analytics-service` (inference, anomaly, diagnosis, RUL)
- `simulation-service` (scenario evaluation)
- `decision-service` (recommendations, approval)
- `model-registry` (versions, datasets, runs)
- `api-gateway` (FastAPI)

## 3. Data Flow
MQTT/REST → Ingestion → Validation → Buffer → Stream Processor → Feature Store → InfluxDB + Twin State → Analytics → Decision → Dashboard/3D.

## 4. Equipment Ontology
- Plant → Area → System → Asset (Pump) → Subsystem (Motor, Bearing, Seal, Impeller) → Component.
- Each asset has: ID, type, rated parameters, operating limits, health index, maintenance history.

## 5. Telemetry Schema (summary)
See `04-telemetry-schema.md`. All records: `{asset_id, ts, signal, value, unit, quality, source, simulated}`.

## 6. Storage
- InfluxDB: high-frequency signals, buckets per asset class, retention policies.
- PostgreSQL: assets, models, datasets, runs, evaluations, alerts, audit logs.

## 7. Model Lifecycle
- Dataset versioning (hash + metadata)
- Training runs with params/metrics
- Model registry (version, stage: staging/production)
- Drift monitoring (PSI, KL divergence on features)
- Retraining triggers (drift, performance decay, new data)

## 8. Security & Audit
- API keys / JWT (future), role-based (engineer, operator, admin)
- Audit log for recommendations and approvals
- Data provenance: simulated vs real labeled

## 9. Deployment
- Docker Compose for dev; Kubernetes-ready manifests for prod.
- Services as containers; InfluxDB, PostgreSQL, Mosquitto, Kafka (optional), FastAPI, React.

## 10. Non-Functional
- Latency: ingestion→dashboard < 2s
- Throughput: ≥ 1000 msg/s per node
- Availability: 99.5% for monitoring
- Data retention: 2 years hot, 5 years cold
