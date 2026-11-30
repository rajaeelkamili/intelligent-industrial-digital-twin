"""Audit logging for recommendations and approvals."""

import sqlite3, time, os, json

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
    init()
    conn = sqlite3.connect(DB)
    conn.execute("INSERT INTO audit (ts,actor,action,target,details) VALUES (?,?,?,?,?)",
                 (time.time(), actor, action, target, json.dumps(details or {})))
    conn.commit()
    conn.close()


def recent(limit=50):
    init()
    conn = sqlite3.connect(DB)
    rows = conn.execute("SELECT ts,actor,action,target,details FROM audit ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [{"ts": r[0], "actor": r[1], "action": r[2], "target": r[3], "details": json.loads(r[4])} for r in rows]
