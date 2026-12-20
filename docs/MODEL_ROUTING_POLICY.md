# Model routing policy

The submission was registered with the **Fireworks-hosted open-weight-only**
option. FlashOps is therefore designed to use Fireworks Nexus Auto with
Fireworks-hosted open models as its cloud lane, and owned local inference as
its default lane.

## Routing matrix

| Mode | Where the model runs | Owner gate | Budget gate | Intended use |
|---|---|---|---|---|
| **Local primero** (`/chat`) | Local OpenAI-compatible endpoint (AMD vLLM Qwen3-Coder-30B default; Intel Ollama optional) | None needed | None needed | Routine work, privacy, zero provider spend |
| **Auto · local → Nexus** | Local first; Fireworks Nexus Auto only if local fails | Task opt-in + `FLASHOPS_NEXUS_AUTHORIZED=1` + key | SQLite daily/monthly/call limits + kill switch | Automatic escalation when owner authorizes |
| **Nexus explícito** (`/chat` label **Nexus explícito**) | Fireworks Nexus Auto directly; no silent local substitution | Same owner gate + key | Same SQLite limits + reservation | Deliberate cloud comparison or hard task |
| **OpenAI / Anthropic closed models** | Only if the owner explicitly connects a Provider Key or tool sign-in in Nexus; **not enabled by default** | Provider key/account configuration | Provider billing terms apply; not covered by Fireworks budget guard | Rare cases when the owner deliberately chooses a closed model |

## Current observed configuration (20 Dec 2026)

- Nexus CLI: `nexus auto` → **Providers: fireworks**; local Anthropic/OpenAI
  keys not set.
- Nexus account: Anthropic, OpenAI and Amazon Bedrock Provider Keys **not
  connected**.
- OpenCode: connection on, provider Fireworks, model `auto`.
- Codex CLI: on via Nexus.
- `nexus model list --json`: **30 serverless/router entries**, all Fireworks
  hosted except the `auto` router itself (see `docs/NEXUS_MODEL_CATALOG.md`).

## How to keep Nexus open-only

For OpenCode/Codex:

```bash
nexus auto --providers fireworks
nexus opencode
nexus codex
```

Then select **Nexus Auto** in each tool. For Cursor, the CLI setting does not
apply: keep Nexus Auto selected without a connected Provider Key, or use the
Nexus Desktop “Nexus Auto with Fireworks-hosted models” toggle.

Check status with:

```bash
nexus auto
nexus opencode status
nexus codex usage
```

## If OpenAI is genuinely needed

This public export does **not** implement a direct OpenAI API lane and does not
contain an OpenAI key. OpenAI can only be reached through Nexus Auto if the
owner deliberately connects an OpenAI Provider Key (or a supported tool
sign-in), which may change the account's model category. Do not do that for
the open-only submission unless the owner understands the eligibility and
billing implications.

The architecture leaves room for an optional OpenAI adapter later: it would be
a separate lane behind the same explicit owner gate, budget ledger and receipt
flow, disabled by default. It is not part of the measured FlashOps results.

## Why local-first still matters with Nexus Pro

Nexus Pro includes Fireworks-hosted turns up to rolling/monthly limits, and
Fireworks turns pause rather than becoming paid overages when the limit is
reached. Local-first is still valuable:

- routine work does not consume the included allowance;
- sensitive prompts stay on owned hardware;
- latency/availability remain under the operator's control;
- Nexus Auto is reserved for comparison or tasks where a cloud open model adds
  value.

Exact Pro quota amounts were not published or confirmed by support; the
FlashOps SQLite budget guard is an application-level control, not a provider
hard dollar cap.
