# Measured evidence

This document separates **measured**, **estimated**, **redacted** and
**unavailable** evidence. Dates are UTC unless noted. No metric below was
invented or retroactively generated.

## 1. Historical AMD receipts (raw copies private)

The original repository pinned two receipts from the 15 December 2026 AMD
demonstration. Their raw JSON contains an internal hostname, so the public
staging repository keeps only their hashes and the measured fields below. The
raw files remain in the private InnerOS repository at commit `a9e826b5`.

| Receipt | SHA-256 of original file | Measured fields |
|---|---|---|
| `approved-3fdf5801cc8c6da6.json` | `E545F67C787F2290A2EBFF9B7856AA6AD66B63127ACAD95994DA3E6D272D9D11` | approved 2026-12-15 06:33:47; lane `local_qwen`; model `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ`; latency **2.44 s**; **64.3 tok/s**; confidence **0.75**; 4 evidence items; human approval receipt |
| `remediation-1cb02dbc73d1f1b4.json` | `CCA78DD8B71208061AD274634F31B5BC8A7ECD7B339D4622F6A2D88ED94D4E37` | 2026-12-15 06:33:52; `killed: 14`; `fill_removed: true`; CPU **87.9% → 0.4%**; load1 **4.32 → 4.05**; free disk **199.8 → 200.8 GB**; alerts 1 → 1 (heartbeat info); `verified: true` |

The receipt ID is a truncated hash identifier, **not a cryptographic
signature**. The system wrote the file; the model did not sign or author it.

### Earlier 15 December AMD Nexus Auto runs (private demo receipts)

These receipts were written in the AMD demo directory before the final pinned
pair. They are useful because they show both successful and failed
verification, rather than only the polished run.

| Receipt | Time | Lane / model | Measurement | Hypothesis summary |
|---|---|---|---|---|
| `approved-502fc8ec5c374739.json` | 04:26:39 | `nexus_auto` / `deepseek-v4p1-flash-1017-ultrafast` | **1.84 s**, **142.6 tok/s** | “No actionable incident”, confidence 0.95 |
| `approved-f3b0fe46a7f739f7.json` | 04:27:20 | `nexus_auto` / `glm-5p3-flash` | **2.01 s**, **82.0 tok/s** | “All systems nominal”, confidence 0.95 |
| `approved-df153853b59e0dbf.json` | 04:28:41 | `nexus_auto` / `glm-5p3-flash` | **2.41 s**, **93.6 tok/s** | “Elevated CPU utilization, likely benign”, confidence 0.25 |
| `remediation-e70f0a30772a4e59.json` | 04:28:46 | human-approved remediation | `killed: 14`, `fill_removed: true`; CPU **88.4% → 0.2%**; load1 7.04 → 6.48; free **130.0 → 131.0 GB** | `verified: true` |

Two earlier remediation attempts (`c1c023702242bce5`, `eb9000b1e1abecf9`)
recorded `verified: false`: the CPU reading was missing or did not show
recovery. That is why the verification gate computes `verified` from host
state instead of assuming a zero exit code means success.

## 2. 19 December AMD bounded incident

Source: internal KPI dossier written 2026-12-19T19:20:34Z and the live demo
state on the AMD host. Raw hostname/IP are omitted here.

| Signal | Value |
|---|---|
| Baseline CPU → injected | **2.2% → 89.1%** |
| Baseline load1 → injected | **2.12 → 5.56** |
| Derived alert during injection | `CPU 89.1% busy` (warning) |
| Local model | `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ` |
| Local correlation | **2.27 s**, **65.2 tok/s**, **148 output tokens**, confidence 0.70, title “High Disk Usage on [internal host]” (hostname redacted) |
| Earlier local run same day | 5.4 s, 28.5 tok/s, 154 output tokens, confidence 0.30 |
| Nexus lane | `ok: false`, `FIREWORKS_API_KEY not set on host` — **no cloud call, no spend** |
| Human approval receipt | `c6b4f269d8c4506e`, lane `local_qwen` |
| Remediation receipt | `1efc23775d205a03`; `killed: 0`, `fill_removed: true`; CPU 1.8% → 0.4%; free 107.9 → 108.8 GB; `verified: true` |
| Post-remediation host | load1 0.22, CPU 0.7%, memory 53.6%, root disk 74.0%, vLLM up, fault inactive |

Note: the host was already at 74% root-disk usage, so the local model focused
its low-confidence hypothesis on disk rather than the injected CPU spike. That
is a real example of why the output is a hypothesis for a human, not an
autonomous command.

