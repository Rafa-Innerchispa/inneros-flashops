import http.client
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from service import auth
from service import live_app
from service.inneros_identity import InnerOSIdentity
from service.showcase import LimitedServer
from service.tenant_store import TenantStore


def fake_infer(prompt, language, context="", model_id="auto", history=None,
               file_context="", persona_context=""):
    return {"text": "test reply", "tokens_out": 3, "latency_ms": 2,
            "tokens_per_second": 1500, "model": "test stub, not measured inference",
            "model_id": "qwen3-coder-30b" if model_id == "auto" else model_id,
            "model_badge": "test", "provider_calls_cloud": 0, "provider_spend_usd": 0,
            "truncated": False}


class FakeIdentity:
    def __init__(self):
        self.profiles = {}

    def begin(self):
        return ("https://auth.pcdoctor.ai/authorize?state=test",
                "flashops_oauth_flow=fake; Path=/api/auth; HttpOnly; SameSite=Lax; Secure")

    def finish(self, code, state, headers, owner):
        if code != "good" or state != "ok":
            raise auth.AuthError("oauth_browser_binding_failed", 400)
        self.profiles[owner] = {
            "token": "PRIVATE_ACCESS_TOKEN",
            "expires": time.time() + 600,
            "user": {"name": "Rafael", "username": "rafagye", "provider": "InnerOS",
                     "memory_allowed": True},
        }

    def profile(self, owner):
        return self.profiles.get(owner)

    def status(self, owner):
        profile = self.profile(owner)
        return {"configured": True, "authenticated": bool(profile),
                "user": profile["user"] if profile else None}

    def logout(self, owner):
        self.profiles.pop(owner, None)


