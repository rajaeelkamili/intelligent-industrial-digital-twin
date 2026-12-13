"""Extract time-domain features from the downloaded real datasets.

CWRU: one row per .mat recording (features averaged over 4096-sample segments).
IMS: one row per bearing per recording, with RUL measured in original recording
intervals (files are sampled every 14th recording).

Outputs go to ``data/real/`` and are committed; raw data stays in
``data/raw/`` and is ignored by git.
"""

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.io import loadmat
from scipy.stats import kurtosis, skew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "data", "real")
CWRU_RAW = os.path.join(RAW, "cwru")
IMS_RAW = os.path.join(RAW, "ims")

IMS_SAMPLE_EVERY = 14


def segment_features(segment):
    segment = np.asarray(segment, dtype=float)
    segment = segment - segment.mean()
    rms = float(np.sqrt(np.mean(segment ** 2)))
    peak = float(np.max(np.abs(segment)))
    spectrum = np.abs(np.fft.rfft(segment))
    freqs = np.fft.rfftfreq(len(segment))
    total = float(spectrum.sum()) + 1e-12
    nyquist = float(freqs[-1]) if len(freqs) > 1 else 1.0
    features = {
        "rms": round(rms, 6),
        "kurtosis": round(float(kurtosis(segment, fisher=True)), 6),
        "crest": round(peak / rms, 6) if rms > 0 else 0.0,
        "std": round(float(np.std(segment)), 6),
        "skew": round(float(skew(segment)), 6),
        "spec_centroid": round(float((freqs * spectrum).sum() / total / nyquist), 6),
        "spec_dom": round(float(freqs[int(np.argmax(spectrum))] / nyquist), 6),
    }
    # Six equal frequency bands, normalised to Nyquist so the same code works
    # for CWRU (12 kHz) and IMS (20 kHz) without hard-coding a sample rate.
    edges = np.linspace(0.0, nyquist, 7)
    for index in range(6):
        low, high = edges[index], edges[index + 1]
        mask = (freqs >= low) & (freqs < high if index < 5 else freqs <= high)
        features[f"band{index + 1}"] = round(float(spectrum[mask].sum() / total), 6)
    return features


FEATURE_NAMES = [
    "rms", "kurtosis", "crest", "std", "skew",
    "spec_centroid", "spec_dom",
    "band1", "band2", "band3", "band4", "band5", "band6",
]


def cwru_features():
    rows = []
    for name in sorted(os.listdir(CWRU_RAW)):
        if not name.endswith(".mat"):
            continue
        label, number = name.replace(".mat", "").split("_")
        mat = loadmat(os.path.join(CWRU_RAW, name))
        key = next((k for k in mat if k.endswith("_DE_time")), None)
        if key is None:
            continue
        signal = np.ravel(mat[key])
        segments = [signal[i : i + 4096] for i in range(0, len(signal) - 4096 + 1, 4096)]
        if not segments:
            continue
        feats = [segment_features(s) for s in segments]
        row = {"file": name, "label": label, "fault": 0 if label == "normal" else 1}
        row["fault_type"] = "normal" if label == "normal" else (
            "IR" if label.startswith("IR") else "OR" if label.startswith("OR") else "B"
        )
        row["severity"] = 0 if label == "normal" else int(label[2:])
        for metric in FEATURE_NAMES:
            row[metric] = round(float(np.mean([f[metric] for f in feats])), 6)
        rows.append(row)
    return pd.DataFrame(rows)


def ims_features():
    files = sorted(f for f in os.listdir(IMS_RAW) if not f.endswith(".json"))
    rows = []
    for index, name in enumerate(files):
        path = os.path.join(IMS_RAW, name)
        try:
            data = np.loadtxt(path)
        except Exception:
            continue
        if data.ndim != 2 or data.shape[1] < 4:
            continue
        rul = (len(files) - 1 - index) * IMS_SAMPLE_EVERY
        for bearing in range(4):
            feats = segment_features(data[:, bearing])
            rows.append({"file": name, "bearing": bearing + 1, "rul": rul, **feats})
    return pd.DataFrame(rows)


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    os.makedirs(OUT, exist_ok=True)
    cwru_path = os.path.join(OUT, "cwru_features.csv")
    ims_path = os.path.join(OUT, "ims_features.csv")

    cwru = cwru_features()
    ims = ims_features()
    if cwru.empty:
        print("No CWRU raw files. Run scripts/fetch_real_datasets.py --cwru first.")
        sys.exit(1)
    if ims.empty:
        print("No IMS raw files. Run scripts/fetch_real_datasets.py --ims first.")
        sys.exit(1)

    cwru.to_csv(cwru_path, index=False)
    ims.to_csv(ims_path, index=False)

    provenance = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "cwru": {
            "source": "CWRU Bearing Data Center, 12k drive-end recordings",
            "rows": int(len(cwru)),
            "recordings": int(cwru["file"].nunique()),
            "classes": cwru["label"].value_counts().to_dict(),
            "features": FEATURE_NAMES,
            "extraction": (
                "mean of per-4096-sample segment features on the DE channel "
                "(time domain plus normalised FFT band energies)"
            ),
            "file": os.path.basename(cwru_path),
            "sha256": _sha256(cwru_path),
        },
        "ims": {
            "source": "NASA Prognostics Data Repository / IMS Set 2 (University of Cincinnati)",
            "rows": int(len(ims)),
            "recordings_sampled": int(ims["file"].nunique()),
            "sample_every": IMS_SAMPLE_EVERY,
            "features": FEATURE_NAMES,
            "extraction": (
                "full 1-second recording per bearing channel (20,480 points), "
                "time domain plus normalised FFT band energies"
            ),
            "rul_unit": "original recording intervals (approximate, sampling step 14)",
            "file": os.path.basename(ims_path),
            "sha256": _sha256(ims_path),
        },
        "note": "Derived features only. Raw data remains outside version control.",
    }
    with open(os.path.join(OUT, "provenance.json"), "w", encoding="utf-8") as fh:
        json.dump(provenance, fh, indent=2)

    print(f"CWRU: {len(cwru)} rows -> {cwru_path}")
    print(f"IMS:  {len(ims)} rows -> {ims_path}")


if __name__ == "__main__":
    main()
