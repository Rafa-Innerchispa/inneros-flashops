"""FlashOps demo server — live telemetry, measured lanes, and ops router.

Stdlib only. Binds to loopback by default; this is a local demo, not an
internet-facing service. Human approval is enforced server-side before the
only host-mutating remediation endpoint can run.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from service import auth, chat_api, fault, lanes, ops_api, telemetry  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
RECEIPTS = Path(os.environ.get("FLASHOPS_RECEIPTS", ROOT / "receipts"))
RECEIPTS.mkdir(parents=True, exist_ok=True)
MAX_BODY_BYTES = 64 * 1024

STATE_LOCK = threading.RLock()
MUTATION_LOCK = threading.Lock()
STATE: dict[str, object] = {
    "snapshot": None,
    "baseline": None,
    "runs": [],
    "approved": None,
    "remediation": None,
}


class RequestError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _json_default(obj: object) -> str:
    return str(obj)


def _snapshot_digest(snapshot: object) -> str:
    return hashlib.sha256(
        json.dumps(snapshot, default=str, sort_keys=True).encode()
    ).hexdigest()[:16]


def _parse_hypothesis(text: str) -> dict:
    """Best-effort JSON extraction from model output."""
    t = str(text or "").strip()
    if "```" in t:
        for chunk in t.split("```"):
            c = chunk.strip()
            if c.startswith("json"):
                c = c[4:].strip()
            if c.startswith("{"):
                t = c
                break
    start, end = t.find("{"), t.rfind("}")
    if start == -1 or end == -1:
        return {"raw": t[:1200], "parse": "failed"}
    try:
        parsed = json.loads(t[start : end + 1])
        if isinstance(parsed, dict):
            return parsed
        return {"raw": t[:1200], "parse": "not_object"}
    except Exception:
        return {"raw": t[:1200], "parse": "invalid_json"}


class FlashOpsHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class Handler(BaseHTTPRequestHandler):
    server_version = "FlashOps/0.4"

    def _send(
        self,
        code: int,
        body: bytes,
        ctype: str,
        extra_headers: list[tuple[str, str]] | None = None,
    ) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:",
        )
        for key, value in extra_headers or []:
            self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(
        self,
        code: int,
        payload: object,
        extra_headers: list[tuple[str, str]] | None = None,
    ) -> None:
        self._send(
            code,
            json.dumps(payload, default=_json_default).encode(),
            "application/json",
            extra_headers,
        )

    def _redirect(self, location: str, extra_headers: list[tuple[str, str]] | None = None) -> None:
        self._send(302, b"", "text/plain", [("Location", location), *(extra_headers or [])])

    def _auth_gate(self) -> bool:
        """Return True when the request may continue to protected APIs."""
        if not auth.required():
            return True
        if not auth.current_user(self.headers):
            self._json(401, {"error": "authentication_required", "auth": auth.status(self.headers)})
            return False
        return True

    def _read_json(self) -> dict:
        raw_len = self.headers.get("Content-Length")
        try:
            n = int(raw_len or 0)
        except ValueError:
            raise RequestError(400, "invalid Content-Length")
        if n < 0 or n > MAX_BODY_BYTES:
            raise RequestError(413, f"body exceeds {MAX_BODY_BYTES} bytes")
        if not n:
            return {}
        raw = self.rfile.read(n)
        try:
            parsed = json.loads(raw or b"{}")
        except Exception:
            raise RequestError(400, "invalid JSON")
        if not isinstance(parsed, dict):
            raise RequestError(400, "JSON object required")
        return parsed

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif path in ("/ops", "/ops.html"):
            self._send(200, (STATIC / "ops.html").read_bytes(), "text/html; charset=utf-8")
        elif path in ("/chat", "/chat.html"):
            self._send(200, (STATIC / "chat.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/studio.css":
            self._send(200, (STATIC / "studio.css").read_bytes(), "text/css; charset=utf-8")
        elif path == "/health":
            self._json(
                200,
                {
                    "ok": True,
                    "service": "flashops",
                    "version": "0.4.0",
                    "auth_mode": auth.auth_mode(),
                },
            )
        elif path == "/api/auth/status":
            self._json(200, auth.status(self.headers))
        elif path == "/api/auth/login":
            if not auth.required():
                self._redirect("/chat")
                return
            if not auth.configured():
                self._json(
                    503,
                    {"error": "oauth_not_configured", "missing": auth.missing_config()},
                )
                return
            try:
                url, flow_cookie = auth.begin_login()
                self._redirect(url, [("Set-Cookie", flow_cookie)])
            except auth.AuthError as exc:
                self._json(exc.status, {"error": exc.code})
        elif path == "/api/auth/callback":
            query = parse_qs(urlparse(self.path).query)
            if query.get("error"):
                self._redirect("/chat?auth=denied", [("Set-Cookie", auth.clear_flow_cookie())])
                return
            code = (query.get("code") or [""])[0]
            state = (query.get("state") or [""])[0]
            try:
                user = auth.finish_login(code, state, self.headers)
                token = auth.make_session(user["email"], user["name"], user["picture"])
                self._redirect(
                    "/chat?auth=ok",
                    [("Set-Cookie", auth.session_cookie(token)),
                     ("Set-Cookie", auth.clear_flow_cookie())],
                )
            except auth.AuthError as exc:
                self._json(exc.status, {"error": exc.code},
                           [("Set-Cookie", auth.clear_flow_cookie())])
        elif path.startswith("/api/") and not self._auth_gate():
            return
        elif ops_api.handle_ops_get(path, self._json):
            pass
        elif chat_api.handle_chat_get(path, self._json):
            pass
        elif path == "/api/snapshot":
            with STATE_LOCK:
                frozen = STATE.get("approved") and STATE.get("snapshot")
                base = STATE.get("baseline") or STATE.get("snapshot")
                snap = STATE["snapshot"] if frozen else None
            if snap is None:
                snap = telemetry.collect(baseline=base)
                with STATE_LOCK:
                    STATE["snapshot"] = snap
            self._json(200, snap)
        elif path == "/api/state":
            with STATE_LOCK:
                payload = {
                    "runs": STATE["runs"],
                    "approved": STATE["approved"],
                    "remediation": STATE["remediation"],
                    "lanes": {
                        "local_model": lanes.LOCAL_MODEL,
                        "nexus_model": lanes.NEXUS_MODEL,
                        "nexus_key": lanes.nexus_key_present(),
                    },
                }
            self._json(200, payload)
        elif path == "/api/fault":
            self._json(200, fault.status())
        elif path == "/api/receipts":
            files = sorted(RECEIPTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
            self._json(200, [{"name": f.name, "size": f.stat().st_size} for f in files[:20]])
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/auth/logout":
            if auth.required() and not auth.origin_allowed(self.headers):
                self._json(403, {"error": "cross_origin_request_blocked"})
                return
            self._json(200, {"ok": True}, [("Set-Cookie", auth.clear_cookie())])
            return
        if path.startswith("/api/") and not self._auth_gate():
            return
        if path.startswith("/api/") and auth.required() and not auth.origin_allowed(self.headers):
            self._json(403, {"error": "cross_origin_request_blocked"})
            return
        try:
            body = self._read_json()
        except RequestError as exc:
            self._json(exc.code, {"error": exc.message})
            return

        if ops_api.handle_ops_post(path, body, self._json):
            return
        if chat_api.handle_chat_post(path, body, self._json):
            return

        if path == "/api/correlate":
            lane = body.get("lane", "both")
            if lane not in ("local", "nexus", "both"):
                self._json(400, {"error": "lane must be local, nexus, or both"})
                return
            with STATE_LOCK:
                snap = STATE.get("snapshot")
                baseline = STATE.get("baseline")
            if not snap:
                snap = telemetry.collect(baseline=baseline)
            prompt = lanes.build_prompt(snap)
            runs: list[dict] = []
            if lane in ("local", "both"):
                r = lanes.lane_local(prompt)
                r["hypothesis"] = _parse_hypothesis(r.get("text", ""))
                runs.append(r)
            if lane in ("nexus", "both"):
                r = lanes.lane_nexus(prompt)
                r["hypothesis"] = _parse_hypothesis(r.get("text", ""))
                runs.append(r)
            with STATE_LOCK:
                STATE["snapshot"] = snap
                STATE["runs"] = runs
                STATE["approved"] = None
            self._json(200, {"snapshot": snap, "runs": runs, "prompt_chars": len(prompt)})

        elif path == "/api/inject":
            with MUTATION_LOCK:
                base = telemetry.collect()
                with STATE_LOCK:
                    STATE["baseline"] = base
                    STATE["snapshot"] = base
                    STATE["runs"] = []
                    STATE["approved"] = None
                    STATE["remediation"] = None
                info = fault.start()
                time.sleep(6.0)
                snap = telemetry.collect(baseline=base)
                with STATE_LOCK:
                    STATE["snapshot"] = snap
            self._json(200, {"fault": info, "baseline": base, "snapshot": snap})

        elif path == "/api/approve":
            with STATE_LOCK:
                runs = list(STATE.get("runs") or [])
                snap = STATE.get("snapshot")
                if not runs:
                    self._json(409, {"error": "no correlated run to approve"})
                    return
                chosen = body.get("lane") or runs[0].get("lane")
                run = next((r for r in runs if r.get("lane") == chosen), None)
                if run is None:
                    self._json(400, {"error": "unknown lane"})
                    return
                if not run.get("ok"):
                    self._json(409, {"error": "cannot approve a failed run"})
                    return
                if not snap:
                    self._json(409, {"error": "no telemetry snapshot to approve"})
                    return
                approved_by = str(body.get("by") or "operator")[:80]
                receipt = {
                    "receipt_id": hashlib.sha256(
                        f"{time.time()}-{chosen}".encode()
                    ).hexdigest()[:16],
                    "approved_at": time.time(),
                    "approved_by": approved_by,
                    "host": snap.get("host") if isinstance(snap, dict) else None,
                    "lane": run["lane"],
                    "model": run.get("model"),
                    "latency_s": run.get("latency_s"),
                    "tok_per_s": run.get("tok_per_s"),
                    "hypothesis": run.get("hypothesis") or {},
                    "snapshot_digest": _snapshot_digest(snap),
                    "decision": "approved",
                    "policy": "human-in-the-loop required before any host mutation",
                }
                out = RECEIPTS / f"approved-{receipt['receipt_id']}.json"
                out.write_text(json.dumps(receipt, indent=2, default=str), encoding="utf-8")
                STATE["approved"] = receipt
            self._json(200, receipt)

        elif path == "/api/remediate":
            with MUTATION_LOCK:
                with STATE_LOCK:
                    approved = STATE.get("approved")
                    approved_snapshot = STATE.get("snapshot")
                    baseline = STATE.get("baseline")
                if not approved or approved.get("decision") != "approved":
                    self._json(409, {"error": "human approval required before remediation"})
                    return
                if not approved_snapshot or approved.get("snapshot_digest") != _snapshot_digest(approved_snapshot):
                    self._json(409, {"error": "approval does not match the current snapshot"})
                    return
                if not fault.status().get("active"):
                    self._json(409, {"error": "no active fault to remediate"})
                    return

                before = telemetry.collect(baseline=baseline)
                free_before = fault.disk_free_gb()
                stopped = fault.stop()
                time.sleep(4.0)
                after = telemetry.collect(with_cpu=True)
                free_after = fault.disk_free_gb()
                critical_before = sum(1 for a in before["alerts"] if a["severity"] == "critical")
                critical_after = sum(1 for a in after["alerts"] if a["severity"] == "critical")
                cpu_before = before["metrics"].get("cpu_pct")
                cpu_after = after["metrics"].get("cpu_pct")
                action_effective = bool(
                    int(stopped.get("killed", 0)) > 0 or stopped.get("fill_removed")
                )
                recovered = bool(
                    critical_after == 0
                    and (
                        critical_before > 0
                        or free_after > free_before
                        or (
                            cpu_before is not None
                            and cpu_after is not None
                            and float(cpu_after) <= float(cpu_before) - 15.0
                        )
                    )
                )
                verified = action_effective and recovered
                receipt = {
                    "receipt_id": hashlib.sha256(f"remediate-{time.time()}".encode()).hexdigest()[:16],
                    "at": time.time(),
                    "by": str(body.get("by") or "operator")[:80],
                    "action": "stop_fault_injection",
                    "approved_receipt_id": approved.get("receipt_id"),
                    "stopped": stopped,
                    "before": {
                        "load1": before["metrics"]["load1"],
                        "cpu_pct": cpu_before,
                        "disk_pct": before["metrics"]["disk"]["pct"],
                        "free_gb": free_before,
                        "alerts": len(before["alerts"]),
                        "critical": critical_before,
                    },
                    "after": {
                        "load1": after["metrics"]["load1"],
                        "cpu_pct": cpu_after,
                        "disk_pct": after["metrics"]["disk"]["pct"],
                        "free_gb": free_after,
                        "alerts": len(after["alerts"]),
                        "critical": critical_after,
                    },
                    "verified": bool(verified),
                    "post_snapshot": after,
                }
                out = RECEIPTS / f"remediation-{receipt['receipt_id']}.json"
                out.write_text(json.dumps(receipt, indent=2, default=str), encoding="utf-8")
                with STATE_LOCK:
                    STATE["baseline"] = None
                    STATE["approved"] = None
                    STATE["remediation"] = receipt
                    STATE["snapshot"] = after
            self._json(200, receipt)
        else:
            self._send(404, b"not found", "text/plain")

    def log_message(self, fmt: str, *args: object) -> None:
        # Authorization codes and OAuth state must not be logged in query strings.
        print(f"[flashops] {self.command} {urlparse(self.path).path}", flush=True)


def serve() -> None:
    host = os.environ.get("FLASHOPS_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASHOPS_PORT", "8791"))
    if host not in ("127.0.0.1", "localhost", "::1"):
        print("WARNING: FlashOps demo has no authentication; do not expose it publicly.", flush=True)
    if auth.required() and not auth.configured():
        print(
            "WARNING: FLASHOPS_AUTH_MODE=required but OIDC configuration is incomplete; "
            "protected APIs will fail closed.",
            flush=True,
        )
    print(f"FlashOps live demo on http://{host}:{port}", flush=True)
    print(f"receipts dir: {RECEIPTS}", flush=True)
    FlashOpsHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    serve()
