"""Requeue tasks whose worker lease expired without completion."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flashops import queue


def recover_stale_leases(path: Path | None = None) -> dict[str, Any]:
    stale = queue.stale_leased(path=path)
    recovered: list[str] = []
    for row in stale:
        changed = queue.fail_task(
            row["task_id"],
            "lease expired — recovered to pending",
            requeue=True,
            path=path,
        )
        if changed:
            recovered.append(row["task_id"])
    return {"recovered": recovered, "count": len(recovered)}
