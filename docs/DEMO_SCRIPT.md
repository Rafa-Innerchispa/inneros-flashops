# Four-minute demo script (human speaker)

**Rules:** speak in your own voice; AI-generated voices/videos are prohibited.
Recording stops at 5 minutes, so target 4:00. Show a real input and result on
screen. Hide API keys, email addresses and billing details before recording.

## 0:00–0:20 — Problem

“On-call automation usually fails in one of two ways: it acts on a single noisy
alert, or it assumes a command worked because it exited zero. Agent fleets also
send routine work to paid cloud models by default. We built InnerOS FlashOps to
make the evidence and the cost visible before anyone acts.”

## 0:20–0:45 — What FlashOps is

“FlashOps has two loops. The incident loop turns live host telemetry into a
hypothesis, requires a human approval bound to that exact snapshot, then
remediates only the bounded fault it started and re-reads the host to verify
recovery. The task loop is a local-first router: SQLite queue, exclusive lease,
local model first, validation, and a hard budget gate before any Nexus
fallback.”

Show the architecture diagram from the README or a slide.

## 0:45–1:20 — Ops router live

On screen: `/chat` (preferred) or terminal + `/ops`.

1. Open `/chat`; point to the side panel: **Local primero**, Nexus key
   ausente/autorización off, local model `Qwen3-Coder-30B` on AMD vLLM (or the
   live local model you are recording), and the savings cards.
2. In the chat box, send a real local task such as
   `Reply with exactly: FLASHOPS_DEMO_OK` in **Local primero** mode.
3. Show the assistant bubble: lane `LOCAL`, model, latency, output tokens and
   “ahorro est. $0.00296”; show the queue pill `done 1` and provider spend
   `$0.00`.

CLI equivalent if preferred:
   `python -m flashops.ops_cli enqueue "Reply with exactly: FLASHOPS_DEMO_OK" --task-id demo-live`
   and `python -m flashops.ops_cli run-once`.

Say: “This is real local inference over an OpenAI-compatible endpoint. The
queue claimed the task, the router measured latency and tokens, and the chat is
only a view over that same queue. No cloud call was made. The local provider
spend is zero; the avoided amount is an explicit configurable estimate, not a
bill.”

## 1:20–1:50 — Paid fallback is blocked

1. In `/chat`, switch to **Nexus explícito** and send
   `Reply with exactly: CLOUD_SHOULD_NOT_RUN` (or use the CLI fallback task
   below).
2. Show the red/blocked assistant bubble:
   `[nexus] FLASHOPS_NEXUS_AUTHORIZED is not set`; queue pill now shows
   `failed 1`; Nexus calls today 0.

CLI equivalent:
   `python -m flashops.ops_cli enqueue "FORCE_LOCAL_FAIL" --task-id demo-block --allow-nexus-fallback`
   then `run-once`; show `ok: false`, error
   `FLASHOPS_NEXUS_AUTHORIZED is not set`, `nexus: null`, and task status
   `failed` (not `done`).

Say: “Even though the task opted in to fallback, the owner gate is closed. The
router fails closed, marks the task failed, and makes zero cloud calls. If the
owner enables the gate, the code reserves budget before the call and reconciles
the reported cost after.”

## 1:50–2:55 — Incident loop and human gate

If a safe isolated demo host is available, show the live flow:

1. Open `/`. Click **Inject bounded fault** (or show the already captured CPU
   spike 2.2% → 89.1% from the 19 Dec AMD run if injecting during recording is
   not safe).
2. Click **Correlate — local + Nexus**. If no Nexus key is configured, show
   the local card with measured latency/tokens and the Nexus card saying
   `FIREWORKS_API_KEY not set`; explain that this is the fail-closed state.
3. Click **Approve**. Show receipt ID and snapshot digest.
4. Click **Remediate + verify**. Show before/after CPU or free disk and
   `verified: YES`.

If using the historical AMD receipt, show the redacted evidence table:
“On 15 December the local Qwen3-Coder-30B lane correlated a real CPU incident
in 2.44 seconds at 64.3 tokens per second. After human approval, remediation
stopped 14 burners and the host re-read showed CPU dropping from 87.9% to 0.4%
and free disk rising from 199.8 to 200.8 GB, with `verified: true`.”

Say: “The UI button is not the security boundary. The server returns 409 if
remediation is called without a matching approval receipt. And a failed
inference cannot be approved.”

## 2:55–3:30 — Nexus use and economics

Show Nexus Desktop Overview or redacted Analytics totals if permitted; hide
keys, email and billing.

“We used Fireworks Nexus Auto with Cursor, Codex CLI and OpenCode during the
build week. In the FlashOps comparison, Nexus Auto resolved DeepSeek and GLM
open models and measured 1.84 to 2.41 seconds per turn. The local lane handled
the routine correlation on owned hardware. Fireworks support confirmed on
December 19 that closed-model costs shown in Analytics are list-price
estimates, not Fireworks charges, and that Fireworks-hosted Nexus Auto turns
count against the Pro allowance and pause at the limit rather than becoming
paid overages. The separate Fireworks Platform balance is only used by a
Platform key.”

Add honestly: “We do not claim the dashboard's account-wide savings estimate
as FlashOps cash saved; it includes other work and closed-model list-price
estimates.”

## 3:30–3:50 — Business value and next steps

“For InnerChispa, this is the same local-first and evidence-first pattern we
need in InnerOS operations: keep routine work local, make paid escalation
explicit, and verify outcomes against the host. The next step is a controlled
pilot with authentication, a supervised worker and integration with the
private InnerOS task and evidence stores. Today this is a reproducible
prototype, not a production SLA service.”

## 3:50–4:00 — Required closing line

“My favorite feature about Fireworks Nexus is how cleanly it lets us compare a
cloud open-model lane against our local model on the same real incident
prompt, with latency and token measurements, while keeping the paid lane
behind an explicit owner gate. For example, on our AMD host Nexus Auto returned
a DeepSeek open-model hypothesis in 1.84 seconds while the local Qwen lane
handled routine correlation on our own hardware.”

## Recording checklist

- [ ] Human voice only; no AI voice/video.
- [ ] Real terminal output visible (live local Ollama/vLLM, or clearly labeled
      historical receipt if live inference is unavailable).
- [ ] `nexus_authorized: false`, zero cloud calls, blocked fallback shown.
- [ ] Approval receipt and verified remediation shown.
- [ ] No keys, tokens, email addresses, billing details, private IPs or
      hostnames visible.
- [ ] Duration ≤ 5:00 (target 4:00).
- [ ] Say the required “My favorite feature about Fireworks Nexus is…” sentence.