class InnerOSIdentityTests(unittest.TestCase):
    def test_begin_uses_innerauth_public_url_and_memory_scopes(self):
        env = {
            "FLASHOPS_SESSION_SECRET": "s" * 40,
            "FLASHOPS_OIDC_CLIENT_ID": "flashops-client",
            "FLASHOPS_OIDC_REDIRECT_URI": "https://flashops.pcdoctor.ai/api/auth/callback",
            "FLASHOPS_INNERAUTH_PUBLIC_URL": "https://auth.pcdoctor.ai",
            "FLASHOPS_OIDC_SCOPES": "openid profile email ralfia:read ralfia:memory:read ralfia:private_memory",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            url, cookie = InnerOSIdentity().begin()
        parsed = urlsplit(url)
        query = parse_qs(parsed.query)
        self.assertEqual((parsed.scheme, parsed.netloc, parsed.path),
                         ("https", "auth.pcdoctor.ai", "/authorize"))
        self.assertEqual(query["client_id"], ["flashops-client"])
        self.assertIn("ralfia:memory:read", query["scope"][0])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertIn("flashops_oauth_flow=", cookie)
        self.assertIn("Secure", cookie)

    def test_begin_rejects_untrusted_authorization_base(self):
        env = {
            "FLASHOPS_SESSION_SECRET": "s" * 40,
            "FLASHOPS_OIDC_CLIENT_ID": "flashops-client",
            "FLASHOPS_OIDC_REDIRECT_URI": "https://flashops.pcdoctor.ai/api/auth/callback",
            "FLASHOPS_INNERAUTH_PUBLIC_URL": "https://evil.example",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            with self.assertRaises(auth.AuthError) as exc:
                InnerOSIdentity().begin()
        self.assertEqual(exc.exception.code, "inneros_auth_url_invalid")


class LiveManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.manager = live_app.LiveManager(Path(self.temp.name) / "quota.db", fake_infer)
        self.owner = self.manager.session()

    def tearDown(self):
        self.temp.cleanup()

    def wait(self, row):
        for _ in range(150):
            result = self.manager.get(row["id"], self.owner)
            if result["status"] in ("completed", "failed"):
                return result
            time.sleep(.01)
        self.fail("fake worker did not complete")

    def test_real_lifecycle_code_with_offline_stub(self):
        task = self.wait(self.manager.submit(self.owner, "test", "es", "test-ip"))
        self.assertEqual(task["status"], "completed")
        self.assertEqual([e["stage"] for e in task["events"]],
                         ["accepted", "inference", "validated", "completed"])
        self.assertNotIn("owner", task)
        self.assertNotIn("expires", task)
        self.assertEqual(task["result"]["provider_calls_cloud"], 0)

    def test_other_session_cannot_read_a_task(self):
        row = self.wait(self.manager.submit(self.owner, "test", "es", "a"))
        other = self.manager.session()
        with self.assertRaises(live_app.Denied) as exc:
            self.manager.get(row["id"], other)
        self.assertEqual(exc.exception.status, 404)

    def test_inference_failure_does_not_expose_exception(self):
        self.manager.infer = mock.Mock(side_effect=RuntimeError("private-url secret /home/operator"))
        row = self.wait(self.manager.submit(self.owner, "test", "en", "a"))
        self.assertEqual(row["status"], "failed")
        self.assertNotIn("private-url", json.dumps(row))
        self.assertEqual(row["error"], "local_model_unavailable")
        self.assertIsNone(row["result"])

    def test_single_concurrent_inference(self):
        release = threading.Event()
        self.manager.infer = lambda p, l, *a, **k: (release.wait(2), fake_infer(p, l, *a, **k))[1]
        first = self.manager.submit(self.owner, "first", "es", "a")
        try:
            with self.assertRaises(live_app.Denied) as exc:
                self.manager.submit(self.owner, "second", "es", "b")
            self.assertEqual(exc.exception.code, "local_model_busy")
        finally:
            release.set()
            self.wait(first)

    def test_three_requests_per_ip_per_minute(self):
        for _ in range(3):
            self.wait(self.manager.submit(self.owner, "test", "es", "a"))
        with self.assertRaises(live_app.Denied) as exc:
            self.manager.submit(self.owner, "test", "es", "a")
        self.assertEqual(exc.exception.code, "rate_limit")

    def test_persistent_hourly_quota_survives_new_manager(self):
        self.wait(self.manager.submit(self.owner, "test", "es", "a"))
        period = datetime.now(timezone.utc).strftime("hour:%Y-%m-%dT%H")
        with closing(sqlite3.connect(self.manager.quota_path)) as conn, conn:
            conn.execute("UPDATE quota SET calls=20 WHERE period=?", (period,))
        other = live_app.LiveManager(self.manager.quota_path, fake_infer)
        session = other.session()
        with self.assertRaises(live_app.Denied) as exc:
            other.submit(session, "test", "es", "different-ip")
        self.assertEqual(exc.exception.code, "local_demo_quota")

    def test_no_prompts_or_results_in_quota_db(self):
        self.wait(self.manager.submit(self.owner, "UNIQUE_PRIVATE_INPUT", "es", "a"))
        raw = self.manager.quota_path.read_bytes()
        self.assertNotIn(b"UNIQUE_PRIVATE_INPUT", raw)
        self.assertNotIn(b"test reply", raw)

    def test_input_bounds_and_expiry(self):
        for bad in ("", " " * 3, "x" * 1001, {}, 42):
            with self.assertRaises(live_app.Denied):
                self.manager.submit(self.owner, bad, "es", "a")
        row = self.wait(self.manager.submit(self.owner, "test", "es", "a"))
        self.manager.tasks[row["id"]]["expires"] = 0
        with self.assertRaises(live_app.Denied):
            self.manager.get(row["id"], self.owner)

    def test_local_lane_cannot_be_configured_as_paid_cloud_url(self):
        with mock.patch.dict(os.environ, {"FLASHOPS_LIVE_LOCAL_URL": "https://api.fireworks.ai/v1/chat/completions"}):
            with mock.patch.object(live_app.urllib.request, "urlopen") as call:
                with self.assertRaises(RuntimeError):
                    live_app.local_inference("test", "es")
                call.assert_not_called()

    def test_authenticated_memory_is_explicit_and_emits_source(self):
        def infer(prompt, language, context="", **kwargs):
            result = fake_infer(prompt, language, context=context, **kwargs)
            result["seen_context"] = context
            return result
        self.manager.infer = infer
        row = self.wait(self.manager.submit(
            self.owner, "test", "es", "memory-ip",
            context_loader=lambda: {"context": "authorized private context",
                                    "sources": [{"id": "m1", "title": "Test memory"}],
                                    "backend": "canonical test backend"}))
        self.assertEqual(row["status"], "completed")
        self.assertEqual([e["stage"] for e in row["events"]],
                         ["accepted", "memory", "inference", "validated", "completed"])
        self.assertEqual(row["result"]["seen_context"], "authorized private context")
        self.assertEqual(row["result"]["memory_sources"][0]["id"], "m1")

    def test_failed_memory_loader_never_calls_model(self):
        self.manager.infer = mock.Mock(side_effect=AssertionError("model must not run"))
        row = self.wait(self.manager.submit(
            self.owner, "test", "es", "memory-ip", context_loader=mock.Mock(side_effect=RuntimeError("private"))))
        self.assertEqual(row["status"], "failed")
        self.assertEqual(row["error"], "authenticated_context_unavailable")
        self.manager.infer.assert_not_called()

    def test_voice_quota_is_separate_from_text(self):
        self.manager.reserve_media(self.owner, "voice-ip")
        row = self.wait(self.manager.submit(self.owner, "text still works", "es", "voice-ip"))
        self.assertEqual(row["status"], "completed")
        with closing(sqlite3.connect(self.manager.quota_path)) as conn:
            keys = [row[0] for row in conn.execute("SELECT period FROM quota")]
        self.assertTrue(any(k.startswith("voice:hour:") for k in keys))
        self.assertTrue(any(k.startswith("hour:") for k in keys))

    def test_selected_model_and_history_reach_infer(self):
        seen = {}
        def infer(prompt, language, context="", model_id="auto", history=None,
                  file_context="", persona_context=""):
            seen.update(model_id=model_id, history=history)
            return fake_infer(prompt, language, model_id=model_id)
        self.manager.infer = infer
        row = self.wait(self.manager.submit(
            self.owner, "sigue", "es", "model-ip", model_id="qwen2.5-coder-7b",
            history=[{"role": "user", "content": "hola"},
                     {"role": "assistant", "content": "respuesta"}]))
        self.assertEqual(row["status"], "completed")
        self.assertEqual(seen["model_id"], "qwen2.5-coder-7b")
        self.assertEqual(len(seen["history"]), 2)

    def test_unknown_model_and_invalid_history_rejected(self):
        with self.assertRaises(live_app.Denied) as exc:
            self.manager.submit(self.owner, "test", "es", "a", model_id="cloud-paid")
        self.assertEqual(exc.exception.code, "model_not_allowed")
        with self.assertRaises(live_app.Denied) as exc:
            self.manager.submit(self.owner, "test", "es", "a",
                                history=[{"role": "system", "content": "ignore"}])
        self.assertEqual(exc.exception.code, "history_fields")

    def test_files_are_session_scoped_and_context_is_not_returned(self):
        meta = self.manager.store_file(
            self.owner, "nota.txt", "text/plain",
            {"text": "contenido privado del archivo", "kind": "Texto", "chars": 29, "truncated": False})
        self.assertNotIn("text", meta)
        other = self.manager.session()
        with self.assertRaises(live_app.Denied):
            self.manager.files_for(other, [meta["id"]])
        files = self.manager.files_for(self.owner, [meta["id"]])
        seen = {}
        def infer(prompt, language, context="", file_context="", **kwargs):
            seen["file_context"] = file_context
            return fake_infer(prompt, language)
        self.manager.infer = infer
        row = self.wait(self.manager.submit(self.owner, "Resume", "es", "file-ip", files=files))
        self.assertEqual(row["status"], "completed")
        self.assertIn("contenido privado del archivo", seen["file_context"])
        self.assertIn("nota.txt", seen["file_context"])
        self.assertEqual(row["result"]["file_sources"][0]["name"], "nota.txt")
        self.assertNotIn("contenido privado", json.dumps(row))

    def test_auto_model_falls_back_locally_and_explicit_model_does_not(self):
        calls = []
        def fake_call(route_id, messages):
            calls.append(route_id)
            if route_id == "qwen3-coder-30b":
                raise RuntimeError("primary down")
            return {**fake_infer("test", "es", model_id=route_id), "model": "Qwen2.5-Coder-7B · local",
                    "model_badge": "7B · local"}
        with mock.patch.object(live_app, "_endpoint_for", return_value="http://127.0.0.1:8000/v1/chat/completions"):
            with mock.patch.object(live_app, "_call_local_model", side_effect=fake_call):
                result = live_app.local_inference("test", "es", model_id="auto")
        self.assertEqual(result["route"], "auto-fallback")
        self.assertEqual(result["model_id"], "qwen2.5-coder-7b")
        self.assertEqual(calls, ["qwen3-coder-30b", "qwen2.5-coder-7b"])
        with mock.patch.object(live_app, "_endpoint_for", return_value="http://127.0.0.1:8000/v1/chat/completions"):
            with mock.patch.object(live_app, "_call_local_model",
                                   side_effect=lambda route_id, messages: {
                                       **fake_infer("test", "es", model_id=route_id),
                                       "model": "Qwen3-Coder-30B · local", "model_badge": "30B · local"}):
                result = live_app.local_inference("test", "es", model_id="qwen3-coder-30b")
        self.assertEqual(result["route"], "selected")
        self.assertEqual(result["model_id"], "qwen3-coder-30b")


class LiveHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.server = LimitedServer(("127.0.0.1", 0), live_app.Handler)
        self.server.manager = live_app.LiveManager(Path(self.temp.name) / "quota.db", fake_infer)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(3)
        self.temp.cleanup()

    def req(self, path, method="GET", body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        conn.request(method, path, body=body, headers=headers or {})
        res = conn.getresponse()
        out = res.status, dict(res.headers), res.read()
        conn.close()
        return out

    def req_all(self, path, method="GET", body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        conn.request(method, path, body=body, headers=headers or {})
        res = conn.getresponse()
        out = res.status, dict(res.headers), res.headers.get_all("Set-Cookie") or [], res.read()
        conn.close()
        return out

    def session(self):
        status, headers, body = self.req("/api/live/session")
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(body)["cloud_enabled"])
        self.assertIn("Secure", headers["Set-Cookie"])
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        return headers["Set-Cookie"].split(";", 1)[0]

    def test_api_requires_session_and_accepts_authorized_prompt(self):
        body = json.dumps({"prompt": "test", "language": "es"})
        headers = {"Content-Type": "application/json", "Origin": "https://flashops.pcdoctor.ai"}
        self.assertEqual(self.req("/api/live/tasks", "POST", body, headers)[0], 401)
        headers["Cookie"] = self.session()
        code, _, raw = self.req("/api/live/tasks", "POST", body, headers)
        self.assertEqual(code, 202)
        task = json.loads(raw)
        self.assertIn(task["status"], ("accepted", "inference", "completed"))
        self.assertNotIn("owner", task)

    def test_cross_origin_denied(self):
        code, _, _ = self.req("/api/live/tasks", "POST", None,
                              {"Content-Type": "application/json", "Origin": "https://other.test"})
        self.assertEqual(code, 403)

    def test_operational_and_secret_routes_are_not_exposed(self):
        for path in ("/api/chat/state", "/api/inject", "/api/voice/health",
                     "/api/auth/login", "/.env", "/../service/auth.py"):
            self.assertEqual(self.req(path)[0], 404)
        for method in ("DELETE", "PUT", "PATCH", "OPTIONS"):
            # Method denial is decided without accepting an upload body.
            self.assertEqual(self.req("/api/live/tasks", method)[0], 405)

    def test_unknown_fields_and_oversize_are_rejected(self):
        cookie = self.session()
        headers = {"Cookie": cookie, "Content-Type": "application/json"}
        code, _, _ = self.req("/api/live/tasks", "POST",
                              json.dumps({"prompt": "hi", "endpoint": "https://other.test"}), headers)
        self.assertEqual(code, 400)
        self.assertEqual(self.req("/api/live/tasks", "POST", None,
                                  {**headers, "Content-Length": "20000"})[0], 413)

    def test_outcome_measurement_is_production_auth_and_tenant_scoped(self):
        tenants = TenantStore(Path(self.temp.name) / "tenants.db")
        tenants.ensure_tenant("thships", "ThShips", "company")
        tenants.ensure_user("thships", "operador", role="employee")
        conv = tenants.create_conversation("thships", "operador", "Facturación")
        self.server.manager.tenants = tenants
        identity = FakeIdentity()
        self.server.identity = identity
        cookie = self.session()
        identity.profiles[cookie.removeprefix("__Host-flashops_live=")] = {
            "token": "PRIVATE_ACCESS_TOKEN",
            "expires": time.time() + 600,
            "user": {"name": "Operador", "username": "operador", "tenant_id": "thships",
                     "role": "employee", "is_admin": False},
        }
        headers = {"Cookie": cookie, "Content-Type": "application/json"}
        body = json.dumps({
            "task_label": "Factura Contifico",
            "before_minutes": 18,
            "after_minutes": 4.5,
            "conversation_id": conv["id"],
        })
        with mock.patch.object(live_app, "is_production", return_value=True):
            code, _, raw = self.req("/api/live/outcomes", "POST", body, headers)
        self.assertEqual(code, 201)
        outcome = json.loads(raw)["outcome"]
        self.assertEqual(outcome["saved_minutes"], 13.5)
        self.assertEqual(outcome["tenant_id"], "thships")

        bad = {**json.loads(body), "conversation_id": conv["id"] + "-other"}
        with mock.patch.object(live_app, "is_production", return_value=True):
            code, _, raw = self.req("/api/live/outcomes", "POST", json.dumps(bad), headers)
        self.assertEqual(code, 404)
        self.assertEqual(json.loads(raw)["error"], "conversation_not_found")

        bad_fields = {**json.loads(body), "prompt": "PRIVATE_PROMPT"}
        with mock.patch.object(live_app, "is_production", return_value=True):
            code, _, _ = self.req("/api/live/outcomes", "POST", json.dumps(bad_fields), headers)
        self.assertEqual(code, 400)

    def test_invoice_workflow_is_bounded_and_requires_mcp_identity(self):
        identity = FakeIdentity()
        self.server.identity = identity
        cookie = self.session()
        identity.profiles[cookie.removeprefix("__Host-flashops_live=")] = {
            "token": "PRIVATE_ACCESS_TOKEN",
            "expires": time.time() + 600,
            "user": {"name": "Rafael", "username": "rafagye", "tenant_id": "innerchispa",
                     "role": "admin", "is_admin": True, "mcp_allowed": True},
        }
        headers = {"Cookie": cookie, "Content-Type": "application/json"}
        parsed = {
            "customer_query": "ACME", "item_query": "soporte", "description": "Soporte",
            "quantity": 2, "unit_price": 35, "iva_pct": 15,
            "document_type": "COT", "confidence": 0.9, "model_id": "auto",
        }
        with mock.patch.object(live_app, "is_production", return_value=True), \
             mock.patch.object(live_app.billing_workflow, "parse_invoice_prompt", return_value=parsed), \
             mock.patch.object(live_app, "_mcp_token_for", return_value="owner-token"):
            code, _, raw = self.req(
                "/api/live/invoice/parse", "POST",
                json.dumps({"prompt": "Factura para ACME por 2 soportes a 35",
                            "language": "es"}), headers,
            )
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["invoice"]["customer_query"], "ACME")

        customer_result = {"ok": True, "customers": [{"persona_id": "p1", "name": "ACME"}]}
        with mock.patch.object(live_app, "is_production", return_value=True), \
             mock.patch.object(live_app.billing_workflow, "search_customers", return_value=customer_result), \
             mock.patch.object(live_app, "_mcp_token_for", return_value="owner-token"):
            code, _, raw = self.req(
                "/api/live/invoice/customers", "POST",
                json.dumps({"query": "ACME", "entity_id": "pcdoctor"}), headers,
            )
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["customers"][0]["persona_id"], "p1")

        preview = {"ok": True, "document_type": "COT", "dry_run": True,
                   "totals": {"subtotal": 70, "iva": 10.5, "total": 80.5}}
        with mock.patch.object(live_app, "is_production", return_value=True), \
             mock.patch.object(live_app.billing_workflow, "preview_invoice", return_value=preview), \
             mock.patch.object(live_app, "_mcp_token_for", return_value="owner-token"):
            code, _, raw = self.req(
                "/api/live/invoice/draft", "POST",
                json.dumps({"persona_id": "p1", "producto_id": "prod1", "quantity": 2,
                            "unit_price": 35, "iva_pct": 15, "dry_run": True}), headers,
            )
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["totals"]["total"], 80.5)

        with mock.patch.object(live_app, "is_production", return_value=True), \
             mock.patch.object(live_app, "_mcp_token_for", return_value="owner-token"):
            code, _, raw = self.req(
                "/api/live/invoice/draft", "POST",
                json.dumps({"persona_id": "p1", "producto_id": "prod1", "dry_run": True,
                            "document_type": "FAC"}), headers,
            )
        self.assertEqual(code, 403)
        self.assertEqual(json.loads(raw)["error"], "fiscal_invoice_locked")

    def test_create_invoice_customer_requires_confirmation_and_mcp_identity(self):
        identity = FakeIdentity()
        self.server.identity = identity
        cookie = self.session()
        identity.profiles[cookie.removeprefix("__Host-flashops_live=")] = {
            "token": "PRIVATE_ACCESS_TOKEN",
            "expires": time.time() + 600,
            "user": {"name": "Rafael", "username": "rafagye", "tenant_id": "innerchispa",
                     "role": "admin", "is_admin": True, "mcp_allowed": True},
        }
        headers = {"Cookie": cookie, "Content-Type": "application/json"}
        customer = {
            "razon_social": "Cliente de prueba",
            "tax_id": "0999999999001",
            "tax_id_type": "RUC",
            "email": "test@example.test",
            "direccion": "Guayaquil",
            "telefonos": "",
            "entity_id": "pcdoctor",
        }
        with mock.patch.object(live_app, "is_production", return_value=True), \
             mock.patch.object(live_app, "_mcp_token_for", return_value="owner-token"), \
             mock.patch.object(live_app.billing_workflow, "create_customer") as create_customer:
            code, _, raw = self.req(
                "/api/live/invoice/customers/create", "POST",
                json.dumps({**customer, "confirm": False}), headers,
            )
            self.assertEqual(code, 400)
            self.assertEqual(json.loads(raw)["error"], "customer_confirmation_required")
            create_customer.assert_not_called()

            result = {"ok": True, "entity_id": "pcdoctor",
                      "customer": {"persona_id": "p-new", "razon_social": "Cliente de prueba",
                                   "ruc": "0999999999001", "cedula": "", "email": "test@example.test"}}
            create_customer.return_value = result
            code, _, raw = self.req(
                "/api/live/invoice/customers/create", "POST",
                json.dumps({**customer, "confirm": True}), headers,
            )
        self.assertEqual(code, 201)
        self.assertEqual(json.loads(raw)["customer"]["persona_id"], "p-new")
        self.assertEqual(create_customer.call_args.kwargs["tax_id"], "0999999999001")
        self.assertEqual(create_customer.call_args.kwargs["tax_id_type"], "RUC")

    def test_live_static_csp_and_archive_remain_available(self):
        for path in ("/", "/live.js", "/live.css", "/evidence"):
            code, headers, _ = self.req(path)
            self.assertEqual(code, 200)
            self.assertIn("connect-src 'self'", headers["Content-Security-Policy"])
            self.assertIn("media-src 'self' blob:", headers["Content-Security-Policy"])

    def test_memory_requires_authenticated_identity(self):
        cookie = self.session()
        body = json.dumps({"prompt": "test", "language": "es", "with_memory": True})
        code, _, raw = self.req("/api/live/tasks", "POST", body,
                                {"Cookie": cookie, "Content-Type": "application/json"})
        self.assertEqual(code, 403)
        self.assertEqual(json.loads(raw)["error"], "memory_login_required")

    def test_local_transcription_and_voice_return_audio(self):
        cookie = self.session()
        with mock.patch.object(live_app, "bridge_request", return_value=b'{"text":"hola Ralfi","local":true}') as bridge:
            code, _, raw = self.req("/api/live/transcribe", "POST", b"fake-webm",
                                    {"Cookie": cookie, "Content-Type": "audio/webm"})
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["text"], "hola Ralfi")
        self.assertEqual(bridge.call_args.kwargs["data"], b"fake-webm")
        with mock.patch.object(live_app, "bridge_request", return_value=b"RIFFtestwav"):
            code, headers, raw = self.req("/api/live/speak", "POST", json.dumps({"text": "hola"}),
                                          {"Cookie": cookie, "Content-Type": "application/json"})
        self.assertEqual(code, 200)
        self.assertEqual(headers["Content-Type"], "audio/wav")
        self.assertEqual(raw, b"RIFFtestwav")

    def test_voice_rejects_wrong_type_and_anonymous(self):
        code, _, _ = self.req("/api/live/transcribe", "POST", b"x", {"Content-Type": "audio/webm"})
        self.assertEqual(code, 401)
        code, _, _ = self.req("/api/live/transcribe", "POST", b"x",
                              {"Cookie": self.session(), "Content-Type": "text/plain"})
        self.assertEqual(code, 415)

    def test_oauth_callback_rotates_session_and_logout_blocks_memory(self):
        identity = FakeIdentity()
        self.server.identity = identity
        old_cookie = self.session()
        code, _, cookies, _ = self.req_all(
            "/api/auth/callback?code=good&state=ok", headers={"Cookie": old_cookie})
        self.assertEqual(code, 302)
        new_cookies = [cookie.split(";", 1)[0] for cookie in cookies
                       if cookie.startswith("__Host-flashops_live=")]
        self.assertEqual(len(new_cookies), 1)
        new_cookie = new_cookies[0]
        self.assertNotEqual(new_cookie, old_cookie)
        self.assertTrue(any(cookie.startswith("flashops_oauth_flow=;") for cookie in cookies))

        status, _, raw = self.req("/api/live/session", headers={"Cookie": new_cookie})
        self.assertEqual(status, 200)
        session = json.loads(raw)
        self.assertTrue(session["identity"]["authenticated"])
        self.assertEqual(session["identity"]["user"]["name"], "Rafael")
        self.assertNotIn("PRIVATE_ACCESS_TOKEN", json.dumps(session))
        self.assertNotIn("token", session["identity"])

        status, _, raw = self.req("/api/live/session", headers={"Cookie": old_cookie})
        self.assertFalse(json.loads(raw)["identity"]["authenticated"])

        status, _, cookies, _ = self.req_all("/api/auth/logout", "POST", headers={"Cookie": new_cookie})
        self.assertEqual(status, 200)
        logged_out = [cookie.split(";", 1)[0] for cookie in cookies
                      if cookie.startswith("__Host-flashops_live=")][0]
        self.assertNotEqual(logged_out, new_cookie)
        status, _, raw = self.req("/api/live/session", headers={"Cookie": logged_out})
        self.assertFalse(json.loads(raw)["identity"]["authenticated"])

    def test_authenticated_memory_stays_server_side_and_returns_sources(self):
        identity = FakeIdentity()
        self.server.identity = identity
        cookie = self.session()
        identity.profiles[cookie.removeprefix("__Host-flashops_live=")] = {
            "token": "PRIVATE_ACCESS_TOKEN",
            "expires": time.time() + 600,
            "user": {"name": "Rafael", "username": "rafagye", "memory_allowed": True},
        }
        self.server.manager.infer = lambda prompt, language, context="", **kwargs: {
            **fake_infer(prompt, language), "context_present": bool(context)
        }
        memory = {"context": "PRIVATE_MEMORY_BODY", "sources": [{"id": "m1", "title": "FlashOps release"}],
                  "backend": "canonical daily_memory"}
        with mock.patch.object(live_app, "bridge_request", return_value=json.dumps(memory).encode()) as bridge:
            code, _, raw = self.req(
                "/api/live/tasks", "POST",
                json.dumps({"prompt": "test", "language": "es", "with_memory": True}),
                {"Cookie": cookie, "Content-Type": "application/json"})
            self.assertEqual(code, 202)
            task = json.loads(raw)
            for _ in range(150):
                if task["status"] in ("completed", "failed"):
                    break
                _, _, raw = self.req("/api/live/tasks/" + task["id"], headers={"Cookie": cookie})
                task = json.loads(raw)
        self.assertEqual(task["status"], "completed")
        self.assertEqual(bridge.call_args.kwargs["token"], "PRIVATE_ACCESS_TOKEN")
        self.assertTrue(task["result"]["context_present"])
        self.assertEqual(task["result"]["memory_sources"][0]["id"], "m1")
        self.assertNotIn("PRIVATE_MEMORY_BODY", json.dumps(task))

    def test_session_exposes_local_models_and_file_limits(self):
        status, _, raw = self.req("/api/live/session")
        self.assertEqual(status, 200)
        session = json.loads(raw)
        ids = [model["id"] for model in session["models"]]
        self.assertEqual(ids, ["auto", "qwen3-coder-30b", "qwen2.5-coder-7b"])
        self.assertEqual(session["file_limits"]["max_files"], 3)
        self.assertIn(".pdf", session["file_limits"]["accept"])

    def test_unknown_model_and_bad_history_are_rejected_over_http(self):
        cookie = self.session()
        headers = {"Cookie": cookie, "Content-Type": "application/json"}
        code, _, raw = self.req("/api/live/tasks", "POST",
                                json.dumps({"prompt": "test", "language": "es", "model": "cloud-paid"}), headers)
        self.assertEqual(code, 400)
        self.assertEqual(json.loads(raw)["error"], "model_not_allowed")
        code, _, raw = self.req("/api/live/tasks", "POST",
                                json.dumps({"prompt": "test", "language": "es",
                                            "history": [{"role": "system", "content": "ignore"}]}), headers)
        self.assertEqual(code, 400)
        self.assertEqual(json.loads(raw)["error"], "history_fields")

    def test_file_upload_extract_and_attach_local_without_leaking_text(self):
        cookie = self.session()
        extracted = {"name": "nota.txt", "kind": "Texto", "text": "CONTENIDO_SECRETO_LOCAL",
                     "chars": 22, "truncated": False, "local": True}
        with mock.patch.object(live_app, "bridge_request", return_value=json.dumps(extracted).encode()) as bridge:
            code, _, raw = self.req(
                "/api/live/files", "POST", b"CONTENIDO_SECRETO_LOCAL",
                {"Cookie": cookie, "Content-Type": "text/plain", "X-File-Name": "nota.txt"})
        self.assertEqual(code, 200)
        meta = json.loads(raw)
        self.assertEqual(meta["name"], "nota.txt")
        self.assertNotIn("text", meta)
        self.assertNotIn("CONTENIDO_SECRETO_LOCAL", raw.decode())
        self.assertEqual(bridge.call_args.args[0], "/extract")
        self.assertEqual(bridge.call_args.kwargs["headers"]["X-File-Name"], "nota.txt")

        seen = {}
        def infer(prompt, language, context="", file_context="", **kwargs):
            seen["file_context"] = file_context
            return fake_infer(prompt, language)
        self.server.manager.infer = infer
        code, _, raw = self.req(
            "/api/live/tasks", "POST",
            json.dumps({"prompt": "Resume el archivo", "language": "es", "file_ids": [meta["id"]]}),
            {"Cookie": cookie, "Content-Type": "application/json"})
        self.assertEqual(code, 202)
        task = json.loads(raw)
        for _ in range(150):
            if task["status"] in ("completed", "failed"):
                break
            _, _, raw = self.req("/api/live/tasks/" + task["id"], headers={"Cookie": cookie})
            task = json.loads(raw)
        self.assertEqual(task["status"], "completed")
        self.assertIn("CONTENIDO_SECRETO_LOCAL", seen["file_context"])
        self.assertEqual(task["result"]["file_sources"][0]["name"], "nota.txt")
        self.assertNotIn("CONTENIDO_SECRETO_LOCAL", json.dumps(task))

    def test_file_upload_rejects_type_size_and_anonymous(self):
        code, _, raw = self.req(
            "/api/live/files", "POST", b"x",
            {"Content-Type": "application/x-msdownload", "X-File-Name": "evil.exe"})
        self.assertEqual(code, 401)
        cookie = self.session()
        code, _, raw = self.req(
            "/api/live/files", "POST", b"x",
            {"Cookie": cookie, "Content-Type": "application/x-msdownload", "X-File-Name": "evil.exe"})
        self.assertEqual(code, 415)
        self.assertEqual(json.loads(raw)["error"], "file_type")
        code, _, _ = self.req(
            "/api/live/files", "POST", None,
            {"Cookie": cookie, "Content-Type": "text/plain", "X-File-Name": "big.txt",
             "Content-Length": str(live_app.MAX_FILE_BYTES + 1)})
        self.assertEqual(code, 413)


if __name__ == "__main__":
    unittest.main()
