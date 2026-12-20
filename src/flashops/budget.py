"""Fireworks spend guard for isolated FlashOps MVP (SQLite, no Mongo).

Mirrors env contract from platform ``paid_api_guard`` for provider ``fireworks``:
``INNEROS_PAID_DAILY_USD_FIREWORKS``, ``INNEROS_PAID_MONTHLY_USD_FIREWORKS``,
``INNEROS_PAID_DAILY_CALLS_FIREWORKS``, and ``INNEROS_PAID_API_GLOBAL_KILL_SWITCH``.
"""

from __future__ import annotations

import os
import math
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
PROVIDER = "fireworks"

DEFAULT_DAILY_USD = 2.0
DEFAULT_MONTHLY_USD = 20.0
DEFAULT_DAILY_CALLS = 50


def _now() -> datetime:
    return datetime.now(timezone.utc)


def kill_switch_on() -> bool:
    return str(os.getenv("INNEROS_PAID_API_GLOBAL_KILL_SWITCH", "")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def nexus_authorized() -> bool:
    """Owner gate: cloud lane is never used unless explicitly enabled."""
    return str(os.getenv("FLASHOPS_NEXUS_AUTHORIZED", "")).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def db_path() -> Path:
    raw = os.environ.get("FLASHOPS_BUDGET_DB", "")
    if raw:
        return Path(raw)
    root = Path(os.environ.get("FLASHOPS_DATA", "flashops/var"))
    root.mkdir(parents=True, exist_ok=True)
    return root / "flashops_budget.db"


def _limits() -> dict[str, float | int]:
    daily = os.getenv("INNEROS_PAID_DAILY_USD_FIREWORKS")
    monthly = os.getenv("INNEROS_PAID_MONTHLY_USD_FIREWORKS")
    calls = os.getenv("INNEROS_PAID_DAILY_CALLS_FIREWORKS")
    try:
        daily_usd = float(daily) if daily not in (None, "") else DEFAULT_DAILY_USD
    except ValueError:
        daily_usd = 0.0
    try:
        monthly_usd = float(monthly) if monthly not in (None, "") else DEFAULT_MONTHLY_USD
    except ValueError:
        monthly_usd = 0.0
    try:
        daily_calls = int(calls) if calls not in (None, "") else DEFAULT_DAILY_CALLS
    except ValueError:
        daily_calls = 0
    return {"daily_usd": daily_usd, "monthly_usd": monthly_usd, "daily_calls": daily_calls}


def _conn(path: Path | None = None) -> sqlite3.Connection:
    p = path or db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(p), timeout=10.0, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=10000")
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS spend_day (
            day TEXT PRIMARY KEY,
            spent_usd REAL NOT NULL DEFAULT 0,
            calls INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS spend_month (
            month TEXT PRIMARY KEY,
            spent_usd REAL NOT NULL DEFAULT 0
        )
        """
    )
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            at TEXT NOT NULL,
            provider TEXT NOT NULL,
            task_id TEXT,
            reserved_usd REAL,
            actual_usd REAL,
            note TEXT
        )
        """
    )
    c.commit()
    return c


def budget_status(path: Path | None = None) -> dict[str, Any]:
    lim = _limits()
    day = _now().strftime("%Y-%m-%d")
    month = _now().strftime("%Y-%m")
    with _LOCK:
        conn = _conn(path)
        d = conn.execute("SELECT * FROM spend_day WHERE day=?", (day,)).fetchone()
        m = conn.execute("SELECT * FROM spend_month WHERE month=?", (month,)).fetchone()
        conn.close()
    spent_day = float(d["spent_usd"]) if d else 0.0
    calls_day = int(d["calls"]) if d else 0
    spent_month = float(m["spent_usd"]) if m else 0.0
    return {
        "provider": PROVIDER,
        "kill_switch": kill_switch_on(),
        "nexus_authorized": nexus_authorized(),
        "limits": lim,
        "spent_day_usd": round(spent_day, 6),
        "spent_month_usd": round(spent_month, 6),
        "calls_today": calls_day,
        "remaining_day_usd": round(max(0.0, float(lim["daily_usd"]) - spent_day), 6),
        "remaining_month_usd": round(max(0.0, float(lim["monthly_usd"]) - spent_month), 6),
        "remaining_calls_today": max(0, int(lim["daily_calls"]) - calls_day),
    }


class BudgetDenied(RuntimeError):
    pass


def reserve_usd(
    amount_usd: float,
    *,
    task_id: str = "",
    path: Path | None = None,
) -> dict[str, Any]:
    """Fail-closed reservation before a paid Nexus call."""
    if not isinstance(amount_usd, (int, float)) or not math.isfinite(float(amount_usd)):
        raise BudgetDenied("reservation amount must be a finite number")
    amount_usd = float(amount_usd)
    if kill_switch_on():
        raise BudgetDenied("INNEROS_PAID_API_GLOBAL_KILL_SWITCH is on")
    if not nexus_authorized():
        raise BudgetDenied("FLASHOPS_NEXUS_AUTHORIZED is not set")
    if amount_usd <= 0:
        amount_usd = 0.01
    lim = _limits()
    if float(lim["daily_usd"]) <= 0 or float(lim["monthly_usd"]) <= 0:
        raise BudgetDenied("fireworks budget limits are zero (not configured)")
    day = _now().strftime("%Y-%m-%d")
    month = _now().strftime("%Y-%m")
    with _LOCK:
        conn = _conn(path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            d = conn.execute("SELECT * FROM spend_day WHERE day=?", (day,)).fetchone()
            m = conn.execute("SELECT * FROM spend_month WHERE month=?", (month,)).fetchone()
            spent_day = float(d["spent_usd"]) if d else 0.0
            calls_day = int(d["calls"]) if d else 0
            spent_month = float(m["spent_usd"]) if m else 0.0
            if calls_day >= int(lim["daily_calls"]):
                raise BudgetDenied("daily call limit reached for fireworks")
            if spent_day + amount_usd > float(lim["daily_usd"]) + 1e-9:
                raise BudgetDenied("daily USD limit would be exceeded for fireworks")
            if spent_month + amount_usd > float(lim["monthly_usd"]) + 1e-9:
                raise BudgetDenied("monthly USD limit would be exceeded for fireworks")
            conn.execute(
                "INSERT INTO spend_day(day, spent_usd, calls) VALUES(?,?,?) "
                "ON CONFLICT(day) DO UPDATE SET spent_usd=spent_usd+?, calls=calls+1",
                (day, amount_usd, 1, amount_usd),
            )
            conn.execute(
                "INSERT INTO spend_month(month, spent_usd) VALUES(?,?) "
                "ON CONFLICT(month) DO UPDATE SET spent_usd=spent_usd+?",
                (month, amount_usd, amount_usd),
            )
            conn.execute(
                "INSERT INTO ledger(at, provider, task_id, reserved_usd, actual_usd, note) "
                "VALUES(?,?,?,?,?,?)",
                (_now().isoformat(), PROVIDER, task_id, amount_usd, None, "reserve"),
            )
            conn.commit()
        except BudgetDenied:
            conn.rollback()
            raise
        except Exception:
            conn.rollback()
            raise
        finally:
            try:
                conn.close()
            except Exception:
                pass
    return {"ok": True, "reserved_usd": amount_usd, "task_id": task_id}


def confirm_actual_usd(
    reserved_usd: float,
    actual_usd: float,
    *,
    task_id: str = "",
    path: Path | None = None,
) -> None:
    """Adjust day/month totals if provider reported lower/higher cost."""
    reserved_usd = float(reserved_usd)
    actual_usd = float(actual_usd)
    if not math.isfinite(reserved_usd) or not math.isfinite(actual_usd) or actual_usd < 0:
        raise BudgetDenied("actual cost must be a finite non-negative number")
    delta = actual_usd - reserved_usd
    if abs(delta) < 1e-9:
        return
    day = _now().strftime("%Y-%m-%d")
    month = _now().strftime("%Y-%m")
    with _LOCK:
        conn = _conn(path)
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("UPDATE spend_day SET spent_usd=MAX(0, spent_usd+?) WHERE day=?", (delta, day))
            conn.execute("UPDATE spend_month SET spent_usd=MAX(0, spent_usd+?) WHERE month=?", (delta, month))
            conn.execute(
                "INSERT INTO ledger(at, provider, task_id, reserved_usd, actual_usd, note) "
                "VALUES(?,?,?,?,?,?)",
                (_now().isoformat(), PROVIDER, task_id, reserved_usd, actual_usd, "confirm"),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
