"""Download the real CWRU and NASA/IMS bearing datasets.

Raw files land in ``data/raw/`` which is git-ignored. Nothing is fabricated:
the script refuses to continue if a download fails, and records every URL in
``data/raw/provenance.json``.

Usage:
    python scripts/fetch_real_datasets.py --all
    python scripts/fetch_real_datasets.py --cwru
    python scripts/fetch_real_datasets.py --ims
"""

import argparse
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
CWRU_DIR = os.path.join(RAW, "cwru")
IMS_DIR = os.path.join(RAW, "ims")
PROVENANCE = os.path.join(RAW, "provenance.json")

CWRU_BASE = "https://engineering.case.edu/sites/default/files/"
CWRU_FILES = {
    "normal": [97, 98, 99, 100],
    "IR007": [105, 106, 107, 108],
    "B007": [118, 119, 120, 121],
    "OR007": [130, 131, 132, 133],
    "IR014": [144, 145, 146, 147],
    "B014": [156, 158, 159, 160],
    "OR014": [169, 170, 171, 172],
    "IR021": [185, 186, 187, 188],
    "B021": [197, 198, 199, 200],
    "OR021": [209, 210, 211, 212],
}

IMS_REPO_API = "https://api.github.com/repos/RicardoPSLopes/IMS-DATASET/git/trees/main?recursive=1"
IMS_RAW_BASE = "https://raw.githubusercontent.com/RicardoPSLopes/IMS-DATASET/main/"
IMS_SAMPLE_EVERY = 14  # 984 recordings in set 2 -> ~71 sampled files


def _download(url, path, timeout=60):
    if os.path.exists(path) and os.path.getsize(path) > 1024:
        return path, os.path.getsize(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "NEXUS-research/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response, open(path, "wb") as fh:
        fh.write(response.read())
    return path, os.path.getsize(path)


def _run_downloads(jobs, workers=6):
    results = []
    failures = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_download, url, path): (url, path) for url, path in jobs}
        for future in as_completed(futures):
            url, path = futures[future]
            try:
                results.append(future.result())
                print(f"ok  {os.path.basename(path)}")
            except Exception as exc:
                failures.append({"url": url, "error": str(exc)})
                print(f"ERR {url} -> {exc}")
    return results, failures


def fetch_cwru():
    jobs = []
    for label, files in CWRU_FILES.items():
        for number in files:
            url = f"{CWRU_BASE}{number}.mat"
            jobs.append((url, os.path.join(CWRU_DIR, f"{label}_{number}.mat")))
    print(f"CWRU: {len(jobs)} files")
    return _run_downloads(jobs)


def _ims_file_list():
    req = urllib.request.Request(IMS_REPO_API, headers={"User-Agent": "NEXUS-research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as response:
        tree = json.loads(response.read())
    names = [
        item["path"]
        for item in tree.get("tree", [])
        if item["path"].startswith("data/") and item.get("type") == "blob"
    ]
    names.sort()
    return names


def fetch_ims():
    names = _ims_file_list()
    sampled = names[::IMS_SAMPLE_EVERY]
    print(f"IMS set 2: {len(names)} recordings available, sampling {len(sampled)}")
    jobs = [
        (IMS_RAW_BASE + name, os.path.join(IMS_DIR, os.path.basename(name)))
        for name in sampled
    ]
    return _run_downloads(jobs, workers=4)


def _write_provenance(cwru, ims, failures):
    os.makedirs(RAW, exist_ok=True)
    data = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "cwru": {
            "source": "Case Western Reserve University Bearing Data Center",
            "url": "https://engineering.case.edu/bearingdatacenter/download-data-file",
            "citation": "Smith, W.A. and Randall, R.B. (2015). Rolling element bearing diagnostics using the Case Western Reserve University data: A benchmark study. Mechanical Systems and Signal Processing.",
            "files": len(cwru),
        },
        "ims": {
            "source": "NASA Prognostics Data Repository / IMS, University of Cincinnati (Set 2)",
            "url": "https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/",
            "mirror": IMS_REPO_API,
            "citation": "J. Lee, H. Qiu, G. Yu, J. Lin, and Rexnord Technical Services (2007). IMS Bearing Data Set, NASA Prognostics Data Repository.",
            "files": len(ims),
        },
        "failures": failures,
        "note": "Raw data is not committed. Derived features are reproducible with scripts/prepare_real_datasets.py.",
    }
    with open(PROVENANCE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    print(f"wrote {PROVENANCE}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--cwru", action="store_true")
    parser.add_argument("--ims", action="store_true")
    args = parser.parse_args()
    if not (args.all or args.cwru or args.ims):
        parser.error("choose --all, --cwru or --ims")

    cwru, ims, failures = [], [], []
    if args.all or args.cwru:
        cwru, failed = fetch_cwru()
        failures += failed
    if args.all or args.ims:
        ims, failed = fetch_ims()
        failures += failed

    if failures:
        print(f"{len(failures)} download(s) failed. Raw files are incomplete.")
        _write_provenance(cwru, ims, failures)
        sys.exit(1)
    _write_provenance(cwru, ims, [])
    print(f"done: {len(cwru)} CWRU files, {len(ims)} IMS files")


if __name__ == "__main__":
    main()
