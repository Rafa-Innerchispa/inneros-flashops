# Technologies used

| Layer | Technology | How it is used |
|---|---|---|
| Runtime | Python 3.10+ standard library | No third-party runtime dependencies; tested locally on Python 3.12 and on Linux hosts running 3.12/3.14 |
| HTTP server | `http.server.ThreadingHTTPServer` | Incident console, `/ops` dashboard and JSON API |
| HTTP client | `urllib.request` | OpenAI-compatible local/Nexus completion calls; vLLM health check |
| Persistence | SQLite 3 (`sqlite3`) | Task queue, lease timestamps, budget daily/monthly totals and ledger |
| Concurrency | `threading`, SQLite `BEGIN IMMEDIATE`, `PRAGMA busy_timeout` | Serialize state transitions within a process; atomic cross-process writes |
| Telemetry | Linux `/proc`, `shutil.disk_usage`, `journalctl`, `docker ps` | Real host metrics and derived alerts |
| Fault injection | `subprocess`, `signal`, `shutil`, JSON state file | Bounded real CPU burners + disk fill with marker-verified cleanup |
| Local inference | vLLM (AMD, Qwen3-Coder-30B-A3B-Instruct-AWQ) and Ollama (Intel, qwen2.5-coder:7b) via OpenAI-compatible `/v1/chat/completions` | Measured lane and live local task validation |
| Cloud inference (optional) | Fireworks Nexus Auto endpoint `api.fireworks.ai/inference/v1/chat/completions` | Optional fallback/comparison lane; never enabled by default |
| Frontend | Vanilla HTML, CSS, JavaScript; Web Speech APIs | `/` incident console, `/ops` dashboard and animated `/chat` Chat Ops with dictation + speech output; no bundler, framework or CDN; all dynamic strings HTML-escaped |
| Auth (optional) | OIDC authorization code + HMAC-SHA256 signed cookies, stdlib | Google/InnerAuth-compatible login for shared deployments; verified-email allowlist; fail-closed API gate and Origin checks |
| Chat persistence | SQLite `chat_messages` table in the same DB as the queue | Chat is a view over real queue/router executions; modes Local, Auto and Nexus explicit |
| Tests | `unittest` (stdlib) + `http.client`/`urllib` | 57 offline tests; no paid network calls |
| CI | GitHub Actions | Matrix Python 3.10 and 3.12 running offline tests |
| Documentation | Markdown + Mermaid | Architecture, state machines, timeline, rubric mapping |

## Models observed in the work

### FlashOps lanes

| Date | Host | Backend | Model | Result |
|---|---|---|---|---|
| 2026-12-15 | AMD | vLLM | `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ` | 2.44 s, 64.3 tok/s, confidence 0.75 |
| 2026-12-19 | AMD | vLLM | `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ` | 2.27 s, 65.2 tok/s, 148 output tokens |
| 2026-12-15 | AMD | Fireworks Nexus Auto | resolved `deepseek-v4p1-flash-1017-ultrafast` | 1.84 s, 142.6 tok/s |
| 2026-12-15 | AMD | Fireworks Nexus Auto | resolved `glm-5p3-flash` | 2.01 s / 82.0 tok/s and 2.41 s / 93.6 tok/s |
| 2026-12-20 | Intel | Ollama | `qwen2.5-coder:7b` | live task 0.64 s; live correlation 3.19 s, 144 tokens, 45.1 tok/s |
| 2026-12-20 | Intel | Ollama via `/chat` | `qwen2.5-coder:7b` | chat local turn 0.31 s, 4 tokens, `CHAT_LOCAL_OK`; Nexus mode blocked before cloud call |
| 2026-12-20 | AMD | vLLM restored via GPU switch pin | `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ` | live task 0.12 s / 5 tokens; `/chat` local turn 0.66 s / 6 tokens; live incident correlation 3.27 s / 177 tokens / 54.2 tok/s + approval |

### Account-wide Nexus models (not attributable to FlashOps)

Nexus Analytics for the shared account displayed DeepSeek, Kimi, GLM and
closed GPT models during the 14-day window. Those account-wide totals include
other InnerChispa work and are not claimed as FlashOps consumption. See
[Nexus economics](ECONOMICS_NEXUS.md).

## External services and limits

- No Fireworks Nexus call is made in tests or in the offline lifecycle demo.
- No production InnerOS service, database, DNS or payment system is touched by
  this repository.
- The `FIREWORKS_API_KEY` and all other secrets are environment-only and are
  excluded from the repository.
