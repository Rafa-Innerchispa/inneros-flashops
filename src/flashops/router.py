"""Local-first inference router: Qwen AMD lane, optional authorized Nexus fallback."""

from __future__ import annotations

import sys
import os
from pathlib import Path
from typing import Any, Callable

from flashops import budget

# Measured lanes live in flashops/service (stdlib HTTP).
_SERVICE_ROOT = Path(__file__).resolve().parents[2]
if str(_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(_SERVICE_ROOT))

from service import lanes  # noqa: E402


LaneFn = Callable[[str], dict[str, Any]]


def route_prompt(
    prompt: str,
    *,
    task_id: str = "",
    allow_nexus_fallback: bool = False,
    preferred_lane: str = "local",
    max_tokens: int = 400,
    lane_local: LaneFn | None = None,
    lane_nexus: LaneFn | None = None,
) -> dict[str, Any]:
    """Route to local by default, or explicitly to Nexus when owner-gated.

    ``preferred_lane="local"`` keeps the original local-first behavior and
    uses Nexus only as an authorized fallback. ``preferred_lane="nexus"``
    skips local and still requires the same opt-in, owner gate, key and budget;
    it never silently falls back to a different lane.
    """
    if preferred_lane not in ("local", "nexus"):
        raise ValueError("preferred_lane must be 'local' or 'nexus'")
    _local = lane_local or (lambda p: lanes.lane_local(p, max_tokens=max_tokens))
    _nexus = lane_nexus or (lambda p: lanes.lane_nexus(p, max_tokens=max_tokens))

    envelope: dict[str, Any] = {
        "task_id": task_id,
        "selected_lane": "nexus_auto" if preferred_lane == "nexus" else "local_qwen",
        "preferred_lane": preferred_lane,
        "local": None,
        "nexus": None,
        "fallback_used": False,
        "ok": False,
        "validated": False,
        "text": "",
    }

    def _try_nexus() -> bool:
        if not allow_nexus_fallback:
            envelope["error"] = "Nexus requested but task did not allow fallback"
            return False
        try:
            reserve_usd = float(os.environ.get("FLASHOPS_NEXUS_RESERVE_USD", "0.05"))
        except ValueError:
            reserve_usd = 0.05
        reserve_usd = max(0.000001, reserve_usd)
        try:
            budget.reserve_usd(reserve_usd, task_id=task_id)
        except budget.BudgetDenied as exc:
            envelope["error"] = str(exc)
            envelope["nexus_skipped"] = "budget_or_authorization"
            return False
        envelope["reserved_usd"] = reserve_usd
        nexus_result = _nexus(prompt)
        envelope["nexus"] = nexus_result
        nexus_text = str(nexus_result.get("text") or "").strip()
        if nexus_result.get("ok") and nexus_text:
            envelope["selected_lane"] = "nexus_auto"
            envelope["fallback_used"] = preferred_lane == "local"
            envelope["text"] = nexus_text
            envelope["ok"] = True
            envelope["validated"] = True
            actual = float(nexus_result.get("cost_usd") or reserve_usd)
            budget.confirm_actual_usd(reserve_usd, actual, task_id=task_id)
            return True
        envelope["error"] = nexus_result.get("error") or (
            "nexus lane returned empty text" if nexus_result.get("ok") else "nexus lane failed"
        )
        envelope["text"] = ""
        return False

    if preferred_lane == "nexus":
        _try_nexus()
        return envelope

    local_result = _local(prompt)
    envelope["local"] = local_result
    local_text = str(local_result.get("text") or "").strip()
    if local_result.get("ok") and local_text:
        envelope["selected_lane"] = "local_qwen"
        envelope["text"] = local_text
        envelope["ok"] = True
        envelope["validated"] = True
        return envelope

    if not allow_nexus_fallback:
        envelope["error"] = local_result.get("error") or (
            "local lane returned empty text" if local_result.get("ok") else "local lane failed"
        )
        envelope["text"] = ""
        return envelope

    _try_nexus()
    return envelope
