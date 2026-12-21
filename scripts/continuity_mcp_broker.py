#!/usr/bin/env python3
"""Initial MCP router/broker scaffold: primary full MCP, fallback cloud continuity.

The broker forwards JSON-RPC requests. It fails over only on transport/5xx
errors and only when the requested tool exists in the fallback catalog.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PRIMARY = os.getenv("BROKER_PRIMARY_URL", "http://127.0.0.1:8253/mcp")
FALLBACK = os.getenv("BROKER_FALLBACK_URL", "https://mcp-cloud.pcdoctor.ai/mcp")
PRIMARY_TOKEN_FILE = os.getenv("BROKER_PRIMARY_TOKEN_FILE", "")
FALLBACK_TOKEN_FILE = os.getenv("BROKER_FALLBACK_TOKEN_FILE", "")
STATE = Path(os.getenv("BROKER_STATE_DB", os.path.expanduser("~/.local/state/inneros-kpis/broker.sqlite3")))


def _token(path: str) -> str:
    return Path(path).read_text(encoding="utf-8").strip() if path and Path(path).is_file() else ""


def _post(url: str, token: str, msg: dict, timeout: float = 20.0) -> dict:
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": "Mozilla/5.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=json.dumps(msg).encode(), method="POST", headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(2 * 1024 * 1024).decode("utf-8", "replace")
        if "text/event-stream" in (r.headers.get("Content-Type") or ""):
            for line in raw.splitlines():
                if line.startswith("data: "):
                    return json.loads(line[6:])
            raise RuntimeError("empty_sse")
        return json.loads(raw)


def _metric(route: str, ok: bool, latency_ms: int = 0) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(STATE)) as c:
        c.execute("CREATE TABLE IF NOT EXISTS events(at TEXT,route TEXT,ok INTEGER,latency_ms INTEGER NOT NULL DEFAULT 0)")
        cols = {row[1] for row in c.execute("PRAGMA table_info(events)")}
        if "latency_ms" not in cols:
            c.execute("ALTER TABLE events ADD COLUMN latency_ms INTEGER NOT NULL DEFAULT 0")
        c.execute("INSERT INTO events(at,route,ok,latency_ms) VALUES(?,?,?,?)",
                  (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), route, int(ok), int(latency_ms)))


def forward(msg: dict) -> dict:
    """Try primary; on transport failure use cloud only for supported tools."""
    ptoken, ftoken = _token(PRIMARY_TOKEN_FILE), _token(FALLBACK_TOKEN_FILE)
    started = time.monotonic()
    try:
        out = _post(PRIMARY, ptoken, msg)
        _metric("primary", True, round((time.monotonic() - started) * 1000))
        return out
    except Exception:
        _metric("primary", False, round((time.monotonic() - started) * 1000))
    method = msg.get("method")
    if method == "tools/call":
        name = str((msg.get("params") or {}).get("name") or "")
        try:
            catalog = _post(FALLBACK, ftoken, {"jsonrpc": "2.0", "id": "broker-catalog", "method": "tools/list", "params": {}})
            names = {t.get("name") for t in (catalog.get("result") or {}).get("tools", [])}
            if name not in names:
                raise RuntimeError("tool_not_available_in_continuity")
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError("fallback_catalog_unavailable") from exc
    started = time.monotonic()
    try:
        out = _post(FALLBACK, ftoken, msg)
        _metric("fallback", True, round((time.monotonic() - started) * 1000))
        return out
    except Exception:
        _metric("fallback", False, round((time.monotonic() - started) * 1000))
        raise


CLIENT_TOKEN_FILE = os.getenv("BROKER_CLIENT_TOKEN_FILE", "/etc/inneros-continuity-mcp/token")
BROKER_HOST = os.getenv("BROKER_HOST", "172.18.0.1")
BROKER_PORT = int(os.getenv("BROKER_PORT", "8255"))


class Handler(BaseHTTPRequestHandler):
    server_version = "InnerOSMCPBroker/0.1"
    def log_message(self, *a): return
    def _send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        if not self.path.rstrip("/").endswith("/mcp"):
            return self._send(404, {"error": "not_found"})
        expected = _token(CLIENT_TOKEN_FILE)
        if not expected or self.headers.get("Authorization", "") != "Bearer " + expected:
            return self._send(401, {"error": "unauthorized"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n <= 0 or n > 1024 * 1024: raise ValueError("body")
            msg = json.loads(self.rfile.read(n))
            out = forward(msg)
            if "id" not in msg:
                return self._send(202, {"ok": True})
            return self._send(200, out)
        except RuntimeError as exc:
            return self._send(503, {"jsonrpc": "2.0", "id": None, "error": {"code": -32000, "message": str(exc)}})
        except Exception:
            return self._send(400, {"error": "invalid_request"})


def serve():
    ThreadingHTTPServer((BROKER_HOST, BROKER_PORT), Handler).serve_forever()


if __name__ == "__main__":
    serve()