## 3. 18 December Challenge 03 ops-router evidence

Source: Intel worktree branch `cursor/flashops-challenge03-demo` at commit
`752741f1cf5930e32fbdd81b08a2f76670927ce7` (commits `61a6ebcd`, `c906fee0`,
`752741f1`). The worktree evidence file records:

| Check | Result |
|---|---|
| Unit tests at that time | 6 passed in 0.11 s; **simulated lanes**, no paid calls |
| `/ops` and `/api/ops/metrics` | HTTP 200 on isolated server |
| Real local task `demo-ch03-1` | lane `local_qwen`, model Qwen3-Coder-30B, latency **1.09 s**, 3 output tokens, text `QUEUE_OK` |
| Nexus fallback with fallback requested but unauthorized | error `FLASHOPS_NEXUS_AUTHORIZED is not set`, `nexus_skipped: budget_or_authorization`; no API call |
| Recovery | expired lease recovered count 1 |
| Nexus real | blocked — `FIREWORKS_API_KEY` unset; no spend |

**Defect found during this staging audit:** the original Challenge 03 queue
marked the blocked fallback task as `done` even though its result contained an
error. The staging export fixes that: a non-`ok` result is now stored as
`failed`, and regression test
`test_failed_inference_marks_task_failed_not_done` covers it. The historical
database was not modified.

## 4. Live local validation on 20 December 2026

The first staging attempts against the AMD vLLM endpoint reset connections
(`Connection reset by peer`). Root-cause inspection found a local GPU scheduler
was repeatedly switching from chat to a video mode whose ComfyUI container
failed before becoming healthy; the failed video attempts interrupted vLLM
during its approximately 10–15 minute model load.

The owner ordered the automatic video window disabled. Chat/Qwen was pinned
with the existing GPU switch, vLLM finished loading in **614.2 s**, and AMD
live tests were repeated successfully. Before AMD was restored, Intel Ollama
`qwen2.5-coder:7b` was also used as an available local OpenAI-compatible
backend. No Fireworks key or Nexus authorization was set in any of these
validations.

### 4.1 Real task lifecycle

`ops_cli enqueue` → `ops_cli run-once` against local Ollama:

| Field | Value |
|---|---|
| Task | `live-local-intel-20261219` |
| Selected lane | `local_qwen` (lane label; backend was Ollama) |
| Model | `qwen2.5-coder:7b` |
| Latency | **0.64 s** |
| Output tokens | **6** |
| Throughput | **9.4 tok/s** |
| Text | `FLASHOPS_LIVE_OK` |
| Validated / task status | `true` / `done` |
| Queue after run | pending 0, leased 0, done 1, failed 0 |
| Nexus calls / budget spend | **0 / $0.00** |

Raw redacted output: [`evidence/live_local_task_20261219.json`](../evidence/live_local_task_20261219.json).

### 4.2 Real telemetry + local correlation + human approval

Staging `service.server` was started on loopback port `18879` with temporary
receipts. It read Intel host telemetry and called the local Ollama endpoint.
No fault injection and no remediation were performed in this validation.

| Field | Value |
|---|---|
| Host telemetry (redacted host) | load1 5.99 on 8 cores; CPU 50.0%; memory 55.3%; root disk 56.6% used, 369.3 GB free; 0 SSH auth failures; 22 containers |
| Alerts | warning `cpu_load` (75% of cores); warning `inference` because the vLLM health probe at :8000 was unreachable (Intel serves Ollama at :11434 instead) |
| Local correlation | **3.19 s**, **144 output tokens**, **45.1 tok/s**, model `qwen2.5-coder:7b` |
| Hypothesis | “Routine Noise”, confidence 0.20, root cause “Normal system load and resource usage within expected limits.” |
| Human approval | receipt `19cef1fcea60d2d1`, decision `approved`, snapshot digest `408a0b696e13b0a0`, approved by `rafael-local-validation` |

Redacted reproduction: [`evidence/live_incident_local_20261219.json`](../evidence/live_incident_local_20261219.json).

### 4.3 Live Chat Ops front-end (`/chat`)

The staging server was started on Intel loopback port `18879` with a temporary
SQLite data directory, local Ollama `qwen2.5-coder:7b`, and
`FLASHOPS_LOCAL_REFERENCE_USD_PER_TURN=0.00296`. No Fireworks key or Nexus
authorization was present.

