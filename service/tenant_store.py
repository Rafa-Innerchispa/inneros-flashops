"""Per-tenant chat persistence (production surface only)."""

from __future__ import annotations

import json
import sqlite3
import secrets
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


_SCHEMA = """
CREATE TABLE IF NOT EXISTS tenants (
  tenant_id TEXT PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
  tenant_id TEXT NOT NULL,
  username TEXT NOT NULL,
  subject TEXT,
  display_name TEXT,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (tenant_id, username)
);
CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  username TEXT NOT NULL,
  title TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_conv_tenant_user ON conversations(tenant_id, username, updated_at DESC);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_id TEXT NOT NULL,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  meta_json TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conversation_id, id);
"""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class TenantStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(str(path), timeout=5)) as conn:
            conn.executescript(_SCHEMA)
            conn.commit()

    def ensure_user(self, tenant_id: str, username: str, *, subject: str = "", display_name: str = "") -> None:
        slug = tenant_id
        now = _utc()
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                "INSERT OR IGNORE INTO tenants (tenant_id, slug, created_at) VALUES (?,?,?)",
                (tenant_id, slug, now),
            )
            conn.execute(
                """INSERT INTO users (tenant_id, username, subject, display_name, updated_at)
                   VALUES (?,?,?,?,?)
                   ON CONFLICT(tenant_id, username) DO UPDATE SET
                     subject=excluded.subject,
                     display_name=excluded.display_name,
                     updated_at=excluded.updated_at""",
                (tenant_id, username, subject, display_name or username, now),
            )
            conn.commit()

    def list_conversations(self, tenant_id: str, username: str, *, limit: int = 40) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT id, title, created_at, updated_at FROM conversations
                   WHERE tenant_id=? AND username=? ORDER BY updated_at DESC LIMIT ?""",
                (tenant_id, username, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def create_conversation(self, tenant_id: str, username: str, title: str = "") -> dict[str, Any]:
        cid = "conv_" + secrets.token_urlsafe(16)
        now = _utc()
        title = (title or "Nueva conversación")[:120]
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                """INSERT INTO conversations (id, tenant_id, username, title, created_at, updated_at)
                   VALUES (?,?,?,?,?,?)""",
                (cid, tenant_id, username, title, now, now),
            )
            conn.commit()
        return {"id": cid, "title": title, "created_at": now, "updated_at": now}

    def touch_conversation(self, conversation_id: str, tenant_id: str, username: str) -> None:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                """UPDATE conversations SET updated_at=? WHERE id=? AND tenant_id=? AND username=?""",
                (_utc(), conversation_id, tenant_id, username),
            )
            conn.commit()

    def get_messages(self, conversation_id: str, tenant_id: str, username: str, *, limit: int = 80) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            ok = conn.execute(
                "SELECT 1 FROM conversations WHERE id=? AND tenant_id=? AND username=?",
                (conversation_id, tenant_id, username),
            ).fetchone()
            if not ok:
                return []
            rows = conn.execute(
                """SELECT role, content, meta_json, created_at FROM messages
                   WHERE conversation_id=? ORDER BY id DESC LIMIT ?""",
                (conversation_id, limit),
            ).fetchall()
        out = []
        for row in reversed(rows):
            meta = {}
            if row["meta_json"]:
                try:
                    meta = json.loads(row["meta_json"])
                except json.JSONDecodeError:
                    meta = {}
            out.append(
                {
                    "role": row["role"],
                    "content": row["content"],
                    "meta": meta,
                    "created_at": row["created_at"],
                }
            )
        return out

    def append_message(
        self,
        conversation_id: str,
        tenant_id: str,
        username: str,
        role: str,
        content: str,
        meta: dict[str, Any] | None = None,
    ) -> None:
        if role not in {"user", "assistant", "system"}:
            raise ValueError("role")
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            ok = conn.execute(
                "SELECT 1 FROM conversations WHERE id=? AND tenant_id=? AND username=?",
                (conversation_id, tenant_id, username),
            ).fetchone()
            if not ok:
                raise KeyError("conversation_not_found")
            conn.execute(
                """INSERT INTO messages (conversation_id, role, content, meta_json, created_at)
                   VALUES (?,?,?,?,?)""",
                (conversation_id, role, content[:50000], json.dumps(meta or {}), _utc()),
            )
            conn.execute(
                "UPDATE conversations SET updated_at=? WHERE id=?",
                (_utc(), conversation_id),
            )
            conn.commit()