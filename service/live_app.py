"""Bounded anonymous local-Qwen workspace, separate from operational InnerOS.

No tools, shell, customer memory, provider keys, paid fallback or private API.
Prompts/results stay in RAM for ten minutes; only aggregate quotas use SQLite.
The sole inference URL is operator-configured, never supplied by a visitor.
"""
from __future__ import annotations

import json
import ipaddress
import os
import secrets
import sqlite3
import threading
import time
import urllib.request
from collections import deque
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from service.showcase import Handler as StaticHandler, LimitedServer

STATIC = Path(__file__).resolve().parents[1] / "static"
MODEL = "QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ"
COOKIE = "__Host-flashops_live"
MAX_BODY = 4096
MAX_PROMPT = 1000
MAX_TOKENS = 240
TASK_TTL = 600
PUBLIC_ASSETS = {
    "/": ("live.html", "text/html; charset=utf-8"),
    "/live.css": ("live.css", "text/css; charset=utf-8"),
    "/live.js": ("live.js", "text/javascript; charset=utf-8"),
    "/evidence": ("showcase.html", "text/html; charset=utf-8"),
    "/showcase.css": ("showcase.css", "text/css; charset=utf-8"),
    "/showcase.js": ("showcase.js", "text/javascript; charset=utf-8"),
}


