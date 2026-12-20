# Business case — why FlashOps matters

## One-line thesis

**FlashOps turns infrastructure alerts and agent tasks into evidence-backed
decisions with a human gate, while routing routine work to owned local models
and keeping paid Fireworks Nexus calls behind an explicit budget and owner
gate.**

This is a hackathon prototype, not a claim of production revenue. The business
case below separates observed build evidence from pilot hypotheses.

## Who has the problem

1. **Small infrastructure and MSP teams** (the InnerChispa / PC Doctor
   operating context): a handful of people run servers, networks, cameras,
   applications and customer sites. They receive alerts but lack a 24/7 NOC and
   cannot send sensitive data or unrestricted agent actions to a cloud service.
2. **Teams adopting coding/ops agents**: agents can propose or execute work,
   but without leases, receipts, human gates and spend controls it is hard to
   know what ran, whether it worked, or what it cost.
3. **Privacy-sensitive SMBs**: data and operations must stay on owned or
   dedicated infrastructure, yet occasional escalation to a frontier cloud
   model is valuable when a hard problem justifies it.

## Pain points

- **Alert noise → manual triage.** A single CPU/disk/auth signal is not an
  incident hypothesis; correlating signals takes operator time.
- **Unverified remediation.** A command exiting zero is not proof the host
  recovered. Teams need before/after evidence.
- **Agent coordination gaps.** Tasks can be stranded, duplicated, lost on
  worker death, or closed as “done” after a failed model call.
- **Uncontrolled inference spend.** Cloud fallback can silently become the
  default; tool/provider billing boundaries are confusing; closed-model
  estimates are not invoices.
- **Data locality and lock-in.** Some work should remain on local hardware;
  some should use Fireworks-hosted open models through Nexus Auto; a minority
  may need a specific frontier provider.

## Product answer

Two cooperating loops on one local control plane:

1. **Incident loop:** live telemetry → derived alerts → local/optional Nexus
   hypothesis → human approval bound to the snapshot → bounded remediation →
   host re-read → `verified` receipt.
2. **Task loop:** SQLite queue → exclusive lease → local model first →
   non-empty output validation → `done`/`failed` → lease recovery; Nexus Auto
   fallback only when task, owner, key and budget all allow it.

`/chat` exposes the task loop as a chat-style console so a non-CLI operator can
use it. It is a view over the same queue, not a separate orchestration engine.

## Value drivers and how to measure them

| Value driver | Metric for a pilot | Why it matters |
|---|---|---|
| Faster triage | median minutes from alert/snapshot to reviewable hypothesis | Less operator time on first response |
| Better decisions | % hypotheses accepted / edited / rejected by operator | Measures usefulness, not just speed |
| Safer operations | % remediations with approval receipt + verified host recovery | Reduces unverified “fixed” claims |
| Cost control | % tasks served local; Nexus turns per 100 tasks; blocked fallback count; spend vs budget | Keeps routine work on owned hardware and prevents surprise cloud usage |
| Reliability | stale leases recovered; failed tasks not marked done; duplicate claims prevented | Makes agent delegation auditable |
| Data locality | % tasks whose prompt/output never leaves the local network | Required for sensitive infrastructure |

The hackathon measured mechanics, not customer ROI: local AMD Qwen3-Coder-30B
handled a live incident correlation in 2.44–3.27 s at 54–65 tok/s depending on
run; local tasks ran in 0.10–0.66 s; Nexus Auto resolved DeepSeek/GLM open
models in 1.84–2.41 s on 15 Dec. Those are per-run observations, not an SLA.

## Illustrative ROI model (assumptions must be replaced by pilot data)

> **This is a worked example, not a measured customer result.**

Assume a small ops team handles **100 incidents/month**, with **15 minutes of
first-response triage** each (25 operator-hours/month). If FlashOps reduces
triage time by **20%**, that saves **5 operator-hours/month**. At a fully
loaded cost of **$25/hour**, the illustrative labour value is **$125/month**.
If it prevents one **30-minute** unverified remediation per month, that is
another **$12.50/month** of illustrative time.

