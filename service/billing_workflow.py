"""Bounded Contifico invoice workflow for the Ralfi IA production surface.

This module deliberately speaks to the existing InnerOS MCP capabilities. It
never receives or returns Contifico API keys, POS tokens, or raw provider
errors. Fiscal FAC emission remains a separate owner-approved operation.
"""
from __future__ import annotations

import json
import math
import re
import secrets
from typing import Any, Callable

from service import mcp_jsonrpc


class BillingError(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


VALID_DOCUMENT_TYPES = {"COT", "FAC"}
VALID_IVA_PCTS = {0, 5, 8, 13, 15}
ALLOWED_ENTITIES = {"pcdoctor"}
SAFE_CUSTOMER_ERRORS = {
    "duplicate_customer",
    "razon_social_required",
    "cedula_or_ruc_required",
    "customer_confirmation_required",
    "customer_tax_id_invalid",
    "customer_email_invalid",
}


def _json_object(text: str) -> dict[str, Any] | None:
    match = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _tool_json(token: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    try:
        raw = mcp_jsonrpc.call_tool(
            token,
            "capability_invoke",
            {"capability_id": name, "parameters": arguments},
        )
    except mcp_jsonrpc.McpError as exc:
        raise BillingError("contifico_mcp_unavailable") from exc
    if isinstance(raw, dict):
        value = raw
    else:
        value = _json_object(str(raw))
    if isinstance(value, dict) and isinstance(value.get("result"), dict):
        # capability_invoke wraps the real capability result.
        value = value["result"]
    if not isinstance(value, dict) or not value.get("ok"):
        safe_error = str(value.get("error") or "") if isinstance(value, dict) else ""
        if safe_error in SAFE_CUSTOMER_ERRORS:
            raise BillingError(safe_error)
        raise BillingError("contifico_request_failed")
    return value


def parse_invoice_prompt(
    prompt: str,
    infer: Callable[..., dict[str, Any]],
    language: str = "es",
) -> dict[str, Any]:
    """Ask the private local model to turn dictated text into bounded fields."""
    text = " ".join((prompt or "").strip().split())[:2000]
    if not text:
        raise BillingError("invoice_prompt_required")
    instruction = (
        "Extract this invoice request into ONE JSON object only. Fields: "
        "customer_query (string), item_query (string), description (string), "
        "quantity (number), unit_price (number), iva_pct (0, 5, 8, 13 or 15), "
        "document_type (COT or FAC), confidence (0-1). Use null for unknown "
        "text fields and 0 for unknown numbers. Do not add prose or code fences.\n\n"
        + text
    )
    result = infer(
        instruction,
        "es" if language == "es" else "en",
        model_id="auto",
        allow_mcp=False,
    )
    parsed = _json_object(str(result.get("text") or ""))
    if parsed is None:
        raise BillingError("invoice_parse_failed")

    def text_field(key: str, limit: int = 200) -> str:
        value = parsed.get(key)
        return str(value).strip()[:limit] if isinstance(value, str) else ""

    def number_field(key: str, default: float, low: float, high: float) -> float:
        value = parsed.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return default
        value = float(value)
        if not math.isfinite(value) or value < low or value > high:
            return default
        return value

    doc_type = str(parsed.get("document_type") or "COT").strip().upper()
    raw_iva = parsed.get("iva_pct")
    iva = int(raw_iva) if (
        isinstance(raw_iva, (int, float)) and not isinstance(raw_iva, bool)
        and math.isfinite(float(raw_iva)) and int(raw_iva) in VALID_IVA_PCTS
    ) else None
    confidence = number_field("confidence", 0, 0, 1)
    return {
        "customer_query": text_field("customer_query"),
        "item_query": text_field("item_query"),
        "description": text_field("description", 500),
        "quantity": number_field("quantity", 1, 1, 100000),
        "unit_price": number_field("unit_price", 0, 0, 1000000),
        # Keep the LLM's tax extraction as a suggestion only; the operator
        # still chooses and confirms the fiscal rate in the form.
        "iva_pct_suggestion": iva,
        "document_type": doc_type if doc_type in VALID_DOCUMENT_TYPES else "COT",
        "confidence": round(confidence, 2),
        "model_id": str(result.get("model_id") or "auto"),
    }


def search_customers(token: str, query: str, *, entity_id: str = "pcdoctor") -> dict[str, Any]:
    entity_id = (entity_id or "pcdoctor").strip().lower()
    if entity_id not in ALLOWED_ENTITIES:
        raise BillingError("contifico_entity_not_allowed")
    needle = (query or "").strip()[:200]
    if not needle:
        raise BillingError("customer_query_required")
    out = _tool_json(
        token,
        "contifico.customer.search.v1",
        {"query": needle, "entity_id": entity_id, "max_pages": 10},
    )
    candidates = []
    for row in out.get("customers") or []:
        if not isinstance(row, dict):
            continue
        candidates.append(
            {
                "persona_id": str(row.get("persona_id") or ""),
                "name": str(row.get("razon_social") or row.get("nombre_comercial") or ""),
                "ruc": str(row.get("ruc") or ""),
                "cedula": str(row.get("cedula") or ""),
                "email": str(row.get("email") or ""),
            }
        )
    return {"ok": True, "entity_id": entity_id, "query": needle, "customers": candidates[:10]}


def create_customer(
    token: str,
    *,
    razon_social: str,
    tax_id: str,
    tax_id_type: str,
    email: str = "",
    direccion: str = "",
    telefonos: str = "",
    entity_id: str = "pcdoctor",
    confirm: bool = False,
) -> dict[str, Any]:
    """Create a Contifico customer only after explicit operator confirmation.

    Contifico's capability performs a duplicate check before POST. This
    wrapper validates shape, strips fields to a strict allowlist and returns
    only safe customer fields. It never retries an uncertain write.
    """
    entity = (entity_id or "pcdoctor").strip().lower()
    if entity not in ALLOWED_ENTITIES:
        raise BillingError("contifico_entity_not_allowed")
    if confirm is not True:
        raise BillingError("customer_confirmation_required")
    name = " ".join(str(razon_social or "").split())[:300]
    identifier = re.sub(r"\D", "", str(tax_id or ""))[:13]
    id_type = str(tax_id_type or "").strip().upper()
    email_value = str(email or "").strip()[:254]
    address = " ".join(str(direccion or "").split())[:500]
    phone = str(telefonos or "").strip()[:80]
    if not name:
        raise BillingError("razon_social_required")
    if id_type not in {"RUC", "CEDULA"}:
        raise BillingError("customer_tax_id_invalid")
    if (id_type == "RUC" and len(identifier) != 13) or (id_type == "CEDULA" and len(identifier) != 10):
        raise BillingError("customer_tax_id_invalid")
    if email_value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email_value):
        raise BillingError("customer_email_invalid")
    payload = {
        "razon_social": name,
        "ruc": identifier if id_type == "RUC" else "",
        "cedula": identifier if id_type == "CEDULA" else "",
        "email": email_value,
        "direccion": address,
        "telefonos": phone,
        "tipo": "J" if id_type == "RUC" else "N",
        "es_cliente": True,
    }
    out = _tool_json(
        token,
        "contifico.customer.create.v1",
        {"payload": payload, "entity_id": entity, "allow_duplicate": False},
    )
    row = out.get("customer") if isinstance(out.get("customer"), dict) else {}
    persona_id = str(out.get("persona_id") or row.get("id") or "")
    if not persona_id:
        raise BillingError("customer_create_incomplete")
    return {
        "ok": True,
        "entity_id": entity,
        "customer": {
            "persona_id": persona_id,
            "razon_social": str(row.get("razon_social") or name)[:300],
            "ruc": str(row.get("ruc") or (identifier if id_type == "RUC" else ""))[:13],
            "cedula": str(row.get("cedula") or (identifier if id_type == "CEDULA" else ""))[:10],
            "email": str(row.get("email") or email_value)[:254],
        },
    }


def search_items(token: str, query: str, *, entity_id: str = "pcdoctor") -> dict[str, Any]:
    entity_id = (entity_id or "pcdoctor").strip().lower()
    if entity_id not in ALLOWED_ENTITIES:
        raise BillingError("contifico_entity_not_allowed")
    needle = (query or "").strip()[:200]
    if not needle:
        raise BillingError("item_query_required")
    out = _tool_json(
        token,
        "contifico.item.search.v1",
        {"query": needle, "entity_id": entity_id, "limit": 10},
    )
    candidates = []
    local = out.get("local_catalog") or {}
    for row in (local.get("items") or []) + (out.get("api_items") or []):
        if not isinstance(row, dict):
            continue
        product_id = str(row.get("contifico_product_id") or row.get("producto_id") or row.get("id") or "")
        if not product_id:
            continue
        price = row.get("unit_price", row.get("precio"))
        try:
            price_value = round(float(price), 2) if price is not None else None
        except (TypeError, ValueError):
            price_value = None
        candidates.append(
            {
                "producto_id": product_id,
                "name": str(row.get("name") or row.get("nombre") or row.get("descripcion") or ""),
                "unit_price": price_value,
                "iva_pct": row.get("porcentaje_iva", row.get("iva_pct")),
            }
        )
    return {"ok": True, "entity_id": entity_id, "query": needle, "items": candidates[:10]}


def _validate_line(
    *,
    persona_id: str,
    producto_id: str,
    description: str,
    quantity: float,
    unit_price: float,
    iva_pct: int | None,
    entity_id: str,
    document_type: str,
) -> dict[str, Any]:
    persona_id = (persona_id or "").strip()[:64]
    producto_id = (producto_id or "").strip()[:64]
    description = (description or "").strip()[:500]
    entity_id = (entity_id or "pcdoctor").strip().lower()
    document_type = (document_type or "COT").strip().upper()
    if not persona_id:
        raise BillingError("customer_selection_required")
    if not producto_id and not description:
        raise BillingError("item_selection_required")
    if entity_id not in ALLOWED_ENTITIES:
        raise BillingError("contifico_entity_not_allowed")
    if document_type not in VALID_DOCUMENT_TYPES:
        raise BillingError("document_type_invalid")
    if isinstance(quantity, bool) or not isinstance(quantity, (int, float)):
        raise BillingError("quantity_invalid")
    if isinstance(unit_price, bool) or not isinstance(unit_price, (int, float)):
        raise BillingError("unit_price_invalid")
    quantity = float(quantity)
    unit_price = float(unit_price)
    if isinstance(iva_pct, bool) or iva_pct is None:
        raise BillingError("iva_invalid")
    try:
        iva_pct = int(iva_pct)
    except (TypeError, ValueError) as exc:
        raise BillingError("iva_invalid") from exc
    if not math.isfinite(quantity) or not (0 < quantity <= 100000):
        raise BillingError("quantity_invalid")
    if not math.isfinite(unit_price) or not (0 <= unit_price <= 1000000):
        raise BillingError("unit_price_invalid")
    if iva_pct not in VALID_IVA_PCTS:
        raise BillingError("iva_invalid")
    subtotal = round(quantity * unit_price, 2)
    iva = round(subtotal * iva_pct / 100, 2)
    return {
        "persona_id": persona_id,
        "producto_id": producto_id or None,
        "description": description,
        "quantity": quantity,
        "unit_price": unit_price,
        "iva_pct": iva_pct,
        "subtotal": subtotal,
        "iva": iva,
        "total": round(subtotal + iva, 2),
        "entity_id": entity_id,
        "document_type": document_type,
    }


def preview_invoice(
    token: str,
    *,
    persona_id: str,
    producto_id: str = "",
    description: str = "",
    quantity: float = 1,
    unit_price: float = 0,
    iva_pct: int | None = None,
    entity_id: str = "pcdoctor",
    document_type: str = "COT",
) -> dict[str, Any]:
    line = _validate_line(
        persona_id=persona_id, producto_id=producto_id, description=description,
        quantity=quantity, unit_price=unit_price, iva_pct=iva_pct,
        entity_id=entity_id, document_type=document_type,
    )
    arguments = {
        "persona_id": line["persona_id"],
        "descripcion": line["description"] or "Servicio",
        "lines": [
            {
                "producto_id": line["producto_id"],
                "descripcion": line["description"] or "Servicio",
                "cantidad": line["quantity"],
                "precio": line["unit_price"],
                "porcentaje_iva": line["iva_pct"],
            }
        ],
        "entity_id": line["entity_id"],
    }
    if line["document_type"] == "FAC":
        # FAC preview is local arithmetic only. Actual emission remains blocked
        # behind owner approval and the gateway fiscal flag.
        fiscal_ready = False
    else:
        _tool_json(token, "contifico.invoice.draft.v1", {**arguments, "dry_run": True})
        fiscal_ready = None
    return {
        "ok": True,
        "document_type": line["document_type"],
        "entity_id": line["entity_id"],
        "line": line,
        "totals": {
            "subtotal": line["subtotal"],
            "iva": line["iva"],
            "total": line["total"],
        },
        "dry_run": True,
        "fiscal_ready": fiscal_ready,
    }


def create_document(
    token: str,
    *,
    persona_id: str,
    producto_id: str = "",
    description: str = "",
    quantity: float = 1,
    unit_price: float = 0,
    iva_pct: int | None = None,
    entity_id: str = "pcdoctor",
    document_type: str = "COT",
    confirm: bool = False,
    owner_approved: bool = False,
    approved_by: str = "",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    line = _validate_line(
        persona_id=persona_id, producto_id=producto_id, description=description,
        quantity=quantity, unit_price=unit_price, iva_pct=iva_pct,
        entity_id=entity_id, document_type=document_type,
    )
    if not confirm:
        raise BillingError("invoice_confirmation_required")
    arguments = {
        "persona_id": line["persona_id"],
        "descripcion": line["description"] or "Servicio",
        "lines": [
            {
                "producto_id": line["producto_id"],
                "descripcion": line["description"] or "Servicio",
                "cantidad": line["quantity"],
                "precio": line["unit_price"],
                "porcentaje_iva": line["iva_pct"],
            }
        ],
        "entity_id": line["entity_id"],
    }
    if line["document_type"] == "FAC":
        if not owner_approved or not approved_by:
            raise BillingError("fiscal_owner_approval_required")
        out = _tool_json(
            token,
            "contifico.invoice.create.v1",
            {
                **arguments,
                "owner_approved": True,
                "approved_by": approved_by[:120],
                "idempotency_key": idempotency_key or ("ralfi-fac-" + secrets.token_urlsafe(18)),
            },
        )
    else:
        out = _tool_json(
            token,
            "contifico.invoice.draft.v1",
            {
                **arguments,
                "idempotency_key": idempotency_key or ("ralfi-cot-" + secrets.token_urlsafe(18)),
            },
        )
    # Never relay payload_sent or provider errors: they can contain POS tokens.
    return {
        "ok": True,
        "document_type": line["document_type"],
        "entity_id": line["entity_id"],
        "document_id": str(out.get("document_id") or ""),
        "document_number": str(out.get("document_number") or ""),
        "estado": str(out.get("estado") or ""),
        "totals": {
            "subtotal": line["subtotal"],
            "iva": line["iva"],
            "total": line["total"],
        },
    }
