"""Persistent chat transcript and savings summary for the FlashOps chat UI.

Messages live in the same SQLite database as the task queue. The chat UI is a
view over real queue/router executions; it is not a separate orchestration
engine.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flashops import queue

_LOCK = threading.Lock()
DEFAULT_LOCAL_REFERENCE_USD_PER_TURN = 0.00296


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def local_reference_usd_per_turn() -> float:
    """Configurable reference value for a local turn.

    Default 0.00296 comes from the internal 15 Dec 2026 Nexus Auto benchmark
    note (USD per run). It is an illustrative, configurable estimate -- not a
    billed price. Set ``FLASHOPS_LOCAL_REFERENCE_USD_PER_TURN=0`` to disable.
    """
    raw = os.environ.get("FLASHOPS_LOCAL_REFERENCE_USD_PER_TURN", str(DEFAULT_LOCAL_REFERENCE_USD_PER_TURN))
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = DEFAULT_LOCAL_REFERENCE_USD_PER_TURN
    return max(0.0, value)


def _conn(path: Path | None = None) -> sqlite3.Connection:
    p = path or queue.db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            ok INTEGER NOT NULL DEFAULT 1,
            lane TEXT,
            model TEXT,
            latency_s REAL,
            tokens_out INTEGER,
            tok_per_s REAL,
            cost_usd REAL,
            avoided_usd REAL,
            created_at TEXT NOT NULL,
            metadata_json TEXT
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_created ON chat_messages(created_at)")
    conn.commit()
    return conn


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    out = dict(row)
    out["ok"] = bool(out.get("ok"))
    raw_meta = out.pop("metadata_json", None)
    try:
        out["metadata"] = json.loads(raw_meta) if raw_meta else {}
    except Exception:
        out["metadata"] = {}
    return out


def add_message(
    role: str,
    content: str,
    *,
    task_id: str | None = None,
    ok: bool = True,
    lane: str | None = None,
    model: str | None = None,
    latency_s: float | None = None,
    tokens_out: int | None = None,
    tok_per_s: float | None = None,
    cost_usd: float | None = None,
    avoided_usd: float | None = None,
    metadata: dict[str, Any] | None = None,
    path: Path | None = None,
) -> dict[str, Any]:
    now = _now_iso()
    with _LOCK:
        conn = _conn(path)
        try:
            cur = conn.execute(
                """
                INSERT INTO chat_messages(
                    task_id, role, content, ok, lane, model, latency_s, tokens_out,
                    tok_per_s, cost_usd, avoided_usd, created_at, metadata_json
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    task_id,
                    role,
                    str(content),
                    int(bool(ok)),
                    lane,
                    model,
                    latency_s,
                    tokens_out,
                    tok_per_s,
                    cost_usd,
                    avoided_usd,
                    now,
                    json.dumps(metadata or {}, ensure_ascii=False),
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM chat_messages WHERE id=?", (cur.lastrowid,)).fetchone()
            return _row_to_dict(row)
        finally:
            conn.close()


def list_messages(limit: int = 100, path: Path | None = None) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 300))
    with _LOCK:
        conn = _conn(path)
        rows = conn.execute(
            "SELECT * FROM chat_messages ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        conn.close()
    return [_row_to_dict(r) for r in reversed(rows)]


def savings_summary(path: Path | None = None) -> dict[str, Any]:
    """Return local vs Nexus counters from actual chat transcript rows."""
    with _LOCK:
        conn = _conn(path)
        rows = conn.execute(
            "SELECT role, ok, lane, tokens_out, cost_usd, avoided_usd FROM chat_messages"
        ).fetchall()
        conn.close()
    local_turns = 0
    nexus_turns = 0
    local_tokens = 0
    nexus_tokens = 0
    local_avoided = 0.0
    nexus_list_estimate = 0.0
    for r in rows:
        if r["role"] != "assistant" or not r["ok"]:
            continue
        tokens = int(r["tokens_out"] or 0)
        if r["lane"] == "local_qwen":
            local_turns += 1
            local_tokens += tokens
            local_avoided += float(r["avoided_usd"] or 0.0)
        elif r["lane"] == "nexus_auto":
            nexus_turns += 1
            nexus_tokens += tokens
            nexus_list_estimate += float(r["cost_usd"] or 0.0)
    return {
        "local_turns": local_turns,
        "local_tokens_out": local_tokens,
        "local_provider_spend_usd": 0.0,
        "local_avoided_estimate_usd": round(local_avoided, 6),
        "local_reference_usd_per_turn": round(local_reference_usd_per_turn(), 6),
        "nexus_turns": nexus_turns,
        "nexus_tokens_out": nexus_tokens,
        "nexus_list_estimate_usd": round(nexus_list_estimate, 6),
        "total_provider_estimate_usd": round(nexus_list_estimate, 6),
        "note": (
            "Local provider spend is $0 on owned hardware (electricity/GPU amortization excluded). "
            "Local avoided estimate uses the configurable per-turn reference, not a bill. "
            "Nexus list estimate is usage.cost reported by the lane when available, not cash saved."
        ),
    }
