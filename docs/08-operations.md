# NEXUS — Operations Guide

## Runtime modes

NEXUS runs with zero infrastructure by default. External services are opt-in
and always degrade gracefully.

| Component | Default | Enabled by | Fallback |
| --- | --- | --- | --- |
| Telemetry store | in-memory ring buffer | `NEXUS_STORE_BACKEND=influx` + reachable InfluxDB | memory |
| Event bus | in-memory counters | `NEXUS_EVENT_BUS=kafka` + reachable broker | memory |
| Audit + registry | SQLite in `data/` | `NEXUS_PG_DSN=postgresql://...` | SQLite |
| MQTT ingestion | retries in the background | `MQTT_BROKER` reachable | simulator |
| Access | this computer only | `NEXUS_API_KEY=...` | refused |

The API never crashes because an external service is down. `GET
/api/storage/status` reports the effective backend, write counters, mirror
errors, and PostgreSQL status.

## Environment variables

See `.env.example`. Key ones:

```
NEXUS_STORE_BACKEND=memory|influx
NEXUS_STORE_MAXLEN=20000
NEXUS_EVENT_BUS=memory|kafka
NEXUS_API_KEY=            # admin; empty = this computer only
NEXUS_ENGINEER_KEY=       # optional, what-if allowed
NEXUS_VIEWER_KEY=         # optional, read only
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
- `kafka` — KRaft single node, port 9094 on the host

All ports are bound to this computer, and `NEXUS_API_KEY` must be set in `.env`.

The compose file enables Influx and Kafka for the backend container. If either
is not ready yet, the app still starts on the in-memory fallback; restart the
container once the dependency is healthy.

## API surface added in this phase

| Endpoint | Purpose |
| --- | --- |
| `GET /api/storage/status` | store, event bus and PostgreSQL status |
| `GET /api/storage/history/{id}?limit=` | readings from the bounded store |
| `GET /api/data-quality` | gaps, duplicates, missing fields, range and stale checks |

## Real readings over MQTT

Publish one JSON object per reading on `industrial/sensors/<machine>`:

```json
{"asset_id": "Pump-A", "temperature": 62.1, "vibration": 2.1, "pressure": 4.2, "energy": 12.5, "timestamp": 1767225600}
```

`timestamp` is in seconds and optional; a missing signal is replaced by its last
known value. As soon as a machine sends real readings, its simulated history is
dropped and the simulator leaves it alone. It takes over again after 60 seconds of
silence. `GET /api/storage/status` shows the source of each machine, the
connection, and the number of refused messages with the last reason.

## Planning stops

One crew does one stop at a time, 24 hours each. `POST /api/stops/suggest` places every
stop as late as possible, 48 hours before the low end of the remaining-life interval. When
the machines are too close to their end for that, the most urgent goes first and the
interface shows which stops come too late.

When its time comes, a simulated machine is repaired and starts a new life. For a machine
that sends real readings, the stop only writes a reminder in the journal. Planned stops are
kept in memory: they do not survive a restart. Changes are written to the audit log.

## Data quality

`backend/quality.py` scores each asset 0..1 from:

- affected readings (65 % weight) — any missing value, duplicate timestamp,
  out-of-range value or sampling gap
- sampling gaps beyond 2.5× the expected interval (15 %)
- out-of-range values (10 %)
- missing sensor values (5 %)
- staleness of the latest reading (5 %)

Because a defective reading counts as affected, a sensor that drops every other
sample cannot hide behind a large clean window. The result is shown in
the **Plant** window. A low score is a reason to inspect
sensors, not a failure prediction.

## Health index

`backend/health_index.py` computes a causal indicator per asset for the live
stream:

- rolling median of vibration over a configurable window (default 15),
- divided by the median of the first 30 valid readings (baseline),
- with the recent slope (last 30 points) reported alongside the level.

Bands are engineering heuristics, not failure probabilities: `< 1.15` healthy,
`< 1.50` watch, otherwise degrading. They must be calibrated per asset.

```bash
curl http://127.0.0.1:8000/api/health-index
curl http://127.0.0.1:8000/api/health-index/Pump-A?window=8
```

The same idea gives the alarm of the IMS
benchmark.

## Controlled sensor-fault injection

The simulator can emit deliberate defects so the pipeline can be demonstrated
without waiting for a real sensor to fail:

```bash
curl -X POST http://127.0.0.1:8000/api/sim/faults \
  -H "Content-Type: application/json" \
  -d '{"rate": 0.05}'
```

- `rate` is the probability that a reading is faulty (0 to 1).
- Fault kinds are missing value, duplicated timestamp and out-of-range spike,
  chosen at random and recorded in `quality_fault`.
- `GET /api/sim/faults` returns the current rate and imputation counters.
- Models never see `None`: `backend/imputation.py` replaces missing values with
  the last known good value and records `imputed_fields` on the reading.
- Raw readings feed `/api/data-quality`; cleaned readings feed the twin, models
  and charts. Both are visible, so imputation is never silent.
- Set `NEXUS_SIM_FAULT_RATE=0.05` to start with injection enabled.
- The **Plant** window of the interface has the same control.

The default is `0` (clean telemetry). Reset (`POST /api/reset`) clears the
fault rate counters and imputation state.

## Alerts

`backend/alerting.py` de-duplicates alerts: at most one alert per asset and kind
(LIMIT, HIGH_RISK, ANOMALY) per 120-second window. Without this, a persistent condition
would write one alert per simulator tick and bury the operator. `/api/alerts`
returns the most recent 40, and `POST /api/reset` clears the cooldown state.

## Security notes

- Without a key, only this computer is answered. Set `NEXUS_API_KEY` to open the API.
- Keys are compared with `hmac.compare_digest`.
- Each key carries a role: admin, engineer or viewer. For named users, put an
  identity provider in front of the API.
- The MQTT broker config is anonymous for local development. Enable
  authentication and TLS before any field deployment.
- Audit rows record actor/action/target/details for approvals and resets.
