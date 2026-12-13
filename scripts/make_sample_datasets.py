"""Generate clearly-labelled SYNTHETIC fixtures for the CWRU/IMS evaluators.

These files only exist to exercise the dataset pipelines end-to-end. They are
NOT the real CWRU or NASA IMS datasets and must never be quoted as benchmark
results. See ``data/samples/README.md`` and ``docs/07-data-strategy.md`` for
how to obtain the real datasets.
"""

import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "samples")


def make_cwru(path, n=1200, seed=42):
    rng = np.random.default_rng(seed)
    # Fault condition is sampled across the whole record, like CWRU's
    # per-condition file layout, so a temporal prefix still sees both classes.
    fault = (rng.random(n) < 0.32).astype(int)
    severity = fault * rng.uniform(0.5, 1.0, n)
    vibration = 0.35 + 1.6 * severity + rng.normal(0, 0.08, n)
    kurtosis = 2.8 + 4.5 * severity + rng.normal(0, 0.25, n)
    temperature = 45 + 18 * severity + rng.normal(0, 0.6, n)
    df = pd.DataFrame(
        {
            "vibration_rms": vibration.round(4),
            "kurtosis": kurtosis.round(4),
            "temperature_c": temperature.round(3),
            "fault": fault,
        }
    )
    df.to_csv(path, index=False)
    return path


def make_ims(path, n=900, seed=7):
    rng = np.random.default_rng(seed)
    cycle = np.arange(n)
    wear = (cycle / max(1, n - 1)) ** 1.4
    vibration = 0.3 + 2.2 * wear + rng.normal(0, 0.05 + 0.08 * wear, n)
    kurtosis = 2.9 + 5.0 * wear + rng.normal(0, 0.2, n)
    rul = (n - 1 - cycle).astype(float)
    df = pd.DataFrame(
        {
            "cycle": cycle,
            "vibration_rms": vibration.round(4),
            "kurtosis": kurtosis.round(4),
            "rul": rul,
        }
    )
    df.to_csv(path, index=False)
    return path


def main():
    os.makedirs(OUT, exist_ok=True)
    c = make_cwru(os.path.join(OUT, "cwru_synthetic.csv"))
    i = make_ims(os.path.join(OUT, "ims_synthetic.csv"))
    print(f"wrote {c}")
    print(f"wrote {i}")


if __name__ == "__main__":
    main()
