import http.client
import json
import threading
import unittest
from service.showcase import Handler, LimitedServer


class PublicBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.server = LimitedServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(3)

    def req(self, path, method="GET"):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        c.request(method, path)
        r = c.getresponse()
        out = (r.status, dict(r.headers), r.read())
        c.close()
        return out

    def test_public_page_is_honest_replay(self):
        code, headers, data = self.req("/")
        self.assertEqual(code, 200)
        self.assertIn(b"Interactive replay", data)
        self.assertIn(b"not claimed as production-validated", data)
        self.assertIn("connect-src 'none'", headers["Content-Security-Policy"])
        self.assertIn("microphone=()", headers["Permissions-Policy"])

    def test_allowlisted_assets_and_head(self):
        for path in ("/showcase.css", "/showcase.js"):
            code, _, data = self.req(path)
            self.assertEqual(code, 200)
            self.assertTrue(data)
        code, headers, data = self.req("/", "HEAD")
        self.assertEqual(code, 200)
        self.assertEqual(data, b"")
        self.assertGreater(int(headers["Content-Length"]), 0)

    def test_private_endpoints_and_paths_never_exposed(self):
        for path in ("/api/chat/state", "/api/voice/health", "/api/auth/login",
                     "/api/inject", "/api/ops/run-once", "/.env", "/../service/auth.py",
                     "/%2e%2e/service/server.py", "/chat", "/receipts", "/openapi.json"):
            self.assertEqual(self.req(path)[0], 404, path)

    def test_all_writes_denied(self):
        for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
            self.assertEqual(self.req("/api/chat/message", method)[0], 405)

    def test_health_explicitly_disables_inference(self):
        code, _, body = self.req("/health")
        self.assertEqual(code, 200)
        self.assertFalse(json.loads(body)["inference_enabled"])


if __name__ == "__main__":
    unittest.main()
