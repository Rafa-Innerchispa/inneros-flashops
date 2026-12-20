"""OAuth2/PKCE consumers for InnerAuth and Google, with production role mapping.

Opaque access tokens stay in this process, never browser JSON or cookies.
InnerAuth userinfo is validated server-to-server; Google uses verified email
from the userinfo endpoint. No unsigned id_token is trusted.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.parse
import urllib.request
from urllib.parse import urlsplit

from service import auth

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


def _resolve(resolver, *, provider, email="", username="", subject="", display_name=""):
    if not resolver:
        return None
    return resolver.resolve_login_user(
        provider=provider,
        email=email,
        username=username,
        subject=subject,
        display_name=display_name,
    )


class InnerOSIdentity:
    def __init__(self, resolver=None):
        self.resolver = resolver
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
        with urllib.request.urlopen(req, timeout=15) as response:
            return json.loads(response.read(65536))

    def exchange(self, code, state, *, verifier):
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
        email = str(user.get("email") or user.get("google_email") or "")
        display_name = str(user.get("name") or username)[:100]
        resolved = _resolve(
            self.resolver, provider="InnerOS", email=email,
            username=username, subject=str(user.get("sub") or ""), display_name=display_name,
        )
        if resolved:
            resolved["memory_allowed"] = bool(resolved.get("memory_allowed") and "ralfia:memory:read" in scopes)
            resolved["mcp_allowed"] = bool(resolved.get("mcp_allowed") and "ralfia:read" in scopes)
            user_data = resolved
        else:
            tenant_id = str(user.get("org_id") or user.get("tenant_id") or f"user_{username}").strip()[:64]
            user_data = {
                "name": display_name,
                "username": username,
                "tenant_id": tenant_id,
                "provider": "InnerOS",
                # Fail closed: elevated access is granted only by the
                # TenantStore mapping configured by the operator.
                "role": "user",
                "is_admin": False,
                "memory_allowed": "ralfia:memory:read" in scopes,
                "mcp_allowed": "ralfia:read" in scopes,
            }
        return {
            "token": token,
            "expires": time.time() + min(3600, max(60, int(tokens.get("expires_in", 900)))),
            "user": user_data,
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


class GoogleIdentity:
    def __init__(self, resolver=None):
        self.resolver = resolver

    @staticmethod
    def configured():
        return bool(
            os.getenv("FLASHOPS_GOOGLE_CLIENT_ID", "").strip()
            and os.getenv("FLASHOPS_GOOGLE_CLIENT_SECRET", "").strip()
            and os.getenv("FLASHOPS_GOOGLE_REDIRECT_URI", "").strip()
            and len(os.getenv("FLASHOPS_SESSION_SECRET", "")) >= 32
        )

    def begin(self):
        if not self.configured():
            raise auth.AuthError("google_identity_not_configured", 503)
        return auth.begin_login(
            auth_url=GOOGLE_AUTH_URL,
            scopes="openid email profile",
            client_id=os.environ["FLASHOPS_GOOGLE_CLIENT_ID"],
            redirect_uri=os.environ["FLASHOPS_GOOGLE_REDIRECT_URI"],
        )

    @staticmethod
    def _json(url, *, data=None, token=None):
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(url, data=data, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as response:
            return json.loads(response.read(131072))

    def exchange(self, code, state, *, verifier):
        form = urllib.parse.urlencode({
            "grant_type": "authorization_code",
            "code": code,
            "client_id": os.environ["FLASHOPS_GOOGLE_CLIENT_ID"],
            "client_secret": os.environ["FLASHOPS_GOOGLE_CLIENT_SECRET"],
            "redirect_uri": os.environ["FLASHOPS_GOOGLE_REDIRECT_URI"],
            "code_verifier": verifier,
        }).encode()
        try:
            tokens = self._json(GOOGLE_TOKEN_URL, data=form)
        except Exception as exc:
            raise auth.AuthError("google_token_exchange_failed", 401) from exc
        token = str(tokens.get("access_token") or "")
        if not token:
            raise auth.AuthError("google_token_missing", 401)
        try:
            info = self._json(GOOGLE_USERINFO_URL, token=token)
        except Exception as exc:
            raise auth.AuthError("google_userinfo_failed", 401) from exc
        email = str(info.get("email") or "").strip().lower()
        verified = info.get("email_verified", False)
        if not email or verified not in (True, "true", "True", 1):
            raise auth.AuthError("google_email_unverified", 403)
        display_name = str(info.get("name") or email.split("@")[0]).strip()[:120]
        resolved = _resolve(
            self.resolver, provider="Google", email=email, username=email,
            subject=str(info.get("sub") or ""), display_name=display_name,
        )
        if not resolved:
            resolved = {
                "name": display_name, "email": email, "username": email,
                "provider": "Google", "role": "guest", "tenant_id": "guest_google",
                "is_admin": False, "memory_allowed": False, "mcp_allowed": False,
            }
        return {
            "token": token,
            "expires": time.time() + min(3600, max(60, int(tokens.get("expires_in", 3600)))),
            "user": resolved,
        }


class ProductionIdentity:
    """Unified session store for InnerAuth and Google production logins."""

    def __init__(self, resolver=None):
        self.resolver = resolver
        self.inneros = InnerOSIdentity(resolver)
        self.google = GoogleIdentity(resolver)
        self.lock = threading.Lock()
        self.sessions = {}

    def configured(self):
        return self.inneros.configured() or self.google.configured()

    def begin(self):
        return self.inneros.begin()

    def begin_google(self):
        return self.google.begin()

    def _finish(self, provider, code, state, headers, owner):
        exchange = self.inneros.exchange if provider == "inneros" else self.google.exchange
        profile = auth.finish_login(code, state, headers, exchange=exchange)
        profile["auth_provider"] = "Google" if provider == "google" else "InnerOS"
        with self.lock:
            self.sessions[owner] = profile
        return profile["user"]

    def finish(self, code, state, headers, owner):
        return self._finish("inneros", code, state, headers, owner)

    def finish_google(self, code, state, headers, owner):
        return self._finish("google", code, state, headers, owner)

    def profile(self, owner):
        with self.lock:
            now = time.time()
            self.sessions = {k: v for k, v in self.sessions.items() if v["expires"] > now}
            return self.sessions.get(owner)

    def status(self, owner):
        profile = self.profile(owner)
        return {
            "configured": self.configured(),
            "authenticated": bool(profile),
            "user": profile["user"] if profile else None,
            "providers": {
                "inneros": self.inneros.configured(),
                "google": self.google.configured(),
            },
        }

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
