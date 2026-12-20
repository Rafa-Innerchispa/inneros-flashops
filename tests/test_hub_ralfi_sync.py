import tempfile
import unittest
from pathlib import Path

from scripts.hub_ralfi_sync import _preferred_entitlement, apply_snapshot
from service.tenant_store import TenantStore


class HubRalfiSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TenantStore(Path(self.temp.name) / "tenants.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def snapshot(self):
        return {
            "tenants": [
                {
                    "tenant_id": "trial_buyer", "name": "Buyer Personal", "kind": "trial",
                    "entitlement_id": "ent_buyer", "product_code": "second_brain",
                    "plan_code": "personal", "status": "active",
                    "external_ref": "commerce:ent_buyer",
                    "limits_json": '{"nexus_monthly_limit":2,"local_monthly_limit":1,"storage_mb":256}',
                },
                {
                    "tenant_id": "trial_suspended", "name": "Suspended Buyer", "kind": "trial",
                    "entitlement_id": "ent_suspended", "product_code": "second_brain",
                    "plan_code": "personal", "status": "suspended",
                    "external_ref": "commerce:ent_suspended", "limits_json": "{}",
                },
                {
                    "tenant_id": "innerchispa", "name": "InnerChispa", "kind": "company",
                    "entitlement_id": "ent_internal", "product_code": "second_brain",
                    "plan_code": "internal", "status": "active",
                    "external_ref": "internal", "limits_json": "{}",
                },
                {
                    "tenant_id": "guest_trial_1", "name": "Invitado", "kind": "guest",
                    "entitlement_id": "ent_guest", "product_code": "ralphi_ia",
                    "plan_code": "guest_trial", "status": "trial",
                    "external_ref": "", "limits_json": "{}",
                },
            ],
            "owners": {
                "trial_buyer": {"email": "buyer@example.test", "display_name": "Buyer"},
                "trial_suspended": {"email": "suspended@example.test", "display_name": "Suspended"},
                "innerchispa": {"email": "owner@innerchispa.test", "display_name": "Owner"},
            },
            "staff": [
                {"email": "installer@example.test", "display_name": "Installer"},
                {"email": "suspended@example.test", "display_name": "Suspended"},
            ],
        }

    def test_second_brain_is_preferred(self):
        rows = [
            {"product_code": "ralphi_ia", "plan_code": "pro"},
            {"product_code": "second_brain", "plan_code": "personal"},
        ]
        self.assertEqual(_preferred_entitlement(rows)["product_code"], "second_brain")

    def test_paid_buyer_upgrades_prior_guest_and_suspension_blocks_access(self):
        buyer_email = "buyer@example.test"
        guest = self.store.resolve_login_user(provider="Google", email=buyer_email,
                                               username=buyer_email)
        self.assertEqual(guest["role"], "guest")
        counts = apply_snapshot(self.store, self.snapshot(), protected={"innerchispa"})
        self.assertEqual(counts, {"hub_tenants": 2, "applied": 2, "skipped": 0,
                                   "errors": 0, "staff_ensured": 1})
        upgraded = self.store.resolve_login_user(provider="Google", email=buyer_email,
                                                  username=buyer_email)
        self.assertEqual((upgraded["role"], upgraded["tenant_id"]),
                         ("tenant_admin", "trial_buyer"))
        entitlements = upgraded["entitlements"]
        self.assertEqual(entitlements["status"], "active")
        self.assertEqual(entitlements["nexus_monthly_limit"], 2)
        self.assertEqual(entitlements["local_monthly_limit"], 1)
        self.assertEqual(entitlements["storage_mb"], 256)

        suspended_email = "suspended@example.test"
        suspended = self.store.resolve_login_user(provider="Google", email=suspended_email,
                                                   username=suspended_email)
        self.assertEqual(suspended["role"], "guest")
        self.assertNotEqual(suspended["tenant_id"], "trial_suspended")
        self.assertIsNone(self.store.get_entitlements("innerchispa"))
        installer = self.store.resolve_login_user(
            provider="Google", email="installer@example.test", username="installer@example.test")
        self.assertEqual((installer["role"], installer["tenant_id"]),
                         ("installer", "innerchispa"))
        self.assertFalse(installer["memory_allowed"])
        self.assertFalse(installer["mcp_allowed"])

        again = apply_snapshot(self.store, self.snapshot(), protected={"innerchispa"})
        self.assertEqual(again["applied"], 2)
        self.assertEqual(len([t for t in self.store.list_tenants()
                               if t["tenant_id"] == "trial_buyer"]), 1)


if __name__ == "__main__":
    unittest.main()
