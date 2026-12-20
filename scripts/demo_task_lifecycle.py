#!/usr/bin/env python3
"""Reproducible offline task lifecycle: assign -> execute -> validate -> close.

This demo exercises the real SQLite queue, lease recovery, budget guard and
router code. The inference endpoint is an explicitly labeled deterministic
local HTTP stub, NOT a model and NOT a latency benchmark. For real inference,
run ``python -m flashops.ops_cli run-once`` with FLASHOPS_LOCAL_URL pointing at
a live vLLM/OpenAI-compatible endpoint (see README).
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for path in (str(SRC), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from flashops import queue  # noqa: E402


class StubHandler(BaseHTTPRequestHandler):
    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            self._json(400, {"error": "invalid json"})
            return
        prompt = ""
        messages = body.get("messages") or []
        if messages and isinstance(messages[0], dict):
            prompt = str(messages[0].get("content") or "")
        if "FORCE_LOCAL_FAIL" in prompt:
            self._json(503, {"error": "offline stub: forced local failure"})
            return
        self._json(
            200,
            {
                "id": "offline-demo",
                "model": "offline-deterministic-adapter",
                "choices": [{"message": {"content": "OFFLINE_DEMO_OK"}}],
                "usage": {
                    "prompt_tokens": len(prompt.split()),
                    "completion_tokens": 3,
                    "total_tokens": len(prompt.split()) + 3,
                },
            },
        )

    def log_message(self, fmt: str, *args: object) -> None:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline FlashOps task lifecycle demo")
    parser.add_argument("--output", type=Path, help="optional path for the JSON summary")
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]

    try:
        with tempfile.TemporaryDirectory(prefix="flashops-demo-") as tmp:
            data = Path(tmp)
            env = os.environ.copy()
            for key in (
                "FIREWORKS_API_KEY",
                "FLASHOPS_NEXUS_AUTHORIZED",
                "FLASHOPS_BUDGET_DB",
                "FLASHOPS_QUEUE_DB",
            ):
                env.pop(key, None)
            env.update({
                "FLASHOPS_DATA": str(data),
                "FLASHOPS_LOCAL_URL": f"http://127.0.0.1:{port}/v1/chat/completions",
                "FLASHOPS_LOCAL_MODEL": "offline-deterministic-adapter",
                "PYTHONPATH": f"{SRC}{os.pathsep}{ROOT}",
            })

            def cli(*cli_args: str, expect: int = 0) -> dict:
                proc = subprocess.run(
                    [sys.executable, "-m", "flashops.ops_cli", *cli_args],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode != expect:
                    raise SystemExit(
                        f"CLI {' '.join(cli_args)} returned {proc.returncode}, expected {expect}\n"
                        f"stdout={proc.stdout}\nstderr={proc.stderr}"
                    )
                return json.loads(proc.stdout)

            print("1) Enqueue task and assign it to a worker (real SQLite lease)")
            enqueued = cli(
                "enqueue",
                "Reply with exactly: OFFLINE_DEMO_OK",
                "--task-id",
                "demo-task-1",
            )
            print(json.dumps(enqueued, indent=2))

            print("\n2) Execute + validate + close through the real router")
            first = cli("run-once", "--worker-id", "demo-worker")
            assert first["ok"] is True
            assert first["result"]["selected_lane"] == "local_qwen"
            assert first["result"]["validated"] is True
            assert first["result"]["text"] == "OFFLINE_DEMO_OK"
            print(json.dumps(first, indent=2))

            print("\n3) Local failure with Nexus fallback requested but NOT authorized")
            cli(
                "enqueue",
                "FORCE_LOCAL_FAIL",
                "--task-id",
                "demo-task-fallback",
                "--allow-nexus-fallback",
            )
            blocked = cli("run-once", "--worker-id", "demo-worker", expect=2)
            assert blocked["ok"] is False
            assert "FLASHOPS_NEXUS_AUTHORIZED" in blocked["error"]
            assert blocked["result"].get("nexus") is None
            print(json.dumps(blocked, indent=2))

            print("\n4) Simulate a dead worker, then recover the expired lease")
            qdb = data / "flashops_queue.db"
            queue.enqueue("Reply with exactly: OFFLINE_DEMO_OK", task_id="demo-recover", path=qdb)
            claimed = queue.claim_next("dead-worker", path=qdb)
            assert claimed and claimed["task_id"] == "demo-recover"
            conn = sqlite3.connect(qdb)
            conn.execute(
                "UPDATE tasks SET lease_until=? WHERE task_id=?",
                ("2000-01-01T00:00:00+00:00", "demo-recover"),
            )
            conn.commit()
            conn.close()
            recovered = cli("recover")
            assert recovered["count"] == 1
            print(json.dumps(recovered, indent=2))

            print("\n5) Recovered task is claimed and completed")
            recovered_run = cli("run-once", "--worker-id", "demo-worker")
            assert recovered_run["ok"] is True
            print(json.dumps(recovered_run, indent=2))

            print("\n6) Final real counters from SQLite + budget ledger")
            metrics = cli("metrics")
            counts = metrics["queue"]["counts"]
            assert counts["done"] == 2 and counts["failed"] == 1 and counts["pending"] == 0
            assert metrics["budget"]["calls_today"] == 0
            print(json.dumps(metrics, indent=2))

            summary = {
                "adapter": "offline deterministic HTTP stub",
                "simulated_inference": True,
                "note": "Exercises real queue/router/recovery/budget code without GPU or cloud calls.",
                "counts": counts,
                "nexus_calls_today": metrics["budget"]["calls_today"],
                "steps": {
                    "enqueue": enqueued,
                    "executed": first,
                    "fallback_blocked": blocked,
                    "recovered": recovered,
                    "recovered_run": recovered_run,
                    "metrics": metrics,
                },
            }
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
            print("\n" + json.dumps({
                "adapter": summary["adapter"],
                "simulated_inference": True,
                "counts": counts,
                "nexus_calls_today": metrics["budget"]["calls_today"],
            }, indent=2))
            print("\nOFFLINE LIFECYCLE DEMO OK - real queue/router code, stub inference, zero cloud calls.")
            return 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