On the cost side, owned local inference has **$0 provider charge** in the
receipts, excluding GPU amortization/electricity; Nexus Pro is **$8/month** on
the shared account. At a list-price reference of roughly **$0.00296 per cloud
turn** from the internal 15 Dec note, even 1,000 escalated turns would be
about **$2.96** of estimated usage value before plan allowances. The real
economic case is not the subscription price alone; it is **keeping the routine
80–95% local** while making the remaining cloud escalation deliberate.

Pilot owners must measure actual triage minutes, operator cost, GPU/electricity
and Nexus usage rather than reusing these assumptions as results.

## Why now

- Fireworks Nexus Auto makes it practical to route tasks to Fireworks-hosted
  open models with a single `auto` model ID and usage/savings visibility.
- Local 30B-class coding models now give useful structured correlation on
  owned hardware; the AMD Qwen3-Coder-30B run is evidence.
- Agent adoption is moving faster than the guardrails around task leases,
  approval, verification and spend.
- InnerChispa already operates local AMD/Intel inference, an agent platform,
  MSP/PC Doctor operations and a multi-product SMB customer base — a realistic
  first distribution channel.

## Differentiation

| Alternative | What it does well | Gap FlashOps targets |
|---|---|---|
| Traditional monitoring/paging | Alert delivery, escalation policies | Does not produce a measured model hypothesis or verified local remediation receipt |
| Generic agent frameworks | Tool calling and orchestration | Often lacks host telemetry evidence, human approval bound to snapshot, local-first budget gate and lease recovery in one small deployable |
| Pure local AI | Data locality, low marginal cost | No deliberate escalation path or model/latency comparison |
| Pure cloud AIOps | Strong models, managed scale | Data leaves the network; routine work pays cloud prices; less control over host mutation |
| Fireworks Nexus alone | Open-model routing, Ultra-fast, usage visibility | Does not decide whether a host mutation is safe, verify recovery or enforce a task-level budget gate |

FlashOps is complementary to Fireworks Nexus: Nexus is the cloud reasoning lane;
FlashOps is the local operational control plane that decides when to use it and
what evidence is required before acting.

## Distribution through InnerChispa

- **Internal first:** InnerOS/PC Doctor ops on owned AMD/Intel hosts; measure
  triage time, blocked fallbacks, local share and verified remediations.
- **Existing SMB/MSP customers:** offer as a managed “local-first AI ops”
  add-on to infrastructure support, with customer-owned or dedicated hardware.
- **CreatorCore / Web Factory ecosystem:** reuse the same task/evidence/budget
  pattern for web operations and client projects.

## Main risks and mitigations

| Risk | Mitigation |
|---|---|
| False confidence in model hypothesis | Human gate; show confidence/evidence; no mutation without approval |
| Local model too slow on cold start | Keep model warm / pin chat; use local Ollama as fallback; measure load time; do not interrupt vLLM with automatic video schedule |
| Surprise cloud spend | Local-first; explicit `FLASHOPS_NEXUS_AUTHORIZED`; key required; SQLite budget limits; kill switch; open-only Nexus Auto configuration |
| Customer data exposure | Local-only mode; redacted evidence; no customer data in repo; secrets in environment/vault, never Git |
| Single-host SQLite limit | Pilot on one host; map to customer task store for scale; explicit roadmap |
| Closed-model provider billing confusion | Fireworks support clarification documented; separate Nexus vs Platform vs provider invoices; open-only provider settings |

## Next commercial milestones

1. Finish a controlled internal pilot with a baseline vs FlashOps triage
   comparison.
2. Validate operator time saved, accepted-hypothesis rate and verified-fix
   rate over at least 20 real incidents.
3. Package a pilot offer: local node + Nexus Pro + onboarding + monthly support.
4. Add SSO/TLS, supervised worker and customer evidence-store integration.
5. Decide pricing/SLA only after pilot data; do not present hackathon
   estimates as customer ROI.
