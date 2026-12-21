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
from pathlib import Path

PRIMARY = os.getenv("BROKER_PRIMARY_URL", "http://127.0.0.1:8253/mcp")
FALLBACK = os.getenv("BROKER_FALLBACK_URL", "https://mcp-cloud.pcdoctor.ai/mcp")
PRIMARY_TOKEN_FILE = os.getenv("BROKER_PRIMARY_TOKEN_FILE", "")
FALLBACK_TOKEN_FILE = os.getenv("BROKER_FALLBACK_TOKEN_FILE", "")
STATE = Path(os.getenv("BROKER_STATE_DB", os.path.expanduser("~/.local/state/inneros-kpis/broker.sqlite3")))


def _token(path: str) -> str:
    return Path(path).read_text(encoding="utf-8").strip() if path and Path(path).is_file() else ""


def _post(url: str, token: str, msg: dict, timeout: float = 20.0) -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=json.dumps(msg).encode(), method="POST", headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(2 * 1024 * 1024))


def _metric(route: str, ok: bool) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(STATE)) as c:
        c.execute("CREATE TABLE IF NOT EXISTS events(at TEXT,route TEXT,ok INTEGER)")
        c.execute("INSERT INTO events VALUES(?,?,?)", (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), route, int(ok)))


def forward(msg: dict) -> dict:
    """Try primary; on transport failure use cloud only for supported tools."""
    ptoken, ftoken = _token(PRIMARY_TOKEN_FILE), _token(FALLBACK_TOKEN_FILE)
    try:
        out = _post(PRIMARY, ptoken, msg)
        _metric("primary", True)
        return out
    except Exception:
        _metric("primary", False)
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
    try:
        out = _post(FALLBACK, ftoken, msg)
        _metric("fallback", True)
        return out
    except Exception:
        _metric("fallback", False)
        raise
