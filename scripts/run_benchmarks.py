"""Score the methods on the real public recordings and write the report.

    python scripts/run_benchmarks.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.datasets import cwru, ims


def _rate(r):
    low, high = r["interval_95"]
    return f"{r['count']} of {r['of']} (95 % interval: {low:.0%} to {high:.0%})"


def report(faults, life):
    level = faults["vibration_level_alone"]
    hours = [s["warning_hours"] for s in life["settings_tried"]]
    others = {b: h for b, h in life["warning_hours"].items() if b != life["failed_bearing"]}
    lines = [
        "# Results on real public recordings",
        "",
        "Written by `scripts/run_benchmarks.py` from `data/real/`. Sources, extraction",
        "and checksums are in `data/real/provenance.json`. These recordings test the",
        "methods. They train none of the live models.",
        "",
        "## CWRU: detecting a bearing fault",
        "",
        f"{faults['recordings']['faulty']} faulty and {faults['recordings']['healthy']} healthy recordings. Each one is judged by a model that saw",
        "neither its fault type nor its motor load.",
        "",
        f"- Faults detected: {_rate(faults['faults_detected'])}",
        f"- False alarms: {_rate(faults['false_alarms'])}",
        "",
        "**How to read it.** With four healthy recordings, zero false alarms is compatible",
        f"with a true rate as high as {faults['false_alarms']['interval_95'][1]:.0%}. The task is also easy: the vibration level alone",
        f"separates every recording (healthy up to {level['highest_healthy_rms']:.3f}, faulty from {level['lowest_faulty_rms']:.3f}). These"
        if level["separates_every_recording"]
        else "with a much higher true rate. These",
        "faults were machined on purpose, and are cleaner than natural wear.",
        "",
        "## NASA/IMS Set 2: warning before a failure",
        "",
        f"Four bearings on one shaft, {life['duration_hours']:.0f} hours. Bearing {life['failed_bearing']} failed at the end.",
        "",
        "| Bearing | First alarm before the end |",
        "| --- | --- |",
    ]
    for bearing, value in life["warning_hours"].items():
        name = f"{bearing} (failed)" if bearing == life["failed_bearing"] else str(bearing)
        lines.append(f"| {name} | {'no alarm' if value is None else f'{value:.0f} h'} |")
    lines += [
        "",
        f"Over {len(hours)} settings of the alarm, the warning for bearing {life['failed_bearing']} stays between {min(hours):.0f} and {max(hours):.0f} hours.",
        "",
        f"**How to read it.** The failed bearing raises the first alarm, but {sum(h is not None for h in others.values())} of the other {len(others)} also",
        "raise one later. They share the shaft, so they may feel the same vibration. The",
        "alarm tells that something is wrong on the line sooner than it tells which bearing.",
        "One failure is one example, not a success rate.",
        "",
        "**No remaining-life score.** Earlier versions reported one. On this data the model",
        "did worse (RMSE 331) than repeating the last value seen in training (RMSE 209),",
        "so it was removed.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    real = os.path.join(ROOT, "data", "real")
    text = report(
        cwru.evaluate(os.path.join(real, "cwru_features.csv")),
        ims.evaluate(os.path.join(real, "ims_features.csv")),
    )
    with open(os.path.join(ROOT, "reports", "benchmark-report.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(text)
