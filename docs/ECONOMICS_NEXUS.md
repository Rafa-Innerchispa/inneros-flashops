# Nexus and inference economics

This page separates **estimated list-price value**, **actual documented
payments**, and **unattributable account-wide usage**. It is deliberately
conservative: an estimate is not cash saved, and shared-account usage is not
FlashOps usage.

Official rules state that token count, spend and estimated savings earn **no
judging points**; they are private proof of Nexus use and must be honest. This
page supports that proof, not the Startup score itself.

## 1. Billing entities are different

| Entity | What it is | Evidence observed on 19 Dec 2026 | What it pays for |
|---|---|---|---|
| **Nexus Pro** | Fireworks routing subscription used by Cursor, Codex CLI, OpenCode and direct API | $8/month plan; Stripe receipt #1434-2081 shows **$8.00 paid 2026-12-17 02:22:59 UTC**; Nexus Pass email said free week through 2026-12-22 23:59 UTC then $8/month | Fireworks-hosted Nexus Auto turns count against included Pro usage; closed-model turns follow the connected provider's billing rules |
| **Fireworks Platform** | Separate serverless/fine-tuning platform account | Prepaid credits **$20.26**; December spend **$0.00**; Auto Reload **off** (owner dashboard observation) | Only calls made with a **Platform** key, not Nexus Pro calls; existing prepaid credits can be consumed even if Auto Reload is off |
| **Cursor** | Coding IDE subscription | Owner reports paying for Cursor separately; exact allocation not audited here | Cursor plan / any provider keys configured inside Cursor |
| **ChatGPT / Codex** | OpenAI consumer or API billing | Separate plan/API account; no FlashOps-attributable OpenAI API charge identified | GPT turns signed in through ChatGPT plan or an OpenAI API key; some models may use an account-level OpenAI Provider Key |

Nexus and Fireworks Platform have separate keys and billing. A Platform key
does not carry a Nexus plan, and a Nexus key does not work for Platform
features. This distinction came from the Fireworks documentation reviewed
internally and was confirmed in the 19 Dec support reply.

## 2. Fireworks support confirmation — 19 December 2026

**Source:** private email thread from Fireworks AI Support (sender Ivan) to
the owner, `2026-12-19T21:28:53Z` (13:28:53 PST), subject “Re: Nexus Pro billing
clarification – open models, usage limits and potential delayed charges”.
The private thread is not reproduced in this repository because it contains
the owner's email address.

Key written statements from that reply:

1. The roughly **$19 in GPT costs shown in Nexus Analytics is a list-price
   estimate, not a Fireworks charge**.
2. When OpenCode, Codex CLI or Cursor uses the Nexus Pro account with Nexus
   Auto selected, **Fireworks-hosted turns (including DeepSeek, Kimi and GLM)
   count against included Pro usage**. The key the tool uses matters more than
   the tool.
3. Pro has rolling and monthly usage limits. At either limit, Fireworks-hosted
   turns **pause until the window resets**; they do not automatically become
   paid overages or draw from the separate Fireworks Platform balance.
4. Closed-model turns follow the connected provider's billing rules, so
   disabling Nexus Auto Reload **does not cap OpenAI or Anthropic charges**.
5. Exact quota amounts and the rolling-window duration are not specified in
   public plan docs and the support agent could not confirm those figures.
   Nexus Desktop → Overview shows percentages used and reset times.
6. If a tool is configured with a **Platform key** instead of a Nexus key,
   Fireworks-hosted usage on that key can draw from prepaid Platform credits at
   serverless rates even with Platform Auto Reload off. Auto Reload controls
   buying more credits, not spending existing credits. Reported spend can lag
   live traffic.
7. Analytics estimates do not identify whether a GPT turn came from a ChatGPT
   subscription, a local API key or an account-level Provider Key. OpenCode
   does not automatically borrow a Codex/ChatGPT sign-in. Suggested checks:
   `nexus opencode status`, `nexus auto`, `nexus codex usage`.
8. To keep OpenCode/Codex on open models: `nexus auto --providers fireworks`,
   then select Nexus Auto in the tool. The CLI setting does not apply to
   Cursor; for Cursor keep Nexus Auto without a connected Provider Key or use
   the Nexus Desktop open-model toggle.
9. Pro has an included-usage cutoff but **no custom dollar cap**. Nexus Spend
   Limits are an Enterprise feature for supported Fireworks models and do not
   cap third-party provider charges.
10. The billing views and empty Fireworks-billed CSV described by the owner
    showed **no posted usage charges beyond the $8 subscription** for the period
    checked. The support agent explicitly **did not confirm whether usage is
    pending or whether a hackathon credit/trial allowance was applied**.

**Conclusion:** the support reply confirms the billing model and explains why
the $19 GPT figure is not a Fireworks charge. It does **not** provide a written
confirmation that no delayed charge can ever appear, nor exact quota numbers.
Those remain open risks to monitor.

