"""Per-tenant production persistence with roles, files and file assignments.

Used only when ``FLASHOPS_SURFACE=production``. The database is local and
private to the production service; extracted file text never leaves the server
except as bounded context sent to the local model.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


_SCHEMA = """
CREATE TABLE IF NOT EXISTS tenants (
  tenant_id TEXT PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL DEFAULT 'company',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
  tenant_id TEXT NOT NULL,
  username TEXT NOT NULL,
  email TEXT NOT NULL DEFAULT '',
  subject TEXT,
  display_name TEXT,
  role TEXT NOT NULL DEFAULT 'guest',
  status TEXT NOT NULL DEFAULT 'approved',
  created_at TEXT,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (tenant_id, username)
);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  created_by TEXT NOT NULL,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_projects_tenant ON projects(tenant_id, updated_at DESC);
CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  username TEXT NOT NULL,
  project_id TEXT,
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
CREATE TABLE IF NOT EXISTS files (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  uploaded_by TEXT NOT NULL,
  name TEXT NOT NULL,
  kind TEXT NOT NULL,
  mime TEXT NOT NULL DEFAULT '',
  chars INTEGER NOT NULL DEFAULT 0,
  truncated INTEGER NOT NULL DEFAULT 0,
  text TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_files_tenant ON files(tenant_id, created_at DESC);
CREATE TABLE IF NOT EXISTS file_assignments (
  file_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  username TEXT NOT NULL,
  assigned_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (file_id, tenant_id, username)
);
CREATE TABLE IF NOT EXISTS tenant_entitlements (
  tenant_id TEXT PRIMARY KEY,
  plan_id TEXT NOT NULL DEFAULT 'second_brain_standard',
  status TEXT NOT NULL DEFAULT 'active',
  nexus_monthly_limit INTEGER NOT NULL DEFAULT 500,
  local_monthly_limit INTEGER NOT NULL DEFAULT 100,
  storage_mb INTEGER NOT NULL DEFAULT 1024,
  features_json TEXT NOT NULL DEFAULT '{}',
  external_ref TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_entitlements_external_ref
  ON tenant_entitlements(external_ref);
CREATE TABLE IF NOT EXISTS task_outcomes (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  username TEXT NOT NULL,
  conversation_id TEXT,
  task_label TEXT NOT NULL,
  before_minutes REAL NOT NULL,
  after_minutes REAL NOT NULL,
  saved_minutes REAL NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_outcomes_tenant_created
  ON task_outcomes(tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_outcomes_conversation
  ON task_outcomes(conversation_id);
"""

ROLES = {"admin", "tenant_admin", "employee", "installer", "guest"}


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _csv(name: str) -> set[str]:
    return {part.strip().lower() for part in os.getenv(name, "").split(",") if part.strip()}


def _int_env(name: str, default: int) -> int:
    try:
        return max(0, int(os.getenv(name, str(default))))
    except (TypeError, ValueError):
        return default


def _default_second_brain_entitlements() -> dict[str, Any]:
    """Provisional safety caps; commercial plan values remain owner-configurable."""
    return {
        "plan_id": os.getenv("RALFI_SB_DEFAULT_PLAN", "second_brain_standard").strip()[:64]
        or "second_brain_standard",
        "status": "active",
        "nexus_monthly_limit": _int_env("RALFI_SB_NEXUS_MONTHLY_LIMIT", 500),
        "local_monthly_limit": _int_env("RALFI_SB_LOCAL_MONTHLY_LIMIT", 100),
        "storage_mb": _int_env("RALFI_SB_STORAGE_MB", 1024),
        "features": {
            "projects": True,
            "files": True,
            "notion_connector": False,
            "video_local": False,
        },
    }


def _meta(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "tenant_id": row["tenant_id"],
        "uploaded_by": row["uploaded_by"],
        "name": row["name"],
        "kind": row["kind"],
        "chars": row["chars"],
        "truncated": bool(row["truncated"]),
        "created_at": row["created_at"],
    }


class TenantStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(str(path), timeout=5)) as conn:
            conn.executescript(_SCHEMA)
            self._ensure_columns(conn)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
            conn.commit()
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass

    @staticmethod
    def _ensure_columns(conn: sqlite3.Connection) -> None:
        def cols(table: str) -> set[str]:
            return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}

        tenant_cols = cols("tenants")
        for name, ddl in (("name", "TEXT NOT NULL DEFAULT ''"), ("kind", "TEXT NOT NULL DEFAULT 'company'")):
            if name not in tenant_cols:
                conn.execute(f"ALTER TABLE tenants ADD COLUMN {name} {ddl}")
        user_cols = cols("users")
        for name, ddl in (
            ("email", "TEXT NOT NULL DEFAULT ''"),
            ("role", "TEXT NOT NULL DEFAULT 'guest'"),
            ("status", "TEXT NOT NULL DEFAULT 'approved'"),
            ("created_at", "TEXT"),
        ):
            if name not in user_cols:
                conn.execute(f"ALTER TABLE users ADD COLUMN {name} {ddl}")
        conversation_cols = cols("conversations")
        if "project_id" not in conversation_cols:
            conn.execute("ALTER TABLE conversations ADD COLUMN project_id TEXT")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_conv_project ON conversations(project_id, updated_at DESC)"
        )

    def ensure_tenant(self, tenant_id: str, name: str = "", kind: str = "company") -> None:
        tenant_id = (tenant_id or "").strip()[:64]
        if not tenant_id:
            raise ValueError("tenant_id")
        kind = kind if kind in {"company", "personal", "guest"} else "company"
        now = _utc()
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                """INSERT OR IGNORE INTO tenants (tenant_id, slug, name, kind, created_at)
                   VALUES (?,?,?,?,?)""",
                (tenant_id, tenant_id.lower(), name[:120], kind, now),
            )
            if name:
                conn.execute(
                    "UPDATE tenants SET name=?, kind=? WHERE tenant_id=? AND (name='' OR name IS NULL)",
                    (name[:120], kind, tenant_id),
                )
            conn.commit()

    def ensure_user(
        self,
        tenant_id: str,
        username: str,
        *,
        email: str = "",
        subject: str = "",
        display_name: str = "",
        role: str = "guest",
        status: str = "approved",
    ) -> None:
        tenant_id = (tenant_id or "").strip()[:64]
        username = (username or "").strip().lower()[:128]
        if not tenant_id or not username:
            raise ValueError("user")
        role = role if role in ROLES else "guest"
        self.ensure_tenant(tenant_id)
        now = _utc()
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                """INSERT INTO users
                   (tenant_id, username, email, subject, display_name, role, status, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(tenant_id, username) DO UPDATE SET
                     email=excluded.email, subject=excluded.subject,
                     display_name=excluded.display_name, role=excluded.role,
                     status=excluded.status, updated_at=excluded.updated_at""",
                (tenant_id, username, (email or "").strip().lower()[:200], subject[:200],
                 (display_name or username)[:120], role, status, now, now),
            )
            conn.commit()

    def get_user(self, tenant_id: str, username: str) -> dict[str, Any] | None:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """SELECT tenant_id, username, email, subject, display_name, role, status, created_at, updated_at
                   FROM users WHERE tenant_id=? AND username=?""",
                (tenant_id, username.lower()),
            ).fetchone()
        return dict(row) if row else None

    def find_user(self, identifier: str) -> dict[str, Any] | None:
        ident = (identifier or "").strip().lower()
        if not ident:
            return None
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """SELECT tenant_id, username, email, subject, display_name, role, status, created_at, updated_at
                   FROM users WHERE lower(email)=? OR lower(username)=?
                   ORDER BY CASE
                     WHEN lower(email)=? AND status='approved'
                          AND role IN ('tenant_admin','employee','installer') THEN 0
                     WHEN lower(email)=? AND status='approved' THEN 1
                     WHEN lower(email)=? THEN 2
                     ELSE 3
                   END, created_at LIMIT 1""",
                (ident, ident, ident, ident, ident),
            ).fetchone()
        return dict(row) if row else None

    def list_users(self, tenant_id: str | None = None) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            if tenant_id:
                rows = conn.execute(
                    """SELECT tenant_id, username, email, display_name, role, status, created_at, updated_at
                       FROM users WHERE tenant_id=? ORDER BY username""",
                    (tenant_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT tenant_id, username, email, display_name, role, status, created_at, updated_at
                       FROM users ORDER BY tenant_id, username"""
                ).fetchall()
        return [dict(row) for row in rows]

    def list_tenants(self) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT t.tenant_id, t.name, t.kind, t.created_at,
                          e.plan_id, e.status AS entitlement_status,
                          e.nexus_monthly_limit, e.local_monthly_limit,
                          e.storage_mb, e.external_ref
                   FROM tenants t
                   LEFT JOIN tenant_entitlements e ON e.tenant_id=t.tenant_id
                   ORDER BY t.tenant_id"""
            ).fetchall()
        return [dict(row) for row in rows]

    def get_entitlements(self, tenant_id: str) -> dict[str, Any] | None:
        tenant_id = (tenant_id or "").strip()[:64]
        if not tenant_id:
            return None
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """SELECT tenant_id, plan_id, status, nexus_monthly_limit,
                          local_monthly_limit, storage_mb, features_json,
                          external_ref, created_at, updated_at
                   FROM tenant_entitlements WHERE tenant_id=?""",
                (tenant_id,),
            ).fetchone()
        if not row:
            return None
        result = dict(row)
        try:
            result["features"] = json.loads(result.pop("features_json") or "{}")
        except (TypeError, json.JSONDecodeError):
            result["features"] = {}
        return result

    def set_tenant_entitlements(
        self,
        tenant_id: str,
        *,
        plan_id: str | None = None,
        status: str = "active",
        nexus_monthly_limit: int | None = None,
        local_monthly_limit: int | None = None,
        storage_mb: int | None = None,
        features: dict[str, Any] | None = None,
        external_ref: str = "",
    ) -> dict[str, Any]:
        tenant_id = (tenant_id or "").strip()[:64]
        if not tenant_id:
            raise ValueError("tenant_id")
        self.ensure_tenant(tenant_id)
        defaults = _default_second_brain_entitlements()
        existing = self.get_entitlements(tenant_id) or {}
        now = _utc()
        status = status if status in {"active", "pending", "suspended", "cancelled"} else "active"
        values = {
            "plan_id": (plan_id or existing.get("plan_id") or defaults["plan_id"]).strip()[:64]
            or defaults["plan_id"],
            "status": status,
            "nexus_monthly_limit": int(existing.get("nexus_monthly_limit", defaults["nexus_monthly_limit"]))
            if nexus_monthly_limit is None else max(0, int(nexus_monthly_limit)),
            "local_monthly_limit": int(existing.get("local_monthly_limit", defaults["local_monthly_limit"]))
            if local_monthly_limit is None else max(0, int(local_monthly_limit)),
            "storage_mb": int(existing.get("storage_mb", defaults["storage_mb"]))
            if storage_mb is None else max(0, int(storage_mb)),
            "features_json": json.dumps(
                features if isinstance(features, dict) else existing.get("features", defaults["features"]),
                ensure_ascii=False, sort_keys=True,
            ),
            "external_ref": (external_ref or "").strip()[:128],
        }
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                """INSERT INTO tenant_entitlements
                   (tenant_id, plan_id, status, nexus_monthly_limit, local_monthly_limit,
                    storage_mb, features_json, external_ref, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(tenant_id) DO UPDATE SET
                     plan_id=excluded.plan_id, status=excluded.status,
                     nexus_monthly_limit=excluded.nexus_monthly_limit,
                     local_monthly_limit=excluded.local_monthly_limit,
                     storage_mb=excluded.storage_mb, features_json=excluded.features_json,
                     external_ref=CASE WHEN excluded.external_ref<>'' THEN excluded.external_ref ELSE tenant_entitlements.external_ref END,
                     updated_at=excluded.updated_at""",
                (tenant_id, values["plan_id"], values["status"], values["nexus_monthly_limit"],
                 values["local_monthly_limit"], values["storage_mb"], values["features_json"],
                 values["external_ref"], now, now),
            )
            conn.commit()
        return self.get_entitlements(tenant_id) or {}

    def find_tenant_by_external_ref(self, external_ref: str) -> dict[str, Any] | None:
        ref = (external_ref or "").strip()[:128]
        if not ref:
            return None
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT tenant_id FROM tenant_entitlements WHERE external_ref=? LIMIT 1",
                (ref,),
            ).fetchone()
        return {"tenant_id": row["tenant_id"]} if row else None

    def provision_second_brain_tenant(
        self,
        *,
        name: str,
        owner_email: str,
        owner_name: str = "",
        tenant_id: str = "",
        plan_id: str | None = None,
        nexus_monthly_limit: int | None = None,
        local_monthly_limit: int | None = None,
        storage_mb: int | None = None,
        features: dict[str, Any] | None = None,
        external_ref: str = "",
        status: str = "active",
    ) -> dict[str, Any]:
        """Idempotently provision an isolated Second Brain tenant and its first owner."""
        name = (name or "").strip()[:120]
        email = (owner_email or "").strip().lower()[:200]
        if not name:
            raise ValueError("tenant_name")
        if not email or "@" not in email or email.startswith("@") or email.endswith("@"):
            raise ValueError("owner_email")
        ref = (external_ref or "").strip()[:128]
        existing_ref = self.find_tenant_by_external_ref(ref) if ref else None
        tid = (tenant_id or (existing_ref or {}).get("tenant_id") or "").strip().lower()
        if not tid:
            tid = "sb_" + secrets.token_hex(8)
        if len(tid) < 2 or len(tid) > 64 or any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for ch in tid):
            raise ValueError("tenant_id")
        username = email.split("@", 1)[0].strip().lower()[:128]
        self.ensure_tenant(tid, name, "company")
        self.ensure_user(
            tid, username, email=email, display_name=(owner_name or name)[:120],
            role="tenant_admin", status="approved",
        )
        entitlements = self.set_tenant_entitlements(
            tid, plan_id=plan_id, status=status,
            nexus_monthly_limit=nexus_monthly_limit,
            local_monthly_limit=local_monthly_limit,
            storage_mb=storage_mb, features=features, external_ref=ref,
        )
        return {
            "tenant": {
                "tenant_id": tid,
                "name": name,
                "kind": "company",
            },
            "owner": {
                "tenant_id": tid,
                "username": username,
                "email": email,
                "display_name": (owner_name or name)[:120],
                "role": "tenant_admin",
                "status": "approved",
            },
            "entitlements": entitlements,
        }

    def resolve_login_user(
        self,
        *,
        provider: str,
        email: str = "",
        username: str = "",
        subject: str = "",
        display_name: str = "",
    ) -> dict[str, Any]:
        """Map an authenticated identity to admin, pre-provisioned employee or isolated guest."""
        email = (email or "").strip().lower()
        username = (username or email.split("@")[0] or subject or "user").strip().lower()[:128]
        admin_emails = _csv("RALFI_ADMIN_EMAILS")
        admin_usernames = _csv("RALFI_ADMIN_USERNAMES")
        is_admin = (email and email in admin_emails) or (username and username in admin_usernames)
        if is_admin:
            tenant_id = os.getenv("RALFI_ADMIN_TENANT", "innerchispa").strip()[:64] or "innerchispa"
            self.ensure_tenant(tenant_id, "InnerChispa", "company")
            self.ensure_user(
                tenant_id, username, email=email, subject=subject,
                display_name=display_name or username, role="admin", status="approved",
            )
            return {
                "username": username,
                "name": display_name or username,
                "email": email,
                "provider": provider,
                "role": "admin",
                "tenant_id": tenant_id,
                "is_admin": True,
                "memory_allowed": True,
                # Admin MCP calls use an operator-provisioned server-side
                # InnerAuth owner token, never the browser's Google token.
                "mcp_allowed": _truthy("FLASHOPS_MCP_ENABLED"),
            }

        existing = self.find_user(email) or self.find_user(username)
        if existing and existing.get("status") == "approved" and existing.get("role") in {"employee", "tenant_admin", "installer"}:
            entitlements = self.get_entitlements(existing["tenant_id"])
            # Tenants provisioned before entitlements existed keep their access.
            # Once a lifecycle record exists, only an active plan is allowed to
            # enter the company tenant; suspended/cancelled users fall through
            # to the isolated trial guest below and never see tenant data.
            if entitlements is None or entitlements.get("status") == "active":
                return {
                    "username": existing["username"],
                    "name": existing.get("display_name") or existing["username"],
                    "email": existing.get("email") or email,
                    "provider": provider,
                    "role": existing["role"],
                    "tenant_id": existing["tenant_id"],
                    "is_admin": False,
                    "memory_allowed": False,
                    "mcp_allowed": False,
                    "entitlements": entitlements,
                }

        identity_key = email or username or subject
        guest_tenant = "guest_" + hashlib.sha256(identity_key.encode("utf-8")).hexdigest()[:16]
        guest_user = "guest_" + hashlib.sha256(identity_key.encode("utf-8")).hexdigest()[:12]
        self.ensure_tenant(guest_tenant, "Invitado", "guest")
        self.ensure_user(
            guest_tenant, guest_user, email=email, subject=subject,
            display_name=display_name or "Invitado", role="guest", status="approved",
        )
        return {
            "username": guest_user,
            "name": display_name or "Invitado",
            "email": email,
            "provider": provider,
            "role": "guest",
            "tenant_id": guest_tenant,
            "is_admin": False,
            "memory_allowed": False,
            "mcp_allowed": False,
        }

    def list_conversations(self, tenant_id: str, username: str, *, limit: int = 40) -> list[dict[str, Any]]:
        return self.list_conversations_filtered(tenant_id, username, limit=limit)

    def create_project(
        self,
        tenant_id: str,
        created_by: str,
        name: str,
        description: str = "",
    ) -> dict[str, Any]:
        project_id = "proj_" + secrets.token_urlsafe(14)
        name = (name or "").strip()[:120]
        description = (description or "").strip()[:1200]
        if not name:
            raise ValueError("project_name")
        now = _utc()
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                """INSERT INTO projects
                   (id, tenant_id, created_by, name, description, status, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (project_id, tenant_id, created_by, name, description, "active", now, now),
            )
            conn.commit()
        return {
            "id": project_id,
            "tenant_id": tenant_id,
            "created_by": created_by,
            "name": name,
            "description": description,
            "status": "active",
            "created_at": now,
            "updated_at": now,
            "conversation_count": 0,
        }

    def get_project(self, project_id: str, tenant_id: str) -> dict[str, Any] | None:
        project_id = (project_id or "").strip()
        if not project_id:
            return None
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """SELECT p.id, p.tenant_id, p.created_by, p.name, p.description, p.status,
                          p.created_at, p.updated_at,
                          (SELECT COUNT(*) FROM conversations c
                           WHERE c.project_id=p.id AND c.tenant_id=p.tenant_id) AS conversation_count
                   FROM projects p WHERE p.id=? AND p.tenant_id=?""",
                (project_id, tenant_id),
            ).fetchone()
        return dict(row) if row else None

    def list_projects(self, tenant_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT p.id, p.tenant_id, p.created_by, p.name, p.description, p.status,
                          p.created_at, p.updated_at,
                          (SELECT COUNT(*) FROM conversations c
                           WHERE c.project_id=p.id AND c.tenant_id=p.tenant_id) AS conversation_count
                   FROM projects p WHERE p.tenant_id=?
                   ORDER BY p.updated_at DESC LIMIT ?""",
                (tenant_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_conversations_filtered(
        self,
        tenant_id: str,
        username: str,
        *,
        limit: int = 40,
        project_id: str | None = None,
    ) -> list[dict[str, Any]]:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            if project_id:
                rows = conn.execute(
                    """SELECT c.id, c.title, c.created_at, c.updated_at, c.project_id,
                              (SELECT COUNT(*) FROM messages m WHERE m.conversation_id=c.id) AS message_count
                       FROM conversations c
                       WHERE c.tenant_id=? AND c.username=? AND c.project_id=?
                       ORDER BY c.updated_at DESC LIMIT ?""",
                    (tenant_id, username, project_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT c.id, c.title, c.created_at, c.updated_at, c.project_id,
                              (SELECT COUNT(*) FROM messages m WHERE m.conversation_id=c.id) AS message_count
                       FROM conversations c
                       WHERE c.tenant_id=? AND c.username=?
                       ORDER BY c.updated_at DESC LIMIT ?""",
                    (tenant_id, username, limit),
                ).fetchall()
        return [dict(row) for row in rows]

    def create_conversation(
        self,
        tenant_id: str,
        username: str,
        title: str = "",
        *,
        project_id: str | None = None,
    ) -> dict[str, Any]:
        cid = "conv_" + secrets.token_urlsafe(16)
        now = _utc()
        title = (title or "Nueva conversación")[:120]
        project_id = (project_id or "").strip() or None
        if project_id and not self.get_project(project_id, tenant_id):
            raise ValueError("project_not_found")
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                """INSERT INTO conversations
                   (id, tenant_id, username, project_id, title, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (cid, tenant_id, username, project_id, title, now, now),
            )
            conn.commit()
        return {
            "id": cid,
            "title": title,
            "project_id": project_id,
            "created_at": now,
            "updated_at": now,
        }

    def touch_conversation(self, conversation_id: str, tenant_id: str, username: str) -> None:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            now = _utc()
            conn.execute(
                """UPDATE conversations SET updated_at=? WHERE id=? AND tenant_id=? AND username=?""",
                (now, conversation_id, tenant_id, username),
            )
            row = conn.execute(
                "SELECT project_id FROM conversations WHERE id=? AND tenant_id=? AND username=?",
                (conversation_id, tenant_id, username),
            ).fetchone()
            if row and row[0]:
                conn.execute(
                    "UPDATE projects SET updated_at=? WHERE id=? AND tenant_id=?",
                    (now, row[0], tenant_id),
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
            if role == "user":
                current = conn.execute(
                    "SELECT title FROM conversations WHERE id=?", (conversation_id,)
                ).fetchone()
                previous_user_messages = conn.execute(
                    "SELECT COUNT(*) FROM messages WHERE conversation_id=? AND role='user'",
                    (conversation_id,),
                ).fetchone()[0]
                if previous_user_messages == 0 and current and current[0] in ("", "Nueva conversación"):
                    title = " ".join(content.strip().split())[:80] or "Nueva conversación"
                    conn.execute(
                        "UPDATE conversations SET title=? WHERE id=?",
                        (title, conversation_id),
                    )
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

    # --- production file library -------------------------------------------------

    def store_file(
        self,
        tenant_id: str,
        uploaded_by: str,
        *,
        name: str,
        kind: str,
        mime: str,
        chars: int,
        truncated: bool,
        text: str,
    ) -> dict[str, Any]:
        file_id = "file_" + secrets.token_urlsafe(18)
        now = _utc()
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute(
                """INSERT INTO files
                   (id, tenant_id, uploaded_by, name, kind, mime, chars, truncated, text, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (file_id, tenant_id, uploaded_by, name[:120], kind[:30], mime[:100],
                 int(chars), 1 if truncated else 0, text[:12000], now),
            )
            conn.commit()
        return {
            "id": file_id, "tenant_id": tenant_id, "uploaded_by": uploaded_by,
            "name": name[:120], "kind": kind[:30], "chars": int(chars),
            "truncated": bool(truncated), "created_at": now,
        }

    def get_file(self, file_id: str) -> dict[str, Any] | None:
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """SELECT id, tenant_id, uploaded_by, name, kind, mime, chars, truncated, text, created_at
                   FROM files WHERE id=?""",
                (file_id,),
            ).fetchone()
        return dict(row) if row else None

    def list_files_for_user(self, user: dict[str, Any], *, limit: int = 100) -> list[dict[str, Any]]:
        role = user.get("role")
        tenant_id = user.get("tenant_id")
        username = user.get("username")
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.row_factory = sqlite3.Row
            if role == "admin":
                rows = conn.execute(
                    """SELECT id, tenant_id, uploaded_by, name, kind, chars, truncated, created_at
                       FROM files ORDER BY created_at DESC LIMIT ?""",
                    (limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT DISTINCT f.id, f.tenant_id, f.uploaded_by, f.name, f.kind, f.chars,
                              f.truncated, f.created_at
                       FROM files f
                       LEFT JOIN file_assignments a
                         ON a.file_id=f.id AND a.tenant_id=f.tenant_id AND a.username=?
                       WHERE f.tenant_id=? AND (f.uploaded_by=? OR a.username=?)
                       ORDER BY f.created_at DESC LIMIT ?""",
                    (username, tenant_id, username, username, limit),
                ).fetchall()
            out = []
            for row in rows:
                item = _meta(row)
                assignments = conn.execute(
                    "SELECT username FROM file_assignments WHERE file_id=? AND tenant_id=? ORDER BY username",
                    (row["id"], row["tenant_id"]),
                ).fetchall()
                item["assigned_to"] = [a[0] for a in assignments]
                out.append(item)
        return out

    def can_access_file(self, user: dict[str, Any], file_row: dict[str, Any] | None) -> bool:
        if not file_row:
            return False
        if user.get("role") == "admin":
            return True
        if file_row.get("tenant_id") != user.get("tenant_id"):
            return False
        if file_row.get("uploaded_by") == user.get("username"):
            return True
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            ok = conn.execute(
                "SELECT 1 FROM file_assignments WHERE file_id=? AND tenant_id=? AND username=?",
                (file_row["id"], file_row["tenant_id"], user.get("username")),
            ).fetchone()
        return bool(ok)

    def assign_file(self, file_id: str, usernames: list[str], assigned_by: str) -> list[str]:
        file_row = self.get_file(file_id)
        if not file_row:
            raise KeyError("file_not_found")
        tenant_id = file_row["tenant_id"]
        cleaned = []
        for raw in usernames:
            username = str(raw or "").strip().lower()[:128]
            if not username:
                continue
            user = self.get_user(tenant_id, username)
            if not user or user.get("role") not in {"employee", "installer", "admin"}:
                raise ValueError("assignee_not_in_tenant")
            cleaned.append(username)
        cleaned = sorted(set(cleaned))
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            conn.execute("DELETE FROM file_assignments WHERE file_id=? AND tenant_id=?", (file_id, tenant_id))
            now = _utc()
            for username in cleaned:
                conn.execute(
                    """INSERT INTO file_assignments (file_id, tenant_id, username, assigned_by, created_at)
                       VALUES (?,?,?,?,?)""",
                    (file_id, tenant_id, username, assigned_by, now),
                )
            conn.commit()
        return cleaned

    def record_outcome(
        self,
        tenant_id: str,
        username: str,
        *,
        task_label: str,
        before_minutes: float,
        after_minutes: float,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        """Store one user-reported before/after task measurement.

        The label and minutes are intentionally bounded. No prompt, response or
        file content is copied here; those remain in their existing tenant tables.
        """
        tenant_id = (tenant_id or "").strip()[:64]
        username = (username or "").strip().lower()[:128]
        label = " ".join((task_label or "").strip().split())[:200]
        if not tenant_id or not username or not label:
            raise ValueError("outcome_fields")
        if not self.get_user(tenant_id, username):
            raise ValueError("user_not_found")
        try:
            before = round(float(before_minutes), 2)
            after = round(float(after_minutes), 2)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("outcome_minutes") from exc
        if not (0 <= before <= 10080 and 0 <= after <= 10080):
            raise ValueError("outcome_minutes")
        conversation_id = (conversation_id or "").strip() or None
        if conversation_id is not None and len(conversation_id) > 64:
            raise ValueError("conversation_id")
        outcome_id = "kpi_" + secrets.token_urlsafe(16)
        saved = round(before - after, 2)
        now = _utc()
        with closing(sqlite3.connect(str(self.path), timeout=5)) as conn:
            if conversation_id:
                ok = conn.execute(
                    """SELECT 1 FROM conversations
                       WHERE id=? AND tenant_id=? AND username=?""",
                    (conversation_id, tenant_id, username),
                ).fetchone()
                if not ok:
                    raise KeyError("conversation_not_found")
            conn.execute(
                """INSERT INTO task_outcomes
                   (id, tenant_id, username, conversation_id, task_label,
                    before_minutes, after_minutes, saved_minutes, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (outcome_id, tenant_id, username, conversation_id, label,
                 before, after, saved, now),
            )
            conn.commit()
        return {
            "id": outcome_id,
            "tenant_id": tenant_id,
            "username": username,
            "conversation_id": conversation_id,
            "task_label": label,
            "before_minutes": before,
            "after_minutes": after,
            "saved_minutes": saved,
            "created_at": now,
        }
