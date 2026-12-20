import http.client
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from service import live_app
from service.showcase import LimitedServer


def fake_infer(prompt, language):
    return {"text": "test reply", "tokens_out": 3, "latency_ms": 2,
            "tokens_per_second": 1500, "model": "test stub, not measured inference",
            "provider_calls_cloud": 0, "provider_spend_usd": 0}


class LiveManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.manager = live_app.LiveManager(Path(self.temp.name) / "quota.db", fake_infer)
        self.owner = self.manager.session()

    def tearDown(self):
        self.temp.cleanup()

    def wait(self, row):
        for _ in range(150):
            result = self.manager.get(row["id"], self.owner)
            if result["status"] in ("completed", "failed"):
                return result
            time.sleep(.01)
        self.fail("fake worker did not complete")

    def test_real_lifecycle_code_with_offline_stub(self):
        task = self.wait(self.manager.submit(self.owner, "test", "es", "test-ip"))
        self.assertEqual(task["status"], "completed")
        self.assertEqual([e["stage"] for e in task["events"]],
                         ["accepted", "inference", "validated", "completed"])
        self.assertNotIn("owner", task)
        self.assertNotIn("expires", task)
        self.assertEqual(task["result"]["provider_calls_cloud"], 0)

    def test_other_session_cannot_read_a_task(self):
        row = self.wait(self.manager.submit(self.owner, "test", "es", "a"))
        other = self.manager.session()
        with self.assertRaises(live_app.Denied) as exc:
            self.manager.get(row["id"], other)
        self.assertEqual(exc.exception.status, 404)

    def test_inference_failure_does_not_expose_exception(self):
        self.manager.infer = mock.Mock(side_effect=RuntimeError("private-url secret /home/operator"))
        row = self.wait(self.manager.submit(self.owner, "test", "en", "a"))
        self.assertEqual(row["status"], "failed")
        self.assertNotIn("private-url", json.dumps(row))
        self.assertEqual(row["error"], "local_model_unavailable")
        self.assertIsNone(row["result"])

    def test_single_concurrent_inference(self):
        release = threading.Event()
        self.manager.infer = lambda p, l: (release.wait(2), fake_infer(p, l))[1]
        first = self.manager.submit(self.owner, "first", "es", "a")
        try:
            with self.assertRaises(live_app.Denied) as exc:
                self.manager.submit(self.owner, "second", "es", "b")
            self.assertEqual(exc.exception.code, "local_model_busy")
        finally:
            release.set()
            self.wait(first)

    def test_three_requests_per_ip_per_minute(self):
        for _ in range(3):
            self.wait(self.manager.submit(self.owner, "test", "es", "a"))
        with self.assertRaises(live_app.Denied) as exc:
            self.manager.submit(self.owner, "test", "es", "a")
        self.assertEqual(exc.exception.code, "rate_limit")

    def test_persistent_hourly_quota_survives_new_manager(self):
        self.wait(self.manager.submit(self.owner, "test", "es", "a"))
        period = datetime.now(timezone.utc).strftime("hour:%Y-%m-%dT%H")
        with closing(sqlite3.connect(self.manager.quota_path)) as conn, conn:
            conn.execute("UPDATE quota SET calls=20 WHERE period=?", (period,))
        other = live_app.LiveManager(self.manager.quota_path, fake_infer)
        session = other.session()
        with self.assertRaises(live_app.Denied) as exc:
            other.submit(session, "test", "es", "different-ip")
        self.assertEqual(exc.exception.code, "local_demo_quota")

    def test_no_prompts_or_results_in_quota_db(self):
        self.wait(self.manager.submit(self.owner, "UNIQUE_PRIVATE_INPUT", "es", "a"))
        raw = self.manager.quota_path.read_bytes()
        self.assertNotIn(b"UNIQUE_PRIVATE_INPUT", raw)
        self.assertNotIn(b"test reply", raw)

    def test_input_bounds_and_expiry(self):
        for bad in ("", " " * 3, "x" * 1001, {}, 42):
            with self.assertRaises(live_app.Denied):
                self.manager.submit(self.owner, bad, "es", "a")
        row = self.wait(self.manager.submit(self.owner, "test", "es", "a"))
        self.manager.tasks[row["id"]]["expires"] = 0
        with self.assertRaises(live_app.Denied):
            self.manager.get(row["id"], self.owner)

    def test_local_lane_cannot_be_configured_as_paid_cloud_url(self):
        with mock.patch.dict(os.environ, {"FLASHOPS_LIVE_LOCAL_URL": "https://api.fireworks.ai/v1/chat/completions"}):
            with mock.patch.object(live_app.urllib.request, "urlopen") as call:
                with self.assertRaises(RuntimeError):
                    live_app.local_inference("test", "es")
                call.assert_not_called()


class LiveHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.server = LimitedServer(("127.0.0.1", 0), live_app.Handler)
        self.server.manager = live_app.LiveManager(Path(self.temp.name) / "quota.db", fake_infer)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(3)
        self.temp.cleanup()

    def req(self, path, method="GET", body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        conn.request(method, path, body=body, headers=headers or {})
        res = conn.getresponse()
        out = res.status, dict(res.headers), res.read()
        conn.close()
        return out

    def session(self):
        status, headers, body = self.req("/api/live/session")
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(body)["cloud_enabled"])
        self.assertIn("Secure", headers["Set-Cookie"])
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        return headers["Set-Cookie"].split(";", 1)[0]

    def test_api_requires_session_and_accepts_authorized_prompt(self):
        body = json.dumps({"prompt": "test", "language": "es"})
        headers = {"Content-Type": "application/json", "Origin": "https://flashops.pcdoctor.ai"}
        self.assertEqual(self.req("/api/live/tasks", "POST", body, headers)[0], 401)
        headers["Cookie"] = self.session()
        code, _, raw = self.req("/api/live/tasks", "POST", body, headers)
        self.assertEqual(code, 202)
        task = json.loads(raw)
        self.assertIn(task["status"], ("accepted", "inference", "completed"))
        self.assertNotIn("owner", task)

    def test_cross_origin_denied(self):
        code, _, _ = self.req("/api/live/tasks", "POST", None,
                              {"Content-Type": "application/json", "Origin": "https://other.test"})
        self.assertEqual(code, 403)

    def test_operational_and_secret_routes_are_not_exposed(self):
        for path in ("/api/chat/state", "/api/inject", "/api/voice/health",
                     "/api/auth/login", "/.env", "/../service/auth.py"):
            self.assertEqual(self.req(path)[0], 404)
        for method in ("DELETE", "PUT", "PATCH", "OPTIONS"):
            # Method denial is decided without accepting an upload body.
            self.assertEqual(self.req("/api/live/tasks", method)[0], 405)

    def test_unknown_fields_and_oversize_are_rejected(self):
        cookie = self.session()
        headers = {"Cookie": cookie, "Content-Type": "application/json"}
        code, _, _ = self.req("/api/live/tasks", "POST",
                              json.dumps({"prompt": "hi", "endpoint": "https://other.test"}), headers)
        self.assertEqual(code, 400)
        self.assertEqual(self.req("/api/live/tasks", "POST", None,
                                  {**headers, "Content-Length": "5000"})[0], 413)

    def test_live_static_csp_and_archive_remain_available(self):
        for path in ("/", "/live.js", "/live.css", "/evidence"):
            code, headers, _ = self.req(path)
            self.assertEqual(code, 200)
            self.assertIn("connect-src 'self'", headers["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()
