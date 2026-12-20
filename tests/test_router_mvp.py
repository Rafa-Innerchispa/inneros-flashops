from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from flashops import budget, metrics, queue, recovery, router


class FlashOpsRouterMvpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.qdb = self.data / "q.db"
        self.bdb = self.data / "b.db"
        self._env = {
            "FLASHOPS_NEXUS_AUTHORIZED": "",
            "INNEROS_PAID_API_GLOBAL_KILL_SWITCH": "",
        }
        self._saved = {k: os.environ.get(k) for k in self._env}
        for k, v in self._env.items():
            if v:
                os.environ[k] = v
            else:
                os.environ.pop(k, None)

    def tearDown(self) -> None:
        self.tmp.cleanup()
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_queue_enqueue_and_complete(self) -> None:
        row = queue.enqueue("hello", path=self.qdb)
        self.assertEqual(row["status"], "pending")
        claimed = queue.claim_next("w1", path=self.qdb)
        assert claimed
        self.assertEqual(claimed["status"], "leased")
        queue.complete(claimed["task_id"], {"ok": True}, path=self.qdb)
        counts = queue.counts_by_status(path=self.qdb)
        self.assertEqual(counts["done"], 1)

    def test_recovery_requeues_stale_lease(self) -> None:
        row = queue.enqueue("x", path=self.qdb)
        with queue._LOCK:
            conn = queue._conn(self.qdb)
            conn.execute(
                "UPDATE tasks SET status=?, lease_until=? WHERE task_id=?",
                ("leased", "2000-01-01T00:00:00+00:00", row["task_id"]),
            )
            conn.commit()
            conn.close()
        out = recovery.recover_stale_leases(path=self.qdb)
        self.assertEqual(out["count"], 1)
        self.assertEqual(queue.counts_by_status(path=self.qdb)["pending"], 1)

    def test_router_local_ok_skips_nexus(self) -> None:
        def fake_local(p: str) -> dict:
            return {"lane": "local_qwen", "ok": True, "text": "hi", "latency_s": 0.1}

        def fake_nexus(p: str) -> dict:
            raise AssertionError("nexus should not run")

        res = router.route_prompt(
            "p",
            allow_nexus_fallback=True,
            lane_local=fake_local,
            lane_nexus=fake_nexus,
        )
        self.assertFalse(res["fallback_used"])
        self.assertEqual(res["text"], "hi")

    def test_router_fallback_blocked_without_authorization(self) -> None:
        def fake_local(_p: str) -> dict:
            return {"lane": "local_qwen", "ok": False, "error": "down"}

        def fake_nexus(_p: str) -> dict:
            return {"lane": "nexus_auto", "ok": True, "text": "cloud"}

        res = router.route_prompt(
            "p",
            allow_nexus_fallback=True,
            lane_local=fake_local,
            lane_nexus=fake_nexus,
        )
        self.assertIn("FLASHOPS_NEXUS_AUTHORIZED", res.get("error", ""))

    def test_budget_reserve_requires_authorization(self) -> None:
        with self.assertRaises(budget.BudgetDenied):
            budget.reserve_usd(0.05, path=self.bdb)

    def test_metrics_snapshot_reads_queue(self) -> None:
        queue.enqueue("m", path=self.qdb)
        snap = metrics.snapshot(path_queue=self.qdb, path_budget=self.bdb)
        self.assertEqual(snap["queue"]["counts"]["pending"], 1)


if __name__ == "__main__":
    unittest.main()