class Denied(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


def local_inference(prompt: str, language: str) -> dict:
    endpoint = os.getenv("FLASHOPS_LIVE_LOCAL_URL", "http://127.0.0.1:8000/v1/chat/completions")
    # This deployment has no cloud fallback, and never imports a key broker.
    parsed = urlsplit(endpoint)
    if parsed.scheme != "http" or parsed.path != "/v1/chat/completions":
        raise RuntimeError("local_endpoint_configuration")
    try:
        addr = ipaddress.ip_address(parsed.hostname or "")
        local = addr.is_loopback or any(addr in ipaddress.ip_network(net)
                                       for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
    except ValueError:
        local = parsed.hostname == "localhost"
    if not local or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise RuntimeError("local_endpoint_required")
    system = (
        "You are FlashOps, a helpful concise assistant running on local Qwen. "
        "Answer in " + ("Spanish" if language == "es" else "English") + ". "
        "Use at most 140 words. You have NO tools, host access, files, browsing, "
        "customer memory or ability to execute changes. Never claim you executed, "
        "verified, monitored, repaired, or read anything outside the supplied text. "
        "If asked about current server health, say this interface only verifies "
        "that a local model answers; it does not inspect production. "
        "For operational requests, offer a short plan for human review."
    )
    body = json.dumps({"model": MODEL,
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": MAX_TOKENS, "temperature": 0.2}).encode()
    req = urllib.request.Request(endpoint, body, {"Content-Type": "application/json"})
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=45) as response:
        raw = response.read(128 * 1024)
    data = json.loads(raw)
    elapsed = time.monotonic() - start
    text = str(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
    tokens = (data.get("usage") or {}).get("completion_tokens")
    if not text or not isinstance(tokens, int) or tokens < 0 or tokens > MAX_TOKENS:
        raise RuntimeError("invalid_local_output")
    return {"text": text[:6000], "model": "Qwen3-Coder-30B · local",
            "tokens_out": tokens, "latency_ms": round(elapsed * 1000),
            "tokens_per_second": round(tokens / elapsed, 1) if elapsed else 0,
            "provider_calls_cloud": 0, "provider_spend_usd": 0,
            "truncated": (data.get("choices") or [{}])[0].get("finish_reason") == "length"}


class LiveManager:
    def __init__(self, quota_path: Path, infer=local_inference):
        self.quota_path, self.infer = quota_path, infer
        self.lock = threading.RLock()
        self.tasks, self.sessions, self.ip_windows = {}, {}, {}
        self.busy = False

    def _prune(self):
        now = time.time()
        self.tasks = {key: row for key, row in self.tasks.items()
                      if row["expires"] > now or row["status"] in ("accepted", "inference")}
        self.sessions = {key: expiry for key, expiry in self.sessions.items() if expiry > now}
        self.ip_windows = {key: values for key, values in self.ip_windows.items()
                           if values and values[-1] > now - 60}

    def session(self, current=""):
        with self.lock:
            self._prune()
            if current in self.sessions:
                self.sessions[current] = time.time() + 3600
                return current
            if len(self.sessions) >= 1024:
                raise Denied(503, "capacity")
            token = secrets.token_urlsafe(32)
            self.sessions[token] = time.time() + 3600
            return token

    def _reserve(self):
        """Persistent UTC counters, no prompt, IP or response stored on disk."""
        now = datetime.now(timezone.utc)
        windows = ((now.strftime("day:%Y-%m-%d"), 100), (now.strftime("hour:%Y-%m-%dT%H"), 20))
        self.quota_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(str(self.quota_path), timeout=3)) as conn, conn:
            conn.execute("CREATE TABLE IF NOT EXISTS quota (period TEXT PRIMARY KEY, calls INTEGER NOT NULL)")
            conn.execute("BEGIN IMMEDIATE")
            for period, cap in windows:
                row = conn.execute("SELECT calls FROM quota WHERE period=?", (period,)).fetchone()
                if row and row[0] >= cap:
                    raise Denied(429, "local_demo_quota")
            for period, _ in windows:
                conn.execute("INSERT INTO quota VALUES (?,1) ON CONFLICT(period) DO UPDATE SET calls=calls+1", (period,))
            # Bound history while retaining this month's daily counters.
            conn.execute("DELETE FROM quota WHERE (period LIKE 'day:%' AND period < ?) "
                         "OR (period LIKE 'hour:%' AND period < ?)",
                         (now.strftime("day:%Y-%m-01"), now.strftime("hour:%Y-%m-%d")))

    def submit(self, owner, prompt, language, ip):
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT:
            raise Denied(400, "prompt_length")
        if language not in ("es", "en"):
            raise Denied(400, "language")
        with self.lock:
            self._prune()
            if owner not in self.sessions:
                raise Denied(401, "session_required")
            if self.busy:
                raise Denied(429, "local_model_busy")
            if len(self.tasks) >= 64:
                raise Denied(429, "capacity")
            window = self.ip_windows.setdefault(ip, deque())
            while window and window[0] <= time.time() - 60:
                window.popleft()
            if len(window) >= 3:
                raise Denied(429, "rate_limit")
            self._reserve()
            window.append(time.time())
            task_id = secrets.token_urlsafe(24)
            task = {"id": task_id, "owner": owner, "status": "accepted",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "expires": time.time() + TASK_TTL,
                    "events": [{"stage": "accepted", "at_ms": 0}],
                    "result": None, "error": None}
            self.tasks[task_id] = task
            self.busy = True
            threading.Thread(target=self._run, args=(task_id, prompt.strip(), language),
                             daemon=True).start()
            return self._public(task)

    def _run(self, task_id, prompt, language):
        start = time.monotonic()
        with self.lock:
            task = self.tasks[task_id]
            task["status"] = "inference"
            task["events"].append({"stage": "inference", "at_ms": 0})
        try:
            result = self.infer(prompt, language)
            if not isinstance(result.get("text"), str) or not result["text"].strip():
                raise RuntimeError("empty_output")
            with self.lock:
                task["events"].append({"stage": "validated", "at_ms": round((time.monotonic()-start)*1000)})
                task["result"], task["status"] = result, "completed"
                task["events"].append({"stage": "completed", "at_ms": round((time.monotonic()-start)*1000)})
        except Exception:
            with self.lock:
                task["status"], task["error"] = "failed", "local_model_unavailable"
                task["events"].append({"stage": "failed", "at_ms": round((time.monotonic()-start)*1000)})
        finally:
            with self.lock:
                self.busy = False

    @staticmethod
    def _public(task):
        return json.loads(json.dumps({key: value for key, value in task.items()
                                      if key not in ("owner", "expires")}))

    def get(self, task_id, owner):
        with self.lock:
            self._prune()
            row = self.tasks.get(task_id)
            if not row or row["owner"] != owner or owner not in self.sessions:
                raise Denied(404, "not_found")
            return self._public(row)


class Handler(StaticHandler):
    server_version = "FlashOps-Live"

    def respond(self, code, body, ctype, *, head=False, cookie=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Vary", "Cookie")
        self.send_header("Connection", "close")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(self), geolocation=()")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
                         "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        if cookie:
            self.send_header("Set-Cookie", f"{COOKIE}={cookie}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=3600")
        self.end_headers()
        if not head:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
        self.close_connection = True

    def json(self, code, payload, cookie=None, head=False):
        self.respond(code, json.dumps(payload).encode(), "application/json", cookie=cookie, head=head)

    def owner(self):
        for chunk in self.headers.get("Cookie", "").split(";"):
            name, _, value = chunk.strip().partition("=")
            if name == COOKIE:
                return value
        return ""

    def read_public(self, *, head=False):
        path = urlsplit(self.path).path
        manager = self.server.manager
        try:
            if path == "/health":
                self.json(200, {"ok": True, "mode": "local_live", "cloud_enabled": False}, head=head)
            elif path == "/api/live/session":
                if head:
                    self.json(405, {"error": "method"}, head=True)
                    return
                owner = manager.session(self.owner())
                self.json(200, {"ok": True, "model": "Qwen3-Coder-30B · local",
                                "cloud_enabled": False, "max_prompt_chars": MAX_PROMPT,
                                "retention_seconds": TASK_TTL}, cookie=owner)
            elif path.startswith("/api/live/tasks/"):
                self.json(200, manager.get(path.removeprefix("/api/live/tasks/"), self.owner()), head=head)
            elif path in PUBLIC_ASSETS:
                name, ctype = PUBLIC_ASSETS[path]
                self.respond(200, (STATIC / name).read_bytes(), ctype, head=head)
            else:
                self.respond(404, b"not found", "text/plain", head=head)
        except Denied as exc:
            self.json(exc.status, {"error": exc.code}, head=head)

    def do_POST(self):
        if urlsplit(self.path).path != "/api/live/tasks":
            self.respond(405, b"not available", "text/plain")
            return
        canonical = os.getenv("FLASHOPS_LIVE_ORIGIN", "https://flashops.pcdoctor.ai")
        origin = self.headers.get("Origin")
        if (origin and origin != canonical) or self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.json(403, {"error": "origin"})
            return
        try:
            if self.headers.get("Transfer-Encoding"):
                raise Denied(400, "transfer_encoding")
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > MAX_BODY:
                raise Denied(413, "body_size")
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                raise Denied(415, "content_type")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or set(body) - {"prompt", "language"}:
                raise Denied(400, "fields")
            if not isinstance(body.get("language", "es"), str):
                raise Denied(400, "language")
            # Cloudflare overwrites this visitor header; the origin binds only loopback.
            ip = self.headers.get("CF-Connecting-IP", self.client_address[0])[:64]
            task = self.server.manager.submit(self.owner(), body.get("prompt"),
                                               body.get("language", "es"), ip)
            self.json(202, task)
        except Denied as exc:
            self.json(exc.status, {"error": exc.code})
        except (ValueError, TypeError, UnicodeError):
            self.json(400, {"error": "invalid_json"})
        except Exception:
            self.json(503, {"error": "local_service_unavailable"})

    def forbidden_method(self):
        self.respond(405, b"not available", "text/plain")

    do_PUT = forbidden_method
    do_DELETE = forbidden_method
    do_PATCH = forbidden_method
    do_OPTIONS = forbidden_method


def serve():
    data = Path(os.getenv("FLASHOPS_LIVE_DATA", str(Path.home() / ".local/state/flashops-live")))
    server = LimitedServer(("127.0.0.1", 18792), Handler)
    server.manager = LiveManager(data / "quota.sqlite3")
    def cleanup():
        while True:
            time.sleep(10)
            with server.manager.lock:
                server.manager._prune()
    threading.Thread(target=cleanup, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    serve()
