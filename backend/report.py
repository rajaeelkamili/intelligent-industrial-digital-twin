"""Generate an engineering report from current system state."""

from datetime import datetime, timezone


def generate_report(snapshot, alerts, drift, maintenance, energy):
    lines = []
    lines.append("# NEXUS Engineering Report")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    lines.append("")
    lines.append("## Equipment Status")
    for e, d in snapshot.items():
        if not d:
            lines.append(f"- **{e}**: no reading yet")
            continue
        r = d.get("reading", {})
        p = d.get("prediction", {})
        lines.append(f"- **{e}**: T={r.get('temperature')} C, V={r.get('vibration')}, P={r.get('pressure')}, E={r.get('energy')} kW | risk_{p.get('risk_horizon_hours')}h={p.get('failure_probability')} RUL={p.get('remaining_useful_life_hours')}h anomaly={p.get('is_anomaly')}")
    lines.append("")
    lines.append("## Maintenance Priority")
    for m in maintenance:
        lines.append(f"- {m['equipment_id']}: {m['priority']} (risk={m['failure_probability']}, RUL={m['remaining_useful_life_hours']}h)")
    lines.append("")
    lines.append("## Drift")
    lines.append(f"- PSI={drift.get('psi')} status={drift.get('status')}")
    lines.append("")
    lines.append("## Alerts (recent)")
    for a in list(alerts)[:10]:
        lines.append(f"- [{a.get('type')}] {a.get('equipment_id')}: {a.get('message')}")
    lines.append("")
    lines.append("## Energy")
    for k, v in (energy or {}).items():
        lines.append(f"- {k}: {v}")
    lines.append("")
    lines.append("## Notes")
    lines.append("- Models are trained on simulated wear. They are not validated on real equipment.")
    return "\n".join(lines)
