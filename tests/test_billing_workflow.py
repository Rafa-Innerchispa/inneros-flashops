import json
import unittest
from unittest import mock

from service import billing_workflow
from service import mcp_jsonrpc
from service import live_app


class BillingWorkflowTests(unittest.TestCase):
    def test_parse_invoice_prompt_returns_bounded_fields(self):
        def infer(prompt, language, **kwargs):
            return {
                "text": json.dumps({
                    "customer_query": "ACME S.A.",
                    "item_query": "Soporte remoto",
                    "description": "Soporte mensual",
                    "quantity": 2,
                    "unit_price": 35,
                    "iva_pct": 12,
                    "document_type": "COT",
                    "confidence": 0.93,
                }),
                "model_id": "qwen3-coder-30b",
            }
        parsed = billing_workflow.parse_invoice_prompt("Factura para ACME...", infer, "es")
        self.assertEqual(parsed["customer_query"], "ACME S.A.")
        self.assertEqual(parsed["quantity"], 2.0)
        self.assertEqual(parsed["unit_price"], 35.0)
        self.assertIsNone(parsed["iva_pct_suggestion"])
        self.assertEqual(parsed["document_type"], "COT")
        self.assertEqual(parsed["confidence"], 0.93)

    def test_search_customers_and_items_use_contifico_capabilities(self):
        customer_payload = {
            "ok": True,
            "capability_id": "contifico.customer.search.v1",
            "status": "COMPLETED",
            "result": {
                "ok": True,
                "customers": [
                    {"persona_id": "p1", "razon_social": "ACME S.A.", "ruc": "099", "email": "a@b.c"}
                ],
            },
        }
        item_payload = {
            "ok": True,
            "capability_id": "contifico.item.search.v1",
            "status": "COMPLETED",
            "result": {
                "ok": True,
                "local_catalog": {
                    "items": [
                        {"contifico_product_id": "prod1", "name": "Soporte remoto", "unit_price": 35}
                    ]
                },
                "api_items": [],
            },
        }
        with mock.patch.object(mcp_jsonrpc, "call_tool", return_value=json.dumps(customer_payload)) as call:
            customers = billing_workflow.search_customers("owner-token", "ACME")
        self.assertEqual(customers["customers"][0]["persona_id"], "p1")
        self.assertEqual(call.call_args.args[1], "capability_invoke")
        self.assertEqual(call.call_args.args[2]["capability_id"], "contifico.customer.search.v1")
        with mock.patch.object(mcp_jsonrpc, "call_tool", return_value=json.dumps(item_payload)) as call:
            items = billing_workflow.search_items("owner-token", "soporte")
        self.assertEqual(items["items"][0]["producto_id"], "prod1")
        self.assertEqual(items["items"][0]["unit_price"], 35.0)
        self.assertEqual(call.call_args.args[1], "capability_invoke")
        self.assertEqual(call.call_args.args[2]["capability_id"], "contifico.item.search.v1")

    def test_create_customer_requires_explicit_confirmation(self):
        with self.assertRaises(billing_workflow.BillingError) as exc:
            billing_workflow.create_customer(
                "owner-token",
                razon_social="ACME S.A.",
                tax_id="0992418575001",
                tax_id_type="RUC",
            )
        self.assertEqual(exc.exception.code, "customer_confirmation_required")

    def test_create_customer_validates_tax_id_before_mcp_write(self):
        with mock.patch.object(mcp_jsonrpc, "call_tool") as call:
            with self.assertRaises(billing_workflow.BillingError) as exc:
                billing_workflow.create_customer(
                    "owner-token",
                    razon_social="ACME S.A.",
                    tax_id="1234",
                    tax_id_type="RUC",
                    confirm=True,
                )
        self.assertEqual(exc.exception.code, "customer_tax_id_invalid")
        call.assert_not_called()

    def test_create_customer_uses_contifico_capability_and_returns_safe_fields(self):
        provider = {
            "ok": True,
            "capability_id": "contifico.customer.create.v1",
            "status": "COMPLETED",
            "result": {
                "ok": True,
                "persona_id": "p-new",
                "customer": {
                    "id": "p-new",
                    "razon_social": "ACME S.A.",
                    "ruc": "0992418575001",
                    "email": "admin@acme.test",
                    "raw": {"pos": "SHOULD_NOT_RETURN"},
                },
            },
        }
        with mock.patch.object(mcp_jsonrpc, "call_tool", return_value=json.dumps(provider)) as call:
            result = billing_workflow.create_customer(
                "owner-token",
                razon_social="  ACME   S.A. ",
                tax_id="0992418575001",
                tax_id_type="RUC",
                email="admin@acme.test",
                confirm=True,
            )
        self.assertEqual(call.call_args.args[1], "capability_invoke")
        self.assertEqual(call.call_args.args[2]["capability_id"], "contifico.customer.create.v1")
        args = call.call_args.args[2]["parameters"]
        self.assertEqual(args["payload"]["ruc"], "0992418575001")
        self.assertEqual(args["payload"]["razon_social"], "ACME S.A.")
        self.assertFalse(args["allow_duplicate"])
        self.assertEqual(result["customer"]["persona_id"], "p-new")
        self.assertNotIn("raw", result["customer"])
        self.assertNotIn("SHOULD_NOT_RETURN", json.dumps(result))

    def test_preview_cot_uses_dry_run_and_calculates_totals(self):
        provider = {
            "ok": True,
            "capability_id": "contifico.invoice.draft.v1",
            "status": "COMPLETED",
            "result": {
                "ok": True,
                "dry_run": True,
                "document_type": "COT",
                "payload": {"tipo_documento": "COT"},
                "totals": {"subtotal": 70, "iva_15": 10.5, "total": 80.5},
            },
        }
        with mock.patch.object(mcp_jsonrpc, "call_tool", return_value=json.dumps(provider)) as call:
            result = billing_workflow.preview_invoice(
                "owner-token", persona_id="p1", producto_id="prod1",
                description="Soporte remoto", quantity=2, unit_price=35, iva_pct=15,
            )
        self.assertTrue(result["dry_run"])
        self.assertEqual(result["totals"]["total"], 80.5)
        self.assertTrue(call.call_args.args[2]["parameters"]["dry_run"])
        self.assertNotIn("payload", result)

    def test_create_requires_confirmation_and_never_returns_pos_payload(self):
        with self.assertRaises(billing_workflow.BillingError) as exc:
            billing_workflow.create_document(
                "owner-token", persona_id="p1", producto_id="prod1",
                description="Soporte", quantity=1, unit_price=10, iva_pct=15, confirm=False,
            )
        self.assertEqual(exc.exception.code, "invoice_confirmation_required")
        provider = {
            "ok": True,
            "capability_id": "contifico.invoice.draft.v1",
            "status": "COMPLETED",
            "result": {
                "ok": True,
                "document_id": "doc1",
                "document_number": "0001",
                "estado": "P",
                "payload_sent": {"pos": "SECRET_POS_TOKEN"},
            },
        }
        with mock.patch.object(mcp_jsonrpc, "call_tool", return_value=json.dumps(provider)):
            result = billing_workflow.create_document(
                "owner-token", persona_id="p1", producto_id="prod1",
                description="Soporte", quantity=1, unit_price=10, iva_pct=15, confirm=True,
            )
        self.assertEqual(result["document_id"], "doc1")
        self.assertNotIn("payload_sent", result)
        self.assertNotIn("SECRET_POS_TOKEN", json.dumps(result))

    def test_fiscal_fac_requires_explicit_owner_approval(self):
        with self.assertRaises(billing_workflow.BillingError) as exc:
            billing_workflow.create_document(
                "owner-token", persona_id="p1", producto_id="prod1",
                description="Servicio", quantity=1, unit_price=10, iva_pct=15,
                document_type="FAC", confirm=True,
            )
        self.assertEqual(exc.exception.code, "fiscal_owner_approval_required")

    def test_missing_or_unconfirmed_tax_rate_is_rejected(self):
        with self.assertRaises(billing_workflow.BillingError) as exc:
            billing_workflow.preview_invoice(
                "owner-token", persona_id="p1", producto_id="prod1",
                description="Soporte", quantity=1, unit_price=10, iva_pct=None,
            )
        self.assertEqual(exc.exception.code, "iva_invalid")

    def test_item_search_preserves_contifico_tax_metadata(self):
        provider = {
            "ok": True,
            "capability_id": "contifico.item.search.v1",
            "status": "COMPLETED",
            "result": {"ok": True, "local_catalog": {"items": [
                {"contifico_product_id": "prod1", "name": "Soporte", "unit_price": 10, "porcentaje_iva": 15}
            ]}, "api_items": []},
        }
        with mock.patch.object(mcp_jsonrpc, "call_tool", return_value=json.dumps(provider)):
            items = billing_workflow.search_items("owner-token", "soporte")
        self.assertEqual(items["items"][0]["iva_pct"], 15)

    def test_nexus_response_measures_external_transfer_bytes(self):
        payload = {
            "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
            "usage": {"completion_tokens": 2, "cost": 0},
            "model": "test-model",
        }
        raw = json.dumps(payload).encode("utf-8")
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = raw
        with mock.patch.object(live_app, "_nexus_key", return_value="test-key"), \
             mock.patch.object(live_app, "nexus_available", return_value=True), \
             mock.patch.object(live_app.urllib.request, "urlopen", return_value=response):
            result = live_app._call_nexus_model("nexus-auto", [{"role": "user", "content": "hola"}])
        self.assertGreater(result["external_bytes_out"], 0)
        self.assertEqual(result["external_bytes_in"], len(raw))
        self.assertEqual(result["external_transfer_bytes"],
                         result["external_bytes_out"] + result["external_bytes_in"])


if __name__ == "__main__":
    unittest.main()
