# Judge quickstart — review FlashOps in ~10 minutes

## What to look for first

1. **README** — what is real vs adapter, measured evidence, quick start.
2. **`/chat`** (run locally) — local Qwen task, blocked Nexus fallback, savings
   panel.
3. **`/`** incident console — human approval and verified remediation.
4. **`docs/MEASURED_EVIDENCE.md`** — real AMD/Intel runs and redactions.
5. **`docs/EVALUATION_MATRIX.md`** — rubric mapping.
6. **`docs/BUSINESS_CASE.md`** + **`docs/MARKET_READINESS.md`** — Startup track
   business value and integration plan.

## Reproduce offline (no GPU, no network, no paid calls)

```bash
git clone https://github.com/Rafa-Innerchispa/inneros-flashops.git
cd inneros-flashops

PYTHONPATH=src:. python -m unittest discover -s tests -p "test_*.py" -v
python scripts/demo_task_lifecycle.py
```

Expected: **71 tests OK**; demo prints real SQLite counters `done 2, failed 1,
pending 0` and `nexus_calls_today: 0`, with `"simulated_inference": true` for
the clearly labeled offline HTTP adapter.

For the voice/OAuth front-end and the isolated Vultr deployment shape, see
[FRONTEND_OAUTH.md](FRONTEND_OAUTH.md).

## Run with a real local model

If you have Ollama:

```bash
ollama serve
ollama pull qwen2.5-coder:7b

export PYTHONPATH=src:.
export FLASHOPS_DATA=./var
export FLASHOPS_LOCAL_URL=http://127.0.0.1:11434/v1/chat/completions
export FLASHOPS_LOCAL_MODEL=qwen2.5-coder:7b

python -m flashops.ops_cli enqueue "Reply with exactly: JUDGE_OK" --task-id judge-1
python -m flashops.ops_cli run-once
```

Expected: `selected_lane: local_qwen`, `validated: true`, task `done`, no
Fireworks call.

Then start the front-end:

```bash
export FLASHOPS_HOST=127.0.0.1
export FLASHOPS_PORT=8791
export FLASHOPS_RECEIPTS=./receipts
python -m service.server
```

Open `http://127.0.0.1:8791/chat`.

## What to test in `/chat`

1. **Local primero**: send `Reply with exactly: LOCAL_OK`. Show lane/model/
   latency/tokens and provider spend `$0.00`.
2. **Nexus explícito** without owner gate: send a message. Expected:
   `[nexus] FLASHOPS_NEXUS_AUTHORIZED is not set`, task `failed`, zero cloud
   calls.
3. **Auto · local → Nexus**: same fail-closed behavior if local fails and owner
   gate/key/budget are absent.
4. Optional: if the owner provides a key and explicitly sets
   `FLASHOPS_NEXUS_AUTHORIZED=1`, the same task can use Nexus Auto; budget is
   reserved before the call.

## What to inspect in code

- `src/flashops/queue.py`: SQLite `BEGIN IMMEDIATE` claim, lease-only
  completion, idempotent recovery.
- `src/flashops/router.py`: local-first validation, explicit Nexus mode,
  fail-closed budget gate.
- `src/flashops/budget.py`: kill switch, daily/monthly/call limits,
  authorization, reservation/reconciliation.
- `service/server.py`: server-enforced approval, frozen approved snapshot,
  bounded remediation verification, security headers/body cap.
- `service/fault.py`: bounded CPU/disk injection, marker-verified cleanup,
  free-space reserve.
- `src/flashops/chat.py`, `service/chat_api.py`, `static/chat.html`: chat is a
  view over the same queue/router, not a separate orchestrator.

## Important honesty notes for judging

- The offline lifecycle demo uses a **deterministic HTTP stub** labeled
  `simulated_inference: true`; it is not presented as model inference.
- Real measured runs are AMD vLLM Qwen3-Coder-30B, Intel Ollama
  qwen2.5-coder:7b, and earlier AMD Nexus Auto open-model turns. Raw receipts
  with internal hostnames are private; redacted reproductions are in
  `evidence/`.
- Local avoided-cost `$0.00296/turn` is a **configurable estimate**, not a bill;
  local provider spend `$0` excludes GPU/electricity/amortization.
- Nexus closed-model figures are **list-price estimates**, not Fireworks
  charges. Fireworks support confirmed this in writing on 19 Dec 2026.
- The repo is a sanitized staging export; the private InnerOS platform,
  credentials, customer data and production configuration are not included.
- FlashOps is a prototype; see `docs/LIMITATIONS.md` for what is not
  production-ready.

## Rubric checklist (Startup track)

| Criterion | Weight | Where to look |
|---|---:|---|
| Business value | 30% | `docs/BUSINESS_CASE.md`, measured runs, before/after workflow |
| Market readiness | 25% | `docs/MARKET_READINESS.md`, InnerChispa integration table, 30/60/90 pilot |
| Technical execution | 20% | `tests/` (34), `service/server.py` gate, `queue.py`, `router.py`, `budget.py` |
| Presentation/demo | 20% | `docs/DEMO_SCRIPT.md` (4 min, human speaker), `/chat`, `/` |
| Documentation | 5% | README, ARCHITECTURE, TECHNOLOGIES, MEASURED_EVIDENCE, LIMITATIONS, SECURITY |
