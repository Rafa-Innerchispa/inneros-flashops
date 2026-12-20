"""Aggregate router/queue/budget metrics from SQLite (real counters, not simulated)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flashops import budget, queue


def snapshot(path_queue: Path | None = None, path_budget: Path | None = None) -> dict[str, Any]:
    counts = queue.counts_by_status(path=path_queue)
    total = sum(counts.values())
    return {
        "queue": {
            "counts": counts,
            "total_tasks": total,
            # Do not expose absolute server paths in the HTTP dashboard.
            "db": (path_queue or queue.db_path()).name,
        },
        "budget": budget.budget_status(path=path_budget),
        "router_policy": {
            "local_first": True,
            "nexus_requires": [
                "task.allow_nexus_fallback",
                "FLASHOPS_NEXUS_AUTHORIZED=1",
                "FIREWORKS_API_KEY on host",
                "budget headroom",
            ],
        },
    }
