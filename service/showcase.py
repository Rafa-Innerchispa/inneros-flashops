"""Isolated read-only public product demo. No router, keys, telemetry or DB.

Only four predeclared static resources and /health are served. Inference and
operational APIs do not exist in this process. Run behind a Cloudflare tunnel.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

STATIC = Path(__file__).resolve().parents[1] / "static"
FILES = {
    "/": ("showcase.html", "text/html; charset=utf-8"),
    "/showcase.css": ("showcase.css", "text/css; charset=utf-8"),
    "/showcase.js": ("showcase.js", "text/javascript; charset=utf-8"),
}


class LimitedServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 16

    def __init__(self, *args, **kwargs):
        self.slots = threading.BoundedSemaphore(24)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    server_version = "FlashOps-Public"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def respond(self, code, body, ctype, *, head=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; connect-src 'none'; object-src 'none'; "
                         "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("ETag", '"' + hashlib.sha256(body).hexdigest()[:24] + '"')
        self.send_header("Connection", "close")
        self.end_headers()
        if not head:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
        self.close_connection = True

    def do_GET(self):
        self.read_public()

    def do_HEAD(self):
        self.read_public(head=True)

    def read_public(self, *, head=False):
        path = urlsplit(self.path).path
        if path == "/health":
            self.respond(200, json.dumps({"ok": True, "mode": "read_only_replay",
                                          "inference_enabled": False}).encode(),
                         "application/json", head=head)
        elif path in FILES:
            filename, ctype = FILES[path]
            self.respond(200, (STATIC / filename).read_bytes(), ctype, head=head)
        else:
            self.respond(404, b"not found", "text/plain", head=head)

    def do_POST(self):
        self.respond(405, b"read-only experience", "text/plain")

    do_PUT = do_POST
    do_DELETE = do_POST
    do_PATCH = do_POST
    do_OPTIONS = do_POST

    def log_message(self, *_args):
        # No client addresses, query strings, OAuth codes or user prompts logged.
        pass


def serve():
    host = os.environ.get("FLASHOPS_SHOWCASE_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASHOPS_SHOWCASE_PORT", "8792"))
    LimitedServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    serve()
