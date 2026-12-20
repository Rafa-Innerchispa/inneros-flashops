"""Private loopback adapter to EXISTING InnerOS voice and memory capabilities.

Run with the existing InnerOS Python environment. Private dependencies are
imported only after validated OAuth token + scope checks for memory reads.
No shell tools, remote URLs from visitors, agent execution or memory writes.
"""
import io
import json
import os
import subprocess
import tempfile
import threading
import urllib.parse
import urllib.error
import urllib.request
import wave
from pathlib import Path
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/mp4", "audio/wav", "audio/x-wav"}
MAX_AUDIO = 2 * 1024 * 1024
MEDIA_LOCK = threading.Lock()


def transcribe(raw, mime):
    if not raw or len(raw) > MAX_AUDIO or mime.split(";")[0] not in AUDIO_TYPES:
        raise ValueError("invalid_audio")
    with tempfile.TemporaryDirectory(prefix="ralfi-stt-") as temp:
        source = Path(temp) / "input.audio"
        source.write_bytes(raw)
        decoded = subprocess.run(
            ["/usr/bin/ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
             "-i", str(source), "-t", "45", "-vn", "-ar", "16000", "-ac", "1",
             "-f", "wav", "pipe:1"], capture_output=True, timeout=20, check=True).stdout
        if not 16000 <= len(decoded) <= 1500000:
            raise ValueError("audio_length")
    boundary = "RalfiLocalAudioBoundary"
    body = (("--" + boundary + '\r\nContent-Disposition: form-data; name="audio_file"; filename="clip.wav"\r\n'
             "Content-Type: audio/wav\r\n\r\n").encode() + decoded +
            ("\r\n--" + boundary + "--\r\n").encode())
    params = urllib.parse.urlencode({"task": "transcribe", "language": "es",
                                    "output": "json", "vad_filter": "true",
                                    "initial_prompt": "Ralfi IA. InnerOS. InnerChispa. PC Doctor."})
    engines = (
        (os.getenv("RALFI_WHISPER_SMALL_URL", "http://127.0.0.1:19001/asr"),
         "Whisper local · faster-whisper small"),
        (os.getenv("RALFI_WHISPER_FALLBACK_URL", "http://127.0.0.1:9001/asr"),
         "Whisper local · faster-whisper base"),
    )
    last_error = None
    for endpoint, engine in engines:
        try:
            req = urllib.request.Request(endpoint + ("&" if "?" in endpoint else "?") + params, body,
                                         {"Content-Type": "multipart/form-data; boundary=" + boundary})
            with urllib.request.urlopen(req, timeout=90) as response:
                data = json.loads(response.read(65536))
            text = str(data.get("text") or "").strip()
            if not text:
                raise ValueError("no_speech")
            return {"text": text[:1000], "engine": engine,
                    "truncated": len(text) > 1000, "local": True}
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code < 500:
                raise
            last_error = exc
    raise last_error or RuntimeError("whisper_unavailable")


def speak(text):
    if not isinstance(text, str) or not text.strip() or len(text) > 1000:
        raise ValueError("speech_length")
    model = os.getenv("RALFI_PIPER_MODEL", "")
    if not Path(model).is_file():
        raise ValueError("local_voice_unavailable")
    with tempfile.TemporaryDirectory(prefix="ralfi-tts-") as temp:
        target = Path(temp) / "reply.wav"
        prefix = ([os.environ["RALFI_PIPER_PYTHON"], "-m", "piper"]
                  if os.getenv("RALFI_PIPER_PYTHON") else [os.getenv("RALFI_PIPER_EXECUTABLE", "piper")])
        subprocess.run(prefix + ["-m", model, "-f", str(target)],
                       input=text.encode(), capture_output=True, timeout=40, check=True)
        raw = target.read_bytes()
    if len(raw) > 2500000:
        raise ValueError("speech_output_limit")
    return raw


