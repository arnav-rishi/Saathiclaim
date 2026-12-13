"""SQLite claim store (one row per claim, JSON body)."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from .config import settings

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


def _db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(settings.db_path, check_same_thread=False)
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS claims (id TEXT PRIMARY KEY, created_at TEXT, updated_at TEXT, status TEXT, language TEXT, body TEXT)"
        )
        _conn.commit()
    return _conn


def save(claim: dict) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _lock:
        db = _db()
        db.execute(
            "INSERT INTO claims (id, created_at, updated_at, status, language, body) VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET updated_at=excluded.updated_at, status=excluded.status, language=excluded.language, body=excluded.body",
            (claim["claim_id"], now, now, claim["status"], claim["language"], json.dumps(claim, ensure_ascii=False)),
        )
        db.commit()


def get(claim_id: str) -> dict | None:
    with _lock:
        row = _db().execute("SELECT body FROM claims WHERE id=?", (claim_id,)).fetchone()
    return json.loads(row[0]) if row else None


def recent(limit: int = 50) -> list[dict]:
    with _lock:
        rows = _db().execute("SELECT body FROM claims ORDER BY updated_at DESC LIMIT ?", (limit,)).fetchall()
    return [json.loads(r[0]) for r in rows]
