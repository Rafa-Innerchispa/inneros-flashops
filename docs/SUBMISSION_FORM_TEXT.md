# Submission form texts

## FINAL v0.9.4 — SUBMITTED 20 Dec 2026 20:47:23 UTC (locked)

**Submission ID:** `420c7383-14d1-476d-810b-a71dac6e99e8`. The owner recorded the
human-voice demo and confirmed final submission. Fireworks shows the project as
**submitted and locked**, with the project card exposing **Watch demo**,
**GitHub** and **Live site**. This is the text that was submitted and supersedes
the older draft excerpts below. Historical sections are retained only as
provenance.

- **Judge access:** `https://flashops.pcdoctor.ai/` is public. Judges do **not**
  need a username, password, API key or account. It opens in English by default
  with an `ES` control for Spanish. `https://ralfi.pcdoctor.ai/` is the private
  production/admin surface and is not shared with judges.
- **Live project URL field:** `https://flashops.pcdoctor.ai/`.
- **Project screenshot:** `flashops-judge-v23-english-20261220.png` — public
  judge view in English, showing Nexus Auto selected, local alternatives,
  animated planet/orbit scene, no login, no private data.

### Project description — 180/180 characters

> FlashOps gives ops teams evidence-backed incident decisions and local-first agent routing across Qwen, Fireworks Nexus and MCP tools, with human approval, tenants and budget gates.

### “What did you build on?” — 804/1000 characters

> Built during Fireworks Ultra-fast Buildathon 2026 on InnerChispa's pre-existing InnerOS (coordination, MCP, AMD/Intel local inference). New: live telemetry→alerts→correlation→server-enforced human approval→verified remediation; SQLite queue with leases/recovery; fail-closed Nexus budget guard; Chat Ops. Ralfi IA v0.9: 3D UI, local Whisper/Piper voice, OAuth InnerAuth/Google admin, persistent projects/chats, local image/video, Second Brain tenant entitlements with tenant_admin role, and owner MCP gateway profile ralfi_owner (27 tools: capabilities, coordination, Notion search, Bright Data). Judges use public Nexus Auto default + 2 local models; production admin gets 33 models (30 Nexus+3 local). MCP/memory/files stay local; Nexus gets public persona only. 121 tests OK; CI green; production v23.

### Private Nexus usage note — 1636/2000 characters

> Used Fireworks Nexus Auto through Cursor, Codex CLI and OpenCode to research, implement and review InnerOS FlashOps and Ralfi IA during the build week. On a real AMD host incident prompt, Nexus Auto resolved Fireworks-hosted DeepSeek V4.1 Flash (1.84 s, 142.6 tok/s) and GLM 5.3 Flash (2.01-2.41 s, 82-93.6 tok/s), compared with local Qwen3-Coder-30B (2.44 s, 64.3 tok/s). We integrated Nexus across the product: the public judge workspace at flashops.pcdoctor.ai defaults to Nexus Auto with no login and also offers two local Qwen models; a real judge call was served by deepseek-v4p1-flash-1214-ultrafast (141 tokens, 1.161 s, $0.000384). Production admin gets 33 models (30 Nexus + 3 local) with Nexus Auto default; employees and guests never see direct Nexus models, and Second Brain tenant_admin also defaults to Nexus Auto when available. The local-first router keeps routine work on owned Qwen hardware and places paid Nexus fallback behind explicit owner authorization, key presence and SQLite daily/monthly/call budget limits. Ralfi IA exposes a 27-tool owner MCP profile (ralfi_owner) for capabilities, coordination, Notion search and Bright Data, while authenticated memory, files and MCP tool results stay on local models; Nexus receives only general prompts and the public Ralfi persona. Fireworks support confirmed on 19 Dec that closed-model figures in Nexus Analytics are list-price estimates, not Fireworks charges, and that Fireworks-hosted Nexus Auto turns count toward included Pro usage. FlashOps uses Fireworks-hosted open models and local models only; no Fireworks Platform prepaid credit was spent in these runs.

### Final readiness

- Project name/description: complete. Public GitHub: complete and public.
  Team/track/tools: complete. Nexus proof: complete (Account ID + Usage/Savings
  screenshots remain private in the form). Social profiles: complete.
