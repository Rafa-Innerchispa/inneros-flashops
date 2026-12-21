import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from service import auth
from service import live_app
from service.inneros_identity import GoogleIdentity, InnerOSIdentity
from service.surface import capabilities, is_judge
from service.tenant_store import TenantStore


class SurfaceTests(unittest.TestCase):
    def test_judge_default(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(is_judge())
            caps = capabilities()
            self.assertFalse(caps["mcp_inneros"])
            self.assertFalse(caps["oauth_memory"])

    def test_live_workspace_defaults_to_english_with_spanish_toggle(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "static" / "live.html").read_text(encoding="utf-8")
        js = (root / "static" / "live.js").read_text(encoding="utf-8")
        self.assertIn('<html lang="en">', html)
        self.assertIn('id="language" type="button" aria-label="Switch to Spanish">ES</button>', html)
        self.assertIn('let lang="en"', js)
        self.assertIn('localStorage.getItem("ralfi.lang")', js)
        self.assertIn('localStorage.setItem("ralfi.lang",lang)', js)

    def test_live_workspace_has_optional_real_outcome_measurement(self):
        root = Path(__file__).resolve().parents[1]
        js = (root / "static" / "live.js").read_text(encoding="utf-8")
        css = (root / "static" / "live.css").read_text(encoding="utf-8")
        self.assertIn('"/api/live/outcomes"', js)
        self.assertIn("outcomeAlreadyPrompted(conversationId)", js)
        self.assertIn("showOutcomePrompt(pending,prompt,conversationId)", js)
        self.assertIn("outcomeTitle", js)
        self.assertIn(".outcome-card", css)

    def test_live_workspace_has_bounded_contifico_invoice_flow(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "static" / "live.html").read_text(encoding="utf-8")
        js = (root / "static" / "live.js").read_text(encoding="utf-8")
        css = (root / "static" / "live.css").read_text(encoding="utf-8")
        for node in ("invoicePanel", "invoiceParse", "invoiceSearch", "invoicePreview", "invoiceCreate"):
            self.assertIn(f'id="{node}"', html)
        for endpoint in ("/api/live/invoice/parse", "/api/live/invoice/customers",
                         "/api/live/invoice/items", "/api/live/invoice/draft"):
            self.assertIn(endpoint, js)
        self.assertIn("isInvoiceIntent(rawPrompt)", js)
        self.assertIn('document_type:"COT"', js)
        self.assertIn(".invoice-panel", css)


class TenantStoreTests(unittest.TestCase):
    def test_conversation_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = TenantStore(Path(tmp) / "t.db")
            store.ensure_user("user_admin", "admin", display_name="Admin")
            conv = store.create_conversation("user_admin", "admin", "Test")
            store.append_message(conv["id"], "user_admin", "admin", "user", "hola")
            store.append_message(conv["id"], "user_admin", "admin", "assistant", "hola!")
            msgs = store.get_messages(conv["id"], "user_admin", "admin")
            self.assertEqual(len(msgs), 2)
            self.assertEqual(msgs[0]["content"], "hola")

    def test_user_reported_outcome_is_tenant_scoped_and_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = TenantStore(Path(tmp) / "t.db")
            store.ensure_tenant("thships", "ThShips", "company")
            store.ensure_user("thships", "operador", role="employee")
            store.ensure_user("other", "otro", role="employee")
            conv = store.create_conversation("thships", "operador", "Facturas")
            saved = store.record_outcome(
                "thships", "operador", task_label="Factura Contifico manual",
                before_minutes=18, after_minutes=4.5, conversation_id=conv["id"],
            )
            self.assertEqual(saved["saved_minutes"], 13.5)
            self.assertEqual(saved["task_label"], "Factura Contifico manual")
            with self.assertRaises(KeyError):
                store.record_outcome(
                    "thships", "operador", task_label="Ajeno",
                    before_minutes=10, after_minutes=2, conversation_id=conv["id"] + "-x",
                )
            with self.assertRaises(ValueError):
                store.record_outcome(
                    "thships", "operador", task_label="", before_minutes=10, after_minutes=2,
                )
            with self.assertRaises(ValueError):
                store.record_outcome(
                    "thships", "operador", task_label="Rango", before_minutes=20000, after_minutes=2,
                )
            with self.assertRaises(ValueError):
                store.record_outcome(
                    "other", "missing", task_label="No existe", before_minutes=10, after_minutes=2,
                )

    def test_admin_employee_guest_roles_and_assigned_files(self):
        env = {
            "RALFI_ADMIN_EMAILS": "admin@example.test,owner@example.test",
            "RALFI_ADMIN_USERNAMES": "admin,owner",
            "RALFI_ADMIN_TENANT": "innerchispa",
        }
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, env, clear=False):
            store = TenantStore(Path(tmp) / "t.db")
            admin = store.resolve_login_user(provider="Google", email="admin@example.test",
                                              username="admin@example.test", display_name="Admin")
            self.assertEqual(admin["role"], "admin")
            self.assertEqual(admin["tenant_id"], "innerchispa")
            self.assertTrue(admin["memory_allowed"])

            store.ensure_tenant("acme", "Acme", "company")
            store.ensure_user("acme", "empleado1", email="emp@acme.test",
                              display_name="Empleado", role="employee", status="approved")
            employee = store.resolve_login_user(provider="Google", email="emp@acme.test",
                                                 username="emp@acme.test")
            self.assertEqual(employee["role"], "employee")
            self.assertEqual(employee["tenant_id"], "acme")
            guest = store.resolve_login_user(provider="Google", email="otro@gmail.com",
                                              username="otro@gmail.com")
            self.assertEqual(guest["role"], "guest")
            self.assertFalse(guest["memory_allowed"])

            company_file = store.store_file(
                "acme", "admin1", name="manual.pdf", kind="PDF", mime="application/pdf",
                chars=5, truncated=False, text="manual secreto")
            other_file = store.store_file(
                "acme", "admin1", name="privado.txt", kind="Texto", mime="text/plain",
                chars=6, truncated=False, text="no asignado")
            self.assertEqual(store.list_files_for_user(employee), [])
            store.assign_file(company_file["id"], ["empleado1"], "admin1")
            names = [row["name"] for row in store.list_files_for_user(employee)]
            self.assertEqual(names, ["manual.pdf"])
            self.assertTrue(store.can_access_file(employee, store.get_file(company_file["id"])))
            self.assertFalse(store.can_access_file(employee, store.get_file(other_file["id"])))
            self.assertEqual(store.list_files_for_user(guest), [])
            self.assertTrue(store.can_access_file(admin, store.get_file(other_file["id"])))

    def test_projects_group_conversations_and_auto_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = TenantStore(Path(tmp) / "t.db")
            store.ensure_tenant("isckcon", "ISKCON", "company")
            store.ensure_user("isckcon", "equipo1", role="employee", status="approved")
            project = store.create_project("isckcon", "equipo1", "Proyecto Kirtan", "Organizar actividades")
            self.assertEqual(project["name"], "Proyecto Kirtan")
            conv = store.create_conversation(
                "isckcon", "equipo1", "Nueva conversación", project_id=project["id"]
            )
            store.append_message(
                conv["id"], "isckcon", "equipo1", "user",
                "Necesitamos organizar el próximo festival de Kirtan",
            )
            store.append_message(
                conv["id"], "isckcon", "equipo1", "assistant", "Propongo tres pasos."
            )
            conversations = store.list_conversations_filtered(
                "isckcon", "equipo1", project_id=project["id"]
            )
            self.assertEqual(len(conversations), 1)
            self.assertEqual(conversations[0]["project_id"], project["id"])
            self.assertEqual(conversations[0]["message_count"], 2)
            self.assertIn("festival de Kirtan", conversations[0]["title"])
            projects = store.list_projects("isckcon")
            self.assertEqual(projects[0]["conversation_count"], 1)
            with self.assertRaises(ValueError):
                store.create_conversation("isckcon", "equipo1", project_id="proj_missing")

    def test_second_brain_tenant_factory_is_idempotent_and_isolated(self):
        env = {
            "RALFI_ADMIN_EMAILS": "admin@example.test",
            "RALFI_ADMIN_USERNAMES": "admin",
            "RALFI_ADMIN_TENANT": "innerchispa",
        }
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, env, clear=False):
            store = TenantStore(Path(tmp) / "t.db")
            first = store.provision_second_brain_tenant(
                name="Acme Second Brain",
                owner_email="owner@acme.test",
                owner_name="Owner Acme",
                tenant_id="acme-sb",
                plan_id="second_brain_team",
                nexus_monthly_limit=1500,
                local_monthly_limit=300,
                storage_mb=5120,
                external_ref="commerce:sub_123",
            )
            self.assertEqual(first["tenant"]["tenant_id"], "acme-sb")
            self.assertEqual(first["owner"]["role"], "tenant_admin")
            self.assertEqual(first["entitlements"]["plan_id"], "second_brain_team")
            self.assertEqual(first["entitlements"]["nexus_monthly_limit"], 1500)

            again = store.provision_second_brain_tenant(
                name="Acme Second Brain",
                owner_email="owner@acme.test",
                external_ref="commerce:sub_123",
            )
            self.assertEqual(again["tenant"]["tenant_id"], "acme-sb")
            self.assertEqual(len([t for t in store.list_tenants() if t["tenant_id"] == "acme-sb"]), 1)

            owner = store.resolve_login_user(
                provider="Google", email="owner@acme.test", username="owner@acme.test"
            )
            self.assertEqual(owner["role"], "tenant_admin")
            self.assertEqual(owner["tenant_id"], "acme-sb")
            self.assertFalse(owner["is_admin"])
            self.assertFalse(owner["mcp_allowed"])
            self.assertEqual(owner["entitlements"]["nexus_monthly_limit"], 1500)

            outsider = store.resolve_login_user(
                provider="Google", email="outsider@example.test", username="outsider@example.test"
            )
            self.assertEqual(outsider["role"], "guest")
            self.assertNotEqual(outsider["tenant_id"], "acme-sb")

            admin = store.resolve_login_user(
                provider="Google", email="admin@example.test", username="admin"
            )
            self.assertTrue(admin["is_admin"])
            self.assertEqual(admin["tenant_id"], "innerchispa")

    def test_media_extensions_are_production_only(self):
        self.assertIn(".png", live_app.PRODUCTION_FILE_EXTENSIONS)
        self.assertIn(".mp4", live_app.PRODUCTION_FILE_EXTENSIONS)
        self.assertNotIn(".png", live_app.JUDGE_FILE_EXTENSIONS)
        self.assertNotIn(".mp4", live_app.JUDGE_FILE_EXTENSIONS)

    def test_mcp_admin_uses_server_owner_token(self):
        env = {
            "RALFI_ADMIN_EMAILS": "admin@example.test",
            "RALFI_ADMIN_USERNAMES": "admin",
            "RALFI_ADMIN_TENANT": "innerchispa",
            "FLASHOPS_MCP_ENABLED": "1",
        }
        with tempfile.TemporaryDirectory() as tmp:
            token_file = Path(tmp) / "mcp_owner.key"
            token_file.write_text("server-owner-token", encoding="utf-8")
            env["RALFI_MCP_OWNER_TOKEN_FILE"] = str(token_file)
            with mock.patch.dict(os.environ, env, clear=False):
                store = TenantStore(Path(tmp) / "t.db")
                google_admin = store.resolve_login_user(
                    provider="Google", email="admin@example.test", username="admin@example.test"
                )
                inner_admin = store.resolve_login_user(
                    provider="InnerOS", email="admin@example.test", username="admin"
                )
                self.assertTrue(google_admin["mcp_allowed"])
                self.assertTrue(inner_admin["mcp_allowed"])
                self.assertEqual(
                    live_app._mcp_token_for({"user": google_admin, "token": "google-token"}),
                    "server-owner-token",
                )
                self.assertIsNone(
                    live_app._mcp_token_for({
                        "user": {"is_admin": False, "provider": "Google"},
                        "token": "google-token",
                    })
                )
                self.assertEqual(
                    live_app._mcp_token_for({
                        "user": {"is_admin": False, "provider": "InnerOS"},
                        "token": "inneros-user-token",
                    }),
                    "inneros-user-token",
                )


