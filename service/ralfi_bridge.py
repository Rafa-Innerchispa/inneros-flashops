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
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/mp4", "audio/wav", "audio/x-wav"}
MAX_AUDIO = 2 * 1024 * 1024
MAX_FILE = 25 * 1024 * 1024
VIDEO_MAX_SECONDS = int(os.getenv("RALFI_VIDEO_MAX_SECONDS", "30"))
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".heif", ".tif", ".tiff"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".mkv", ".m4v", ".avi"}
MAX_FILE_TEXT = 12000
TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".jsonl", ".xml", ".yaml", ".yml",
    ".log", ".ini", ".cfg", ".conf", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx",
    ".html", ".htm", ".css", ".scss", ".sql", ".sh", ".bash", ".ps1", ".java", ".c", ".h",
    ".cpp", ".hpp", ".cs", ".go", ".rs", ".rb", ".php", ".vue", ".svelte", ".toml",
}
TEXT_MIMES = {
    "application/json", "application/xml", "application/x-yaml", "application/yaml",
    "application/javascript", "application/x-javascript", "application/x-sh",
}
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MEDIA_LOCK = threading.Lock()
FILE_LOCK = threading.Lock()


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


def _safe_name(raw_name):
    name = Path(urllib.parse.unquote(raw_name or "archivo")).name
    name = "".join(ch for ch in name if ch.isprintable() and ch not in "\x00/\\").strip()
    return name[:120] or "archivo"