## 3. Models observed

### FlashOps lanes

- Local AMD: `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ` via vLLM.
- Local Intel live validation: `qwen2.5-coder:7b` via Ollama.
- Nexus Auto direct calls on 15 Dec resolved to:
  `deepseek-v4p1-flash-1017-ultrafast` and `glm-5p3-flash`.

### Account-wide Nexus Analytics (not attributable to FlashOps)

The shared account's 14-day view displayed:

- `deepseek-v4p1-flash-1214`
- `deepseek-v4p1-flash-1017`
- `gpt-6.1-sol (Closed)`
- `kimi-k3p1-pro`
- `glm-5p3-flash`
- `gpt-6-luna (Closed)`
- `gpt-6.1-flash`
- `deepseek-v4p1-flash`

The Nexus Cost view showed roughly **$19 estimated at list price**, with 98%
attributed to `gpt-6.1-sol (Closed)` and 2% to `gpt-6-luna (Closed)`. The
dashboard itself labels closed-model costs as list-price estimates, not
Fireworks-billed charges and not counted toward spend limits. Those GPT turns
could come from Cursor, Codex or another provider key; they are **not**
claimed as FlashOps inference.

Similarly, a local `nexus codex usage --json` observation for one Codex session
reported 755 requests (706 DeepSeek V4.1 Flash 1214 Ultra-fast billed by
Fireworks, 8 GLM 5.3 billed by Fireworks, 39 GPT-6.1 Sol without Fireworks
billing metadata, 2 router metadata) and about **$7.9513 estimated at list
price**. That session included Commerce and other work; it is not a FlashOps
total.

## 4. Tokens and cache observed for FlashOps

| Run | Lane | Output tokens | Latency / throughput | Cache |
|---|---|---:|---|---|
| 15 Dec 06:33 AMD incident | local Qwen3-Coder-30B | receipt records latency/throughput but not output token count | 2.44 s / 64.3 tok/s | Not recorded in receipt |
| 15 Dec early Nexus Auto runs | DeepSeek / GLM | not recorded in receipts | 1.84–2.41 s / 82.0–142.6 tok/s | Not recorded in receipt |
| 19 Dec 19:06 AMD | local Qwen3-Coder-30B | 154 | 5.4 s / 28.5 tok/s | Not recorded in receipt |
| 19 Dec 19:20 AMD | local Qwen3-Coder-30B | 148 | 2.27 s / 65.2 tok/s | Not recorded in receipt |
| 20 Dec 01:37 Intel live task | Ollama qwen2.5-coder:7b | 6 | 0.64 s / 9.4 tok/s | Not recorded |
| 20 Dec 01:38 Intel live incident | Ollama qwen2.5-coder:7b | 144 | 3.19 s / 45.1 tok/s | Not recorded |
| 20 Dec 01:40 Intel `/chat` local message | Ollama qwen2.5-coder:7b | 4 | 0.31 s / 13.0 tok/s | Not recorded; chat shows provider spend $0 and configurable avoided estimate $0.00296 |
| 20 Dec 01:54 AMD `/chat` local message | vLLM Qwen3-Coder-30B | 6 | 0.66 s / 9.1 tok/s | Not recorded; provider spend $0 and configurable avoided estimate $0.00296 |
| 20 Dec 01:55 AMD live incident correlation | vLLM Qwen3-Coder-30B | 177 | 3.27 s / 54.2 tok/s | Not recorded; no Nexus call |

**Cache:** the AMD vLLM launch command observed in the host process list
included `--enable-prefix-caching`. However, `service/lanes.py` records only
`usage.completion_tokens` and optional `usage.cost`; it does not capture
`prompt_tokens`, cached prompt tokens or cache hit rate. Therefore FlashOps
cache utilization and cache-driven savings **cannot be quantified** from the
receipts. The account-wide Nexus dashboard aggregates cache effects across all
work and is not a FlashOps measurement.

The internal 15 Dec benchmark note reports three runs: Nexus Auto
`deepseek-v4p1-flash-1017-ultrafast` mean **1.53 s**, **600 tokens**,
**$0.00296/run**; local Qwen3-Coder-30B mean **6.53 s**, **440 tokens**, **$0**.
The raw per-run files were not available during this audit, so this is labeled
as an internal note, not a reproduced receipt.

## 5. Estimated savings vs actual spend

