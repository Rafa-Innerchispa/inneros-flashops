"""Minimal MCP client (JSON-RPC over HTTP) for InnerOS router / compact profile."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


class McpError(RuntimeError):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail


def _router_url() -> str:
    return os.getenv(
        "FLASHOPS_MCP_ROUTER_URL",
        "http://127.0.0.1:8250/mcp",
    ).rstrip("/")


def _rpc(
    method: str,
    params: dict[str, Any] | None,
    *,
    token: str,
    req_id: int = 1,
) -> Any:
    url = _router_url()
    if not url.endswith("/mcp"):
        url = url + "/mcp" if "/mcp" not in url else url
    body = json.dumps(
        {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
    ).encode()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
    }
    req = urllib.request.Request(url, body, headers)
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = resp.read(2 * 1024 * 1024)
    except urllib.error.HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", "replace")
        raise McpError(f"http_{exc.code}", detail) from exc
    except urllib.error.URLError as exc:
        raise McpError("mcp_unreachable", str(exc.reason)) from exc
    data = json.loads(raw)
    if data.get("error"):
        err = data["error"]
        raise McpError(str(err.get("code") or "rpc_error"), str(err.get("message") or err))
    return data.get("result")


def initialize_session(token: str) -> dict[str, Any]:
    result = _rpc(
        "initialize",
        {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "ralfi-live", "version": "0.8"},
        },
        token=token,
        req_id=1,
    )
    _rpc("notifications/initialized", {}, token=token, req_id=2)
    return result if isinstance(result, dict) else {}


def list_tools(token: str) -> list[dict[str, Any]]:
    result = _rpc("tools/list", {}, token=token, req_id=3)
    tools = (result or {}).get("tools") if isinstance(result, dict) else None
    return list(tools) if isinstance(tools, list) else []


def call_tool(token: str, name: str, arguments: dict[str, Any] | None) -> Any:
    result = _rpc(
        "tools/call",
        {"name": name, "arguments": arguments or {}},
        token=token,
        req_id=4,
    )
    if isinstance(result, dict) and result.get("content"):
        parts = []
        for block in result["content"]:
            if isinstance(block, dict) and block.get("text"):
                parts.append(str(block["text"]))
        return "\n".join(parts) if parts else result
    return result