def _extract_docx(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if "word/document.xml" not in archive.namelist():
            raise ValueError("invalid_docx")
        root = ET.fromstring(archive.read("word/document.xml"))
    parts = [node.text for node in root.iter() if node.tag.endswith("}t") and node.text]
    return "\n".join(parts)


def _vision_describe(raw, mime):
    import base64

    model = os.getenv("RALFI_VISION_MODEL", "qwen2.5vl:7b")
    url = os.getenv("RALFI_VISION_URL", "http://127.0.0.1:11434/api/chat")
    payload = json.dumps(
        {
            "model": model,
            "stream": False,
            "options": {"num_ctx": 4096, "num_predict": 160, "temperature": 0.1},
            "messages": [
                {
                    "role": "user",
                    "content": "Describe esta imagen en español en pocas frases, solo hechos visibles.",
                    "images": [base64.standard_b64encode(raw).decode()],
                }
            ],
        }
    ).encode()
    req = urllib.request.Request(url, payload, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as response:
        data = json.loads(response.read(512 * 1024))
    msg = (data.get("message") or {}).get("content") or ""
    if not str(msg).strip():
        raise ValueError("empty_vision")
    return str(msg).strip()


def _video_context(raw, name):
    with tempfile.TemporaryDirectory(prefix="ralfi-vid-") as temp:
        source = Path(temp) / "input.bin"
        source.write_bytes(raw)
        audio_result = subprocess.run(
            [
                "/usr/bin/ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(source),
                "-t",
                str(VIDEO_MAX_SECONDS),
                "-vn",
                "-ar",
                "16000",
                "-ac",
                "1",
                "-f",
                "wav",
                "pipe:1",
            ],
            capture_output=True,
            timeout=90,
            check=False,
        )
        audio = audio_result.stdout if audio_result.returncode == 0 else b""
        try:
            duration = float(
                subprocess.check_output(
                    [
                        "/usr/bin/ffprobe",
                        "-v", "error",
                        "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1",
                        str(source),
                    ],
                    timeout=20,
                    text=True,
                ).strip()
            )
        except Exception:
            duration = 3.0
        duration = max(0.1, min(duration, float(VIDEO_MAX_SECONDS)))
        timestamps = [0.0]
        if duration > 4:
            timestamps.append(duration / 2)
        if duration > 8:
            timestamps.append(max(0.0, duration - 0.5))
        parts = [f"Video: {name}"]
        if len(audio) >= 16000:
            try:
                tr = transcribe(audio, "audio/wav")
                parts.append("Audio/transcripción: " + tr.get("text", ""))
            except Exception:
                parts.append("Audio: sin voz reconocible o transcripción local no disponible")
        for index, timestamp in enumerate(sorted(set(round(t, 2) for t in timestamps))[:3], 1):
            frame_result = subprocess.run(
                [
                    "/usr/bin/ffmpeg",
                    "-nostdin",
                    "-hide_banner",
                    "-loglevel", "error",
                    "-ss", str(timestamp),
                    "-i", str(source),
                    "-frames:v", "1",
                    "-f", "image2pipe",
                    "-vcodec", "mjpeg",
                    "pipe:1",
                ],
                capture_output=True,
                timeout=60,
                check=False,
            )
            if frame_result.returncode == 0 and frame_result.stdout:
                try:
                    parts.append(
                        f"Frame {index}: " + _vision_describe(frame_result.stdout, "image/jpeg")
                    )
                except Exception as exc:
                    parts.append(f"Frame {index}: (visión local no disponible: {type(exc).__name__})")
        return "\n".join(parts), "Vídeo"


def extract_file(raw, mime, raw_name):
    """Extract plain text locally from bounded text, code, PDF, DOCX, image or short video."""
    name = _safe_name(raw_name)
    mime = (mime or "application/octet-stream").split(";")[0].strip().lower()
    if not raw or len(raw) > MAX_FILE:
        raise ValueError("invalid_file_size")
    extension = Path(name).suffix.lower()
    if extension == ".pdf" or mime == "application/pdf":
        if not raw.startswith(b"%PDF-"):
            raise ValueError("invalid_pdf")
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ValueError("pdf_engine_unavailable") from exc
        reader = PdfReader(io.BytesIO(raw))
        if len(reader.pages) > 60:
            raise ValueError("pdf_too_long")
        text = "\n\n".join((page.extract_text() or "") for page in reader.pages[:30])
        kind = "PDF"
    elif extension == ".docx" or mime == DOCX_MIME:
        text = _extract_docx(raw)
        kind = "DOCX"
    elif mime.startswith("image/") or extension in IMAGE_EXTENSIONS:
        try:
            text = _vision_describe(raw, mime)
        except Exception as exc:
            text = f"[Imagen {name}, {len(raw)} bytes; visión local: {type(exc).__name__}]"
        kind = "Imagen"
    elif mime.startswith("video/") or extension in VIDEO_EXTENSIONS:
        text, kind = _video_context(raw, name)
    elif mime.startswith("text/") or mime in TEXT_MIMES or extension in TEXT_EXTENSIONS:
        if b"\x00" in raw[:2048]:
            raise ValueError("binary_file_not_text")
        text = raw.decode("utf-8", errors="replace")
        kind = "Código" if extension in {
            ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".htm", ".css",
            ".scss", ".sql", ".sh", ".bash", ".ps1", ".java", ".c", ".h", ".cpp", ".hpp",
            ".cs", ".go", ".rs", ".rb", ".php", ".vue", ".svelte",
        } else "Texto"
    else:
        raise ValueError("unsupported_file_type")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise ValueError("empty_file")
    truncated = len(text) > MAX_FILE_TEXT
    return {"name": name, "kind": kind, "text": text[:MAX_FILE_TEXT],
            "chars": len(text), "truncated": truncated, "local": True}


def memory_context(token, query, provider="InnerOS"):
    if not token or not isinstance(query, str) or not query.strip() or len(query) > 1000:
        raise PermissionError("identity_required")
    from raphiia_openai import oauth_store, voice_auth, daily_memory
    from raphiia_openai.settings import RALFIA_OWNER_ID
    provider = (provider or "InnerOS").strip().lower()
    if provider == "google":
        req = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Accept": "application/json", "Authorization": "Bearer " + token},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                info = json.loads(response.read(65536))
        except Exception as exc:
            raise PermissionError("identity_required") from exc
        email = str(info.get("email") or "").strip().lower()
        verified = info.get("email_verified", False)
        admins = {part.strip().lower() for part in os.getenv("RALFI_ADMIN_EMAILS", "").split(",") if part.strip()}
        if not email or verified not in (True, "true", "True", 1) or email not in admins:
            raise PermissionError("admin_required")
        username = email
        is_owner = True
        allow_private = True
    else:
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
        admin_usernames = {
            part.strip().lower()
            for part in os.getenv("RALFI_ADMIN_USERNAMES", "").split(",")
            if part.strip()
        }
        is_owner = username.lower() in admin_usernames and profile.get("owner_id") == RALFIA_OWNER_ID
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
            path = urlsplit(self.path).path
            limit = MAX_FILE if path == "/extract" else (MAX_AUDIO if path == "/transcribe" else 8192)
            if size <= 0 or size > limit or self.headers.get("Transfer-Encoding"):
                self.out(413, {"error": "body_limit"})
                return
            paths = ("/memory",) if os.getenv("RALFI_BRIDGE_MODE", "media") == "memory" else (
                "/transcribe", "/speak", "/extract")
            if path not in paths:
                self.out(404, {"error": "not_found"})
                return
            raw = self.rfile.read(size)
            if path == "/memory":
                bearer = self.headers.get("Authorization", "")
                token = bearer[7:] if bearer.startswith("Bearer ") else ""
                provider = self.headers.get("X-Auth-Provider", "InnerOS")
                self.out(200, memory_context(token, json.loads(raw).get("query"), provider=provider))
                return
            if path == "/extract":
                if not FILE_LOCK.acquire(blocking=False):
                    self.out(429, {"error": "local_file_busy"})
                    return
                try:
                    result = extract_file(raw, self.headers.get("Content-Type", ""),
                                          self.headers.get("X-File-Name", "archivo"))
                    self.out(200, result)
                finally:
                    FILE_LOCK.release()
                return
            if not MEDIA_LOCK.acquire(blocking=False):
                self.out(429, {"error": "local_voice_busy"})
                return
            try:
                if path == "/transcribe":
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