class ProductionIdentityTests(unittest.TestCase):
    def test_google_begin_uses_pkce_and_configured_redirect(self):
        env = {
            "FLASHOPS_SESSION_SECRET": "s" * 40,
            "FLASHOPS_GOOGLE_CLIENT_ID": "google-client",
            "FLASHOPS_GOOGLE_CLIENT_SECRET": "google-secret",
            "FLASHOPS_GOOGLE_REDIRECT_URI": "https://ralfi.pcdoctor.ai/api/auth/google/callback",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            url, cookie = GoogleIdentity().begin()
        self.assertIn("accounts.google.com/o/oauth2/v2/auth", url)
        self.assertIn("client_id=google-client", url)
        self.assertIn("code_challenge_method=S256", url)
        self.assertIn("ralfi.pcdoctor.ai", url)
        self.assertIn("flashops_oauth_flow=", cookie)

    def test_inneros_exchange_maps_admin_role(self):
        env = {
            "FLASHOPS_OIDC_CLIENT_ID": "cid",
            "FLASHOPS_OIDC_REDIRECT_URI": "https://ralfi.pcdoctor.ai/api/auth/callback",
            "FLASHOPS_INNERAUTH_INTERNAL_URL": "http://127.0.0.1:8103",
            "RALFI_ADMIN_EMAILS": "admin@example.test",
            "RALFI_ADMIN_USERNAMES": "admin",
            "RALFI_ADMIN_TENANT": "innerchispa",
        }
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, env, clear=False):
            store = TenantStore(Path(tmp) / "t.db")
            identity = InnerOSIdentity(store)
            responses = [
                {"access_token": "tok", "expires_in": 900},
                {"sub": "user_admin", "preferred_username": "admin", "name": "Admin",
                 "email": "admin@example.test", "scopes": ["ralfia:read", "ralfia:memory:read"]},
            ]
            with mock.patch.object(InnerOSIdentity, "_json", side_effect=responses):
                profile = identity.exchange("code", "state", verifier="verifier")
        self.assertEqual(profile["user"]["role"], "admin")
        self.assertEqual(profile["user"]["tenant_id"], "innerchispa")
        self.assertTrue(profile["user"]["memory_allowed"])

    def test_google_exchange_requires_verified_email_and_maps_admin(self):
        env = {
            "FLASHOPS_GOOGLE_CLIENT_ID": "gid",
            "FLASHOPS_GOOGLE_CLIENT_SECRET": "gsecret",
            "FLASHOPS_GOOGLE_REDIRECT_URI": "https://ralfi.pcdoctor.ai/api/auth/google/callback",
            "RALFI_ADMIN_EMAILS": "owner@example.test",
            "RALFI_ADMIN_USERNAMES": "owner",
            "RALFI_ADMIN_TENANT": "innerchispa",
        }
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, env, clear=False):
            store = TenantStore(Path(tmp) / "t.db")
            identity = GoogleIdentity(store)
            responses = [
                {"access_token": "gtok", "expires_in": 3600},
                {"email": "owner@example.test", "email_verified": True, "name": "Owner", "sub": "g-1"},
            ]
            with mock.patch.object(GoogleIdentity, "_json", side_effect=responses):
                profile = identity.exchange("code", "state", verifier="verifier")
            self.assertEqual(profile["user"]["role"], "admin")
            self.assertEqual(profile["user"]["tenant_id"], "innerchispa")
            with mock.patch.object(GoogleIdentity, "_json",
                                   side_effect=[{"access_token": "gtok"},
                                                {"email": "x@example.com", "email_verified": False}]):
                with self.assertRaises(auth.AuthError):
                    identity.exchange("code", "state", verifier="verifier")


