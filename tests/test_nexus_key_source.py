from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from service import lanes


class NexusKeySourceTests(unittest.TestCase):
    def test_key_file_is_supported_without_requiring_env_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            key_file = Path(tmp) / "fireworks.key"
            key_file.write_text("file-secret-value\n", encoding="utf-8")
            with mock.patch.dict(
                os.environ,
                {"FIREWORKS_API_KEY": "", "FIREWORKS_API_KEY_FILE": str(key_file)},
                clear=False,
            ):
                self.assertEqual(lanes.fireworks_api_key(), "file-secret-value")
                self.assertTrue(lanes.nexus_key_present())

    def test_missing_or_unreadable_key_file_fails_closed(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"FIREWORKS_API_KEY": "", "FIREWORKS_API_KEY_FILE": "/no/such/flashops-key"},
            clear=False,
        ):
            self.assertEqual(lanes.fireworks_api_key(), "")
            self.assertFalse(lanes.nexus_key_present())
            result = lanes.lane_nexus("hello")
            self.assertFalse(result["ok"])
            self.assertIn("not set", result["error"])


if __name__ == "__main__":
    unittest.main()
