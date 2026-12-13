"""Run the dataset evaluators and write an honest markdown report.

Usage:
    python scripts/run_benchmarks.py
    python scripts/run_benchmarks.py --cwru C:/data/cwru.csv --ims C:/data/ims.csv

The report states the exact file it scored. When run on the bundled fixtures
it is explicitly marked SYNTHETIC; never quote those numbers as real-world
benchmark results.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.datasets.cwru import evaluate as evaluate_cwru
from backend.datasets.ims import evaluate_rul

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "data", "samples")
REPORTS = os.path.join(ROOT, "reports")


def _fmt(value):
    return f"{value:.4f}" if isinstance(value, float) else str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cwru", default=os.path.join(SAMPLES, "cwru_synthetic.csv"))
    parser.add_argument("--ims", default=os.path.join(SAMPLES, "ims_synthetic.csv"))
    parser.add_argument("--out", default=os.path.join(REPORTS, "benchmark-report.md"))
    args = parser.parse_args()

    synthetic = os.path.abspath(args.cwru).startswith(os.path.abspath(SAMPLES))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines = ["# NEXUS Benchmark Report", "", f"Generated: {now}", ""]
    if synthetic:
        lines += [
            "> **SYNTHETIC FIXTURES — NOT REAL BENCHMARK RESULTS.**",
            "> These files only exercise the pipelines end-to-end. See",
            "> `data/samples/README.md` for how to score the real CWRU/NASA IMS data.",
            "",
        ]

    lines += ["## CWRU (fault detection)", ""]
    lines += ["File: `" + args.cwru + "`", "", "```json"]
    lines += [json.dumps(evaluate_cwru(args.cwru), indent=2), "```", ""]

    lines += ["## NASA IMS (RUL regression)", ""]
    lines += ["File: `" + args.ims + "`", "", "```json"]
    lines += [json.dumps(evaluate_rul(args.ims), indent=2), "```", ""]

    lines += [
        "## Method",
        "",
        "- CWRU: logistic regression on numeric features, temporal 60/20/20 split,",
        "  stratified fallback if the training prefix is single-class.",
        "- IMS: linear regression predicting RUL from condition features; cycle/time",
        "  columns are excluded to avoid target leakage.",
        "- Metrics: precision/recall/F1/false-alarm-rate and RMSE/MAE.",
        "",
        "## Limitations",
        "",
        "- Baselines are intentionally simple; they are not tuned.",
        "- No claim is made about performance on the user's pump.",
        "- Real-world validation requires an approved pilot with labelled failures.",
        "",
    ]

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
