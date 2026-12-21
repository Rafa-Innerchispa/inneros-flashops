import unittest
from unittest import mock
from scripts import continuity_mcp_broker as b


class BrokerTests(unittest.TestCase):
    def test_primary_healthy_returns_primary(self):
        with mock.patch.object(b, "_post", return_value={"result": {"source": "primary"}}), mock.patch.object(b, "_metric"):
            self.assertEqual(b.forward({"method": "tools/list"})["result"]["source"], "primary")

    def test_primary_down_supported_tool_uses_fallback(self):
        calls = []
        def fake(url, token, msg, timeout=20.0):
            calls.append((url, msg.get("method"), (msg.get("params") or {}).get("name")))
            if url == b.PRIMARY:
                raise OSError("down")
            if msg.get("method") == "tools/list":
                return {"result": {"tools": [{"name": "continuity_status"}]}}
            return {"result": {"source": "fallback"}}
        with mock.patch.object(b, "_post", side_effect=fake), mock.patch.object(b, "_metric"):
            out = b.forward({"method": "tools/call", "params": {"name": "continuity_status", "arguments": {}}})
        self.assertEqual(out["result"]["source"], "fallback")
        self.assertEqual(calls[-1][2], "continuity_status")

    def test_primary_down_unsupported_tool_is_rejected(self):
        def fake(url, token, msg, timeout=20.0):
            if url == b.PRIMARY:
                raise OSError("down")
            return {"result": {"tools": [{"name": "continuity_status"}]}}
        with mock.patch.object(b, "_post", side_effect=fake), mock.patch.object(b, "_metric"):
            with self.assertRaises(RuntimeError):
                b.forward({"method": "tools/call", "params": {"name": "shell_exec", "arguments": {}}})
