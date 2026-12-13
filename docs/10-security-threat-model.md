# NEXUS — Security Threat Model

## 1. Assets

- Telemetry stream and derived predictions (integrity, availability).
- API keys and database credentials (confidentiality).
- Audit trail and model registry (integrity, non-repudiation).
- Physical asset safety (indirect: decisions taken from outputs).

## 2. Actors

- Plant operator (viewer), maintenance engineer, administrator.
- Network attacker with access to the plant IT/OT boundary.
- Malicious or compromised sensor / MQTT publisher.
- Insider with legitimate credentials.

## 3. Threats and current controls

| Threat | Impact | Current control | Gap |
| --- | --- | --- | --- |
| Unauthenticated API access | read/modify state | optional `NEXUS_API_KEY`, constant-time compare | no OIDC/JWT, no per-user identity |
| Role spoofing via `X-Role` | privilege escalation | demo-only role header | must be replaced by real authz |
| MQTT spoofing | false telemetry, wrong decisions | broker reachable only locally by default | anonymous broker in dev compose |
| MQTT eavesdropping | data disclosure | local network only | no TLS |
| Replay of old readings | stale state | timestamps + data-quality monitor | no nonce/signature |
| API key leakage | full access | env var, not committed | no rotation, no per-key scope |
| SQL injection | data loss | parameterised queries | none identified |
| SQLite file tampering | false audit trail | local volume permissions | no hash-chaining |
| Model poisoning via CSV upload | wrong scores | path is operator-supplied, not user upload | no schema allow-list |
| Denial of service | unavailable twin | bounded buffers, background loop | no rate limiting |
| Dependency compromise | supply chain | pinned minimum versions | no lockfile/SBOM |

## 4. Deployment requirements

- Put the API behind a reverse proxy with TLS and real authentication.
- Enable `NEXUS_API_KEY` at minimum; prefer OIDC in front of the proxy.
- Enable MQTT authentication and TLS; disable anonymous access.
- Segment OT and IT networks; do not expose the broker or databases publicly.
- Restrict `docker compose` ports to localhost in production.
- Run PostgreSQL/InfluxDB with non-default credentials and backups.
- Rotate keys, review audit logs, and alert on repeated 401/403.

## 5. Data handling

- Simulated readings are labelled `simulated: true`.
- Raw public datasets are not committed; derived features and provenance are.
- Audit rows store actor/action/target/details. Do not put secrets in details.
- No personal data is processed by the platform.

## 6. Residual risk

The project remains a research/demonstration platform. The largest residual
risks are (1) trusting simulated failure probabilities, (2) weak authentication
if the API is exposed, and (3) anonymous MQTT in the development compose file.
All three must be closed before a field pilot.
