"""OAuth2/PKCE consumer for existing InnerAuth. No fabricated ID-token trust.

Opaque access tokens stay in this process, never browser JSON or cookies.
This consumes the issuer's validated /userinfo response, NOT unsigned id_tokens.
"""
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from urllib.parse import urlsplit

from service import auth


class InnerOSIdentity:
    def __init__(self):
        self.lock = threading.Lock()
        self.sessions = {}

    @staticmethod
    def configured():
        return bool(os.getenv("FLASHOPS_OIDC_CLIENT_ID") and
                    os.getenv("FLASHOPS_OIDC_REDIRECT_URI") and
                    len(os.getenv("FLASHOPS_SESSION_SECRET", "")) >= 32)

    def begin(self):
        if not self.configured():
            raise auth.AuthError("inneros_identity_not_configured", 503)
        public_base = os.getenv("FLASHOPS_INNERAUTH_PUBLIC_URL", "https://auth.pcdoctor.ai").rstrip("/")
        parsed = urlsplit(public_base)
        local_test = parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}
        if not ((parsed.scheme == "https" and parsed.hostname == "auth.pcdoctor.ai") or local_test):
            raise auth.AuthError("inneros_auth_url_invalid", 503)
        scopes = os.getenv(
            "FLASHOPS_OIDC_SCOPES",
            "openid profile email ralfia:read ralfia:memory:read ralfia:private_memory",
        ).strip()
        return auth.begin_login(auth_url=public_base + "/authorize", scopes=scopes)

    @staticmethod
    def _json(url, body=None, token=None):
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(url, body, headers)
        with urllib.request.urlopen(req, timeout=12) as response:
            return json.loads(response.read(65536))

    def exchange(self, code, state, *, verifier):
        # Operator-provided endpoints are fixed at deployment; never request fields.
        base = os.getenv("FLASHOPS_INNERAUTH_INTERNAL_URL", "http://127.0.0.1:8103").rstrip("/")
        data = urllib.parse.urlencode({
            "grant_type": "authorization_code", "code": code,
            "client_id": os.environ["FLASHOPS_OIDC_CLIENT_ID"],
            "redirect_uri": os.environ["FLASHOPS_OIDC_REDIRECT_URI"],
            "code_verifier": verifier,
        }).encode()
        tokens = self._json(base + "/token", data)
        token = str(tokens.get("access_token") or "")
        if not token:
            raise auth.AuthError("inneros_token_missing", 401)
        user = self._json(base + "/userinfo", token=token)
        username = str(user.get("preferred_username") or "")
        scopes = user.get("scopes") or []
        if isinstance(scopes, str):
            scopes = scopes.split()
        if (not username or user.get("sub") != "user_" + username or
                "ralfia:read" not in scopes):
            raise auth.AuthError("inneros_read_permission_required", 403)
        tenant_id = str(user.get("org_id") or user.get("tenant_id") or f"user_{username}").strip()[:64]
        return {
            "token": token,
            "expires": time.time() + min(3600, max(60, int(tokens.get("expires_in", 900)))),
            "user": {
                "name": str(user.get("name") or username)[:100],
                "username": username,
                "tenant_id": tenant_id,
                "provider": "InnerOS",
                "memory_allowed": "ralfia:memory:read" in scopes,
                "mcp_allowed": "ralfia:read" in scopes,
            },
        }

    def finish(self, code, state, headers, owner):
        profile = auth.finish_login(code, state, headers, exchange=self.exchange)
        with self.lock:
            self.sessions[owner] = profile
        return profile["user"]

    def profile(self, owner):
        with self.lock:
            now = time.time()
            self.sessions = {k: v for k, v in self.sessions.items() if v["expires"] > now}
            return self.sessions.get(owner)

    def status(self, owner):
        profile = self.profile(owner)
        return {"configured": self.configured(), "authenticated": bool(profile),
                "user": profile["user"] if profile else None}

    def logout(self, owner):
        with self.lock:
            self.sessions.pop(owner, None)


def bridge_request(path, *, data, token=None, mime="application/json", headers=None):
    """Fixed private loopback capability bridge; private code/keys stay separate."""
    if path not in ("/transcribe", "/speak", "/memory", "/extract"):
        raise ValueError("bridge_path")
    request_headers = {"Content-Type": mime}
    if token:
        request_headers["Authorization"] = "Bearer " + token
    request_headers.update(headers or {})
    port = 18795 if path == "/memory" else 18794
    req = urllib.request.Request(f"http://127.0.0.1:{port}" + path, data, request_headers)
    with urllib.request.urlopen(req, timeout=180) as response:
        raw = response.read(30 * 1024 * 1024)
    return raw
