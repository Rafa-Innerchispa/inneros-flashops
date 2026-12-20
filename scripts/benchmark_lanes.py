#!/usr/bin/env python3
"""Opt-in lane benchmark — calls real endpoints only when owner authorizes."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from service import lanes  # noqa: E402

PROMPT = os.environ.get(
    "FLASHOPS_BENCH_PROMPT",
    "Return one word: ok",
)


def main() -> None:
    if os.environ.get("FLASHOPS_BENCHMARK_AUTHORIZED") not in {"1", "true", "yes"}:
        print(
            json.dumps(
                {
                    "skipped": True,
                    "reason": "Set FLASHOPS_BENCHMARK_AUTHORIZED=1 to run live HTTP benchmarks",
                },
                indent=2,
            )
        )
        sys.exit(0)
    results = {
        "local": lanes.lane_local(PROMPT, max_tokens=16),
        "nexus": lanes.lane_nexus(PROMPT, max_tokens=16),
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()