"""Optional OIDC/Google authentication for the FlashOps web console.

The local hackathon demo runs without auth by default.  Public deployments must
set ``FLASHOPS_AUTH_MODE=required`` and provide an OIDC client, an allowlist and
a strong session secret.  The implementation is deliberately stdlib-only and
fails closed when required configuration is missing.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Mapping

SESSION_COOKIE = "flashops_session"
FLOW_COOKIE = "flashops_oauth_flow"
_FLOW_LOCK = threading.Lock()
_CONSUMED_STATES: dict[str, float] = {}
STATE_TTL_S = 600
DEFAULT_SESSION_TTL_S = 7 * 86400

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


class AuthError(RuntimeError):
    def __init__(self, code: str, status: int = 401) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


def auth_mode() -> str:
    raw = os.environ.get("FLASHOPS_AUTH_MODE", "off").strip().lower()
    # A typo in a shared-host setting must never silently disable auth.
    return "off" if raw in {"off", "0", "false", "no"} else "required"


def required() -> bool:
    return auth_mode() == "required"


def _session_secret() -> str:
    return os.environ.get("FLASHOPS_SESSION_SECRET", "").strip()


def _allowed_emails() -> set[str]:
    raw = os.environ.get("FLASHOPS_ALLOWED_EMAILS", "")
    return {part.strip().lower() for part in raw.split(",") if part.strip()}


def _cookie_secure() -> bool:
    return os.environ.get("FLASHOPS_COOKIE_SECURE", "1").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }


def _session_ttl() -> int:
    try:
        return max(300, int(os.environ.get("FLASHOPS_SESSION_TTL_SECONDS", DEFAULT_SESSION_TTL_S)))
    except ValueError:
        return DEFAULT_SESSION_TTL_S


def oidc_settings() -> dict[str, str]:
    return {
        "client_id": os.environ.get("FLASHOPS_OIDC_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("FLASHOPS_OIDC_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.environ.get("FLASHOPS_OIDC_REDIRECT_URI", "").strip(),
        "auth_url": os.environ.get("FLASHOPS_OIDC_AUTH_URL", GOOGLE_AUTH_URL).strip(),
        "token_url": os.environ.get("FLASHOPS_OIDC_TOKEN_URL", GOOGLE_TOKEN_URL).strip(),
        "userinfo_url": os.environ.get("FLASHOPS_OIDC_USERINFO_URL", GOOGLE_USERINFO_URL).strip(),
        "scopes": os.environ.get("FLASHOPS_OIDC_SCOPES", "openid email profile").strip(),
    }


def missing_config() -> list[str]:
    """Return only variable names, never values."""
    missing: list[str] = []
    if len(_session_secret()) < 32:
        missing.append("FLASHOPS_SESSION_SECRET (min 32 chars)")
    cfg = oidc_settings()
    for key in ("client_id", "client_secret", "redirect_uri"):
        if not cfg[key]:
            missing.append(f"FLASHOPS_OIDC_{key.upper()}")
    if not _allowed_emails():
        missing.append("FLASHOPS_ALLOWED_EMAILS")
    return missing


def configured() -> bool:
    return not missing_config()


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64d(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _sign(payload: dict[str, Any]) -> str:
    secret = _session_secret()
    if len(secret) < 32:
        raise AuthError("auth_not_configured", 503)
    body = _b64e(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def _unsign(token: str, *, kind: str) -> dict[str, Any] | None:
    secret = _session_secret()
    if len(secret) < 32 or not token or token.count(".") != 1:
        return None
    body, sig = token.rsplit(".", 1)
    expected = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(_b64d(body))
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("kind") != kind:
        return None
    try:
        exp = int(data.get("exp") or 0)
    except (TypeError, ValueError):
        return None
    if exp < int(time.time()):
        return None
    return data


def make_session(email: str, name: str = "", picture: str = "") -> str:
    now = int(time.time())
    return _sign(
        {
            "kind": "session",
            "email": email.strip().lower(),
            "name": name.strip()[:120],
            "picture": picture.strip()[:500],
            "iat": now,
            "exp": now + _session_ttl(),
            "nonce": secrets.token_hex(8),
        }
    )


def verify_session(token: str) -> dict[str, Any] | None:
    data = _unsign(token or "", kind="session")
    if not data or not data.get("email"):
        return None
    return {
        "email": str(data["email"]),
        "name": str(data.get("name") or data["email"]),
        "picture": str(data.get("picture") or ""),
    }


def _cookies(header: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for chunk in (header or "").split(";"):
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        key = key.strip()
        if key:
            out[key] = value.strip()
    return out


def current_user(headers: Mapping[str, str]) -> dict[str, Any] | None:
    if not required():
        return {"email": "local@flashops", "name": "Operador local", "picture": "", "local": True}
    token = _cookies(headers.get("Cookie", "")).get(SESSION_COOKIE, "")
    user = verify_session(token)
    if user and user["email"].lower() not in _allowed_emails():
        return None
    if user:
        user["local"] = False
    return user


def status(headers: Mapping[str, str]) -> dict[str, Any]:
    user = current_user(headers)
    return {
        "required": required(),
        "configured": configured() if required() else True,
        "authenticated": bool(user),
        "user": user,
        "missing": missing_config() if required() else [],
    }


def new_state() -> str:
    now = int(time.time())
    return _sign(
        {
            "kind": "oauth_state",
            "nonce": secrets.token_hex(16),
            "iat": now,
            "exp": now + STATE_TTL_S,
        }
    )


def verify_state(state: str) -> bool:
    return _unsign(state or "", kind="oauth_state") is not None


def authorize_url(
    state: str | None = None,
    verifier: str | None = None,
    *,
    auth_url: str | None = None,
    scopes: str | None = None,
    client_id: str | None = None,
    redirect_uri: str | None = None,
) -> str:
    cfg = oidc_settings()
    effective_client_id = client_id or cfg["client_id"]
    effective_redirect_uri = redirect_uri or cfg["redirect_uri"]
    if not effective_client_id or not effective_redirect_uri:
        raise AuthError("oauth_not_configured", 503)
    params = {
        "client_id": effective_client_id,
        "redirect_uri": effective_redirect_uri,
        "response_type": "code",
        "scope": scopes or cfg["scopes"],
        "state": state or new_state(),
        "access_type": "online",
        "prompt": "select_account",
    }
    if verifier:
        params["code_challenge"] = _b64e(hashlib.sha256(verifier.encode("ascii")).digest())
        params["code_challenge_method"] = "S256"
    return f"{auth_url or cfg['auth_url']}?{urllib.parse.urlencode(params)}"


def _flow_cookie(value: str, max_age: int) -> str:
    cookie = f"{FLOW_COOKIE}={value}; Path=/api/auth; HttpOnly; SameSite=Lax; Max-Age={max_age}"
    return cookie + ("; Secure" if _cookie_secure() else "")


def begin_login(
    *,
    auth_url: str | None = None,
    scopes: str | None = None,
    client_id: str | None = None,
    redirect_uri: str | None = None,
) -> tuple[str, str]:
    state, verifier = new_state(), secrets.token_urlsafe(48)
    flow = _sign({"kind": "browser_flow", "state": state, "verifier": verifier,
                  "exp": int(time.time()) + STATE_TTL_S})
    return authorize_url(
        state, verifier, auth_url=auth_url, scopes=scopes,
        client_id=client_id, redirect_uri=redirect_uri,
    ), _flow_cookie(flow, STATE_TTL_S)


def clear_flow_cookie() -> str:
    return _flow_cookie("", 0)


def finish_login(code: str, state: str, headers: Mapping[str, str], *, exchange=None) -> dict[str, Any]:
    """Browser-bound, expiring authorization code + PKCE; consume before exchange."""
    flow = _unsign(_cookies(headers.get("Cookie", "")).get(FLOW_COOKIE, ""),
                   kind="browser_flow")
    expected = str((flow or {}).get("state") or "")
    verifier = str((flow or {}).get("verifier") or "")
    if not code or not flow or not verifier or not expected or not hmac.compare_digest(expected, state):
        raise AuthError("oauth_browser_binding_failed", 400)
    if not verify_state(state):
        raise AuthError("invalid_oauth_state", 400)
    now = time.time()
    fingerprint = hashlib.sha256(state.encode()).hexdigest()
    with _FLOW_LOCK:
        for key in [key for key, expiry in _CONSUMED_STATES.items() if expiry < now]:
            del _CONSUMED_STATES[key]
        if fingerprint in _CONSUMED_STATES:
            raise AuthError("oauth_state_already_used", 400)
        if len(_CONSUMED_STATES) >= 4096:
            raise AuthError("oauth_capacity_reached", 503)
        _CONSUMED_STATES[fingerprint] = now + STATE_TTL_S
    return (exchange or exchange_code)(code, state, verifier=verifier)


def _http_json(url: str, *, data: bytes | None = None, headers: dict[str, str] | None = None) -> dict[str, Any]:
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        parsed = json.load(resp)
    if not isinstance(parsed, dict):
        raise AuthError("invalid_provider_response", 400)
    return parsed


def exchange_code(code: str, state: str, *, verifier: str | None = None) -> dict[str, Any]:
    if not code or not verify_state(state):
        raise AuthError("invalid_oauth_state", 400)
    cfg = oidc_settings()
    if not configured():
        raise AuthError("oauth_not_configured", 503)
    params = {
            "code": code,
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "redirect_uri": cfg["redirect_uri"],
            "grant_type": "authorization_code",
        }
    if verifier:
        params["code_verifier"] = verifier
    form = urllib.parse.urlencode(params).encode("utf-8")
    try:
        tokens = _http_json(
            cfg["token_url"],
            data=form,
            headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
        )
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
        raise AuthError("oauth_token_exchange_failed", 401) from exc
    access_token = str(tokens.get("access_token") or "")
    if not access_token:
        raise AuthError("oauth_access_token_missing", 401)
    try:
        info = _http_json(
            cfg["userinfo_url"],
            headers={"Accept": "application/json", "Authorization": f"Bearer {access_token}"},
        )
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
        raise AuthError("oauth_userinfo_failed", 401) from exc
    email = str(info.get("email") or "").strip().lower()
    verified = info.get("email_verified", False)
    if not email or verified not in (True, "true", "True", 1):
        raise AuthError("email_not_verified", 403)
    if email not in _allowed_emails():
        raise AuthError("email_not_allowed", 403)
    return {
        "email": email,
        "name": str(info.get("name") or email.split("@")[0]).strip()[:120],
        "picture": str(info.get("picture") or "").strip()[:500],
    }


def session_cookie(token: str) -> str:
    parts = [
        f"{SESSION_COOKIE}={token}",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
        f"Max-Age={_session_ttl()}",
    ]
    if _cookie_secure():
        parts.append("Secure")
    return "; ".join(parts)


def clear_cookie() -> str:
    parts = [f"{SESSION_COOKIE}=", "Path=/", "HttpOnly", "SameSite=Lax", "Max-Age=0"]
    if _cookie_secure():
        parts.append("Secure")
    return "; ".join(parts)


def origin_allowed(headers: Mapping[str, str]) -> bool:
    """Reject cross-site state-changing browser requests when Origin is sent."""
    origin = (headers.get("Origin") or "").strip().rstrip("/")
    if not origin:
        return headers.get("Sec-Fetch-Site", "") != "cross-site"
    allowed: set[str] = set()
    public = os.environ.get("FLASHOPS_PUBLIC_ORIGIN", "").strip().rstrip("/")
    if public:
        allowed.add(public)
        return origin in allowed
    host = (headers.get("Host") or "").strip()
    if host:
        allowed.add(f"https://{host}")
        allowed.add(f"http://{host}")
    return origin in allowed
