# Judge rubric alignment — Startup track

Official Startup weights from the Fireworks Ultra-fast Buildathon rubric page:
Business value **30%**, Market readiness **25%**, Technical execution **20%**,
Presentation and demonstration **20%**, Documentation **5%**.

## Business value — 30%

**Problem:** on-call automation and agent fleets often either act on a single
noisy alert or assume a command succeeded because it exited zero. They also
send routine reasoning to paid cloud models by default, with weak spend
controls.

**What FlashOps changes:**

- Converts multiple host signals into one evidence-backed hypothesis with a
  measured latency/tokens cost per lane.
- Keeps routine triage on local hardware; the measured AMD local lane handled a
  real CPU incident in 2.44 s at 64.3 tok/s. Local Ollama handled a real router
  task in 0.64 s and a live telemetry correlation in 3.19 s.
- Refuses to mutate the host without a human approval bound to the snapshot.
- Refuses to mark failed inference as done and refuses paid fallback unless
  owner authorization, key and budget all pass.

**Quantified benefit to validate with a customer pilot:** time from alert to
reviewable hypothesis, percentage of routine tasks kept local, avoided paid
calls, and reduction in unverified “fixed” claims. The hackathon measurements
prove the mechanics and per-turn latency; they are not yet a customer ROI
study.

## Market readiness — 25%

**Existing InnerChispa workflows it fits:** InnerOS already coordinates agent
lanes, runs local vLLM on owned hardware, has a paid-API guard and records
receipts. FlashOps reuses those patterns in a standalone stdlib-only package:
same budget environment names, local-first lane, explicit human gate and
receipts.

**What is ready now:** single-host deployment for a controlled demo or pilot;
no third-party Python dependencies; SQLite queue; loopback server; CLI and
two UIs; reproducible offline demo; tests.

**Steps still needed to offer it to customers:**

1. Add authentication/SSO and TLS in front of any non-loopback deployment.
2. Map SQLite queue/receipts to the customer's task store and evidence archive
   (for InnerChispa, the private InnerOS stores).
3. Replace manual `run-once` with a supervised worker service, health checks,
   retry/backoff and alerts.
4. Define supported telemetry sources and per-customer thresholds; today the
   collector targets Linux `/proc`, journal and Docker.
5. Add approval identity/audit (who approved, role, timestamp, immutable log)
   and cryptographically signed receipts if required.
6. Run a bounded pilot on a staging host; validate false-positive rate,
   operator time saved and escalation path.
7. Package pricing/SLA and support boundaries. Current code is a prototype,
   not a production SLA product.

## Technical execution — 20%

**Working end to end:** real host telemetry → alerts → local completion →
hypothesis → approval → bounded remediation → host re-read → `verified` receipt;
SQLite enqueue → exclusive lease → local router → validation → done/failed;
expired lease recovery; budget reserve/reconcile; `/ops` dashboard.

**Engineering decisions to highlight:**

- Stdlib only, small surface, easy to inspect.
- SQLite `BEGIN IMMEDIATE` claims and budget transactions.
- Fail-closed paid gate with kill switch and limits.
- Server-side human gate; approved snapshot frozen; failed runs cannot be
  approved; remediation only acts if a fault is active.
- Bounded fault injection with marker-verified PID cleanup and free-space
  reserve.
- Chat Ops front-end over the same SQLite queue: explicit Local / Auto / Nexus
  modes, per-turn lane/model/latency/tokens, local-vs-Nexus savings cards, and
  fail-closed Nexus mode.
- Explicit separation of real runs vs deterministic offline adapter.
- 34 offline tests, including security and chat regressions.

**Known limits:** single-host SQLite, at-least-once recovery, no auth on local
UI, basic telemetry, best-effort JSON parsing, no cache accounting, no
cryptographic receipt signing. See [Limitations](LIMITATIONS.md).

## Presentation and demonstration — 20%

Use [DEMO_SCRIPT.md](DEMO_SCRIPT.md): a four-minute human-spoken script with a
live local task in `/chat` or CLI, blocked paid fallback, incident evidence and
a clear business close. Show a real input and result on screen. Do not use
AI-generated voice or video. Required sentence: “My favorite feature about
Fireworks Nexus is…” with a concrete build example.

Recommended live path if AMD vLLM is unavailable: Intel Ollama
`qwen2.5-coder:7b` for the local task and telemetry correlation, plus the
historical AMD receipts for the bounded fault/remediation result. State clearly
which host/model is live and which numbers are historical.

## Documentation — 5%

This repository includes English README, architecture and state diagrams,
technology list, measured evidence with hashes and redactions, timeline and
original commit references, economics/billing clarification, limitations,
security notes, configuration example, installation/run instructions,
reproducible offline demo and submission texts.

Every claim distinguishes measured vs estimated vs adapter. Raw private
receipts are not exposed; hashes and measured fields allow comparison with the
private originals.
