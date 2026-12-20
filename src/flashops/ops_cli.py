from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys

from flashops import metrics, queue, recovery, router


def main() -> None:
    parser = argparse.ArgumentParser(description="FlashOps local-first ops router")
    sub = parser.add_subparsers(dest="cmd", required=True)

    enq = sub.add_parser("enqueue", help="Add task to persistent queue")
    enq.add_argument("prompt", help="Prompt text or @file path")
    enq.add_argument("--task-id", default="")
    enq.add_argument("--allow-nexus-fallback", action="store_true")

    sub.add_parser("recover", help="Requeue expired leases")
    sub.add_parser("metrics", help="JSON metrics snapshot")

    run = sub.add_parser("run-once", help="Claim and route one pending task")
    run.add_argument("--worker-id", default=os.environ.get("FLASHOPS_WORKER_ID", "flashops-cli"))

    args = parser.parse_args()
    if args.cmd == "enqueue":
        prompt = args.prompt
        if prompt.startswith("@"):
            try:
                prompt = open(prompt[1:], encoding="utf-8").read()
            except OSError as exc:
                print(json.dumps({"ok": False, "error": f"cannot read prompt file: {exc}"}))
                sys.exit(2)
        try:
            out = queue.enqueue(
                prompt,
                task_id=args.task_id or None,
                allow_nexus_fallback=bool(args.allow_nexus_fallback),
            )
        except (ValueError, sqlite3.IntegrityError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}))
            sys.exit(2)
        print(json.dumps(out, indent=2))
        return
    if args.cmd == "recover":
        print(json.dumps(recovery.recover_stale_leases(), indent=2))
        return
    if args.cmd == "metrics":
        print(json.dumps(metrics.snapshot(), indent=2))
        return
    if args.cmd == "run-once":
        row = queue.claim_next(args.worker_id)
        if not row:
            print(json.dumps({"ok": False, "reason": "no pending tasks"}))
            sys.exit(1)
        try:
            result = router.route_prompt(
                row["prompt"],
                task_id=row["task_id"],
                allow_nexus_fallback=bool(row["allow_nexus_fallback"]),
            )
            if result.get("ok"):
                queue.complete(row["task_id"], result)
                print(json.dumps({"ok": True, "task_id": row["task_id"], "result": result}, indent=2))
            else:
                error = result.get("error") or "inference failed validation"
                queue.fail_task(row["task_id"], error, requeue=False)
                print(json.dumps({
                    "ok": False,
                    "task_id": row["task_id"],
                    "error": error,
                    "result": result,
                }, indent=2))
                sys.exit(2)
        except Exception as exc:
            queue.fail_task(row["task_id"], str(exc), requeue=False)
            print(json.dumps({"ok": False, "task_id": row["task_id"], "error": str(exc)}))
            sys.exit(2)


if __name__ == "__main__":
    main()
