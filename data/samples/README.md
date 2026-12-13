# Sample datasets

Everything in this folder is **SYNTHETIC**. It exists so the benchmark
endpoints can be exercised end-to-end on a laptop, and so the tests have a
deterministic fixture.

These files are **not** the real CWRU or NASA IMS datasets and must never be
quoted as real-world benchmark results. Real datasets are large, need
registration/extraction, and live outside this repository.

## Real datasets

- **CWRU Bearing Data Center** — <https://engineering.case.edu/bearingdatacenter>
  Download the `.mat` files, extract time-domain features (RMS, kurtosis,
  crest factor, …) and export a CSV with a `fault` column (0/1 or class name).
- **NASA IMS / Center for Intelligent Maintenance Systems** — run-to-failure
  bearing data, distributed via the NASA Prognostics Data Repository:
  <https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/>
  Export a CSV with numeric features and a `rul` column (or time-ordered rows).

The repository now ships derived features and full provenance in `data/real/`:

```
python scripts/fetch_real_datasets.py --all
python scripts/prepare_real_datasets.py
python scripts/run_benchmarks.py
```

Raw signals stay in `data/raw/` (git-ignored). Only the derived feature CSVs
and `data/real/provenance.json` are committed, so the benchmark is reproducible
without redistributing the original datasets.

Place other real CSVs anywhere outside git (they are large) and call:

```
GET /api/benchmarks/cwru?path=C:/data/cwru_features.csv
GET /api/benchmarks/ims?path=C:/data/ims_features.csv
```

Both endpoints fit a simple baseline on a temporal split and score the
held-out tail. They are deliberately simple: the goal is a defensible,
reproducible pipeline, not a leaderboard number.

## Regenerate the synthetic fixtures

```
python scripts/make_sample_datasets.py
```
