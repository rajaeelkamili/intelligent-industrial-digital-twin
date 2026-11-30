"""Simple SQLite-backed model registry."""

import sqlite3, json, time, os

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
    init()
    conn = sqlite3.connect(DB)
    conn.execute("INSERT INTO models (name,version,stage,metrics,created) VALUES (?,?,?,?,?)",
                 (name, version, stage, json.dumps(metrics or {}), time.time()))
    conn.commit()
    conn.close()


def list_models():
    init()
    conn = sqlite3.connect(DB)
    rows = conn.execute("SELECT id,name,version,stage,metrics,created FROM models ORDER BY created DESC").fetchall()
    conn.close()
    result = []
    for r in rows:
        result.append({"id": r[0], "name": r[1], "version": r[2], "stage": r[3], "metrics": json.loads(r[4]), "created": r[5]})
    return result