class NexusCatalogTests(unittest.TestCase):
    def test_judge_defaults_to_nexus_auto_and_admin_sees_all_models(self):
        env = {"FLASHOPS_NEXUS_ENABLED": "1", "FIREWORKS_API_KEY": "test-nexus-key"}
        with mock.patch.dict(os.environ, env, clear=False):
            judge_ids = [m["id"] for m in live_app.public_models(None)]
            admin_ids = [m["id"] for m in live_app.public_models({"is_admin": True})]
            employee_ids = [m["id"] for m in live_app.public_models({"is_admin": False})]
            self.assertIn("nexus-auto", judge_ids)
            self.assertNotIn("accounts/fireworks/models/glm-5p3-flash", judge_ids)
            self.assertIn("accounts/fireworks/models/glm-5p3-flash", admin_ids)
            self.assertGreaterEqual(len([i for i in admin_ids if i.startswith("accounts/fireworks/")]), 29)
            self.assertIn("nexus-auto", employee_ids)
            self.assertNotIn("accounts/fireworks/models/glm-5p3-flash", employee_ids)
            self.assertEqual(live_app.default_model(None), "nexus-auto")
            self.assertEqual(live_app.default_model({"is_admin": True}), "nexus-auto")
            self.assertEqual(
                live_app.default_model({"is_admin": False, "role": "tenant_admin"}),
                "nexus-auto",
            )
            self.assertEqual(live_app.default_model({"is_admin": False}), "auto")

    def test_inneros_identity_fallback_never_grants_admin(self):
        env = {
            "FLASHOPS_OIDC_CLIENT_ID": "cid",
            "FLASHOPS_OIDC_REDIRECT_URI": "https://ralfi.pcdoctor.ai/api/auth/callback",
            "FLASHOPS_INNERAUTH_INTERNAL_URL": "http://127.0.0.1:8103",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            identity = InnerOSIdentity(resolver=None)
            responses = [
                {"access_token": "tok", "expires_in": 900},
                {"sub": "user_admin", "preferred_username": "admin", "name": "Admin",
                 "email": "admin@example.test", "scopes": ["ralfia:read", "ralfia:memory:read"]},
            ]
            with mock.patch.object(InnerOSIdentity, "_json", side_effect=responses):
                profile = identity.exchange("code", "state", verifier="verifier")
        self.assertEqual(profile["user"]["role"], "user")
        self.assertFalse(profile["user"]["is_admin"])

    def test_manager_rejects_admin_only_model_for_non_admin(self):
        env = {"FLASHOPS_NEXUS_ENABLED": "1", "FIREWORKS_API_KEY": "test-nexus-key"}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, env, clear=False):
            manager = live_app.LiveManager(Path(tmp) / "q.sqlite3")
            with self.assertRaises(live_app.Denied) as caught:
                manager.submit(
                    "owner", "test", "es", "127.0.0.1",
                    model_id="accounts/fireworks/models/glm-5p3-flash",
                    identity_profile={"user": {"is_admin": False}},
                )
        self.assertEqual(caught.exception.status, 403)
        self.assertEqual(caught.exception.code, "model_not_allowed")

    def test_public_demo_has_per_visitor_nexus_quota(self):
        env = {
            "FLASHOPS_NEXUS_ENABLED": "1",
            "FIREWORKS_API_KEY": "test-nexus-key",
            "FLASHOPS_NEXUS_IP_HOURLY_CAP": "5",
            "FLASHOPS_NEXUS_IP_DAILY_CAP": "15",
            "FLASHOPS_NEXUS_HOURLY_CAP": "20",
            "FLASHOPS_NEXUS_DAILY_CAP": "100",
        }
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, env, clear=False):
            manager = live_app.LiveManager(Path(tmp) / "q.sqlite3")
            for _ in range(5):
                manager._reserve_nexus("203.0.113.10")
            with self.assertRaises(live_app.Denied) as caught:
                manager._reserve_nexus("203.0.113.10")
            self.assertEqual(caught.exception.status, 429)
            self.assertEqual(caught.exception.code, "nexus_quota")
            # Another visitor still gets the basic public demo allowance.
            manager._reserve_nexus("203.0.113.11")
