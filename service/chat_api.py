"""HTTP handlers for the FlashOps chat-style task console."""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path
from typing import Callable

_ROOT = Path(__file__).resolve().parent.parent
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from flashops import budget, chat, queue, router  # noqa: E402
from service import lanes  # noqa: E402

JsonFn = Callable[[int, object], None]
MAX_MESSAGE_CHARS = 8000


def _state() -> dict:
    counts = queue.counts_by_status()
    return {
        "messages": chat.list_messages(limit=100),
        "queue": {"counts": counts, "total_tasks": sum(counts.values())},
        "budget": budget.budget_status(),
        "savings": chat.savings_summary(),
        "lanes": {
            "local_model": lanes.LOCAL_MODEL,
            "nexus_model": lanes.NEXUS_MODEL,
            "nexus_key_present": bool(os.environ.get("FIREWORKS_API_KEY", "").strip()),
            "nexus_authorized": budget.nexus_authorized(),
        },
        "policy": {
            "local_first": True,
            "nexus_requires": [
                "task.allow_nexus_fallback",
                "FLASHOPS_NEXUS_AUTHORIZED=1",
                "FIREWORKS_API_KEY on host",
                "budget headroom",
            ],
        },
    }


def handle_chat_get(path: str, send_json: JsonFn) -> bool:
    if path == "/api/chat/state":
        send_json(200, _state())
        return True
    if path == "/api/chat/history":
        send_json(200, {"messages": chat.list_messages(limit=100)})
        return True
    if path == "/api/chat/savings":
        send_json(200, chat.savings_summary())
        return True
    return False


def handle_chat_post(
    path: str,
    body: dict,
    send_json: JsonFn,
    *,
    worker_id: str | None = None,
) -> bool:
    if path != "/api/chat/message":
        return False

    message = body.get("message")
    if not isinstance(message, str) or not message.strip():
        send_json(400, {"error": "message required"})
        return True
    if len(message) > MAX_MESSAGE_CHARS:
        send_json(400, {"error": f"message exceeds {MAX_MESSAGE_CHARS} characters"})
        return True
    mode = body.get("mode", "local")
    if mode not in ("local", "auto", "nexus"):
        send_json(400, {"error": "mode must be local, auto, or nexus"})
        return True
    task_id = body.get("task_id") or None
    if task_id is not None and not isinstance(task_id, str):
        send_json(400, {"error": "task_id must be a string"})
        return True

    allow_nexus = mode in ("auto", "nexus")
    try:
        queued = queue.enqueue(message, task_id=task_id, allow_nexus_fallback=allow_nexus)
    except sqlite3.IntegrityError:
        send_json(409, {"error": "task_id already exists"})
        return True
    except ValueError as exc:
        send_json(400, {"error": str(exc)})
        return True

    tid = queued["task_id"]
    chat.add_message("user", message, task_id=tid, metadata={"mode": mode})
    wid = worker_id or os.environ.get("FLASHOPS_WORKER_ID", "flashops-chat")
    row = queue.claim_task(tid, f"{wid}:{mode}", path=None)
    if not row:
        send_json(500, {"ok": False, "task_id": tid, "error": "could not claim queued task"})
        return True
    try:
        result = router.route_prompt(
            row["prompt"],
            task_id=tid,
            allow_nexus_fallback=allow_nexus,
            preferred_lane="nexus" if mode == "nexus" else "local",
        )
        if result.get("ok"):
            queue.complete(tid, result)
            lane = result.get("selected_lane")
            lane_result = (
                result.get("nexus") if lane == "nexus_auto" else result.get("local")
            ) or {}
            cost_usd = float(lane_result.get("cost_usd") or 0.0) if lane == "nexus_auto" else 0.0
            avoided_usd = chat.local_reference_usd_per_turn() if lane == "local_qwen" else 0.0
            assistant = chat.add_message(
                "assistant",
                result.get("text") or "",
                task_id=tid,
                ok=True,
                lane=lane,
                model=lane_result.get("model"),
                latency_s=lane_result.get("latency_s"),
                tokens_out=lane_result.get("tokens_out"),
                tok_per_s=lane_result.get("tok_per_s"),
                cost_usd=cost_usd,
                avoided_usd=avoided_usd,
                metadata={
                    "mode": mode,
                    "fallback_used": result.get("fallback_used"),
                    "validated": result.get("validated"),
                    "reserved_usd": result.get("reserved_usd"),
                },
            )
            send_json(
                200,
                {
                    "ok": True,
                    "task_id": tid,
                    "mode": mode,
                    "assistant": assistant,
                    "result": result,
                    "savings": chat.savings_summary(),
                },
            )
            return True

        error = result.get("error") or "inference failed validation"
        queue.fail_task(tid, error, requeue=False)
        assistant = chat.add_message(
            "assistant",
            f"[{mode}] {error}",
            task_id=tid,
            ok=False,
            lane=result.get("selected_lane"),
            metadata={
                "mode": mode,
                "error": error,
                "nexus_skipped": result.get("nexus_skipped"),
                "fallback_used": result.get("fallback_used"),
            },
        )
        send_json(
            200,
            {
                "ok": False,
                "task_id": tid,
                "mode": mode,
                "error": error,
                "assistant": assistant,
                "result": result,
                "savings": chat.savings_summary(),
            },
        )
    except Exception as exc:
        queue.fail_task(tid, str(exc), requeue=False)
        chat.add_message("assistant", f"[{mode}] {exc}", task_id=tid, ok=False, metadata={"mode": mode, "error": str(exc)})
        send_json(500, {"ok": False, "task_id": tid, "mode": mode, "error": str(exc)})
    return True
