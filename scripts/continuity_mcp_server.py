#!/usr/bin/env python3
"""Cloud-side coordination MCP subset for Ralfi continuity (stdlib + SQLite)."""
from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DB = Path(os.getenv("CONTINUITY_DB", "/var/lib/inneros-continuity/continuity.sqlite3"))
TOKEN_FILE = os.getenv("CONTINUITY_MCP_TOKEN_FILE", "/etc/inneros-continuity-mcp/token")
HOST = os.getenv("CONTINUITY_MCP_HOST", "127.0.0.1")
PORT = int(os.getenv("CONTINUITY_MCP_PORT", "8254"))
HISTORY_DB = Path(os.getenv("CONTINUITY_HISTORY_DB", "/var/lib/inneros-ralfi-cloud/tenants.sqlite3"))


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def conn() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB), timeout=10)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL DEFAULT 'open',priority TEXT NOT NULL DEFAULT 'normal',origin TEXT NOT NULL DEFAULT 'cloud',
      created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY,sender TEXT NOT NULL,recipient TEXT NOT NULL DEFAULT '*',
      body TEXT NOT NULL,origin TEXT NOT NULL DEFAULT 'cloud',created_at TEXT NOT NULL,read_at TEXT);
    CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL,
      origin TEXT NOT NULL DEFAULT 'cloud',created_at TEXT NOT NULL);
    """)
    return c


TOOLS = [
    ("continuity_status", "Estado de la coordinación cloud y réplica de Ralfi.", {}),
    ("create_task", "Crea una tarea de coordinación en la nube.", {"title": "string", "description": "string?", "priority": "normal|high|low?"}),
    ("list_tasks", "Lista tareas cloud; status opcional.", {"status": "string?"}),
    ("update_task_status", "Actualiza estado de tarea: open/in_progress/done/blocked.", {"task_id": "string", "status": "string"}),
    ("post_message", "Publica mensaje para coordinación o inbox de un agente.", {"sender": "string", "recipient": "string?", "body": "string"}),
    ("poll_inbox", "Lee mensajes para un destinatario.", {"recipient": "string?", "limit": "integer?"}),
    ("attach_note", "Guarda una nota de contexto coordinada.", {"title": "string", "body": "string"}),
    ("search_history", "Busca texto en el historial restaurado de Ralfi (solo lectura).", {"query": "string", "limit": "integer?"}),
]


def call(name: str, a: dict) -> dict:
    with conn() as c:
        if name == "continuity_status":
            counts = {t: c.execute("SELECT COUNT(*) FROM " + t).fetchone()[0] for t in ("tasks", "messages", "notes")}
            history = {"available": HISTORY_DB.is_file(), "messages": 0}
            if HISTORY_DB.is_file():
                h = sqlite3.connect("file:" + str(HISTORY_DB) + "?mode=ro", uri=True)
                try:
                    history["messages"] = h.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
                except sqlite3.Error:
                    pass
                finally:
                    h.close()
            return {"ok": True, "origin": "inneros-cloud-continuity", "counts": counts, "history": history, "at": now()}
        if name == "create_task":
            title = str(a.get("title") or "").strip()[:200]
            if not title:
                raise ValueError("title_required")
            tid, ts = "ct_" + uuid.uuid4().hex[:12], now()
            c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)", (tid, title, str(a.get("description") or "")[:4000],
                      "open", str(a.get("priority") or "normal")[:20], "cloud", ts, ts))
            return {"ok": True, "task_id": tid, "title": title, "status": "open", "created_at": ts}
        if name == "list_tasks":
            st = a.get("status")
            rows = c.execute("SELECT * FROM tasks" + (" WHERE status=?" if st else "") + " ORDER BY created_at DESC LIMIT 100",
                             (st,) if st else ()).fetchall()
            return {"ok": True, "tasks": [dict(r) for r in rows]}
        if name == "update_task_status":
            tid, st = str(a.get("task_id") or ""), str(a.get("status") or "")
            if st not in {"open", "in_progress", "done", "blocked"}:
                raise ValueError("invalid_status")
            cur = c.execute("UPDATE tasks SET status=?,updated_at=? WHERE id=?", (st, now(), tid))
            if not cur.rowcount:
                raise ValueError("task_not_found")
            return {"ok": True, "task_id": tid, "status": st}
        if name == "post_message":
            sender, body = str(a.get("sender") or "").strip()[:120], str(a.get("body") or "").strip()[:8000]
            if not sender or not body:
                raise ValueError("sender_and_body_required")
            mid, ts = "cm_" + uuid.uuid4().hex[:12], now()
            c.execute("INSERT INTO messages VALUES(?,?,?,?,?,?,?)", (mid, sender, str(a.get("recipient") or "*")[:120],
                      body, "cloud", ts, None))
            return {"ok": True, "message_id": mid, "created_at": ts}
        if name == "poll_inbox":
            rec = str(a.get("recipient") or "*")
            lim = max(1, min(100, int(a.get("limit") or 20)))
            rows = c.execute("SELECT * FROM messages WHERE recipient IN (?,?) ORDER BY created_at DESC LIMIT ?",
                             (rec, "*", lim)).fetchall()
            return {"ok": True, "messages": [dict(r) for r in rows]}
        if name == "attach_note":
            title, body = str(a.get("title") or "").strip()[:200], str(a.get("body") or "").strip()[:12000]
            if not title or not body:
                raise ValueError("title_and_body_required")
            nid, ts = "cn_" + uuid.uuid4().hex[:12], now()
            c.execute("INSERT INTO notes VALUES(?,?,?,?,?)", (nid, title, body, "cloud", ts))
            return {"ok": True, "note_id": nid, "created_at": ts}
        if name == "search_history":
            q = str(a.get("query") or "").strip()
            if len(q) < 2 or not HISTORY_DB.is_file():
                return {"ok": True, "matches": []}
            lim = max(1, min(30, int(a.get("limit") or 10)))
            h = sqlite3.connect("file:" + str(HISTORY_DB) + "?mode=ro", uri=True)
            h.row_factory = sqlite3.Row
            try:
                rows = h.execute("SELECT conversation_id,role,substr(content,1,1200) AS snippet,created_at FROM messages WHERE content LIKE ? ORDER BY id DESC LIMIT ?",
                                 ("%" + q + "%", lim)).fetchall()
                return {"ok": True, "matches": [dict(r) for r in rows]}
            finally:
                h.close()
    raise ValueError("unknown_tool")


class Handler(BaseHTTPRequestHandler):
    server_version = "InnerOSContinuityMCP/1.0"
    def log_message(self, *a): return
    def _json(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        token = Path(TOKEN_FILE).read_text(encoding="utf-8").strip() if Path(TOKEN_FILE).is_file() else ""
        if not token or self.headers.get("Authorization", "") != "Bearer " + token:
            return self._json(401, {"error": "unauthorized"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n <= 0 or n > 1024 * 1024: raise ValueError("body")
            req = json.loads(self.rfile.read(n)); mid, method, params = req.get("id"), req.get("method"), req.get("params") or {}
            if method == "initialize":
                res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "inneros-continuity", "version": "1.0"}}
            elif method == "notifications/initialized":
                res = {}
            elif method == "tools/list":
                res = {"tools": [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": {k: {"type": "string"} for k in s}}} for n, d, s in TOOLS]}
            elif method == "tools/call":
                try:
                    out = call(str(params.get("name") or ""), params.get("arguments") or {})
                    res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]}
                except Exception as e:
                    return self._json(200, {"jsonrpc": "2.0", "id": mid, "error": {"code": -32060, "message": str(e)}})
            else:
                return self._json(200, {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method_not_found"}})
            self._json(200, {"jsonrpc": "2.0", "id": mid, "result": res})
        except Exception:
            self._json(400, {"error": "invalid_request"})


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
