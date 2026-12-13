"""Audit logging for recommendations and approvals.

Uses PostgreSQL when ``NEXUS_PG_DSN`` is configured and reachable, otherwise a
local SQLite file. Every write carries a UTC timestamp and free-form JSON
details so approvals can be reconstructed later.
"""

import json
import os
import sqlite3
import time

from backend.db import pg

DB = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "audit.db")
os.makedirs(os.path.dirname(DB), exist_ok=True)


def init():
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts REAL, actor TEXT, action TEXT, target TEXT, details TEXT)""")
    conn.commit()
    conn.close()


def log(actor, action, target, details=None):
    payload = json.dumps(details or {})
    if pg.enabled():
        try:
            pg.execute(
                "INSERT INTO nexus_audit (ts, actor, action, target, details) VALUES (%s, %s, %s, %s, %s)",
                (time.time(), actor, action, target, payload),
            )
            return
        except Exception:
            pass
    init()
    conn = sqlite3.connect(DB)
    conn.execute(
        "INSERT INTO audit (ts,actor,action,target,details) VALUES (?,?,?,?,?)",
        (time.time(), actor, action, target, payload),
    )
    conn.commit()
    conn.close()


def recent(limit=50):
    limit = max(1, min(int(limit), 500))
    if pg.enabled():
        try:
            rows = pg.fetchall(
                "SELECT ts, actor, action, target, details FROM nexus_audit ORDER BY ts DESC LIMIT %s",
                (limit,),
            )
            return [
                {"ts": r[0], "actor": r[1], "action": r[2], "target": r[3], "details": json.loads(r[4])}
                for r in rows
            ]
        except Exception:
            pass
    init()
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT ts,actor,action,target,details FROM audit ORDER BY ts DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [
        {"ts": r[0], "actor": r[1], "action": r[2], "target": r[3], "details": json.loads(r[4])}
        for r in rows
    ]