| Check | Result |
|---|---|
| `GET /chat` | HTTP 200, 17,387 bytes |
| Local chat message | `CHAT_LOCAL_OK`, model `qwen2.5-coder:7b`, **0.31 s**, 4 output tokens, 13.0 tok/s, task `done` |
| Local spend / avoided estimate | provider spend **$0.00**; configurable avoided estimate **$0.00296** (not a bill) |
| Nexus explicit chat message | `ok: false`, error `FLASHOPS_NEXUS_AUTHORIZED is not set`, task `failed`, zero Nexus calls |
| Queue after both | done **1**, failed **1**, pending 0, leased 0 |
| Chat transcript | user/assistant messages persisted in SQLite `chat_messages` |

Redacted reproduction: [`evidence/live_chat_local_20261219.json`](../evidence/live_chat_local_20261219.json).

### 4.4 AMD vLLM Qwen3-Coder-30B restored

After the automatic video window was disabled and chat pinned:

- `docker ps` showed `inneros-vllm-qwen3-coder-30b-awq` running.
- `GET /v1/models` returned HTTP 200 with model
  `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ`.
- GPU mode status: `modo_activo: chat`, `salud.chat: true`,
  `trabajos: running 0, pending 0`, `checkpoints: 0`.

| Check | Result |
|---|---|
| Real `ops_cli run-once` task | **0.12 s**, **5 output tokens**, **42.7 tok/s**, text `FLASHOPS_AMD_OK`, task `done`, zero cloud calls |
| `/chat` local message | **0.66 s**, **6 output tokens**, **9.1 tok/s**, text `FLASHOPS_AMD_CHAT_OK`, provider spend **$0.00**, avoided estimate **$0.00296**, task `done` |
| `/chat` Nexus explicit message | `ok: false`, `FLASHOPS_NEXUS_AUTHORIZED is not set`, task `failed`, zero Nexus calls |
| Queue after both chat messages | done **1**, failed **1**, pending 0, leased 0 |
| Live telemetry | load1 1.72 on 16 cores; CPU 3.4%; memory 41.3%; root disk 73.9% used, 109.07 GB free; 0 auth failures; 14 containers; vLLM healthy |
| Local Qwen3 incident correlation | **3.27 s**, **177 output tokens**, **54.2 tok/s**, confidence **0.65**, 483-character prompt |
| Hypothesis | “High Disk Usage on [internal host]”, root cause focused on disk pressure; proposed investigation only |
| Human approval | receipt **`382b40f5c5fd0b93`**, decision `approved`, snapshot digest `7ebc6b55e77fd076`, approved by `rafael-amd-local-validation` |
| Remediation | **Not called** — no fault was injected |

Redacted reproductions:
[`evidence/live_amd_task_20261220.json`](../evidence/live_amd_task_20261220.json),
[`evidence/live_amd_chat_20261220.json`](../evidence/live_amd_chat_20261220.json),
and [`evidence/live_amd_incident_20261220.json`](../evidence/live_amd_incident_20261220.json).

## 5. Staging verification results

Run in this workspace on 2026-12-20 (UTC) and on the Intel host:

```text
PYTHONPATH=src:. python -m unittest discover -s tests -p "test_*.py" -v
Ran 44 tests ... OK
```

Covered: queue exclusivity, input validation, lease-only completion, idempotent
recovery, budget authorization/kill switch/call limit/reconciliation, router
local-first behavior, blocked fallback, authorized fallback with fake lanes,
explicit Nexus routing and denied Nexus routing, empty-output failure, failed
task not marked done, duplicate task rejection, metrics path redaction, fault
bounds, server approval gate, frozen approved snapshot, verified remediation,
failed-run approval rejection, unknown-lane rejection, body-size cap, security
headers, Chat Ops local persistence/savings, blocked Nexus chat task, chat
claiming its own task, chat input validation, `/chat` page serving and offline
demo reproducibility.

The 20 Dec front-end extension added ten auth/session/Origin/key-file tests and
the live browser smoke below. Auth tests use temporary test secrets only and
make no provider call.

No test made a network call to Fireworks or any paid provider.

## 6. Evidence gaps

- Nexus Account ID and the two required Nexus screenshots (Usage and Savings)
  are owner-account evidence and are not included in the public repository.
- Exact billed token/cache counts for FlashOps-only turns are not available:
  the code records output tokens, latency and optional `usage.cost`, not cache
  hit tokens.
- Fireworks support could not confirm whether any usage was pending or whether
  hackathon credits applied (see [Nexus economics](ECONOMICS_NEXUS.md)).