| Item | Amount | Classification |
|---|---:|---|
| Fireworks Platform posted spend observed Dec 2026 | **$0.00** | Actual billing view observation; prepaid balance $20.26 unchanged; support said views showed no posted usage charges beyond subscription, but could not rule out pending usage |
| Nexus Pro payment | **$8.00** paid 2026-12-17 02:22:59 UTC | Actual Stripe receipt on the shared account; not exclusively attributable to FlashOps |
| Nexus Auto list-price estimate per direct FlashOps turn | ~$0.00006 (15 Dec demo note) and $0.00296/run (internal 3-run note) | **Estimated list-price value**, not billed cash and not reconciled to a Fireworks invoice |
| Local Qwen / Ollama marginal inference | **$0** provider charge | Owned hardware; excludes GPU/electricity/amortization, which were not measured |
| Chat local avoided estimate | `$0.00296` per local turn by default | Configurable illustrative reference from the internal 15 Dec note; not billed and not cash saved |
| Account-wide closed-model estimate | ~$19 list price | **Estimate only**, mostly GPT closed models, not billed by Fireworks, not attributable to FlashOps |

**Bottom line:** the documented external cash cost specifically attributable
to FlashOps inference is **$0** in the evidence available. The shared Nexus
Pro subscription cost **$8.00** for the period. Any “savings” figures from
Nexus Analytics are list-price estimates across the shared account and must
not be presented as cash saved by FlashOps or as an invoice.

## 6. Lessons for cost control

1. **Separate keys by billing entity.** A Platform key can spend prepaid
   credits; a Nexus key cannot access Platform features. Label them explicitly.
2. **Turn Auto Reload off** and keep a low prepaid balance, but do not confuse
   that with a hard cap on third-party closed-model provider keys.
3. **Remove or disable closed-model Provider Keys** for open-only experiments.
   Use `nexus auto --providers fireworks` for OpenCode/Codex, and the Nexus
   Desktop open-model toggle or no Provider Key for Cursor.
4. **Gate paid fallback in code, not in prompts.** FlashOps requires task
   opt-in, `FLASHOPS_NEXUS_AUTHORIZED=1`, key presence and budget headroom.
   Default is local-only and fail-closed.
5. **Reserve before calling and reconcile after.** Log reserved vs actual cost
   separately; if a provider fails after reservation, keep the reservation
   conservative.
6. **Use a global kill switch** (`INNEROS_PAID_API_GLOBAL_KILL_SWITCH=1`) and
   daily/monthly/call limits for automated workers.
7. **Do not treat list-price estimates as billed spend.** Compare the
   Fireworks-billed CSV and Billing page; remember spend reporting can lag.
8. **Check the harness and credential.** Nexus Auto in OpenCode/Codex/Cursor
   can use provider keys; inspect `nexus opencode status`, `nexus codex usage`
   and Nexus settings before attributing cost.
9. **Exact Nexus Pro quota is not published and was not confirmed by support.**
   Watch Nexus Desktop → Overview for percentages/reset times and avoid
   assuming a dollar ceiling exists.
10. **Never store keys in Git, Notion, chat or receipts.** The staging repo was
    scanned for secret patterns before publication.

## 7. Open evidence items

- Obtain the two owner-account screenshots required by the hackathon:
  Analytics → Usage (dates, total tokens, model names for build week) and
  Savings (last 7 days of savings and spend), with Nexus Account ID visible and
  keys/email/billing details hidden.
- Export the Fireworks-billed usage CSV for the event window if available and
  keep it private.
- Check Nexus Desktop → Overview on the submission day for current usage
  percentages and reset times.
- Do not claim a specific dollar saving for FlashOps until per-project billed
  data or an explicitly scoped estimate exists.

## 8. Nexus web snapshot observed 20 Dec 2026 (~01:35–01:48 UTC)

Read-only browser inspection of the owner's Nexus account (personal identifiers
omitted). This is **account-wide**, includes other InnerChispa work and is not
attributed to FlashOps.

### Home

- Plan: Pro. “This month: Pro **9% used** · resets Sun, Jan 17”.
- Current session: **0%**.
- Cache hit rate: **95%**.
- Ultra-fast boost: **100%** left, about **22h 17m** remaining at observation;
  “Ultra-fast is on”.
- Setup: Install Nexus and first request marked done.

### Savings (this billing period UTC, baseline Claude Opus 5.5)

- Total saved this month: **$1,034**.
- Spend vs Claude Opus 5.5: **$43 spend** vs **estimated $1,077** if everything
  had run on Claude Opus 5.5.
- Account cache hit rate: **95%**.
- By model (spend / estimated Claude Opus 5.5 cost / saved):

| Model | Cache hit | Spend | vs Claude baseline | Saved |
|---|---:|---:|---:|---:|
| Deepseek V4.1 Flash 1214 | 95% | $26 | $944 | $917 (97.2%) |
| Deepseek V4.1 Flash 1017 | 99% | $5 | $102 | $97 (95.6%) |
| GLM 5.3 Flash | 85% | $0.61 | $10 | $10 (94.2%) |
| Kimi K3.1 Pro | 87% | $10 | $16 | $6 (38.4%) |
| GLM 5.3 | 80% | $2 | $4 | $2 (52.5%) |
| Deepseek V4.1 Flash | 91% | $0.08 | $1 | $1 (94.0%) |

