import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.mirror_ralfi_to_vultr import merge_from_standby
from service.tenant_store import TenantStore


class MirrorTests(unittest.TestCase):
    def test_merges_cloud_messages_and_conversations_without_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td); primary = td / "primary.sqlite3"; standby = td / "standby.sqlite3"
            store = TenantStore(primary)
            conv = store.create_conversation("innerchispa", "admin", "Primary chat")
            store.append_message(conv["id"], "innerchispa", "admin", "user", "hola local")
            shutil.copy2(primary, standby)
            cloud = TenantStore(standby)
            cloud.append_message(conv["id"], "innerchispa", "admin", "user", "mensaje creado en nube")
            cloud.append_message(conv["id"], "innerchispa", "admin", "assistant", "respuesta nube")
            new_conv = cloud.create_conversation("innerchispa", "admin", "Chat nube")
            cloud.append_message(new_conv["id"], "innerchispa", "admin", "user", "nuevo hilo")
            result = merge_from_standby(primary, standby)
            self.assertEqual(result["messages"], 3)
            self.assertEqual(result["conversations"], 1)
            again = merge_from_standby(primary, standby)
            self.assertEqual(again["messages"], 0)
            self.assertEqual(again["conversations"], 0)
            msgs = store.get_messages(conv["id"], "innerchispa", "admin")
            self.assertEqual(len(msgs), 3)
            self.assertTrue(any("nube" in m["content"] for m in msgs))


if __name__ == "__main__":
    unittest.main()
