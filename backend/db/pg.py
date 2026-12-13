"""Optional PostgreSQL backend for audit and model registry.

Enabled only when ``NEXUS_PG_DSN`` is set and ``psycopg`` is importable. Every
call is wrapped by the callers so a missing/failed database falls back to the
local SQLite implementation.
"""

import os
import threading

PG_DSN = os.getenv("NEXUS_PG_DSN", "")
_LOCK = threading.Lock()
_SCHEMA_READY = False

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS nexus_audit (
        id BIGSERIAL PRIMARY KEY,
        ts DOUBLE PRECISION NOT NULL,
        actor TEXT NOT NULL,
        action TEXT NOT NULL,
        target TEXT NOT NULL,
        details TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS nexus_models (
        id BIGSERIAL PRIMARY KEY,
        name TEXT NOT NULL,
        version TEXT NOT NULL,
        stage TEXT NOT NULL,
        metrics TEXT NOT NULL,
        created DOUBLE PRECISION NOT NULL
    )""",
]


def enabled():
    if not PG_DSN:
        return False
    try:
        import psycopg  # noqa: F401
    except Exception:
        return False
    return True


def _connect():
    import psycopg

    return psycopg.connect(PG_DSN, connect_timeout=3)


def ensure_schema():
    global _SCHEMA_READY
    if _SCHEMA_READY or not enabled():
        return
    with _LOCK:
        if _SCHEMA_READY:
            return
        with _connect() as conn:
            with conn.cursor() as cur:
                for statement in SCHEMA:
                    cur.execute(statement)
            conn.commit()
        _SCHEMA_READY = True


def execute(statement, params=()):
    ensure_schema()
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(statement, params)
        conn.commit()


def fetchall(statement, params=()):
    ensure_schema()
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(statement, params)
            return cur.fetchall()


def status():
    if not PG_DSN:
        return {"enabled": False, "reason": "NEXUS_PG_DSN not set"}
    try:
        ensure_schema()
        fetchall("SELECT 1")
        return {"enabled": True, "backend": "postgresql"}
    except Exception as exc:
        return {"enabled": False, "reason": str(exc)}
