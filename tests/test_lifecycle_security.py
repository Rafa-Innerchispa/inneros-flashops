from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flashops import budget, chat, metrics, queue, recovery, router
from service import chat_api, fault, ops_api


class LifecycleAndSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.qdb = self.data / "queue.db"
        self.bdb = self.data / "budget.db"
        self._env = mock.patch.dict(os.environ, {}, clear=False)
        self._env.start()
        for key in (
            "FLASHOPS_NEXUS_AUTHORIZED",
            "INNEROS_PAID_API_GLOBAL_KILL_SWITCH",
            "FLASHOPS_DATA",
            "FLASHOPS_BUDGET_DB",
            "FLASHOPS_QUEUE_DB",
            "FLASHOPS_NEXUS_RESERVE_USD",
            "FLASHOPS_LOCAL_REFERENCE_USD_PER_TURN",
        ):
            os.environ.pop(key, None)

    def tearDown(self) -> None:
        self._env.stop()
        self.tmp.cleanup()

    # --- queue lifecycle -------------------------------------------------
    def test_queue_claim_is_exclusive(self) -> None:
        queue.enqueue("one", task_id="one", path=self.qdb)
        first = queue.claim_next("worker-a", path=self.qdb)
        second = queue.claim_next("worker-b", path=self.qdb)
        self.assertIsNotNone(first)
        self.assertIsNone(second)
        self.assertEqual(first["lease_owner"], "worker-a")

    def test_queue_rejects_empty_prompt_and_bad_task_id(self) -> None:
        with self.assertRaises(ValueError):
            queue.enqueue("   ", path=self.qdb)
        with self.assertRaises(ValueError):
            queue.enqueue("ok", task_id="../escape", path=self.qdb)

    def test_complete_requires_a_lease(self) -> None:
        queue.enqueue("one", task_id="one", path=self.qdb)
        self.assertFalse(queue.complete("one", {"ok": True}, path=self.qdb))
        self.assertEqual(queue.counts_by_status(path=self.qdb)["pending"], 1)

    def test_recovery_is_idempotent(self) -> None:
        queue.enqueue("x", task_id="x", path=self.qdb)
        queue.claim_next("dead", path=self.qdb)
        with queue._LOCK:
            conn = queue._conn(self.qdb)
            conn.execute(
                "UPDATE tasks SET lease_until=? WHERE task_id=?",
                ("2000-01-01T00:00:00+00:00", "x"),
            )
            conn.commit()
            conn.close()
        first = recovery.recover_stale_leases(path=self.qdb)
        second = recovery.recover_stale_leases(path=self.qdb)
        self.assertEqual(first["count"], 1)
        self.assertEqual(second["count"], 0)
        self.assertEqual(queue.counts_by_status(path=self.qdb)["pending"], 1)

    # --- budget guard ----------------------------------------------------
    def test_budget_enforces_daily_call_limit(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "FLASHOPS_NEXUS_AUTHORIZED": "1",
                "INNEROS_PAID_DAILY_USD_FIREWORKS": "1",
                "INNEROS_PAID_MONTHLY_USD_FIREWORKS": "2",
                "INNEROS_PAID_DAILY_CALLS_FIREWORKS": "2",
                "FLASHOPS_BUDGET_DB": str(self.bdb),
            },
        ):
            budget.reserve_usd(0.01, task_id="a")
            budget.reserve_usd(0.01, task_id="b")
            with self.assertRaises(budget.BudgetDenied):
                budget.reserve_usd(0.01, task_id="c")

    def test_budget_kill_switch_denies(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "FLASHOPS_NEXUS_AUTHORIZED": "1",
                "INNEROS_PAID_API_GLOBAL_KILL_SWITCH": "1",
                "FLASHOPS_BUDGET_DB": str(self.bdb),
            },
        ):
            with self.assertRaises(budget.BudgetDenied):
                budget.reserve_usd(0.01)

    def test_budget_confirm_reconciles_reservation(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "FLASHOPS_NEXUS_AUTHORIZED": "1",
                "INNEROS_PAID_DAILY_USD_FIREWORKS": "1",
                "INNEROS_PAID_MONTHLY_USD_FIREWORKS": "2",
                "INNEROS_PAID_DAILY_CALLS_FIREWORKS": "10",
                "FLASHOPS_BUDGET_DB": str(self.bdb),
            },
        ):
            budget.reserve_usd(0.05, task_id="a")
            budget.confirm_actual_usd(0.05, 0.02, task_id="a")
            status = budget.budget_status()
            self.assertAlmostEqual(status["spent_day_usd"], 0.02, places=6)
            self.assertAlmostEqual(status["remaining_day_usd"], 0.98, places=6)

    # --- router ----------------------------------------------------------
    def test_router_fallback_authorized_uses_budget(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "FLASHOPS_TEST": "1",
                "FLASHOPS_NEXUS_AUTHORIZED": "1",
                "INNEROS_PAID_DAILY_USD_FIREWORKS": "1",
                "INNEROS_PAID_MONTHLY_USD_FIREWORKS": "2",
                "INNEROS_PAID_DAILY_CALLS_FIREWORKS": "10",
                "FLASHOPS_BUDGET_DB": str(self.bdb),
            },
        ):
            def local(_p: str) -> dict:
                return {"lane": "local_qwen", "ok": False, "error": "down"}

            def nexus(_p: str) -> dict:
                return {"lane": "nexus_auto", "ok": True, "text": "cloud", "cost_usd": 0.02}

            result = router.route_prompt(
                "p",
                task_id="task-1",
                allow_nexus_fallback=True,
                lane_local=local,
                lane_nexus=nexus,
            )
            self.assertTrue(result["ok"])
            self.assertTrue(result["fallback_used"])
            self.assertEqual(result["selected_lane"], "nexus_auto")
            self.assertAlmostEqual(budget.budget_status()["spent_day_usd"], 0.02, places=6)

    def test_router_empty_local_output_is_failure(self) -> None:
        def local(_p: str) -> dict:
            return {"lane": "local_qwen", "ok": True, "text": "   "}

        result = router.route_prompt("p", lane_local=local)
        self.assertFalse(result["ok"])
        self.assertFalse(result["validated"])
        self.assertIn("empty", result["error"])

    def test_router_preferred_nexus_calls_nexus_only(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "FLASHOPS_NEXUS_AUTHORIZED": "1",
                "INNEROS_PAID_DAILY_USD_FIREWORKS": "1",
                "INNEROS_PAID_MONTHLY_USD_FIREWORKS": "2",
                "INNEROS_PAID_DAILY_CALLS_FIREWORKS": "10",
                "FLASHOPS_BUDGET_DB": str(self.bdb),
            },
        ):
            def local(_p: str) -> dict:
                raise AssertionError("local should not run when preferred_lane=nexus")

            def nexus(_p: str) -> dict:
                return {"lane": "nexus_auto", "ok": True, "text": "cloud", "cost_usd": 0.01}

            result = router.route_prompt(
                "p",
                task_id="nexus-1",
                allow_nexus_fallback=True,
                preferred_lane="nexus",
                lane_local=local,
                lane_nexus=nexus,
            )
            self.assertTrue(result["ok"])
            self.assertEqual(result["selected_lane"], "nexus_auto")
            self.assertIsNone(result["local"])
            self.assertFalse(result["fallback_used"])
            self.assertAlmostEqual(budget.budget_status()["spent_day_usd"], 0.01, places=6)

    def test_router_preferred_nexus_denied_never_calls_local(self) -> None:
        def local(_p: str) -> dict:
            raise AssertionError("local should not run when preferred_lane=nexus")

        def nexus(_p: str) -> dict:
            raise AssertionError("nexus should not run without owner authorization")

        result = router.route_prompt(
            "p",
            allow_nexus_fallback=True,
            preferred_lane="nexus",
            lane_local=local,
            lane_nexus=nexus,
        )
        self.assertFalse(result["ok"])
        self.assertIn("FLASHOPS_NEXUS_AUTHORIZED", result["error"])
        self.assertIsNone(result["local"])
        self.assertIsNone(result["nexus"])

    def test_failed_inference_marks_task_failed_not_done(self) -> None:
        with mock.patch.dict(os.environ, {"FLASHOPS_DATA": str(self.data)}):
            responses: list[tuple[int, dict]] = []
            ops_api.handle_ops_post(
                "/api/ops/enqueue",
                {"prompt": "will fail", "task_id": "t1"},
                lambda code, payload: responses.append((code, payload)),
            )
            with mock.patch.object(
                ops_api.router,
                "route_prompt",
                return_value={"ok": False, "error": "local down"},
            ):
                handled = ops_api.handle_ops_post(
                    "/api/ops/run-once",
                    {},
                    lambda code, payload: responses.append((code, payload)),
                    worker_id="test-worker",
                )
            self.assertTrue(handled)
            self.assertFalse(responses[-1][1]["ok"])
            task = queue.get_task("t1")
            self.assertIsNotNone(task)
            self.assertEqual(task["status"], "failed")
            self.assertIn("local down", task["error"])

    def test_ops_api_rejects_duplicate_task_id(self) -> None:
        with mock.patch.dict(os.environ, {"FLASHOPS_DATA": str(self.data)}):
            responses: list[tuple[int, dict]] = []
            send = lambda code, payload: responses.append((code, payload))
            ops_api.handle_ops_post("/api/ops/enqueue", {"prompt": "one", "task_id": "dup"}, send)
            ops_api.handle_ops_post("/api/ops/enqueue", {"prompt": "two", "task_id": "dup"}, send)
            self.assertEqual(responses[0][0], 200)
            self.assertEqual(responses[1][0], 409)

    # --- chat console ----------------------------------------------------
    def test_chat_local_message_persists_and_reports_local_savings(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "FLASHOPS_DATA": str(self.data),
                "FLASHOPS_LOCAL_REFERENCE_USD_PER_TURN": "0.01",
            },
        ):
            fake = {
                "task_id": "chat-1",
                "selected_lane": "local_qwen",
                "ok": True,
                "validated": True,
                "fallback_used": False,
                "text": "hola local",
                "local": {
                    "lane": "local_qwen",
                    "ok": True,
                    "model": "demo-local",
                    "latency_s": 0.1,
                    "tokens_out": 10,
                    "tok_per_s": 100.0,
                    "text": "hola local",
                },
                "nexus": None,
            }
            responses: list[tuple[int, dict]] = []
            with mock.patch.object(chat_api.router, "route_prompt", return_value=fake):
                handled = chat_api.handle_chat_post(
                    "/api/chat/message",
                    {"message": "hola", "mode": "local", "task_id": "chat-1"},
                    lambda code, payload: responses.append((code, payload)),
                )
            self.assertTrue(handled)
            code, payload = responses[-1]
            self.assertEqual(code, 200)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["assistant"]["lane"], "local_qwen")
            self.assertAlmostEqual(payload["assistant"]["avoided_usd"], 0.01, places=6)
            messages = chat.list_messages()
            self.assertEqual([m["role"] for m in messages], ["user", "assistant"])
            summary = chat.savings_summary()
            self.assertEqual(summary["local_turns"], 1)
            self.assertEqual(summary["local_tokens_out"], 10)
            self.assertEqual(summary["local_provider_spend_usd"], 0.0)
            self.assertAlmostEqual(summary["local_avoided_estimate_usd"], 0.01, places=6)
            self.assertEqual(queue.get_task("chat-1")["status"], "done")
            self.assertEqual(budget.budget_status()["calls_today"], 0)

    def test_chat_nexus_blocked_is_failed_not_saved_as_done(self) -> None:
        with mock.patch.dict(os.environ, {"FLASHOPS_DATA": str(self.data)}):
            fake = {
                "task_id": "chat-2",
                "selected_lane": "nexus_auto",
                "ok": False,
                "validated": False,
                "fallback_used": False,
                "text": "",
                "local": None,
                "nexus": None,
                "error": "FLASHOPS_NEXUS_AUTHORIZED is not set",
                "nexus_skipped": "budget_or_authorization",
            }
            responses: list[tuple[int, dict]] = []
            with mock.patch.object(chat_api.router, "route_prompt", return_value=fake):
                chat_api.handle_chat_post(
                    "/api/chat/message",
                    {"message": "cloud?", "mode": "nexus", "task_id": "chat-2"},
                    lambda code, payload: responses.append((code, payload)),
                )
            self.assertEqual(responses[-1][0], 200)
            self.assertFalse(responses[-1][1]["ok"])
            self.assertFalse(responses[-1][1]["assistant"]["ok"])
            self.assertIn("FLASHOPS_NEXUS_AUTHORIZED", responses[-1][1]["error"])
            self.assertEqual(queue.get_task("chat-2")["status"], "failed")
            self.assertEqual(chat.savings_summary()["nexus_turns"], 0)
            self.assertEqual(budget.budget_status()["calls_today"], 0)

    def test_chat_claims_its_own_task_not_an_earlier_pending_task(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"FLASHOPS_DATA": str(self.data), "FLASHOPS_QUEUE_DB": str(self.qdb)},
        ):
            queue.enqueue("earlier unrelated task", task_id="earlier", path=self.qdb)
            fake = {
                "task_id": "chat-3",
                "selected_lane": "local_qwen",
                "ok": True,
                "validated": True,
                "fallback_used": False,
                "text": "chat reply",
                "local": {"lane": "local_qwen", "ok": True, "model": "demo", "latency_s": 0.1, "tokens_out": 2, "tok_per_s": 20.0},
                "nexus": None,
            }
            responses: list[tuple[int, dict]] = []
            with mock.patch.object(chat_api.router, "route_prompt", return_value=fake) as route:
                chat_api.handle_chat_post(
                    "/api/chat/message",
                    {"message": "hello", "mode": "local", "task_id": "chat-3"},
                    lambda code, payload: responses.append((code, payload)),
                )
            self.assertTrue(responses[-1][1]["ok"])
            self.assertEqual(route.call_args.kwargs["task_id"], "chat-3")
            self.assertEqual(queue.get_task("earlier")["status"], "pending")
            self.assertEqual(queue.get_task("chat-3")["status"], "done")

    def test_chat_api_rejects_empty_message_and_bad_mode(self) -> None:
        with mock.patch.dict(os.environ, {"FLASHOPS_DATA": str(self.data)}):
            responses: list[tuple[int, dict]] = []
            send = lambda code, payload: responses.append((code, payload))
            chat_api.handle_chat_post("/api/chat/message", {"message": " ", "mode": "local"}, send)
            chat_api.handle_chat_post("/api/chat/message", {"message": "hi", "mode": "free-lunch"}, send)
            self.assertEqual(responses[0][0], 400)
            self.assertEqual(responses[1][0], 400)

    def test_metrics_does_not_expose_absolute_db_path(self) -> None:
        queue.enqueue("m", path=self.qdb)
        snap = metrics.snapshot(path_queue=self.qdb, path_budget=self.bdb)
        self.assertEqual(snap["queue"]["db"], "queue.db")
        self.assertNotIn(str(self.data), str(snap["queue"]))

    # --- fault safety ----------------------------------------------------
    def test_fault_bounds_are_capped(self) -> None:
        self.assertEqual(fault._bounded_int("99999", 120, 1, fault.MAX_BURN_SECONDS), 300)
        self.assertEqual(fault._bounded_int("-5", 120, 1, fault.MAX_BURN_SECONDS), 1)
        self.assertEqual(fault._bounded_int("bad", 120, 1, fault.MAX_BURN_SECONDS), 120)

    def test_fault_status_inactive_with_clean_temp_paths(self) -> None:
        old_fill, old_state, old_pids = fault.FILL_PATH, fault.STATE_FILE, list(fault._pids)
        try:
            fault.FILL_PATH = self.data / "fill.bin"
            fault.STATE_FILE = self.data / "fault.json"
            fault._pids = []
            self.assertFalse(fault.status()["active"])
            self.assertFalse(fault.stop()["fill_removed"])
        finally:
            fault.FILL_PATH, fault.STATE_FILE, fault._pids = old_fill, old_state, old_pids


if __name__ == "__main__":
    unittest.main()
