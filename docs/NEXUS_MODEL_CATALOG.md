# Nexus model catalog snapshot

Read-only snapshot generated with `nexus model list --json` on 2026-12-20
01:56:29.896Z. It contains **30 serverless/router entries** currently cached
by Nexus CLI. Prices are **serverless list prices per 1M tokens**
(input / output; cached-input price in parentheses when available).

## How to interpret this list

- On **Nexus Pro and Team**, use model ID `auto`. Directly selecting one of the
  specific Fireworks open-model IDs normally requires an **Enterprise** plan;
  Auto still routes to these Fireworks-hosted open models.
- The response `model` field names the model that actually served an Auto turn.
- The price column is useful for comparing candidate models and estimating
  value. It is **not an invoice**: Pro included usage counts Fireworks-hosted
  turns and pauses when the rolling/monthly allowance is exhausted. Analytics'
  closed-model costs are list-price estimates, not Fireworks charges.
- `vision` means the model supports image input; `tools` means tool calling is
  listed by Nexus.
- The local FlashOps default is still owned hardware (AMD vLLM
  `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ`), with Nexus Auto available
  only behind the explicit owner gate and budget guard.

## Snapshot table

| ID | Display name | Max input | Max output | Vision | Tools | Price per 1M tokens (input / output) | Tier |
|---|---|---:|---:|---|---|---|---|
| auto | Nexus Auto | 1048575 | 131072 | yes | yes | Router: billed to Nexus/Fireworks plan; response.model names served model |  |
| accounts/fireworks/routers/deepseek-flash-latest | DeepSeek V4.1 Flash 1017 (Latest) | 1048576 | 384000 | yes | yes | $0.3 / $1.2 (cached input $0.006) | standard |
| accounts/fireworks/models/deepseek-v4p1-flash | DeepSeek V4.1 Flash | 1048576 | 384000 | yes | yes | $0.3 / $1.2 (cached input $0.006) | standard |
| accounts/fireworks/models/deepseek-v4p1-flash-1017 | DeepSeek V4.1 Flash 1017 | 1048576 | 384000 | yes | yes | $0.3 / $1.2 (cached input $0.006) | standard |
| accounts/fireworks/routers/deepseek-v4p1-flash-1017-spot | DeepSeek V4.1 Flash 1017 | 1048576 | 384000 | yes | yes | $0.15 / $0.6 (cached input $0.003) | spot |
| accounts/fireworks/routers/deepseek-v4p1-flash-1017-ultrafast | DeepSeek V4.1 Flash 1017 Ultra-fast | 1048576 | 384000 | yes | yes | $1.2 / $4.8 (cached input $0.024) | ultrafast |
| accounts/fireworks/models/deepseek-v4p1-flash-1214 | DeepSeek V4.1 Flash 1214 | 1048576 | 131072 | yes | yes | $0.15 / $0.6 (cached input $0.003) | standard |
| accounts/fireworks/routers/deepseek-v4p1-flash-1214-ultrafast | DeepSeek V4.1 Flash 1214 Ultra-fast | 1048576 | 131072 | yes | yes | $0.375 / $1.5 (cached input $0.0075) | ultrafast |
| accounts/fireworks/routers/deepseek-v4p1-flash-spot | DeepSeek V4.1 Flash | 1048576 | 384000 | yes | yes | $0.15 / $0.6 (cached input $0.003) | spot |
| accounts/fireworks/models/ember-1 | Ember-1 | 1048576 | 131072 | yes | yes | $3 / $15 (cached input $0.3) | standard |
| accounts/fireworks/models/glm-5p3 | GLM 5.3 | 1048576 | 131072 | no | yes | $1.4 / $4.4 (cached input $0.26) | standard |
| accounts/fireworks/routers/glm-5p3-fast | GLM 5.3 Fast | 1048576 | 131072 | no | yes | $2.1 / $6.6 (cached input $0.39) | fast |
| accounts/fireworks/models/glm-5p3-flash | GLM 5.3 Flash | 1048576 | 131072 | yes | yes | $0.15 / $0.5 (cached input $0.03) | standard |
| accounts/fireworks/routers/glm-5p3-flash-ultrafast | GLM 5.3 Flash Ultra-fast | 1048576 | 131072 | yes | yes | $0.15 / $0.5 (cached input $0.03) | ultrafast |
| accounts/fireworks/routers/glm-5p3-spot | GLM 5.3 | 1048576 | 131072 | no | yes | $0.7 / $2.2 (cached input $0.13) | spot |
| accounts/fireworks/routers/glm-fast-latest | GLM 5.3 Fast (Latest) | 1048576 | 131072 | no | yes | $2.1 / $6.6 (cached input $0.39) | fast |
| accounts/fireworks/routers/glm-flash-latest | GLM 5.3 Flash (Latest) | 1048576 | 131072 | yes | yes | $0.15 / $0.5 (cached input $0.03) | standard |
| accounts/fireworks/routers/glm-latest | GLM 5.3 (Latest) | 1048576 | 131072 | no | yes | $1.4 / $4.4 (cached input $0.26) | standard |
| accounts/fireworks/routers/kimi-fast-latest | Kimi K3 Fast (Latest) | 1048576 | 131072 | yes | yes | $4.5 / $22.5 (cached input $0.45) | fast |
| accounts/fireworks/models/kimi-k3 | Kimi K3 | 1048576 | 131072 | yes | yes | $3 / $15 (cached input $0.3) | standard |
| accounts/fireworks/routers/kimi-k3-fast | Kimi K3 Fast | 1048576 | 131072 | yes | yes | $4.5 / $22.5 (cached input $0.45) | fast |
| accounts/fireworks/routers/kimi-k3-spot | Kimi K3 | 1048576 | 131072 | yes | yes | $1.5 / $7.5 (cached input $0.15) | spot |
| accounts/fireworks/models/kimi-k3p1-pro | Kimi K3.1 Pro | 1048576 | 131072 | yes | yes | $2 / $10 (cached input $0.2) | standard |
| accounts/fireworks/routers/kimi-k3p1-pro-ultrafast | Kimi K3.1 Pro Ultra-fast | 1048576 | 131072 | yes | yes | $5 / $25 (cached input $0.5) | ultrafast |
| accounts/fireworks/routers/kimi-latest | Kimi K3.1 Pro (Latest) | 1048576 | 131072 | yes | yes | $2 / $10 (cached input $0.2) | standard |
| accounts/fireworks/routers/minimax-latest | MiniMax M3 (Latest) | 512000 | 512000 | no | yes | $0.3 / $1.2 (cached input $0.06) | standard |
| accounts/fireworks/models/minimax-m3 | MiniMax M3 | 512000 | 512000 | no | yes | $0.3 / $1.2 (cached input $0.06) | standard |
| accounts/fireworks/models/minimax-m3p1-flash | MiniMax M3.1 Flash | 1048576 | 131072 | yes | yes | $0.15 / $0.6 (cached input $0.015) | standard |
| accounts/fireworks/models/minimax-m4 | MiniMax M4 | 1048576 | 131072 | yes | yes | $0.8 / $3.1 (cached input $0.05) | standard |
| accounts/fireworks/models/muse-spark-open | Muse Spark Open | 1048576 | 131072 | yes | yes | $1.25 / $4.25 (cached input $0.15) | standard |

## Fast facts

- **30 entries** in the cached Nexus serverless list.
- Cheapest Flash-style families include DeepSeek V4.1 Flash 1214/spot, GLM 5.3 Flash, and MiniMax M3.1 Flash at **$0.15 input / $0.50–$0.60 output** per 1M tokens.
- **Ultra-fast** variants trade cost for latency; DeepSeek V4.1 Flash 1017 Ultra-fast is **$1.20 / $4.80**, Kimi K3.1 Pro Ultra-fast is **$5 / $25**.
- GLM 5.3 and several Fast/spot variants are text-only; Flash, Kimi, DeepSeek, MiniMax M4, and Muse Spark Open list vision support.
- All listed entries except `auto` are Fireworks-hosted serverless models, not Claude/OpenAI closed-model credentials.
- The owner's current Nexus Auto configuration is **providers: fireworks**; local Anthropic/OpenAI keys are not set and account-level Anthropic/OpenAI Provider Keys are not connected.

