# Ralfi IA → Contifico voice/text workflow

## Current production boundary

- Owner/admin only, through authenticated Ralfi IA and the server-side MCP owner
  credential. Browser requests never contain Contifico API or POS tokens.
- Only the `pcdoctor` entity is enabled in this workflow.
- The first live document type is non-fiscal `COT` (quote/draft). The UI/API
  rejects `FAC`; no fiscal invoice can be emitted from this panel.
- No real Contifico document was created during tests. Validation used unit
  tests, read-only Contifico searches and dry-run preview.

## Workflow

1. Rafael dictates or types a request in the chat.
2. Ralfi IA routes invoice-intent prompts into the Contifico panel and uses a
   local model to propose customer/product/quantity/description/price fields.
   Model-proposed tax is not trusted or preselected.
3. Read-only customer and item searches run through the existing Contifico
   capabilities, using `capability_invoke`.
4. If there is one customer/item candidate it can be selected; if there are
   several the owner chooses. If a customer is not found, an authenticated
   operator can open **New customer**, enter legal name, RUC/ID and contact,
   and explicitly confirm. The backend validates shape and calls the existing
   `contifico.customer.create.v1` capability with duplicate checking. Ralfi
   never creates a customer automatically from model output.
5. The operator must confirm an IVA rate. If Contifico product metadata returns
   `porcentaje_iva`, it can be preselected; otherwise no rate is selected by
   default.
6. **Prepare draft** calls the non-fiscal COT capability with `dry_run=true`
   and displays subtotal, IVA and total. This step does not create a document.
7. The owner checks the explicit confirmation control and chooses **Create COT
   in Contifico**. The backend sends an idempotency key. It returns only safe
   receipt fields, never the provider payload/POS token.
8. After a COT is created, the panel asks how long the manual process took and
   how long it took now. The result is stored in `task_outcomes`.

## Tax calculation fix

- Contifico's old math used 15% over the entire subtotal, even when line items
  had different rates. The core now sums IVA per line, separates zero-rate and
  taxable bases, rejects missing/invalid tax rates, and preserves product tax
  metadata if the source catalog provides it.
- Four focused tests cover single-rate totals, mixed rates, zero rate, payload
  bases and fail-closed handling for missing/invalid rates.
- The operator still must confirm the applicable rate in Contifico or against
  the product's tax classification. Do not treat a model guess as tax advice.

## Fiscal FAC

- The existing server capability `contifico.invoice.create.v1` is gated by
  `CONTIFICO_FISCAL_EMIT_ENABLED`, owner approval and `approved_by`.
- The Ralfi panel intentionally does not expose this capability. Enabling a
  fiscal invoice requires a separate owner authorization and an end-to-end
  validation with a real customer, product, tax setup, POS and signing
  configuration. Do not use a real FAC for a smoke test.

## Transfer/KPI limits

- Ralfi records model-provider request/response bytes, model spend, token count
  and inference timing. It does not yet measure all Vultr network egress,
  Contifico transport, or mailbox import traffic.
- Email archival for THSHIPS must use incremental IMAP/Graph sync and dedupe,
  then search the retained index instead of re-downloading mailbox history.
- Separate per-tenant network accounting and provider-level egress dashboards
  remain a follow-up before scale.

## Tests and release

- FlashOps suite: 152 tests OK.
- Contifico math suite: 4 tests OK.
- New customer create path: shape validation, explicit confirmation, duplicate
  guard call and safe response are unit tested with mocked MCP results. No
  customer write was made during verification.
- Fiscal FAC remains blocked; no real invoice or COT created in verification.
