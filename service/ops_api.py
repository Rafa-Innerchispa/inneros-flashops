"""HTTP handlers for FlashOps ops router (queue, metrics, recovery)."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Callable

_ROOT = Path(__file__).resolve().parent.parent
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from flashops import metrics, queue, recovery, router  # noqa: E402

JsonFn = Callable[[int, object], None]
ReadJsonFn = Callable[[], dict]


def handle_ops_get(path: str, send_json: JsonFn) -> bool:
    if path == "/api/ops/metrics":
        send_json(200, metrics.snapshot())
        return True
    if path == "/api/ops/tasks":
        send_json(200, {"tasks": queue.list_tasks()})
        return True
    return False


def handle_ops_post(
    path: str,
    body: dict,
    send_json: JsonFn,
    *,
    worker_id: str | None = None,
) -> bool:
    wid = worker_id or os.environ.get("FLASHOPS_WORKER_ID", "flashops-http")
    wid = str(wid)[:64]

    if path == "/api/ops/enqueue":
        prompt = body.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            send_json(400, {"error": "prompt required"})
            return True
        allow = body.get("allow_nexus_fallback", False)
        if not isinstance(allow, bool):
            send_json(400, {"error": "allow_nexus_fallback must be a boolean"})
            return True
        task_id = body.get("task_id") or None
        if task_id is not None and not isinstance(task_id, str):
            send_json(400, {"error": "task_id must be a string"})
            return True
        try:
            out = queue.enqueue(prompt, task_id=task_id, allow_nexus_fallback=allow)
        except sqlite3.IntegrityError:
            send_json(409, {"error": "task_id already exists"})
            return True
        except ValueError as exc:
            send_json(400, {"error": str(exc)})
            return True
        send_json(200, out)
        return True

    if path == "/api/ops/recover":
        send_json(200, recovery.recover_stale_leases())
        return True

    if path == "/api/ops/run-once":
        row = queue.claim_next(wid)
        if not row:
            send_json(200, {"ok": False, "reason": "no pending tasks"})
            return True
        try:
            result = router.route_prompt(
                row["prompt"],
                task_id=row["task_id"],
                allow_nexus_fallback=bool(row["allow_nexus_fallback"]),
            )
            if result.get("ok"):
                queue.complete(row["task_id"], result)
                send_json(200, {"ok": True, "task_id": row["task_id"], "result": result})
            else:
                error = result.get("error") or "inference failed validation"
                queue.fail_task(row["task_id"], error, requeue=False)
                send_json(200, {
                    "ok": False,
                    "task_id": row["task_id"],
                    "error": error,
                    "result": result,
                })
        except Exception as exc:
            queue.fail_task(row["task_id"], str(exc))
            send_json(500, {"ok": False, "task_id": row["task_id"], "error": str(exc)})
        return True

    return False
