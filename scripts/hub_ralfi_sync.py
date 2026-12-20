"""One-way sync of paid Hub tenants into the private Ralfi IA production DB.

The Hub in Vultr remains the commerce source of truth. This Intel-side worker
reads a sanitized read-only snapshot over SSH and uses the same TenantStore API
as the Ralfi admin endpoint. It does not read or print secrets.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from service.tenant_store import TenantStore


REMOTE_QUERY = r'''
import json, sqlite3
db = "/var/lib/inneros-tenant-hub/tenant_hub.db"
con = sqlite3.connect("file:" + db + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
tenants = [dict(r) for r in con.execute("""
    SELECT t.tenant_id,t.name,t.kind,t.status AS tenant_status,
           e.entitlement_id,e.product_code,e.plan_code,e.status,
           e.external_ref,e.limits_json
    FROM tenant_entitlements e
    JOIN tenants t ON t.tenant_id=e.tenant_id
    WHERE e.product_code IN ('second_brain','ralphi_ia')
      AND e.plan_code NOT LIKE '%trial%'
      AND t.kind <> 'guest'
      AND t.status='active'
""")]
owners = {}
for row in con.execute("""
    SELECT m.tenant_id,u.email,u.display_name,m.role
    FROM memberships m JOIN users u ON u.user_id=m.user_id
    WHERE m.status='active'
      AND m.role IN ('owner','admin','tenant_admin')
    ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'tenant_admin' THEN 1 ELSE 2 END,
             m.created_at
"""):
    owners.setdefault(row["tenant_id"], {
        "email": row["email"], "display_name": row["display_name"]
    })
staff = [dict(r) for r in con.execute("""
    SELECT u.email,u.display_name
    FROM platform_roles r JOIN users u ON u.user_id=r.user_id
    WHERE r.role='installer' AND r.status='active'
      AND NOT EXISTS (
        SELECT 1 FROM platform_roles o
        WHERE o.user_id=u.user_id AND o.role='platform_owner' AND o.status='active'
      )
    ORDER BY u.display_name
""")]
con.close()
print(json.dumps({"tenants": tenants, "owners": owners, "staff": staff}, ensure_ascii=False))
'''

STATUS_MAP = {
    "active": "active",
    "pending": "pending",
    "suspended": "suspended",
    "cancelled": "cancelled",
    "expired": "cancelled",
}


def fetch_hub_snapshot(ssh_target: str, timeout: float = 30.0) -> dict[str, Any]:
    if not ssh_target:
        raise RuntimeError("hub_sync_target_missing")
    proc = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", ssh_target, "python3", "-"],
        input=REMOTE_QUERY.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError("hub_snapshot_failed")
    try:
        snapshot = json.loads(proc.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("hub_snapshot_invalid") from exc
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("tenants"), list):
        raise RuntimeError("hub_snapshot_invalid")
    return snapshot


def _preferred_entitlement(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    for product in ("second_brain", "ralphi_ia"):
        for row in rows:
            if row.get("product_code") == product:
                return row
    return None


def apply_snapshot(store: TenantStore, snapshot: dict[str, Any],
                   protected: set[str] | None = None) -> dict[str, int]:
    protected = protected or set()
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in snapshot.get("tenants", []):
        tenant_id = str(row.get("tenant_id") or "").strip()
        if (tenant_id and tenant_id not in protected
                and str(row.get("kind") or "").lower() != "guest"):
            grouped.setdefault(tenant_id, []).append(row)
    owners = snapshot.get("owners") or {}
    counts = {"hub_tenants": len(grouped), "applied": 0, "skipped": 0,
              "errors": 0, "staff_ensured": 0}
    for tenant_id, rows in grouped.items():
        entitlement = _preferred_entitlement(rows)
        owner = owners.get(tenant_id) or {}
        email = str(owner.get("email") or "").strip().lower()
        display_name = str(owner.get("display_name") or "").strip()[:120]
        tenant_name = str((rows[0].get("name") or display_name or email).strip())[:120]
        if (not entitlement or not email or not tenant_name or
                "trial" in str(entitlement.get("plan_code") or "").lower()):
            counts["skipped"] += 1
            continue
        status = STATUS_MAP.get(str(entitlement.get("status") or "").strip().lower())
        if not status:
            counts["skipped"] += 1
            continue
        try:
            limits = json.loads(entitlement.get("limits_json") or "{}")
            if not isinstance(limits, dict):
                limits = {}
        except (TypeError, json.JSONDecodeError):
            limits = {}
        external_ref = str(entitlement.get("external_ref") or "").strip()
        if not external_ref:
            external_ref = "hub:" + str(entitlement.get("entitlement_id") or tenant_id)
        try:
            store.provision_second_brain_tenant(
                name=tenant_name,
                owner_email=email,
                owner_name=display_name,
                tenant_id=tenant_id,
                plan_id=str(entitlement.get("plan_code") or "second_brain_standard"),
                nexus_monthly_limit=limits.get("nexus_monthly_limit"),
                local_monthly_limit=limits.get("local_monthly_limit"),
                storage_mb=limits.get("storage_mb"),
                features=limits.get("features") if isinstance(limits.get("features"), dict) else None,
                external_ref=external_ref,
                status=status,
            )
            counts["applied"] += 1
        except ValueError:
            counts["errors"] += 1
    for staff in snapshot.get("staff") or []:
        email = str(staff.get("email") or "").strip().lower()
        display_name = str(staff.get("display_name") or "").strip()[:120]
        if not email or "@" not in email:
            continue
        existing = store.find_user(email)
        if existing and existing.get("status") == "approved" and existing.get("role") in {
            "admin", "tenant_admin", "employee", "installer"
        }:
            continue
        username = email.split("@", 1)[0].strip().lower()[:128]
        if not username:
            continue
        store.ensure_user(
            "innerchispa", username, email=email,
            display_name=display_name or username, role="installer", status="approved",
        )
        counts["staff_ensured"] += 1
    return counts


def main() -> int:
    ssh_target = os.getenv("INNEROS_HUB_SYNC_SSH_TARGET", "root@45.32.171.62").strip()
    db_path = os.getenv(
        "INNEROS_RALFI_SYNC_DB_PATH",
        str(Path.home() / ".local/state/inneros-ralfi-production/tenants.sqlite3"),
    ).strip()
    protected = {
        item.strip()
        for item in os.getenv("INNEROS_RALFI_SYNC_PROTECTED_TENANTS", "innerchispa").split(",")
        if item.strip()
    }
    try:
        snapshot = fetch_hub_snapshot(ssh_target)
        store = TenantStore(Path(db_path))
        counts = apply_snapshot(store, snapshot, protected)
    except Exception:
        print(json.dumps({"ok": False, "error": "hub_ralfi_sync_failed"}), flush=True)
        return 1
    print(json.dumps({"ok": True, **counts}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