- Project demo: **complete** — recorded by Rafael with his natural human voice;
  the submitted card exposes **Watch demo**.
- Final confirmation: **complete** by the owner; the entry is now read-only and
  locked by Fireworks.
- The agent prepared and verified the draft; the owner recorded the demo and
  completed the final submission.

## v0.5 owner review update — not sent

The default URL `https://flashops.pcdoctor.ai/` now accepts a live question
and generates a fresh answer using local AMD Qwen through an isolated Intel
web gateway. The atom reflects actual task state. Public browser smoke:
128 output tokens, 1.946 s inference, 65.8 tok/s, zero cloud calls. This is
not a replay; the previous replay is at `/evidence`. It is a bounded local
inference demo, not private InnerOS tools, migrated Ralphi memory, SSO or
automatic Nexus failover. See `LIVE_WORKSPACE.md` before editing the form.

Official requirements reviewed on 2026-12-20: one entry per project; public
GitHub repository link; optional live URL; team/track/tools; one human demo
video ≤5 min (aim 4); per-builder Nexus Account ID + usage note; two Nexus
screenshots with Account ID visible and keys/email/billing hidden; social
profiles; “I'm ready to submit”.

Official rules updated deadline: **Monday 21 Dec 2026 04:59 UTC** (Sunday 20
Dec 23:59 Ecuador / 8:59 PM PST). AI-generated voiceovers make the submission
ineligible. Token count, spend and estimated savings earn no judging points;
they are private proof of Nexus use. Every claim must separate measured
results from estimates.

## Project name

**InnerOS FlashOps**

## v0.4 material prepared for owner review (not yet copied to the form)

- Public product URL: `https://flashops.pcdoctor.ai/`.
- Describe it as **an interactive replay of measured evidence**, not a public
  live-execution console. Private `/chat` remains a separate real local-model
  workspace with voice controls and a collapsed technical drawer.
- New implementation: `service.showcase`, allowlisted read-only static routes,
  bilingual incident/cost-control walkthroughs, isolated cloud deployment and
  dedicated Cloudflare Tunnel. Suite now has 57 tests.
- Voice recovery, end-to-end SSO and private Nexus cloud failover are still
  pending integration; do not present them as production-complete.
- No final readiness checkbox or Submit action was taken in the v0.4 work.

## 180-character project description

> FlashOps turns live alerts into evidence-backed decisions and routes agent tasks local-first in a chat console, with human approval, Fireworks Nexus escalation and a budget gate.

(178 characters.)

## Team, track and tools

- Team: InnerChispa LLC — Rafael López
- Track: Startup
- Model option declared at registration: Nexus Auto — Open weights only
- Coding agents/tools used during build week: Cursor, Codex CLI, OpenCode
- Models used in FlashOps measurements: local Qwen3-Coder-30B-A3B-Instruct-AWQ
  (AMD vLLM), local `qwen2.5-coder:7b` (Intel Ollama live validation), Nexus
  Auto resolved DeepSeek V4.1 Flash and GLM 5.3 Flash
- Front-end extension (20 Dec): animated `/chat` console with voice controls,
  OIDC/Google session gate and gated Nexus key-file support. These are real
  FlashOps features; the live measured local turn in the new UI was
  `UI_V030_OK` at 0.15 s / 7 output tokens / 47.6 tok/s on AMD.

### “What did you build on?” field actually saved in the Fireworks draft (949 / 1000)

> Built during Fireworks Ultra-fast Buildathon 2026 on InnerChispa's pre-existing
> InnerOS infrastructure (agent coordination, MCP tooling, AMD/Intel local
> inference, GitHub workflows).
>
> New during the event: live host telemetry, bounded reversible fault injection,
> measured incident correlation, server-enforced human approval, verified
> remediation receipts, SQLite task queue with exclusive leases and recovery,
> Fireworks budget guard, and the animated /chat task console with voice
> dictation/output, local thread view, OIDC/Google session gate and gated Nexus
> key-file support. Live AMD local UI smoke: UI_V030_OK in 0.15 s, 7 tokens,
> 47.6 tok/s; 44 offline tests.
>
> Cloud reasoning used Nexus Auto with Fireworks-hosted open models (DeepSeek,
> Kimi, GLM) via Cursor, Codex CLI and OpenCode. Local: Qwen3-Coder-30B via vLLM
> on AMD; Ollama on Intel. Nexus Pro is paid; local runs on owned hardware.
> FlashOps does not use closed OpenAI/Anthropic models.

