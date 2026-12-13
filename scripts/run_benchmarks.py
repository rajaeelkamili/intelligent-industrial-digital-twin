"""Run the dataset evaluators and write an honest markdown report.

Usage:
    python scripts/run_benchmarks.py
    python scripts/run_benchmarks.py --cwru C:/data/cwru.csv --ims C:/data/ims.csv

By default the script prefers the derived real features in ``data/real/`` and
falls back to the synthetic fixtures when those are absent. The report states
exactly which file was scored and explicitly marks synthetic inputs.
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
REAL = os.path.join(ROOT, "data", "real")
REPORTS = os.path.join(ROOT, "reports")


def _default(name):
    real = os.path.join(REAL, name)
    return real if os.path.exists(real) else os.path.join(SAMPLES, name)


def _fmt(value):
    return f"{value:.4f}" if isinstance(value, float) else str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cwru", default=_default("cwru_features.csv"))
    parser.add_argument("--ims", default=_default("ims_features.csv"))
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
    else:
        lines += [
            "> Real datasets: CWRU 12k drive-end recordings and NASA/IMS Set 2.",
            "> Raw signals are not committed; derived features and provenance are.",
            "",
        ]

    cwru_result = evaluate_cwru(args.cwru)
    ims_result = evaluate_rul(args.ims)
    cwru_label = os.path.relpath(args.cwru, ROOT)
    ims_label = os.path.relpath(args.ims, ROOT)

    lines += ["## CWRU (fault detection)", ""]
    lines += ["File: `" + cwru_label + "`", "", "```json"]
    lines += [json.dumps(cwru_result, indent=2), "```", ""]
    lines += ["Metrics: " + ", ".join(
        f"{key}={_fmt(value)}" for key, value in cwru_result.get("metrics", {}).items()
    ), ""]

    lines += ["## NASA IMS (RUL regression)", ""]
    lines += ["File: `" + ims_label + "`", "", "```json"]
    lines += [json.dumps(ims_result, indent=2), "```", ""]
    lines += ["Metrics: " + ", ".join(
        f"{key}={_fmt(value)}" for key, value in ims_result.get("metrics", {}).items()
    ), ""]

    provenance_path = os.path.join(REAL, "provenance.json")
    if not synthetic and os.path.exists(provenance_path):
        with open(provenance_path, encoding="utf-8") as fh:
            provenance = json.load(fh)
        lines += ["## Provenance", "", "```json", json.dumps(provenance, indent=2), "```", ""]

    lines += [
        "## Interpretation",
        "",
    ]
    cwru_f1 = cwru_result.get("metrics", {}).get("f1")
    ims_skill = ims_result.get("metrics", {}).get("skill_score")
    if cwru_f1 is not None:
        lines.append(
            f"- CWRU baseline F1={cwru_f1:.3f}. With only four normal recordings, "
            "the normal class is under-represented; precision/recall are reported "
            "per split rather than hidden in an aggregate."
        )
    if ims_skill is not None:
        if ims_skill <= 0:
            lines.append(
                f"- IMS baseline skill score={ims_skill:.3f}: the feature-only "
                "linear model does not beat predicting the training mean. Raw "
                "time-domain features do not extrapolate RUL on this run; the next "
                "step is a health index (trend/slope features) and a capped RUL target."
            )
        else:
            lines.append(
                f"- IMS baseline skill score={ims_skill:.3f} versus the naive "
                "training-mean predictor."
            )
    lines.append("")

    lines += [
        "## Method",
        "",
        "- CWRU: logistic regression on time-domain features (RMS, kurtosis,",
        "  crest factor, std, skew), temporal 60/20/20 split by recording,",
        "  stratified fallback if the training prefix is single-class.",
        "- IMS: linear regression predicting RUL from condition features;",
        "  identifier/time columns are excluded to avoid target leakage.",
        "- Metrics: precision/recall/F1/false-alarm-rate and RMSE/MAE.",
        "",
        "## Limitations",
        "",
        "- Baselines are intentionally simple; they are not tuned.",
        "- CWRU recordings are ordered by condition, which limits a pure",
        "  temporal split; the stratified fallback is reported when used.",
        "- IMS RUL is approximated from sampled recording order.",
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