- The 3-run internal benchmark note (Nexus Auto mean 1.53 s / 600 tokens /
  $0.00296 per run; local Qwen mean 6.53 s / 440 tokens / $0) is reported in
  the internal Notion log but its raw per-run files were not available in this
  audit. It is therefore labeled **internal note, not reproduced**.

## 7. Front-end v0.3 live smoke (20 Dec 2026 UTC)

- Served `/chat` returned HTTP 200 from the AMD demo host and rendered in the
  attached Chrome browser with the new sidebar, animated orchestration core,
  three lane selectors, live savings/status cards, voice controls, quick
  prompts and authenticated-session placeholder.
- Real local Qwen3-Coder-30B turn through the new composer:
  prompt `Responde exactamente: UI_V030_OK` → reply `UI_V030_OK`, **0.15 s**,
  **7 output tokens**, **47.6 tok/s**, lane `local_qwen`, estimated local
  avoided value `$0.00296`, provider spend `$0`, queue `done 3 / failed 0`.
- “Nuevo hilo” produced the empty-thread welcome view with quick prompts and
  “Ver historial completo” restored all six transcript rows; SQLite history was
  not deleted.
- Voice input/output are feature-detected in the page; the browser exposed the
  controls without the unavailable fallback. Automated smoke did not grant a
  microphone permission or capture audio, so live dictation remains a manual
  browser check over HTTPS/localhost with microphone permission.
- OAuth/session gate verified by 10 offline tests: missing config fail-closed,
  signed state/session expiry and tamper rejection, `401` without cookie,
  authenticated state access, cross-origin POST `403`, and Nexus key-file
  source. The local LAN demo intentionally runs `FLASHOPS_AUTH_MODE=off`;
  production/Vultr must use `required` and real owner-provided OIDC settings.

## 8. Final hackathon workspace and verification — v0.9.4 (20 Dec 2026 UTC)

This section records the state after the multi-surface workspace, tenant
factory and owner MCP integration. Earlier sections remain historical snapshots
and are not rewritten.

- **Judge surface:** `https://flashops.pcdoctor.ai/` is public and requires no
  username, password, API key or account. It opens in **English by default**
  with an `ES` button that switches to Spanish; the toggle was exercised in a
  real browser (`lang=en → es → en`). `default_model=nexus-auto`,
  `nexus_available=true`, four visible choices (`auto`, `qwen3-coder-30b`,
  `qwen2.5-coder-7b`, `nexus-auto`) and public persona `ralphi-ia-v1`.
  The judge release is `releases/v23` (rollback `v21`).
- **Production surface:** `https://ralfi.pcdoctor.ai/` requires InnerAuth or
  Google OAuth and is not a judge credential. Admin catalog is 33 models
  (30 Nexus + 3 local) with `nexus-auto` default; employees and guests never
  receive direct Nexus models. Production release is `releases/v23` (rollback
  `v22`); both live services reported `active` and `/health` reported
  `ok=true`, `nexus_available=true`.
- **Owner MCP gateway:** `ralfi_owner` profile on loopback `:8253`, canonical
  backend `:8102`, OAuth passthrough and server-side owner token; 27 bounded
  tools. Bright Data MCP was reachable with 34 tools and a real Google search
  returned five organic results. Notion page search returned real workspace
  pages. Existing public gateway `:8250` / `chatgpt_compact` was left intact.
- **Second Brain tenant factory:** production migration added
  `tenant_entitlements` and role `tenant_admin` without altering existing
  tenants; `provision_second_brain_tenant` is idempotent by `external_ref`.
  Limits are internal safety caps (500 Nexus/month, 100 local/month, 1024 MB),
  not published commercial pricing.
- **Offline verification:** `Ran 121 tests in 23.270s — OK`; `node --check
  static/live.js`, `python -m compileall -q service tests` and
  `git diff --check` passed. No test made a paid network call.
- **Honest limits:** tenant entitlements are not yet bridged to Commerce
  subscriptions; per-tenant Notion OAuth, invitation UI and monthly quota
  enforcement remain pending. Cloudflare/public endpoints reduce abuse but do
  not make an anonymous demo invulnerable.
- **Submission confirmation:** Rafael recorded the human-voice demo and
  confirmed final submission. Fireworks shows **Project submitted** on
  20 Dec 2026 at 20:47:23 UTC, submission ID
  `420c7383-14d1-476d-810b-a71dac6e99e8`, entry locked and **Watch demo**
  available on the project card.
