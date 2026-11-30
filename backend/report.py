"""Generate an engineering report from current system state."""

from datetime import datetime


def generate_report(snapshot, predictions, alerts, drift, maintenance, energy):
    lines = []
    lines.append("# NEXUS Engineering Report")
    lines.append(f"Generated: {datetime.utcnow().isoformat()}Z")
    lines.append("")
    lines.append("## Equipment Status")
    for e, d in snapshot.items():
        r = d.get("reading", {})
        p = d.get("prediction", {})
        lines.append(f"- **{e}**: T={r.get('temperature')} C, V={r.get('vibration')}, P={r.get('pressure')}, E={r.get('energy')} kW | failure_prob={p.get('failure_probability')} RUL={p.get('remaining_useful_life_hours')}h anomaly={p.get('is_anomaly')}")
    lines.append("")
    lines.append("## Maintenance Priority")
    for m in maintenance:
        lines.append(f"- {m['equipment_id']}: {m['priority']} (fail={m['failure_probability']}, RUL={m['remaining_useful_life_hours']}h)")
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
    lines.append("- Simulated telemetry labeled. Real-hardware validation requires approved pilot.")
    return "\n".join(lines)
