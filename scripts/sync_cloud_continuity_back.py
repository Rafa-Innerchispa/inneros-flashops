#!/usr/bin/env python3
"""Pull cloud continuity tasks/messages/notes into a local durable merge archive."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path

VULTR = os.getenv("INNEROS_CONTINUITY_VULTR", "root@45.32.171.62")
REMOTE_DB = "/var/lib/inneros-continuity/continuity.sqlite3"
LOCAL_DB = Path(os.path.expanduser("~/.local/state/inneros-continuity-local/continuity.sqlite3"))
STATUS = Path(os.path.expanduser("~/.local/state/inneros-kpis/continuity-sync.json"))


def merge(local: Path, incoming: Path) -> dict[str, int]:
    local.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(local)); c.executescript("""
    CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL DEFAULT 'open',priority TEXT NOT NULL DEFAULT 'normal',origin TEXT NOT NULL DEFAULT 'cloud',
      created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY,sender TEXT NOT NULL,recipient TEXT NOT NULL DEFAULT '*',
      body TEXT NOT NULL,origin TEXT NOT NULL DEFAULT 'cloud',created_at TEXT NOT NULL,read_at TEXT);
    CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL,
      origin TEXT NOT NULL DEFAULT 'cloud',created_at TEXT NOT NULL);
    """); c.commit(); c.close()
    src = sqlite3.connect("file:" + str(incoming) + "?mode=ro", uri=True); src.row_factory = sqlite3.Row
    dst = sqlite3.connect(str(local)); out = {"tasks": 0, "messages": 0, "notes": 0}
    try:
        for table, cols in (("tasks", "id,title,description,status,priority,origin,created_at,updated_at"),
                            ("messages", "id,sender,recipient,body,origin,created_at,read_at"),
                            ("notes", "id,title,body,origin,created_at")):
            for r in src.execute("SELECT * FROM " + table):
                q = ",".join("?" for _ in cols.split(","))
                cur = dst.execute("INSERT OR IGNORE INTO " + table + "(" + cols + ") VALUES(" + q + ")",
                                  tuple(r[k] for k in cols.split(",")))
                out[table] += cur.rowcount
        dst.commit()
    finally:
        src.close(); dst.close()
    return out


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="continuity-sync-") as td:
        incoming = Path(td) / "cloud.sqlite3"
        remote = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", VULTR]
        code = "import sqlite3; s=sqlite3.connect('file:'+%r+'?mode=ro',uri=True); d=sqlite3.connect('/tmp/continuity-export.sqlite3'); s.backup(d); d.close(); s.close()" % REMOTE_DB
        if subprocess.run(remote + ["python3 -c " + __import__("shlex").quote(code)], check=False).returncode != 0:
            raise SystemExit("cloud_continuity_unreachable")
        subprocess.run(["scp", "-q", VULTR + ":/tmp/continuity-export.sqlite3", str(incoming)], check=True)
        subprocess.run(remote + ["rm -f /tmp/continuity-export.sqlite3"], check=False)
        merged = merge(LOCAL_DB, incoming)
        snap = {"ok": True, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "merged": merged}
        STATUS.parent.mkdir(parents=True, exist_ok=True); STATUS.write_text(json.dumps(snap) + "\n", encoding="utf-8")
        print(json.dumps(snap)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
