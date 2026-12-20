from __future__ import annotations

import http.client
import base64
import hashlib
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

    def test_unknown_auth_mode_fails_closed(self) -> None:
        with mock.patch.dict(os.environ, {"FLASHOPS_AUTH_MODE": "requried"}):
            self.assertTrue(auth.required())

    def test_login_uses_browser_cookie_and_pkce_s256(self) -> None:
        url, cookie = auth.begin_login()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        value = cookie.split(";", 1)[0].split("=", 1)[1]
        flow = auth._unsign(value, kind="browser_flow")
        expected = base64.urlsafe_b64encode(
            hashlib.sha256(flow["verifier"].encode("ascii")).digest()
        ).decode().rstrip("=")
        self.assertEqual(q["code_challenge"], [expected])
        self.assertEqual(q["code_challenge_method"], ["S256"])
        self.assertEqual(q["state"], [flow["state"]])
        self.assertIn("HttpOnly", cookie)
        self.assertNotIn(flow["verifier"], url)

    def test_callback_without_browser_cookie_never_contacts_provider(self) -> None:
        with mock.patch.object(auth, "exchange_code") as exchange:
            with self.assertRaisesRegex(auth.AuthError, "browser_binding"):
                auth.finish_login("fake-code", auth.new_state(), {})
        exchange.assert_not_called()

    def test_callback_rejects_another_browser_state(self) -> None:
        _, cookie = auth.begin_login()
        with mock.patch.object(auth, "exchange_code") as exchange:
            with self.assertRaisesRegex(auth.AuthError, "browser_binding"):
                auth.finish_login("fake-code", auth.new_state(), {"Cookie": cookie.split(";", 1)[0]})
        exchange.assert_not_called()

    def test_callback_consumes_state_before_provider_exchange(self) -> None:
        url, cookie = auth.begin_login()
        state = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["state"][0]
        headers = {"Cookie": cookie.split(";", 1)[0]}
        with mock.patch.object(auth, "exchange_code", return_value={"email": "owner@example.test"}) as exchange:
            self.assertEqual(auth.finish_login("test-code", state, headers)["email"], "owner@example.test")
            self.assertTrue(exchange.call_args.kwargs["verifier"])
            with self.assertRaisesRegex(auth.AuthError, "already_used"):
                auth.finish_login("test-code", state, headers)
            self.assertEqual(exchange.call_count, 1)

    def test_provider_exchange_includes_pkce_verifier(self) -> None:
        with mock.patch.object(auth, "_http_json", side_effect=[
            {"access_token": "test-access"},
            {"email": "owner@example.test", "email_verified": True, "name": "Owner"},
        ]) as http:
            user = auth.exchange_code("test-code", auth.new_state(), verifier="test-verifier")
        self.assertEqual(user["email"], "owner@example.test")
        form = urllib.parse.parse_qs(http.call_args_list[0].kwargs["data"].decode())
        self.assertEqual(form["code_verifier"], ["test-verifier"])

    def test_removing_email_allowlist_revokes_existing_cookie_access(self) -> None:
        token = auth.make_session("owner@example.test")
        with mock.patch.dict(os.environ, {"FLASHOPS_ALLOWED_EMAILS": "other@example.test"}):
            self.assertIsNone(auth.current_user({"Cookie": f"{auth.SESSION_COOKIE}={token}"}))

    def test_canonical_origin_ignores_spoofed_forwarded_host(self) -> None:
        with mock.patch.dict(os.environ, {"FLASHOPS_PUBLIC_ORIGIN": "https://good.example.test"}):
            self.assertFalse(auth.origin_allowed({"Origin": "https://evil.test",
                                                 "Host": "good.example.test",
                                                 "X-Forwarded-Host": "evil.test"}))
        self.assertFalse(auth.origin_allowed({"Sec-Fetch-Site": "cross-site"}))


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
