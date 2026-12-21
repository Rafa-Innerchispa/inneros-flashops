#!/usr/bin/env python3
"""Vultr-local Hub -> Ralfi cloud standby entitlement sync (no Intel dependency)."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

from scripts.hub_ralfi_sync import apply_snapshot
from service.tenant_store import TenantStore

HUB_DB = os.getenv("INNEROS_HUB_LOCAL_DB", "/var/lib/inneros-tenant-hub/tenant_hub.db")
RALFI_DB = os.getenv("INNEROS_RALFI_CLOUD_DB", "/var/lib/inneros-ralfi-cloud/tenants.sqlite3")


def local_snapshot(db: str) -> dict:
    c = sqlite3.connect("file:" + db + "?mode=ro", uri=True); c.row_factory = sqlite3.Row
    try:
        tenants = [dict(r) for r in c.execute("""
          SELECT t.tenant_id,t.name,t.kind,t.status AS tenant_status,e.entitlement_id,
                 e.product_code,e.plan_code,e.status,e.external_ref,e.limits_json
          FROM tenant_entitlements e JOIN tenants t ON t.tenant_id=e.tenant_id
          WHERE e.product_code IN ('second_brain','ralphi_ia') AND e.plan_code NOT LIKE '%trial%'
            AND t.kind <> 'guest' AND t.status='active'""")]
        owners = {}
        for r in c.execute("""SELECT m.tenant_id,u.email,u.display_name,m.role FROM memberships m
          JOIN users u ON u.user_id=m.user_id WHERE m.status='active' AND m.role IN ('owner','admin','tenant_admin')
          ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'tenant_admin' THEN 1 ELSE 2 END,m.created_at"""):
            owners.setdefault(r["tenant_id"], {"email": r["email"], "display_name": r["display_name"]})
        staff = [dict(r) for r in c.execute("""SELECT u.email,u.display_name FROM platform_roles r
          JOIN users u ON u.user_id=r.user_id WHERE r.role='installer' AND r.status='active'
          AND NOT EXISTS (SELECT 1 FROM platform_roles o WHERE o.user_id=u.user_id AND o.role='platform_owner' AND o.status='active')
          ORDER BY u.display_name""")]
        return {"tenants": tenants, "owners": owners, "staff": staff}
    finally:
        c.close()


def main() -> int:
    try:
        snap = local_snapshot(HUB_DB)
        counts = apply_snapshot(TenantStore(Path(RALFI_DB)), snap, {"innerchispa"})
    except Exception:
        print(json.dumps({"ok": False, "error": "cloud_hub_sync_failed"}), flush=True)
        return 1
    print(json.dumps({"ok": True, **counts}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
