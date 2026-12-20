import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from service import live_app
from service.tenant_store import TenantStore


def fake_infer(prompt, language, context="", model_id="auto", history=None,
               file_context="", persona_context=""):
    return {
        "text": "test reply", "tokens_out": 3, "latency_ms": 2,
        "tokens_per_second": 1500, "model": "test stub, not measured inference",
        "model_id": "qwen3-coder-30b" if model_id == "auto" else model_id,
        "model_badge": "test", "provider_calls_cloud": 0,
        "provider_spend_usd": 0, "truncated": False,
    }


def wait(manager, owner, row):
    for _ in range(150):
        result = manager.get(row["id"], owner)
        if result["status"] in ("completed", "failed"):
            return result
        time.sleep(.01)
    raise AssertionError("fake worker did not complete")


class EntitlementEnforcementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = TenantStore(self.root / "tenants.sqlite3")
        self.env = {
            "RALFI_ADMIN_EMAILS": "owner@innerchispa.test",
            "RALFI_ADMIN_USERNAMES": "owner",
            "RALFI_ADMIN_TENANT": "innerchispa",
            "RALFI_TRIAL_DAILY_MESSAGES": "2",
        }
        self.env_patch = mock.patch.dict(os.environ, self.env, clear=False)
        self.env_patch.start()

    def tearDown(self):
        self.env_patch.stop()
        self.temp.cleanup()

    def provision(self, **overrides):
        values = dict(
            name="Acme Second Brain", owner_email="owner@acme.test",
            owner_name="Owner Acme", tenant_id="acme-sb",
            plan_id="second_brain_team", nexus_monthly_limit=2,
            local_monthly_limit=1, external_ref="commerce:sub_acme",
        )
        values.update(overrides)
        return self.store.provision_second_brain_tenant(**values)

    def test_active_entitlement_required_for_tenant_login_and_installer_is_limited(self):
        self.provision()
        owner = self.store.resolve_login_user(
            provider="Google", email="owner@acme.test", username="owner@acme.test")
        self.assertEqual((owner["role"], owner["tenant_id"]), ("tenant_admin", "acme-sb"))
        self.assertEqual(owner["entitlements"]["status"], "active")

        self.store.ensure_user(
            "acme-sb", "inst1", email="inst@acme.test", display_name="Installer",
            role="installer", status="approved")
        installer = self.store.resolve_login_user(
            provider="Google", email="inst@acme.test", username="inst@acme.test")
        self.assertEqual((installer["role"], installer["tenant_id"]), ("installer", "acme-sb"))
        self.assertFalse(installer["is_admin"])
        self.assertFalse(installer["memory_allowed"])
        file_row = self.store.store_file(
            "acme-sb", "owner@acme.test", name="manual.pdf", kind="PDF",
            mime="application/pdf", chars=4, truncated=False, text="safe")
        self.store.assign_file(file_row["id"], ["inst1"], "owner@acme.test")
        self.assertTrue(self.store.can_access_file(installer, self.store.get_file(file_row["id"])))

        self.store.set_tenant_entitlements("acme-sb", status="suspended")
        for email in ("owner@acme.test", "inst@acme.test"):
            blocked = self.store.resolve_login_user(
                provider="Google", email=email, username=email)
            self.assertEqual(blocked["role"], "guest")
            self.assertNotEqual(blocked["tenant_id"], "acme-sb")
            self.assertFalse(self.store.can_access_file(blocked, file_row))

        self.store.set_tenant_entitlements("acme-sb", status="active")
        restored = self.store.resolve_login_user(
            provider="Google", email="owner@acme.test", username="owner@acme.test")
        self.assertEqual((restored["role"], restored["tenant_id"]), ("tenant_admin", "acme-sb"))

    def test_prior_guest_login_upgrades_to_tenant_admin_after_purchase(self):
        buyer_email = "buyer@example.test"
        guest = self.store.resolve_login_user(
            provider="Google", email=buyer_email, username=buyer_email)
        self.assertEqual(guest["role"], "guest")
        self.assertNotEqual(guest["tenant_id"], "paid-tenant")
        self.provision(
            owner_email=buyer_email, owner_name="Buyer",
            tenant_id="paid-tenant", plan_id="second_brain_personal",
        )
        upgraded = self.store.resolve_login_user(
            provider="Google", email=buyer_email, username=buyer_email)
        self.assertEqual((upgraded["role"], upgraded["tenant_id"]),
                         ("tenant_admin", "paid-tenant"))
        self.assertTrue(upgraded["entitlements"]["status"] == "active")

        self.store.provision_second_brain_tenant(
            name="Suspended Buyer", owner_email=buyer_email,
            tenant_id="paid-tenant", plan_id="second_brain_personal",
            external_ref="commerce:sub_suspended", status="suspended",
        )
        self.assertEqual(
            self.store.get_entitlements("paid-tenant")["status"], "suspended")

    def test_paid_local_monthly_limit_is_persistent_and_live_suspension_blocks_cached_session(self):
        self.provision(local_monthly_limit=1)
        owner = self.store.resolve_login_user(
            provider="Google", email="owner@acme.test", username="owner@acme.test")
        manager = live_app.LiveManager(self.root / "quota.sqlite3", fake_infer, tenants=self.store)
        session = manager.session()
        profile = {"user": owner}
        first = wait(manager, session, manager.submit(
            session, "primera", "es", "203.0.113.1", model_id="auto", identity_profile=profile))
        self.assertEqual(first["status"], "completed")

        with self.assertRaises(live_app.Denied) as caught:
            manager.submit(session, "segunda", "es", "203.0.113.2", model_id="auto", identity_profile=profile)
        self.assertEqual((caught.exception.status, caught.exception.code), (429, "tenant_quota"))

        restarted = live_app.LiveManager(self.root / "quota.sqlite3", fake_infer, tenants=self.store)
        restarted_session = restarted.session()
        with self.assertRaises(live_app.Denied) as caught:
            restarted.submit(restarted_session, "tercera", "es", "203.0.113.3",
                             model_id="auto", identity_profile=profile)
        self.assertEqual(caught.exception.code, "tenant_quota")

        self.store.set_tenant_entitlements("acme-sb", status="suspended")
        with self.assertRaises(live_app.Denied) as caught:
            restarted.submit(restarted_session, "suspendida", "es", "203.0.113.4",
                             model_id="auto", identity_profile=profile)
        self.assertEqual((caught.exception.status, caught.exception.code), (403, "entitlement_inactive"))

    def test_paid_nexus_and_local_lanes_have_independent_limits(self):
        self.provision(nexus_monthly_limit=1, local_monthly_limit=1)
        owner = self.store.resolve_login_user(
            provider="Google", email="owner@acme.test", username="owner@acme.test")
        manager = live_app.LiveManager(self.root / "quota.sqlite3", fake_infer, tenants=self.store)
        nexus_key = manager._entitlement_window(owner, "nexus")
        manager._commit_usage(nexus_key)
        with self.assertRaises(live_app.Denied) as caught:
            manager._entitlement_window(owner, "nexus")
        self.assertEqual(caught.exception.code, "nexus_quota")
        local_key = manager._entitlement_window(owner, "local")
        self.assertNotEqual(local_key, nexus_key)
        manager._commit_usage(local_key)
        with self.assertRaises(live_app.Denied) as caught:
            manager._entitlement_window(owner, "local")
        self.assertEqual(caught.exception.code, "tenant_quota")

    def test_guest_trial_daily_allowance_is_enforced_without_company_access(self):
        self.provision()
        guest = self.store.resolve_login_user(
            provider="Google", email="stranger@example.test", username="stranger@example.test")
        self.assertEqual(guest["role"], "guest")
        self.assertNotIn("entitlements", guest)
        manager = live_app.LiveManager(self.root / "quota.sqlite3", fake_infer, tenants=self.store)
        session = manager.session()
        for index in range(2):
            row = wait(manager, session, manager.submit(
                session, f"prueba {index}", "es", f"198.51.100.{index + 1}",
                model_id="auto", identity_profile={"user": guest}))
            self.assertEqual(row["status"], "completed")
        with self.assertRaises(live_app.Denied) as caught:
            manager.submit(session, "prueba extra", "es", "198.51.100.9",
                           model_id="auto", identity_profile={"user": guest})
        self.assertEqual((caught.exception.status, caught.exception.code), (429, "trial_daily_limit"))
        restarted = live_app.LiveManager(self.root / "quota.sqlite3", fake_infer, tenants=self.store)
        with self.assertRaises(live_app.Denied) as caught:
            restarted.submit(restarted.session(), "otra", "es", "198.51.100.10",
                             model_id="auto", identity_profile={"user": guest})
        self.assertEqual(caught.exception.code, "trial_daily_limit")

    def test_zero_limit_denies_and_owner_admin_bypasses(self):
        self.provision(local_monthly_limit=0)
        owner = self.store.resolve_login_user(
            provider="Google", email="owner@acme.test", username="owner@acme.test")
        manager = live_app.LiveManager(self.root / "quota.sqlite3", fake_infer, tenants=self.store)
        with self.assertRaises(live_app.Denied) as caught:
            manager._entitlement_window(owner, "local")
        self.assertEqual(caught.exception.code, "tenant_quota")
        admin = self.store.resolve_login_user(
            provider="Google", email="owner@innerchispa.test", username="owner")
        self.assertTrue(admin["is_admin"])
        self.assertIsNone(manager._entitlement_window(admin, "local"))
        self.assertIsNone(manager._entitlement_window(admin, "nexus"))


if __name__ == "__main__":
    unittest.main()
