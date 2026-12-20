import tempfile
import unittest
from pathlib import Path

from scripts.oauth_trial_hub_sync import collect_verified_guests
from service.tenant_store import TenantStore


class OAuthTrialHubSyncTests(unittest.TestCase):
    def test_collects_only_approved_real_guest_emails_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tenants.sqlite3"
            store = TenantStore(path)
            store.ensure_user("g1", "guest_a", email="person@gmail.com",
                              display_name="Person A", role="guest", status="approved")
            store.ensure_user("g2", "guest_dup", email="PERSON@gmail.com",
                              display_name="Person A duplicate", role="guest", status="approved")
            store.ensure_user("g1", "guest_bad", email="qa@example.invalid",
                              display_name="QA", role="guest", status="approved")
            store.ensure_user("g1", "guest_pending", email="pending@gmail.com",
                              display_name="Pending", role="guest", status="pending")
            store.ensure_user("innerchispa", "employee", email="employee@gmail.com",
                              display_name="Employee", role="employee", status="approved")
            rows = collect_verified_guests(path)
            self.assertEqual(rows, [{"email": "person@gmail.com", "display_name": "Person A"}])


if __name__ == "__main__":
    unittest.main()
