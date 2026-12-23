"""Model registry with PostgreSQL when configured, SQLite otherwise.

Tracks model versions, lifecycle stage and the metrics collected at
registration. It is deliberately small: the objective is traceability, not a
full MLOps platform.
"""

import json
import os
import sqlite3
import time

from backend.db import pg

DB = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "registry.db")
os.makedirs(os.path.dirname(DB), exist_ok=True)


def init():
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS models (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, version TEXT, stage TEXT, metrics TEXT, created REAL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS datasets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, version TEXT, source TEXT, simulated INTEGER, created REAL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_id INTEGER, dataset_id INTEGER, params TEXT, metrics TEXT, created REAL)""")
    conn.commit()
    conn.close()


def register_model(name, version, stage="staging", metrics=None):
    metrics = metrics or {}
    known = next((m for m in list_models() if (m["name"], m["version"]) == (name, version)), None)
    if known and (known["stage"], known["metrics"]) == (stage, metrics):
        return  # same model as at the last start
    payload = json.dumps(metrics)
    if pg.enabled():
        try:
            pg.execute(
                "INSERT INTO nexus_models (name, version, stage, metrics, created) VALUES (%s, %s, %s, %s, %s)",
                (name, version, stage, payload, time.time()),
            )
            return
        except Exception:
            pass
    init()
    conn = sqlite3.connect(DB)
    conn.execute(
        "INSERT INTO models (name,version,stage,metrics,created) VALUES (?,?,?,?,?)",
        (name, version, stage, payload, time.time()),
    )
    conn.commit()
    conn.close()


def list_models():
    if pg.enabled():
        try:
            rows = pg.fetchall(
                "SELECT id, name, version, stage, metrics, created FROM nexus_models ORDER BY created DESC"
            )
            return [
                {
                    "id": r[0],
                    "name": r[1],
                    "version": r[2],
                    "stage": r[3],
                    "metrics": json.loads(r[4]),
                    "created": r[5],
                }
                for r in rows
            ]
        except Exception:
            pass
    init()
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT id,name,version,stage,metrics,created FROM models ORDER BY created DESC"
    ).fetchall()
    conn.close()
    return [
        {"id": r[0], "name": r[1], "version": r[2], "stage": r[3], "metrics": json.loads(r[4]), "created": r[5]}
        for r in rows
    ]