## Nexus Account ID

`<OWNER_ACCOUNT_ID — enter in the private form only; do not put in public repo>`

## Nexus usage note (specific task)

“During the Fireworks Ultra-fast Buildathon 2026, InnerChispa built InnerOS
FlashOps: a local-first incident intelligence and agent-task router. We used
Fireworks Nexus Auto through Cursor, Codex CLI and OpenCode for research,
implementation and review. In the FlashOps incident demo on 15 December, the
same real host-telemetry prompt was measured on two lanes: Nexus Auto resolved
to `deepseek-v4p1-flash-1017-ultrafast` (1.84 s, 142.6 tok/s) and
`glm-5p3-flash` (2.01–2.41 s, 82.0–93.6 tok/s), while local
Qwen3-Coder-30B via vLLM handled the routine correlation in 2.44 s at
64.3 tok/s on owned hardware. On 19 December we confirmed with Fireworks
support that closed-model figures in Nexus Analytics are list-price estimates,
not Fireworks charges, and that Fireworks-hosted Nexus Auto turns count
against the included Nexus Pro usage. FlashOps therefore keeps paid Nexus
fallback behind an explicit owner gate, key presence and SQLite budget limits.
No Fireworks Platform prepaid credit was spent in these FlashOps runs.”

## Short usage note (if field is shorter)

“Used Nexus Auto with Cursor/Codex/OpenCode during build week. On a real host
incident prompt, Nexus Auto resolved DeepSeek V4.1 Flash (1.84 s) and GLM 5.3
Flash (2.01–2.41 s) for comparison against local Qwen3-Coder-30B (2.44 s at
64.3 tok/s). FlashOps now routes routine work local-first and gates any paid
Nexus fallback behind owner authorization and a budget guard.”

## Two required Nexus screenshots (captured and uploaded to the form)

1. **Analytics → Usage** for build week: dates, total tokens and model names
   visible; hide API keys, email addresses and billing details.
2. **Savings** last 7 days: savings and spend visible; Account ID visible; hide
   keys/email/billing.

Do not reuse a screenshot that exposes a key, email or payment method.

## Social profiles

Form filled with Rafael's LinkedIn and Discord; Twitter/X marked not available.

## Demo video

Use [DEMO_SCRIPT.md](DEMO_SCRIPT.md). Human voice only; no AI-generated voice
or video. Target 4:00, hard stop 5:00.

## Submission status (reviewed 20 Dec 2026 UTC)

- Repository is **public** with Rafael's explicit approval:
  `https://github.com/Rafa-Innerchispa/inneros-flashops`. Anonymous raw README
  returned HTTP 200; CI for commits through the animated chat UI is green.
- Fireworks project form was filled in the browser: name, 178-character
  description, public repo, technologies/prior-work explanation, private Nexus
  Account ID, usage note, Usage and Savings screenshots, social profiles, and
  the latest animated `/chat` screenshot as optional project screenshot.
- The submission is still a **draft in review**. “Demo video” is missing and
  the final confirmation is unchecked. The agent has **not** clicked Submit.
- Rafael must review every field and record the human-voice demo video before
  explicitly authorizing final submission.

## Model-option compliance note (open-weight-only registration)

The registration declared **Nexus Auto — Open weights only**. The submission
must therefore describe FlashOps as using Fireworks-hosted open models via
Nexus Auto and owned local models. Do not claim the account-wide closed GPT
estimates as FlashOps usage: they are separate-tool/account-wide list-price
estimates and earn no points. Before submitting, review the private Analytics
screenshot and be ready to explain any unrelated closed-model entries; if the
dashboard allows changing model category and the owner decides that is more
accurate, do that explicitly in the dashboard before the team confirms. Do not
connect OpenAI/Anthropic Provider Keys for the open-only submission.
