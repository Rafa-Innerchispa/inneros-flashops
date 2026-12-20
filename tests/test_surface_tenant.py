import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from service.surface import capabilities, is_judge
from service.tenant_store import TenantStore


class SurfaceTests(unittest.TestCase):
    def test_judge_default(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(is_judge())
            caps = capabilities()
            self.assertFalse(caps["mcp_inneros"])
            self.assertFalse(caps["oauth_memory"])


class TenantStoreTests(unittest.TestCase):
    def test_conversation_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = TenantStore(Path(tmp) / "t.db")
            store.ensure_user("user_rafagye", "rafagye", display_name="Rafael")
            conv = store.create_conversation("user_rafagye", "rafagye", "Test")
            store.append_message(conv["id"], "user_rafagye", "rafagye", "user", "hola")
            store.append_message(conv["id"], "user_rafagye", "rafagye", "assistant", "hola!")
            msgs = store.get_messages(conv["id"], "user_rafagye", "rafagye")
            self.assertEqual(len(msgs), 2)
            self.assertEqual(msgs[0]["content"], "hola")