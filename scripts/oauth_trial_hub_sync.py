"""Register OAuth-verified Ralfi guests in the Hub as trial-only tenants.

The public Hub registration endpoint stays closed. Only isolated `guest` users
that already authenticated through Ralfi's Google/InnerAuth flow are eligible.
The worker sends them over SSH to a loopback-only signed Hub endpoint; it never
prints or stores the HMAC secret on Intel.
"""
from __future__ import annotations

import base64
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any


BLOCKED_SUFFIXES = (".invalid", ".test", ".localhost")


def collect_verified_guests(db_path: str | Path) -> list[dict[str, str]]:
    source = Path(db_path)
    if not source.is_file():
        raise RuntimeError("ralfi_db_not_found")
    con = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT email,display_name FROM users "
            "WHERE role='guest' AND status='approved' AND email<>'' "
            "ORDER BY email,created_at,tenant_id,username"
        ).fetchall()
    finally:
        con.close()
    users: dict[str, dict[str, str]] = {}
    for row in rows:
        email = str(row["email"] or "").strip().lower()
        if not email or "@" not in email or len(email) > 254:
            continue
        local, _, domain = email.rpartition("@")
        if not local or "." not in domain or domain.endswith(BLOCKED_SUFFIXES):
            continue
        users.setdefault(email, {
            "email": email,
            "display_name": str(row["display_name"] or "").strip()[:120],
        })
    return [users[key] for key in sorted(users)]


REMOTE_HELPER = r'''
import base64, hashlib, hmac, json, time, urllib.error, urllib.request
PAYLOAD = json.loads(base64.b64decode("__PAYLOAD_B64__").decode("utf-8"))
secret = ""
for line in open("/etc/inneros-tenant-hub/hub.env", encoding="utf-8"):
    if line.startswith("INNEROS_HUB_IDENTITY_SECRET="):
        secret = line.split("=", 1)[1].strip()
counts = {"processed": 0, "created": 0, "existing": 0, "errors": 0}
if not secret:
    print(json.dumps({"ok": False, "error": "identity_secret_missing"}))
    raise SystemExit(1)
for user in PAYLOAD.get("users", []):
    raw = json.dumps(user, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ts = str(int(time.time()))
    sig = hmac.new(secret.encode("utf-8"), ts.encode("ascii") + b"." + raw,
                   hashlib.sha256).hexdigest()
    req = urllib.request.Request(
        "http://127.0.0.1:8795/api/integrations/identity/verified-users",
        data=raw, method="POST",
        headers={"Content-Type": "application/json", "X-InnerOS-Timestamp": ts,
                 "X-InnerOS-Signature": "sha256=" + sig},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read(65536))
        if not body.get("ok"):
            counts["errors"] += 1
        else:
            counts["processed"] += 1
            counts["created" if body.get("created") else "existing"] += 1
    except Exception:
        counts["errors"] += 1
print(json.dumps({"ok": counts["errors"] == 0, **counts}))
raise SystemExit(0 if counts["errors"] == 0 else 1)
'''


def push_users(ssh_target: str, users: list[dict[str, str]], timeout: float = 120.0) -> dict[str, Any]:
    if not ssh_target:
        raise RuntimeError("hub_identity_sync_target_missing")
    payload = base64.b64encode(
        json.dumps({"users": users}, ensure_ascii=False).encode("utf-8")
    ).decode("ascii")
    helper = REMOTE_HELPER.replace("__PAYLOAD_B64__", payload)
    proc = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", ssh_target, "python3", "-"],
        input=helper.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError("hub_identity_sync_failed")
    try:
        result = json.loads(proc.stdout.decode("utf-8").strip().splitlines()[-1])
    except (UnicodeDecodeError, json.JSONDecodeError, IndexError) as exc:
        raise RuntimeError("hub_identity_sync_invalid") from exc
    if not isinstance(result, dict) or not result.get("ok"):
        raise RuntimeError("hub_identity_sync_rejected")
    return result


def main() -> int:
    ssh_target = os.getenv("INNEROS_HUB_SYNC_SSH_TARGET", "root@45.32.171.62").strip()
    db_path = os.getenv(
        "INNEROS_RALFI_SYNC_DB_PATH",
        str(Path.home() / ".local/state/inneros-ralfi-production/tenants.sqlite3"),
    ).strip()
    try:
        users = collect_verified_guests(db_path)
        result = push_users(ssh_target, users) if users else {
            "ok": True, "processed": 0, "created": 0, "existing": 0, "errors": 0
        }
    except Exception:
        print(json.dumps({"ok": False, "error": "oauth_trial_hub_sync_failed"}), flush=True)
        return 1
    print(json.dumps({"ok": True, "verified_guests": len(users), **result}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
