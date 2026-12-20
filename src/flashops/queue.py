"""Persistent SQLite task queue for FlashOps router MVP."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()

STATUS_PENDING = "pending"
STATUS_LEASED = "leased"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
MAX_PROMPT_CHARS = 20_000
_TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def db_path() -> Path:
    raw = os.environ.get("FLASHOPS_QUEUE_DB", "")
    if raw:
        return Path(raw)
    root = Path(os.environ.get("FLASHOPS_DATA", "flashops/var"))
    root.mkdir(parents=True, exist_ok=True)
    return root / "flashops_queue.db"


def _conn(path: Path | None = None) -> sqlite3.Connection:
    p = path or db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(p), timeout=10.0, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=10000")
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            prompt TEXT NOT NULL,
            allow_nexus_fallback INTEGER NOT NULL DEFAULT 0,
            lease_owner TEXT,
            lease_until TEXT,
            attempts INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            result_json TEXT,
            error TEXT
        )
        """
    )
    c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)")
    c.commit()
    return c


def enqueue(
    prompt: str,
    *,
    task_id: str | None = None,
    allow_nexus_fallback: bool = False,
    path: Path | None = None,
) -> dict[str, Any]:
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"prompt exceeds {MAX_PROMPT_CHARS} characters")
    tid = task_id or f"ops_{uuid.uuid4().hex[:12]}"
    if not isinstance(tid, str) or not _TASK_ID_RE.match(tid):
        raise ValueError("task_id must match [A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
    now = _now_iso()
    with _LOCK:
        conn = _conn(path)
        try:
            conn.execute(
                """
                INSERT INTO tasks(
                    task_id, status, prompt, allow_nexus_fallback,
                    lease_owner, lease_until, attempts, created_at, updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?)
                """,
                (tid, STATUS_PENDING, prompt, int(allow_nexus_fallback), None, None, 0, now, now),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    return {"task_id": tid, "status": STATUS_PENDING, "created_at": now}


def claim_next(
    worker_id: str,
    lease_seconds: int = 120,
    path: Path | None = None,
) -> dict[str, Any] | None:
    if lease_seconds <= 0:
        raise ValueError("lease_seconds must be positive")
    now = datetime.now(timezone.utc)
    lease_until = datetime.fromtimestamp(now.timestamp() + lease_seconds, tz=timezone.utc).isoformat()
    with _LOCK:
        conn = _conn(path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM tasks WHERE status=? ORDER BY created_at, task_id LIMIT 1",
                (STATUS_PENDING,),
            ).fetchone()
            if not row:
                conn.rollback()
                return None
            cur = conn.execute(
                """
                UPDATE tasks SET status=?, lease_owner=?, lease_until=?, attempts=attempts+1,
                updated_at=? WHERE task_id=? AND status=?
                """,
                (STATUS_LEASED, worker_id, lease_until, _now_iso(), row["task_id"], STATUS_PENDING),
            )
            if cur.rowcount != 1:
                conn.rollback()
                return None
            out = dict(conn.execute("SELECT * FROM tasks WHERE task_id=?", (row["task_id"],)).fetchone())
            conn.commit()
            return out
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def claim_task(
    task_id: str,
    worker_id: str,
    lease_seconds: int = 120,
    path: Path | None = None,
) -> dict[str, Any] | None:
    """Atomically claim one specific pending task (used by the chat console)."""
    if lease_seconds <= 0:
        raise ValueError("lease_seconds must be positive")
    now = datetime.now(timezone.utc)
    lease_until = datetime.fromtimestamp(now.timestamp() + lease_seconds, tz=timezone.utc).isoformat()
    with _LOCK:
        conn = _conn(path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM tasks WHERE task_id=? AND status=?",
                (task_id, STATUS_PENDING),
            ).fetchone()
            if not row:
                conn.rollback()
                return None
            cur = conn.execute(
                """
                UPDATE tasks SET status=?, lease_owner=?, lease_until=?, attempts=attempts+1,
                updated_at=? WHERE task_id=? AND status=?
                """,
                (STATUS_LEASED, worker_id, lease_until, _now_iso(), task_id, STATUS_PENDING),
            )
            if cur.rowcount != 1:
                conn.rollback()
                return None
            out = dict(conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone())
            conn.commit()
            return out
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def complete(
    task_id: str,
    result: dict[str, Any],
    *,
    path: Path | None = None,
) -> bool:
    with _LOCK:
        conn = _conn(path)
        try:
            cur = conn.execute(
                """
                UPDATE tasks SET status=?, result_json=?, error=NULL, lease_owner=NULL,
                lease_until=NULL, updated_at=? WHERE task_id=? AND status=?
                """,
                (STATUS_DONE, json.dumps(result, ensure_ascii=False), _now_iso(), task_id, STATUS_LEASED),
            )
            conn.commit()
            return cur.rowcount == 1
        finally:
            conn.close()


def fail_task(
    task_id: str,
    error: str,
    *,
    requeue: bool = False,
    path: Path | None = None,
) -> bool:
    status = STATUS_PENDING if requeue else STATUS_FAILED
    with _LOCK:
        conn = _conn(path)
        try:
            cur = conn.execute(
                """
                UPDATE tasks SET status=?, error=?, lease_owner=NULL, lease_until=NULL,
                updated_at=? WHERE task_id=? AND status=?
                """,
                (status, str(error)[:500], _now_iso(), task_id, STATUS_LEASED),
            )
            conn.commit()
            return cur.rowcount == 1
        finally:
            conn.close()


def get_task(task_id: str, path: Path | None = None) -> dict[str, Any] | None:
    with _LOCK:
        conn = _conn(path)
        row = conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        conn.close()
    return dict(row) if row else None


def list_tasks(limit: int = 50, path: Path | None = None) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 200))
    with _LOCK:
        conn = _conn(path)
        rows = conn.execute(
            "SELECT task_id, status, allow_nexus_fallback, attempts, created_at, updated_at, error "
            "FROM tasks ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        conn.close()
    return [dict(r) for r in rows]


def counts_by_status(path: Path | None = None) -> dict[str, int]:
    with _LOCK:
        conn = _conn(path)
        rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM tasks GROUP BY status"
        ).fetchall()
        conn.close()
    out = {STATUS_PENDING: 0, STATUS_LEASED: 0, STATUS_DONE: 0, STATUS_FAILED: 0}
    for r in rows:
        out[str(r["status"])] = int(r["n"])
    return out


def stale_leased(path: Path | None = None) -> list[dict[str, Any]]:
    now = _now_iso()
    with _LOCK:
        conn = _conn(path)
        rows = conn.execute(
            "SELECT * FROM tasks WHERE status=? AND lease_until IS NOT NULL AND lease_until < ?",
            (STATUS_LEASED, now),
        ).fetchall()
        conn.close()
    return [dict(r) for r in rows]