def memory_context(token, query):
    if not token or not isinstance(query, str) or not query.strip() or len(query) > 1000:
        raise PermissionError("identity_required")
    from raphiia_openai import oauth_store, voice_auth, daily_memory
    from raphiia_openai.settings import RALFIA_OWNER_ID
    principal = oauth_store.validate_access_token(token)
    if not principal or principal.get("client_id") != os.environ.get("RALFI_SURFACE_CLIENT_ID"):
        raise PermissionError("identity_required")
    scopes = set(str(principal.get("scope") or "").split())
    if not {"ralfia:read", "ralfia:memory:read"}.issubset(scopes):
        raise PermissionError("memory_scope_required")
    username = str(principal.get("username") or "")
    profile = voice_auth._db()[voice_auth.COL_VOICE_USERS].find_one({"username": username}, {"_id": 0}) or {}
    if profile.get("status") != "approved":
        raise PermissionError("approval_required")
    is_owner = username.lower() in {"rafagye", "rlopez"} and profile.get("owner_id") == RALFIA_OWNER_ID
    allow_private = is_owner and "ralfia:private_memory" in scopes
    privacy = ["PUBLIC", "PROJECT", "INTERNAL_WORK"] + (["PRIVATE_PERSONAL"] if allow_private else [])
    payload = {"query": query, "actor": "RAFAEL" if is_owner else username.upper(),
               "allowed_privacy": privacy, "limit": 4}
    if allow_private:
        payload["owner_id"] = RALFIA_OWNER_ID
    found = daily_memory.search_memory(payload)
    items = [row for row in found.get("items", []) if row.get("privacy_scope") in privacy]
    return {"context": "\n\n".join(str(row.get("title") or "") + "\n" + str(row.get("body") or "")[:650]
                                  for row in items)[:3000],
            "sources": [{"id": row.get("memory_id"), "title": str(row.get("title") or "")[:100]}
                        for row in items], "backend": "InnerOS canonical daily_memory",
            "private_scope_used": allow_private}


class Handler(BaseHTTPRequestHandler):
    def out(self, status, data, mime="application/json"):
        raw = json.dumps(data).encode() if mime == "application/json" else data
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "private, no-store")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        self.connection.settimeout(15)
        try:
            size = int(self.headers.get("Content-Length", 0))
            limit = MAX_AUDIO if self.path == "/transcribe" else 8192
            if size <= 0 or size > limit or self.headers.get("Transfer-Encoding"):
                self.out(413, {"error": "body_limit"})
                return
            paths = ("/memory",) if os.getenv("RALFI_BRIDGE_MODE", "media") == "memory" else ("/transcribe", "/speak")
            if self.path not in paths:
                self.out(404, {"error": "not_found"})
                return
            raw = self.rfile.read(size)
            if self.path == "/memory":
                bearer = self.headers.get("Authorization", "")
                token = bearer[7:] if bearer.startswith("Bearer ") else ""
                self.out(200, memory_context(token, json.loads(raw).get("query")))
                return
            if not MEDIA_LOCK.acquire(blocking=False):
                self.out(429, {"error": "local_voice_busy"})
                return
            try:
                if self.path == "/transcribe":
                    self.out(200, transcribe(raw, self.headers.get("Content-Type", "")))
                else:
                    self.out(200, speak(json.loads(raw).get("text")), "audio/wav")
            finally:
                MEDIA_LOCK.release()
        except PermissionError:
            self.out(403, {"error": "identity_or_memory_scope_required"})
        except Exception as exc:
            print("ralfi_bridge_error", type(exc).__name__, flush=True)
            self.out(503, {"error": "local_voice_or_context_unavailable"})

    def do_GET(self):
        if urlsplit(self.path).path == "/health":
            mode = os.getenv("RALFI_BRIDGE_MODE", "media")
            self.out(200, {"ok": True, "mode": mode, "local": True})
        else:
            self.out(404, {"error": "not_found"})

    def log_message(self, *_args):
        pass


if __name__ == "__main__":
    port = 18795 if os.getenv("RALFI_BRIDGE_MODE", "media") == "memory" else 18794
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
