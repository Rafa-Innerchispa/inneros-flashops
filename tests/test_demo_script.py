from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OfflineDemoTests(unittest.TestCase):
    def test_offline_lifecycle_demo_is_reproducible(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "demo_task_lifecycle.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
        self.assertIn("OFFLINE LIFECYCLE DEMO OK", proc.stdout)
        self.assertIn('"simulated_inference": true', proc.stdout)
        self.assertIn("FLASHOPS_NEXUS_AUTHORIZED", proc.stdout)


if __name__ == "__main__":
    unittest.main()
