# NEXUS — Operations Guide

## Runtime modes

NEXUS runs with zero infrastructure by default. External services are opt-in
and always degrade gracefully.

| Component | Default | Enabled by | Fallback |
| --- | --- | --- | --- |
| Telemetry store | in-memory ring buffer | `NEXUS_STORE_BACKEND=influx` + reachable InfluxDB | memory |
| Event bus | in-memory counters | `NEXUS_EVENT_BUS=kafka` + reachable broker | memory |
| Audit + registry | SQLite in `data/` | `NEXUS_PG_DSN=postgresql://...` | SQLite |
| MQTT ingestion | disabled unless broker connects | `MQTT_BROKER` reachable | simulator only |
| API key | disabled | `NEXUS_API_KEY=...` | open local API |

The API never crashes because an external service is down. `GET
/api/storage/status` reports the effective backend, write counters, mirror
errors, and PostgreSQL status.

## Environment variables

See `.env.example`. Key ones:

```
NEXUS_STORE_BACKEND=memory|influx
NEXUS_STORE_MAXLEN=20000
NEXUS_EVENT_BUS=memory|kafka
NEXUS_API_KEY=            # empty = no auth
NEXUS_PG_DSN=             # empty = SQLite
INFLUX_URL=http://localhost:8086
INFLUX_TOKEN=dev-token
INFLUX_ORG=industrial
INFLUX_BUCKET=sensors
KAFKA_BOOTSTRAP_SERVERS=localhost:9092
KAFKA_TOPIC=industrial-events
```

## Local run

```bash
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

or:

```bash
python -m backend.main
```

## Docker stack

```bash
docker compose up --build
```

Services:

- `backend` — FastAPI app, port 8000
- `influxdb` — port 8086, org `industrial`, bucket `sensors`, token `dev-token`
- `postgres` — port 5432, user/password/db `nexus`
- `mosquitto` — MQTT, port 1883, anonymous allowed for local dev only
- `kafka` — KRaft single node, ports 9092 (internal) and 9094 (host)

The compose file enables Influx and Kafka for the backend container. If either
is not ready yet, the app still starts on the in-memory fallback; restart the
container once the dependency is healthy.

## API surface added in this phase

| Endpoint | Purpose |
| --- | --- |
| `GET /api/storage/status` | store, event bus and PostgreSQL status |
| `GET /api/storage/history/{id}?limit=` | readings from the bounded store |
| `GET /api/data-quality` | gaps, duplicates, missing fields, range and stale checks |

## Data quality

`backend/quality.py` scores each asset 0..1 from:

- missing sensor values (45 % weight)
- duplicate timestamps (20 %)
- sampling gaps beyond 2.5× the expected interval (15 %)
- out-of-range values against engineering plausibility bounds (10 %)
- staleness of the latest reading (10 %)

The result is shown in the topbar (`DATA OK|DEGRADED|POOR xx%`). A low score is
a reason to inspect sensors, not a failure prediction.

## Security notes

- Set `NEXUS_API_KEY` before exposing the API beyond localhost.
- Keys are compared with `hmac.compare_digest`.
- `X-Role` is a demo header, not authentication. Do not rely on it in
  production; put a real identity provider in front of the API.
- The MQTT broker config is anonymous for local development. Enable
  authentication and TLS before any field deployment.
- Audit rows record actor/action/target/details for approvals and resets.
