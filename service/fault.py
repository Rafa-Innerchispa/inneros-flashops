"""Controlled, reversible fault injection for the demo.

Everything here is bounded in time/size and reversible by ``remediate()``.
It creates real CPU/disk load so telemetry reports real alerts. The module is
intended for an isolated Linux demo host; never run it on a production node.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MARKER = "FLASHOPS_DEMO_BURNER_V1"
MAX_BURN_SECONDS = 300
MAX_BURN_PROCS = 32
MAX_FILL_MB = 1024
RESERVE_DISK_MB = 256


def _bounded_int(raw: str | None, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(raw) if raw not in (None, "") else default
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


STATE_FILE = Path(
    os.environ.get(
        "FLASHOPS_FAULT_STATE",
        str(Path(tempfile.gettempdir()) / "flashops_fault.json"),
    )
)
BURN_SECONDS = _bounded_int(os.environ.get("FLASHOPS_BURN_SECONDS"), 120, 1, MAX_BURN_SECONDS)
BURN_PROCS = _bounded_int(
    os.environ.get("FLASHOPS_BURN_PROCS"),
    min(14, max(1, os.cpu_count() or 1)),
    1,
    min(MAX_BURN_PROCS, max(1, os.cpu_count() or 1)),
)
FILL_MB = _bounded_int(os.environ.get("FLASHOPS_FILL_MB"), 900, 0, MAX_FILL_MB)
FILL_PATH = Path(
    os.environ.get("FLASHOPS_FILL_PATH", str(Path.home() / "flashops-fill.bin"))
)
DISK_PATH = os.environ.get("FLASHOPS_DISK_PATH", "/")

_pids: list[int] = []


def _read_state() -> dict:
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_state(info: dict) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(info), encoding="utf-8")
    except Exception:
        pass


def _tracked_pids() -> list[int]:
    found: list[int] = []
    for pid in list(_pids) + list(_read_state().get("burn_pids") or []):
        if isinstance(pid, int) and pid > 0 and pid not in found:
            found.append(pid)
    return found


def _is_our_burner(pid: int) -> bool:
    """Refuse to kill a reused PID that is not one of our marked burners."""
    if os.name != "posix":
        return pid in _pids
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
        return MARKER.encode() in raw
    except Exception:
        return False


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _burner_code() -> str:
    return (
        f"# {MARKER}\n"
        "import time\n"
        f"end=time.time()+{BURN_SECONDS}\n"
        "x=0.0\n"
        "while time.time()<end:\n"
        "    x=x*1.0000001+1e-6\n"
    )


def start() -> dict:
    """Start bounded CPU burn + disk fill. Returns the persisted state."""
    stop()
    procs: list[int] = []
    popen_kwargs: dict = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        popen_kwargs["start_new_session"] = True
    for _ in range(BURN_PROCS):
        try:
            p = subprocess.Popen(
                [sys.executable, "-c", _burner_code()],
                **popen_kwargs,
            )
            procs.append(p.pid)
        except Exception:
            break
    _pids.extend(procs)

    filled = 0
    try:
        if FILL_MB > 0 and FILL_PATH.parent.exists() and not FILL_PATH.is_dir():
            free_bytes = shutil.disk_usage(str(FILL_PATH.parent)).free
            reserve_bytes = RESERVE_DISK_MB * 1024 * 1024
            allowed_mb = min(FILL_MB, max(0, int((free_bytes - reserve_bytes) // (1024 * 1024))))
            if allowed_mb > 0:
                with open(FILL_PATH, "wb") as fh:
                    chunk = b"\0" * (8 * 1024 * 1024)
                    remaining = allowed_mb
                    while remaining > 0:
                        size_mb = min(8, remaining)
                        fh.write(chunk[: size_mb * 1024 * 1024])
                        filled += size_mb
                        remaining -= size_mb
    except Exception:
        pass

    info = {
        "started_at": time.time(),
        "burn_pids": procs,
        "burn_seconds": BURN_SECONDS,
        "fill_mb": filled,
        "fill_path": str(FILL_PATH),
    }
    _write_state(info)
    return info


def stop() -> dict:
    """Kill only our marked burners and remove the fill file."""
    killed = 0
    for pid in _tracked_pids():
        try:
            if not _is_our_burner(pid):
                continue
            if os.name == "nt":
                os.kill(pid, signal.SIGTERM)
            else:
                os.kill(pid, signal.SIGKILL)
            killed += 1
        except Exception:
            pass
    _pids.clear()

    removed = False
    try:
        if FILL_PATH.is_file() or FILL_PATH.is_symlink():
            FILL_PATH.unlink()
            removed = True
    except Exception:
        pass

    try:
        if STATE_FILE.exists():
            STATE_FILE.unlink()
    except Exception:
        pass
    return {"killed": killed, "fill_removed": removed}


def status() -> dict:
    alive = sum(
        1
        for pid in _tracked_pids()
        if _pid_alive(pid) and _is_our_burner(pid)
    )
    fill_present = FILL_PATH.is_file()
    return {
        "active": alive > 0 or fill_present,
        "burners_alive": alive,
        "fill_present": fill_present,
        "fill_gb": round(FILL_PATH.stat().st_size / 1e9, 2) if fill_present else 0,
    }


def disk_free_gb(path: str | None = None) -> float:
    try:
        return round(shutil.disk_usage(path or DISK_PATH).free / 1e9, 1)
    except Exception:
        return 0.0
