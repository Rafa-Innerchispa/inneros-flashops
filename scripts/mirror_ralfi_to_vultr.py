#!/usr/bin/env python3
"""Bidirectional-safe mirror: merge standby-origin rows back, then push fresh primary DB."""
from __future__ import annotations

import hashlib
import json
import os
import shlex
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path

PRIMARY = Path(os.path.expanduser("~/.local/state/inneros-ralfi-production/tenants.sqlite3"))
VULTR = os.getenv("INNEROS_MIRROR_VULTR", "root@45.32.171.62")
REMOTE_DB = "/var/lib/inneros-ralfi-cloud/tenants.sqlite3"
STATUS = Path(os.path.expanduser("~/.local/state/inneros-kpis/mirror.json"))


def merge_from_standby(primary: Path, standby: Path) -> dict[str, int]:
    out = {"projects": 0, "conversations": 0, "messages": 0, "files": 0, "assignments": 0}
    p = sqlite3.connect(str(primary), timeout=10); p.row_factory = sqlite3.Row
    s = sqlite3.connect("file:" + str(standby) + "?mode=ro", uri=True); s.row_factory = sqlite3.Row
    try:
        for r in s.execute("SELECT * FROM projects"):
            cur = p.execute("INSERT OR IGNORE INTO projects(id,tenant_id,created_by,name,description,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
                            (r["id"], r["tenant_id"], r["created_by"], r["name"], r["description"], r["status"], r["created_at"], r["updated_at"]))
            out["projects"] += cur.rowcount
        for r in s.execute("SELECT * FROM conversations"):
            cur = p.execute("INSERT OR IGNORE INTO conversations(id,tenant_id,username,project_id,title,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                            (r["id"], r["tenant_id"], r["username"], r["project_id"], r["title"], r["created_at"], r["updated_at"]))
            out["conversations"] += cur.rowcount
        for r in s.execute("SELECT conversation_id,role,content,meta_json,created_at FROM messages ORDER BY id"):
            exists = p.execute("SELECT 1 FROM messages WHERE conversation_id=? AND role=? AND created_at=? AND content=? LIMIT 1",
                               (r["conversation_id"], r["role"], r["created_at"], r["content"])).fetchone()
            if not exists:
                p.execute("INSERT INTO messages(conversation_id,role,content,meta_json,created_at) VALUES(?,?,?,?,?)",
                          (r["conversation_id"], r["role"], r["content"], r["meta_json"], r["created_at"]))
                out["messages"] += 1
        try:
            for r in s.execute("SELECT * FROM files"):
                cur = p.execute("INSERT OR IGNORE INTO files(id,tenant_id,uploaded_by,name,kind,mime,chars,truncated,text,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                                tuple(r[k] for k in ("id","tenant_id","uploaded_by","name","kind","mime","chars","truncated","text","created_at")))
                out["files"] += cur.rowcount
            for r in s.execute("SELECT * FROM file_assignments"):
                cur = p.execute("INSERT OR IGNORE INTO file_assignments(file_id,tenant_id,username,assigned_by,created_at) VALUES(?,?,?,?,?)",
                                tuple(r[k] for k in ("file_id","tenant_id","username","assigned_by","created_at")))
                out["assignments"] += cur.rowcount
        except sqlite3.Error:
            pass
        p.commit()
    finally:
        p.close(); s.close()
    return out


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="ralfi-mirror-") as td:
        td = Path(td)
        remote = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", VULTR]
        code = "import sqlite3; s=sqlite3.connect('file:'+%r+'?mode=ro',uri=True); d=sqlite3.connect('/tmp/ralfi-standby-sync.sqlite3'); s.backup(d); d.close(); s.close()" % REMOTE_DB
        if subprocess.run(remote + ["python3 -c " + shlex.quote(code)], check=False).returncode != 0:
            raise SystemExit("standby_backup_failed")
        standby = td / "standby.sqlite3"
        subprocess.run(["scp", "-q", VULTR + ":/tmp/ralfi-standby-sync.sqlite3", str(standby)], check=True)
        subprocess.run(remote + ["rm -f /tmp/ralfi-standby-sync.sqlite3"], check=False)
        merged = merge_from_standby(PRIMARY, standby)
        upload = td / "primary.sqlite3"
        src = sqlite3.connect("file:" + str(PRIMARY) + "?mode=ro", uri=True); dst = sqlite3.connect(str(upload)); src.backup(dst); dst.close(); src.close()
        check = sqlite3.connect(str(upload)).execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok": raise SystemExit("primary_integrity_failed")
        subprocess.run(["scp", "-q", str(upload), VULTR + ":/tmp/ralfi-mirror.sqlite3"], check=True)
        remote_cmd = "install -m 600 /tmp/ralfi-mirror.sqlite3 /var/lib/inneros-ralfi-cloud/tenants.sqlite3.new && mv -f /var/lib/inneros-ralfi-cloud/tenants.sqlite3.new /var/lib/inneros-ralfi-cloud/tenants.sqlite3 && rm -f /tmp/ralfi-mirror.sqlite3"
        subprocess.run(remote + ["sh -c " + shlex.quote(remote_cmd)], check=True)
        sha = hashlib.sha256(upload.read_bytes()).hexdigest(); size = upload.stat().st_size
        snap = {"ok": True, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "merged": merged, "bytes": size, "sha256": sha}
        STATUS.parent.mkdir(parents=True, exist_ok=True); STATUS.write_text(json.dumps(snap) + "\n", encoding="utf-8")
        print(json.dumps(snap)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
