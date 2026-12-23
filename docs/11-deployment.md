# NEXUS — Deployment Guide

## 1. Local (no infrastructure)

```bash
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. In-memory storage and no event broker are used by
default; everything degrades gracefully.

## 2. Docker Compose (full stack)

```bash
cp .env.example .env
docker compose up --build
```

Services: FastAPI (8000), InfluxDB (8086), PostgreSQL (5432), Mosquitto (1883),
Kafka (9094). Ports are bound to this computer.

The backend container is configured to use InfluxDB, Kafka and PostgreSQL. If a
dependency is not ready yet, the app starts on its fallback path; restart the
backend container once the dependency is healthy.

The stack refuses to start without `NEXUS_API_KEY` in `.env`.

## 3. Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `API_HOST` / `API_PORT` | 127.0.0.1 / 8000 | bind address |
| `NEXUS_API_KEY` | empty | admin key; empty = this computer only |
| `NEXUS_ENGINEER_KEY`, `NEXUS_VIEWER_KEY` | empty | keys with fewer rights |
| `NEXUS_STORE_BACKEND` | memory | `memory` or `influx` |
| `NEXUS_STORE_MAXLEN` | 20000 | ring buffer size per asset |
| `NEXUS_EVENT_BUS` | memory | `memory` or `kafka` |
| `NEXUS_PG_DSN` | empty | PostgreSQL DSN for audit/registry |
| `NEXUS_SIM_FAULT_RATE` | 0 | simulated sensor-defect probability |
| `INFLUX_*`, `KAFKA_*`, `MQTT_*` | dev defaults | external services |

## 4. Production checklist

- [ ] TLS terminated at a reverse proxy (Caddy, nginx, Traefik).
- [ ] Real authentication in front of the API (OIDC or gateway).
- [ ] Keys set, one per role, and rotated.
- [ ] MQTT authentication + TLS; anonymous access disabled.
- [ ] Postgres/InfluxDB strong credentials, private network, backups.
- [ ] Docker ports bound to localhost or an internal network only.
- [ ] Logs and metrics shipped; alert on 401/403 spikes and data-quality drops.
- [ ] Model registry and audit database backed up.
- [ ] Approved pilot scope and labelled failure data before any field claim.

## 5. Reverse proxy example (Caddy)

```caddyfile
twin.example.com {
    reverse_proxy 127.0.0.1:8000
    encode gzip
}
```

Caddy provisions TLS automatically. Put your identity provider or access
gateway in front if the API must be reachable beyond a trusted network.

## 6. Persistence and backup

- SQLite files: `data/audit.db`, `data/registry.db`.
- PostgreSQL: `nexus_audit`, `nexus_models` tables.
- InfluxDB: bucket `sensors`, organisation `industrial`.
- Back up the PostgreSQL volume and the InfluxDB volume together; audit and
  telemetry must share a consistent retention policy.
- Raw datasets are reproducible with `scripts/fetch_real_datasets.py`; only the
  derived features and provenance are versioned.

## 7. CI

`.github/workflows/ci.yml` runs the test suite on every push and pull request
using `requirements-test.txt`. The full
runtime stack is exercised locally or in Docker.

## 8. Rollback

- Images are immutable; redeploy the previous tag.
- Database migrations are additive (`CREATE TABLE IF NOT EXISTS`), so rolling
  back the app does not drop audit data.
- If Influx or Kafka fail, the app keeps serving from memory; no rollback is
  required for an infrastructure outage.

## 9. Known operational limits

- Live models retrain only at startup; there is no scheduled retraining job.
- Drift is monitored with PSI but does not trigger automatic retraining.
- The simulator loop writes one tick per second; increase buffers before
  raising the rate.
- MQTT ingestion is single-threaded and best-effort.
