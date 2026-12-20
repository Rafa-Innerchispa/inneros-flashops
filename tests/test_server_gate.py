from __future__ import annotations

import http.client
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import service.server as srv


def _snapshot(cpu: float = 5.0, critical: int = 0, free_gb: float = 11.0) -> dict:
    alerts = []
    if critical:
        alerts.append({
            "ts": 1.0,
            "host": "demo-host",
            "source": "host",
            "severity": "critical",
            "signal": "cpu_utilization",
            "message": f"CPU {cpu}% busy",
            "tags": {},
        })
    else:
        alerts.append({
            "ts": 1.0,
            "host": "demo-host",
            "source": "host",
            "severity": "info",
            "signal": "heartbeat",
            "message": "all host signals within thresholds",
            "tags": {},
        })
    return {
        "host": "demo-host",
        "collected_at": 1.0,
        "metrics": {
            "load1": 0.2,
            "cores": 4,
            "cpu_pct": cpu,
            "mem_pct": 30.0,
            "disk": {"total_gb": 100.0, "used_gb": 89.0, "free_gb": free_gb, "pct": 89.0},
            "auth_failures_15m": 0,
            "containers": 1,
            "vllm": {"ok": True, "model": "demo-model"},
        },
        "alerts": alerts,
    }


class IncidentServerGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self._receipts = srv.RECEIPTS
        srv.RECEIPTS = Path(self.tmp.name)
        with srv.STATE_LOCK:
            srv.STATE.update({
                "snapshot": None,
                "baseline": None,
                "runs": [],
                "approved": None,
                "remediation": None,
            })
        self.server = srv.FlashOpsHTTPServer(("127.0.0.1", 0), srv.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        srv.RECEIPTS = self._receipts
        self.tmp.cleanup()

    def _request(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict, dict]:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data is not None else {},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read() or b"{}"), dict(resp.headers)
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}"), dict(exc.headers)

    def test_health_and_security_headers(self) -> None:
        code, payload, headers = self._request("GET", "/health")
        self.assertEqual(code, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))

    def test_chat_page_is_served(self) -> None:
        req = urllib.request.Request(self.base + "/chat")
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("InnerOS FlashOps", body)
            self.assertIn("/api/chat/message", body)

    def test_remediation_requires_approval(self) -> None:
        with mock.patch.object(srv.telemetry, "collect", return_value=_snapshot()):
            code, payload, _ = self._request("POST", "/api/remediate", {"by": "tester"})
        self.assertEqual(code, 409)
        self.assertIn("approval", payload["error"].lower())
        self.assertEqual(list(Path(self.tmp.name).glob("*.json")), [])

    def test_full_gate_approve_then_verified_remediation(self) -> None:
        initial = _snapshot(cpu=5.0, critical=0, free_gb=11.0)
        before = _snapshot(cpu=88.0, critical=1, free_gb=10.0)
        after = _snapshot(cpu=3.0, critical=0, free_gb=11.0)
        local_run = {
            "lane": "local_qwen",
            "ok": True,
            "latency_s": 0.12,
            "model": "demo-model",
            "tokens_out": 7,
            "tok_per_s": 58.3,
            "text": json.dumps({
                "title": "High CPU",
                "confidence": 0.9,
                "root_cause": "test",
                "proposed_action": "stop test fault",
                "evidence": ["cpu high"],
            }),
        }
        collect = mock.Mock(side_effect=[initial, before, after])
        with mock.patch.object(srv.telemetry, "collect", collect), \
             mock.patch.object(srv.lanes, "lane_local", return_value=dict(local_run)), \
             mock.patch.object(srv.fault, "status", return_value={"active": True}), \
             mock.patch.object(srv.fault, "stop", return_value={"killed": 1, "fill_removed": True}), \
             mock.patch.object(srv.fault, "disk_free_gb", side_effect=[10.0, 11.0]), \
             mock.patch.object(srv.time, "sleep", return_value=None):
            code, snap, _ = self._request("GET", "/api/snapshot")
            self.assertEqual(code, 200)
            self.assertEqual(snap["host"], "demo-host")

            code, corr, _ = self._request("POST", "/api/correlate", {"lane": "local"})
            self.assertEqual(code, 200)
            self.assertEqual(corr["runs"][0]["lane"], "local_qwen")

            code, approved, _ = self._request(
                "POST", "/api/approve", {"by": "tester", "lane": "local_qwen"}
            )
            self.assertEqual(code, 200)
            self.assertEqual(approved["decision"], "approved")
            calls_after_approval = collect.call_count

            # Once approved, the snapshot is frozen so a page reload cannot
            # invalidate the approval digest before remediation.
            code, frozen, _ = self._request("GET", "/api/snapshot")
            self.assertEqual(code, 200)
            self.assertEqual(collect.call_count, calls_after_approval)
            self.assertEqual(frozen["collected_at"], snap["collected_at"])

            code, receipt, _ = self._request("POST", "/api/remediate", {"by": "tester"})
            self.assertEqual(code, 200)
            self.assertTrue(receipt["verified"])
            self.assertEqual(receipt["approved_receipt_id"], approved["receipt_id"])
            self.assertEqual(receipt["before"]["cpu_pct"], 88.0)
            self.assertEqual(receipt["after"]["cpu_pct"], 3.0)
            files = list(Path(self.tmp.name).glob("*.json"))
            self.assertEqual(len(files), 2)

            code, second, _ = self._request("POST", "/api/remediate", {"by": "tester"})
            self.assertEqual(code, 409)
            self.assertIn("approval", second["error"].lower())

    def test_approve_rejects_failed_run(self) -> None:
        with srv.STATE_LOCK:
            srv.STATE["snapshot"] = _snapshot()
            srv.STATE["runs"] = [{"lane": "local_qwen", "ok": False, "error": "down"}]
        code, payload, _ = self._request("POST", "/api/approve", {"by": "tester"})
        self.assertEqual(code, 409)
        self.assertIn("failed", payload["error"])

    def test_correlate_rejects_unknown_lane(self) -> None:
        code, payload, _ = self._request("POST", "/api/correlate", {"lane": "unexpected"})
        self.assertEqual(code, 400)
        self.assertIn("lane", payload["error"])

    def test_oversized_body_is_rejected(self) -> None:
        port = self.server.server_address[1]
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.putrequest("POST", "/api/correlate")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(srv.MAX_BODY_BYTES + 1))
        conn.endheaders()
        # Invalid size must be rejected from headers alone, before upload.
        # Sending after rejection races the early close on Windows sockets.
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        self.assertEqual(resp.status, 413)
        self.assertIn(b"exceeds", body)


if __name__ == "__main__":
    unittest.main()