These are dashboard estimates versus a Claude Opus 5.5 baseline, not cash
received or an invoice. They are account-wide and cannot be assigned to
FlashOps.

### Analytics → Cost (last 14 days UTC)

- Total closed-model cost shown: **$19**.
- `gpt-6.1-sol (Closed)`: **$18.93 (97%)**; `gpt-6-luna (Closed)`: **$0.56
  (3%)**.
- Page disclaimer: “Closed model costs are list-price estimates, not billed by
  Fireworks or counted toward spend limits. CSV exports show Fireworks-billed
  usage only.”
- Tokens tab disclaimer: “These per-second token metrics cover Fireworks models
  only.”

### Billing

- Pro plan; credits balance **$0.00**; Auto Reload **Off**.
- Page says account credits can cover eligible usage past plan limits; with
  $0.00 credits there is no credit buffer.
- Billing history observed: **$8.00 Paid**, **$8.00 Upcoming**, **$0.00 Paid**
  (exact dates hidden here).

### Model Providers / Third-party models

- Model Providers: Anthropic **Not connected**, OpenAI **Not connected**,
  Amazon Bedrock **Not connected**.
- Third-party models page says it chooses third-party models called with your
  own provider keys; default external-model permission is enabled, with no
  per-model overrides. This matters because Codex/OpenCode may still use a
  local sign-in/API key; the Nexus account-level providers are not connected.

### Official Nexus docs reviewed

- **Plans:** Pro $8/month (1 seat); Team $10/seat/month; Enterprise usage-based.
  Pro/Team include usage reset on a rolling window and monthly. Included usage
  counts turns that run on Fireworks; Anthropic/OpenAI turns use your own
  subscription/provider. At included usage limit, Fireworks turns pause until
  reset. Pro/Team use `auto`; direct selection of a specific Fireworks open
  model is Enterprise. Nexus and Fireworks Platform are separate accounts,
  sign-ins, keys and billing.
- **Open Models:** `auto` picks a model per new user turn. Open-only setting:
  `nexus auto --providers fireworks` then select Nexus Auto in each tool;
  Nexus Desktop has a “Nexus Auto with Fireworks-hosted models” toggle. The CLI
  setting does not apply to Cursor; Cursor uses Fireworks-hosted open models
  unless the account has a Provider Key. Open-only Auto turns bill to Fireworks
  and do not incur closed-model spend; the setting does not block separately
  selected closed models. Model ID examples: `kimi-latest`, `glm-latest`,
  `deepseek-flash-latest`, `kimi-fast-latest`, `glm-fast-latest`, pinned
  `kimi-k3`, `glm-5p3`, `glm-5p3-flash`.
- **Nexus Auto:** model ID `auto` (formerly `firerouter`; `firerouter` no longer
  works). Easy turns go to a Fireworks open model; harder turns can go to
  Anthropic/OpenAI models only if credentials are available and enabled.
  Supported Fireworks open families listed: Kimi (`kimi-k3p1-pro`, `kimi-k3`,
  `kimi-k3-fast`), GLM (`glm-5p3`, `glm-5p3-fast`, `glm-5p3-flash`), DeepSeek
  (`deepseek-v4p1-flash-1214`, `deepseek-v4p1-flash`). The response `model`
  field names the model that served the turn.
- **Spend Limits:** Enterprise-only per-user ceilings on covered Fireworks
  hosted models; dedicated deployments and closed-model usage do not count;
  covered requests return HTTP 402 when a user reaches the limit. Pro has an
  included-usage cutoff, not a custom dollar cap.
- **Usage and Cost:** session meter (`nexus codex usage` / `nexus claude
  usage`) is a local estimate from tokens and published rates; Analytics is
  account usage/cost for the selected range; Billing is the source of truth
  for the Fireworks invoice. Closed Model (own key) is a list-price estimate
  through Nexus, not a Fireworks charge or provider invoice.

### Practical implication for FlashOps

- Account-level closed-model providers are not connected, but the user's tools
  may still have their own ChatGPT/Claude sign-in or local provider key. To
  enforce open-only Nexus Auto: run `nexus auto --providers fireworks` for
  OpenCode/Codex, use Nexus Desktop toggle where supported, and for Cursor keep
  Nexus Auto without a connected Provider Key. Check `nexus opencode status`,
  `nexus auto`, and `nexus codex usage`.
- FlashOps's own `lane_nexus` calls the Fireworks API with `model: auto`; it
  does not use a Claude/ChatGPT sign-in. Its budget guard remains necessary
  because Pro has no custom dollar cap and third-party provider keys could
  incur separate charges if configured in other tools.
