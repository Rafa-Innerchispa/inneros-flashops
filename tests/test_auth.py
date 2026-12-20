from __future__ import annotations

import http.client
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

import service.server as srv
from service import auth


SECRET = "test-session-secret-that-is-longer-than-thirty-two-bytes"


class AuthUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self._env = mock.patch.dict(
            os.environ,
            {
                "FLASHOPS_AUTH_MODE": "required",
                "FLASHOPS_SESSION_SECRET": SECRET,
                "FLASHOPS_OIDC_CLIENT_ID": "client-id.apps.googleusercontent.com",
                "FLASHOPS_OIDC_CLIENT_SECRET": "client-secret-for-tests",
                "FLASHOPS_OIDC_REDIRECT_URI": "https://example.test/api/auth/callback",
                "FLASHOPS_ALLOWED_EMAILS": "owner@example.test",
                "FLASHOPS_COOKIE_SECURE": "0",
            },
            clear=False,
        )
        self._env.start()

    def tearDown(self) -> None:
        self._env.stop()

    def test_required_config_and_signed_session_round_trip(self) -> None:
        self.assertTrue(auth.required())
        self.assertTrue(auth.configured())
        token = auth.make_session("Owner@Example.test", "Owner", "https://img.test/a.png")
        user = auth.verify_session(token)
        self.assertEqual(user["email"], "owner@example.test")
        self.assertEqual(user["name"], "Owner")
        self.assertEqual(auth.current_user({"Cookie": f"x=1; {auth.SESSION_COOKIE}={token}"})["email"], "owner@example.test")
        self.assertIsNone(auth.verify_session(token[:-1] + ("0" if token[-1] != "0" else "1")))

    def test_expired_and_wrong_kind_tokens_are_rejected(self) -> None:
        now = int(time.time())
        with mock.patch.object(auth.time, "time", return_value=now - 1_000_000):
            expired = auth.make_session("owner@example.test")
        self.assertIsNone(auth.verify_session(expired))
        state = auth.new_state()
        self.assertTrue(auth.verify_state(state))
        self.assertIsNone(auth.verify_session(state))

    def test_authorize_url_contains_state_and_no_client_secret(self) -> None:
        url = auth.authorize_url()
        parsed = urllib.parse.urlparse(url)
        query = urllib.parse.parse_qs(parsed.query)
        self.assertEqual(parsed.netloc, "accounts.google.com")
        self.assertEqual(query["response_type"], ["code"])
        self.assertEqual(query["client_id"], ["client-id.apps.googleusercontent.com"])
        self.assertTrue(auth.verify_state(query["state"][0]))
        self.assertNotIn("client-secret-for-tests", url)

    def test_missing_config_is_reported_by_name_only(self) -> None:
        with mock.patch.dict(os.environ, {"FLASHOPS_SESSION_SECRET": "", "FLASHOPS_ALLOWED_EMAILS": ""}):
            missing = auth.missing_config()
        self.assertTrue(any(name.startswith("FLASHOPS_SESSION_SECRET") for name in missing))
        self.assertIn("FLASHOPS_ALLOWED_EMAILS", missing)
        self.assertNotIn(SECRET, " ".join(missing))

    def test_origin_allowlist(self) -> None:
        headers = {"Host": "chat.example.test", "X-Forwarded-Proto": "https"}
        self.assertTrue(auth.origin_allowed({**headers, "Origin": "https://chat.example.test"}))
        self.assertFalse(auth.origin_allowed({**headers, "Origin": "https://evil.example"}))
        self.assertTrue(auth.origin_allowed(headers))


class AuthServerGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._receipts = srv.RECEIPTS
        srv.RECEIPTS = Path(self.tmp.name)
        self._env = mock.patch.dict(
            os.environ,
            {
                "FLASHOPS_AUTH_MODE": "required",
                "FLASHOPS_SESSION_SECRET": SECRET,
                "FLASHOPS_OIDC_CLIENT_ID": "client-id.apps.googleusercontent.com",
                "FLASHOPS_OIDC_CLIENT_SECRET": "client-secret-for-tests",
                "FLASHOPS_OIDC_REDIRECT_URI": "https://example.test/api/auth/callback",
                "FLASHOPS_ALLOWED_EMAILS": "owner@example.test",
                "FLASHOPS_COOKIE_SECURE": "0",
                "FLASHOPS_DATA": str(Path(self.tmp.name) / "var"),
            },
            clear=False,
        )
        self._env.start()
        self.server = srv.FlashOpsHTTPServer(("127.0.0.1", 0), srv.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        srv.RECEIPTS = self._receipts
        self._env.stop()
        self.tmp.cleanup()

    def _request(self, method: str, path: str, headers: dict[str, str] | None = None) -> tuple[int, dict]:
        req = urllib.request.Request(self.base + path, method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}")

    def test_protected_api_requires_session_cookie(self) -> None:
        code, payload = self._request("GET", "/api/chat/state")
        self.assertEqual(code, 401)
        self.assertEqual(payload["error"], "authentication_required")
        self.assertTrue(payload["auth"]["required"])
        self.assertFalse(payload["auth"]["authenticated"])

        code, status = self._request("GET", "/api/auth/status")
        self.assertEqual(code, 200)
        self.assertFalse(status["authenticated"])

    def test_valid_session_cookie_is_accepted_and_cross_origin_post_blocked(self) -> None:
        token = auth.make_session("owner@example.test", "Owner")
        code, payload = self._request(
            "GET",
            "/api/chat/state",
            {"Cookie": f"{auth.SESSION_COOKIE}={token}"},
        )
        self.assertEqual(code, 200)
        self.assertIn("lanes", payload)

        code, payload = self._request(
            "POST",
            "/api/chat/message",
            {
                "Cookie": f"{auth.SESSION_COOKIE}={token}",
                "Origin": "https://evil.example",
                "Content-Type": "application/json",
            },
        )
        self.assertEqual(code, 403)
        self.assertEqual(payload["error"], "cross_origin_request_blocked")

    def test_login_endpoint_redirects_to_configured_oidc(self) -> None:
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        conn.request("GET", "/api/auth/login")
        resp = conn.getresponse()
        location = resp.getheader("Location", "")
        resp.read()
        conn.close()
        self.assertEqual(resp.status, 302)
        self.assertTrue(location.startswith("https://accounts.google.com/o/oauth2/v2/auth?"))


if __name__ == "__main__":
    unittest.main()
