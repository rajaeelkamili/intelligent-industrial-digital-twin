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
| Unauthenticated API access | read/modify state | local calls only without a key; otherwise a key on every `/api` route and on `/ws` | no per-user identity |
| Role spoofing | privilege escalation | the role comes from the key, never from the caller | shared keys |
| Another web site using the browser | commands, data theft | no CORS, origin check, `SameSite=Strict` HttpOnly session | none identified |
| Reading server files | data disclosure | no endpoint takes a path | none identified |
| MQTT spoofing | false telemetry, wrong decisions | broker reachable only locally by default | anonymous broker in dev compose |
| MQTT eavesdropping | data disclosure | local network only | no TLS |
| Replay of old readings | stale state | timestamps + data-quality monitor | no nonce/signature |
| API key leakage | access of its role | env var, not committed, never stored by the page | no rotation |
| SQL injection | data loss | parameterised queries | none identified |
| Forged audit entries | false history | no endpoint writes the audit log directly | none identified |
| SQLite file tampering | false audit trail | local volume permissions | no hash-chaining |
| Denial of service | unavailable twin | bounded buffers, background loop | no rate limiting |
| Dependency compromise | supply chain | pinned minimum versions | no lockfile/SBOM |

## 4. Deployment requirements

- Put the API behind a reverse proxy with TLS and real authentication.
- Set `NEXUS_API_KEY` (required by the compose file); prefer OIDC in front of the proxy.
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
risks are (1) trusting simulated failure probabilities, (2) shared keys
instead of named users, and (3) anonymous MQTT in the development compose file.
All three must be closed before a field pilot.
