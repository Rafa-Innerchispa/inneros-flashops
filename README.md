# InnerOS FlashOps

**Local-first incident intelligence and agent-task routing, with evidence before action.**

Fireworks Ultra-fast Buildathon 2026 · Startup track · InnerChispa LLC

**Fireworks submission:** submitted and locked by the owner on 20 Dec 2026 at
20:47:23 UTC · Submission ID `420c7383-14d1-476d-810b-a71dac6e99e8`.

**[Talk to Ralfi IA live — jueces](https://flashops.pcdoctor.ai/)** ·
**[Ralfi IA producción](https://ralfi.pcdoctor.ai/)**

Español / English. La superficie de jueces usa **Nexus Auto por defecto** y
mantiene disponibles los modelos locales; la superficie de producción exige
login InnerAuth o Google, aplica tenants y da al admin acceso a los **33
modelos** disponibles (30 Nexus + 3 locales). Ralfi IA aplica la persona curada
`ralphi-ia-v1`: capa pública segura para jueces/invitados/empleados y capa
privada del fundador solo para admin en inferencia local. Memoria autenticada y
adjuntos nunca se envían a Nexus. La UI abre en **inglés por defecto** con
conmutador a español (la preferencia se guarda en el navegador), e incluye
orbe/planeta 3D, chat con input siempre visible, archivos, voz local y
responsive móvil.
Ver [RALFI_PERSONA.md](docs/RALFI_PERSONA.md) y
[Live workspace, voz, identidad y mediciones](docs/LIVE_WORKSPACE.md).
Producción incluye proyectos, chats persistentes con recuperación automática,
reconocimiento local de imágenes y videos cortos, y límites explícitos de
contexto. Ver [PROJECTS_AND_CONTEXT.md](docs/PROJECTS_AND_CONTEXT.md).
Incluye además una fábrica de tenants Second Brain con entitlements y rol
`tenant_admin`, y un gateway MCP propietario acotado con perfil `ralfi_owner`
(27 herramientas: coordinación, capacidades, búsqueda Notion y Bright Data).
The private `/chat` workspace now has a minimal v0.4 product view with
technical controls behind **Detalles**. See
[Public experience and trust boundaries](docs/PUBLIC_EXPERIENCE.md).

FlashOps turns live infrastructure signals into an evidence-backed operational
decision, and routes agent work local-first so routine tasks stay on owned
hardware. A host mutation cannot run until a human approves the current
snapshot. A paid cloud lane cannot run unless the task, owner, key and budget
all allow it.

> **Status:** hackathon prototype and reproducible buildathon export. The
> public Ralfi IA workspace is wired to the existing InnerAuth identity plane
> and, only after explicit login/opt-in, to the canonical InnerOS memory read
> path. It still has no operational tools or production mutation access.
> See
> [Limitations](docs/LIMITATIONS.md) and [Security](SECURITY.md).

## What is in the build

| Area | What works | Verification |
|---|---|---|
| **Incident pipeline** | Live host telemetry → alerts → local/cloud correlation → JSON hypothesis → human approval receipt → bounded remediation → before/after host verification | 15 Dec 2026 AMD receipts; 19 Dec live telemetry + local correlation on Intel; server-gate tests |
| **Local-first ops router** | SQLite task queue → exclusive lease → local Qwen lane → validation → done/failed → stale-lease recovery | 18 Dec Challenge 03 run; 19/20 Dec live Ollama task; offline lifecycle demo |
| **Budget guard** | Fail-closed Nexus gate: task opt-in + `FLASHOPS_NEXUS_AUTHORIZED=1` + key + daily/monthly/call limits + kill switch | Unit tests; real blocked fallback run; Fireworks support clarification |
| **Ralfi IA live workspace** | Public judge root: English default + Spanish toggle, animated 3D planet/orbits, Nexus Auto default plus two local Qwen choices, fixed-top chat thread with internal scroll, local attachments, browser recording → private Whisper small bridge, local Piper WAV output. Production adds InnerAuth/Google OAuth admin, 33-model admin catalog, persistent projects/chats, local image/video understanding and explicit authorized-memory read | Public judge Nexus call 141 tokens / 1.161 s / `$0.000384`; Qwen 7B file answer; Auto 30B history answer 7 tokens / 197 ms / 0 cloud; 121 offline tests |
| **Second Brain tenant factory** | Idempotent `provision_second_brain_tenant`, `tenant_entitlements` table, `tenant_admin` role, monthly Nexus/local/storage limits and `POST /api/admin/tenants`; existing tenants preserved | Production release v22 migration; offline tenant/entitlement tests; 121 offline tests OK |
| **Owner MCP gateway** | Private `ralfi_owner` profile on loopback gateway `:8253` with 27 bounded tools: capabilities, coordination, Notion search and Bright Data web research; server-side owner token; local-model-only tool results | Bright Data real Google search returned 5 organic results; Notion search real; fake-model orchestrator tool loop verified; existing public `chatgpt_compact` gateway untouched |
| **Chat Ops front-end** | `/chat`: animated glass task console over the same SQLite queue and router; modes Local, Auto (local → Nexus) and Nexus explicit; voice dictation + speech output; live lane/model/latency/token/cost cards; local-vs-Nexus savings view | Live AMD Qwen chat UI run; offline suite |
| **OAuth / shared-deploy gate** | Optional OIDC authorization-code login compatible with Google or InnerAuth endpoints; signed HttpOnly session cookie, verified-email allowlist, signed state, PKCE S256, session rotation and Origin checks | Auth unit + server-gate tests; real InnerAuth + authorized-memory E2E on the live workspace |
| **Evidence** | JSON receipts for approval and remediation; SQLite results; redacted measured evidence | `evidence/`, [Measured evidence](docs/MEASURED_EVIDENCE.md) |
| **Demo** | `/` incident console, `/chat` task chat, `/ops` queue/budget dashboard, CLI, offline deterministic lifecycle demo | 121 offline tests; live local runs |

## Architecture

```mermaid
flowchart LR
    subgraph Host["Isolated demo host (Linux recommended)"]
        T[Telemetry<br/>/proc, disk, journal, docker, vLLM health] --> A[Derived alerts]
        F[Bounded fault injector<br/>CPU + disk, removable] --> T
        A --> P[Correlation prompt]
        P --> L1[Local lane<br/>vLLM or Ollama]
        P --> L2[Optional Nexus Auto lane]
        L1 --> H[Hypothesis JSON + measured latency/tokens]
        L2 --> H
        H --> G{Human approval<br/>server-enforced}
        G -->|approved receipt| R[Remediation<br/>stop only our marked burners + fill file]
        R --> V[Re-read host<br/>verified = action effective + recovery]
        V --> E[(Receipts JSON)]
    end

    subgraph Router["Local-first ops router"]
        Q[(SQLite queue)] --> C[Atomic claim / lease]
        C --> RT{Router}
        RT -->|local succeeds| D[Validate non-empty output]
        RT -->|local fails + allowed| B{Budget + owner gate}
        B -->|all pass| N[Nexus Auto]
        B -->|denied| X[Fail closed<br/>no cloud call]
        D -->|ok| Done[done + result JSON]
        D -->|empty/error| Failed[failed + error]
        N -->|ok| Done
        N -->|error| Failed
        Stale[Expired leases] --> Recover[requeue to pending]
        Recover --> Q
    end

    E --> UI[Incident UI /]
    Q --> OpsUI[Ops dashboard /ops]
    Q --> ChatUI[Chat Ops /chat<br/>task chat + savings view]
    ChatUI --> Q
```

Full component and state-machine detail: [Architecture](docs/ARCHITECTURE.md).

## What is real and what is an adapter

**Real in the measured runs**

- Host telemetry reads `/proc/loadavg`, `/proc/stat`, `/proc/meminfo`, real
  `disk_usage("/")`, `journalctl` SSH failures, `docker ps`, and the local
  inference health endpoint.
- Fault injection creates real CPU burner processes and a real disk fill file,
  bounded by time, process count, fill size and a free-space reserve.
- Correlation calls a real OpenAI-compatible completion endpoint. The AMD runs
  used `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ` via vLLM; the Intel live
  validation used `qwen2.5-coder:7b` via local Ollama.
- The ops router uses a real SQLite queue, real leases, real HTTP inference and
  real budget rows.

**Explicitly labeled adapters**

- `scripts/demo_task_lifecycle.py` starts a deterministic local HTTP stub so a
  reviewer can exercise the real queue/router/recovery code without a GPU.
  Its output says `"simulated_inference": true`. It is **not** a model and not a
  latency benchmark.
- `flashops.cli` / `flashops.webapp` are the original offline rule-correlator
  MVP retained for tests and the synthetic demo. They are not the measured
  inference lane.

## Measured evidence (selected)

| Date (UTC) | Path | Result |
|---|---|---|
| 2026-12-15 06:33 | AMD live CPU incident, local Qwen3-Coder-30B via vLLM | latency **2.44 s**, **64.3 tok/s**, confidence **0.75**, 4 evidence items; remediation CPU **87.9% → 0.4%**, free disk **199.8 → 200.8 GB**, `verified: true` |
| 2026-12-15 04:26–04:28 | AMD Nexus Auto direct lane | `deepseek-v4p1-flash-1017-ultrafast` 1.84 s / 142.6 tok/s; `glm-5p3-flash` 2.01 s / 82.0 tok/s and 2.41 s / 93.6 tok/s; remediation CPU **88.4% → 0.2%**, `verified: true` |
| 2026-12-19 18:24–19:20 | AMD bounded fault + local Qwen + approval + remediation | CPU **2.2% → 89.1%** during injection; local correlation **2.27 s / 65.2 tok/s / 148 tokens**; Nexus blocked (`FIREWORKS_API_KEY` absent); remediation `verified: true` |
| 2026-12-20 01:37 | Intel local Ollama `qwen2.5-coder:7b`, real router task | **0.64 s**, 6 output tokens, text `FLASHOPS_LIVE_OK`; task `done`; zero cloud calls |
| 2026-12-20 01:38 | Intel live telemetry + local Ollama correlation + approval | **3.19 s**, 144 output tokens, **45.1 tok/s**, confidence 0.2, title “Routine Noise”; approval receipt written |
| 2026-12-20 01:40 | Intel `/chat` local message + blocked Nexus message | local: **0.31 s**, 4 output tokens, `CHAT_LOCAL_OK`, provider spend **$0**, avoided estimate **$0.00296**; Nexus mode: `FLASHOPS_NEXUS_AUTHORIZED is not set`, task `failed`, zero cloud calls; queue done 1 / failed 1 |
| 2026-12-20 01:54 | AMD vLLM `Qwen3-Coder-30B-A3B-Instruct-AWQ` restored, real `/chat` local + blocked Nexus | local: **0.66 s**, 6 output tokens, `FLASHOPS_AMD_CHAT_OK`, provider spend **$0**, avoided estimate **$0.00296**; Nexus mode failed closed, zero cloud calls; queue done 1 / failed 1 |
| 2026-12-20 01:55 | AMD live telemetry + local Qwen3 correlation + approval | **3.27 s**, **177 output tokens**, **54.2 tok/s**, confidence 0.65; approval receipt `382b40f5c5fd0b93`; no fault injected/remediated |

Raw historical receipts contain an internal hostname and remain private. The
redacted reproductions and SHA-256 references are in
[Measured evidence](docs/MEASURED_EVIDENCE.md) and `evidence/`.

## Quick start (offline, no dependencies)

Requires Python 3.10+ (standard library only).

```bash
git clone <this-repo-url>
cd inneros-flashops

# 1. Run all tests: no network, no paid calls
PYTHONPATH=src:. python -m unittest discover -s tests -p "test_*.py" -v

# 2. Run the reproducible task lifecycle demo
python scripts/demo_task_lifecycle.py
```

The demo shows: enqueue → worker lease → local execution → validation → done;
a failed local task with Nexus fallback requested but **blocked** before any
cloud call; a dead-worker lease → recovery → re-claim → done; final SQLite
counters and zero Nexus calls.

On Windows PowerShell:

```powershell
$env:PYTHONPATH="src;."
python -m unittest discover -s tests -p "test_*.py" -v
python scripts\demo_task_lifecycle.py
```

## Run with a real local model

Any OpenAI-compatible local endpoint works. Example with Ollama:

```bash
ollama serve
ollama pull qwen2.5-coder:7b

export PYTHONPATH="src:."
export FLASHOPS_DATA="./var"
export FLASHOPS_LOCAL_URL="http://127.0.0.1:11434/v1/chat/completions"
export FLASHOPS_LOCAL_MODEL="qwen2.5-coder:7b"

python -m flashops.ops_cli enqueue "Reply with exactly: FLASHOPS_OK" --task-id local-1
python -m flashops.ops_cli run-once --worker-id local-worker
python -m flashops.ops_cli metrics
```

Example with vLLM serving Qwen3-Coder-30B:

```bash
export FLASHOPS_LOCAL_URL="http://127.0.0.1:8000/v1/chat/completions"
export FLASHOPS_LOCAL_MODEL="QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ"
```

If the local lane fails and the task did not opt in to Nexus fallback, the task
is marked `failed` with the error. It is never closed as `done`.

## Optional Nexus fallback (paid, fail-closed)

Nexus is **off by default**. A fallback call requires all of:

1. task enqueued with `--allow-nexus-fallback` / `"allow_nexus_fallback": true`;
2. `FLASHOPS_NEXUS_AUTHORIZED=1` (explicit owner gate);
3. `FIREWORKS_API_KEY` present in the process environment;
4. non-zero daily/monthly/call budget headroom and global kill switch off.

```bash
export FIREWORKS_API_KEY="<owner-provided, never committed>"
export FLASHOPS_NEXUS_AUTHORIZED=1
export INNEROS_PAID_DAILY_USD_FIREWORKS=2.0
export INNEROS_PAID_MONTHLY_USD_FIREWORKS=20.0
export INNEROS_PAID_DAILY_CALLS_FIREWORKS=50

python -m flashops.ops_cli enqueue "Return one word: ok" --task-id paid-1 --allow-nexus-fallback
python -m flashops.ops_cli run-once
```

Set `INNEROS_PAID_API_GLOBAL_KILL_SWITCH=1` to stop paid calls immediately.
A reservation is written before the call and reconciled with the provider's
reported `usage.cost` when available. If the provider call fails after a
reservation, the reservation remains conservative (no silent release).

Never place a real key in `.env.example`, Git, chat, receipts or screenshots.
See [Nexus economics](docs/ECONOMICS_NEXUS.md) for the difference between
Nexus Pro, Fireworks Platform billing, Cursor and ChatGPT.

## Incident demo server

```bash
export PYTHONPATH="src:."
export FLASHOPS_HOST=127.0.0.1
export FLASHOPS_PORT=8791
export FLASHOPS_RECEIPTS="./receipts"
export FLASHOPS_LOCAL_URL="http://127.0.0.1:11434/v1/chat/completions"
export FLASHOPS_LOCAL_MODEL="qwen2.5-coder:7b"
python -m service.server
```

Open `http://127.0.0.1:8791/chat` (Chat Ops), `http://127.0.0.1:8791/`
(incident console) or `/ops` (queue/budget). `/health` returns
`{"ok": true, ...}`.

### Chat Ops front-end (`/chat`)

`/chat` is a chat-style view over the **same SQLite queue and router**. Each
message is a real task: it is enqueued, claimed with a lease, routed, validated
and closed as `done` or `failed`. The transcript is stored in the same SQLite
database (`chat_messages` table) so it survives a restart.

Three explicit modes:

| Mode | What it does | When Nexus is called |
|---|---|---|
| **Local primero** | Local model only; failed local task closes as `failed` | Never |
| **Auto · local → Nexus** | Local first; Nexus only if local fails | Only with task opt-in + `FLASHOPS_NEXUS_AUTHORIZED=1` + key + budget headroom |
| **Nexus explícito** | Skips local and requests Nexus Auto | Same owner gate + budget; if denied, fails closed and does **not** call local |

The side panel shows local turns/tokens, **local provider spend $0**, a
configurable **local avoided estimate** (default `$0.00296/turn`, sourced from
the internal 15 Dec Nexus benchmark note and clearly labeled as an estimate),
plus Nexus turns and the Nexus lane's reported list-price estimate. These are
shown separately and are not presented as cash billed or cash saved.

```bash
curl -s -X POST http://127.0.0.1:8791/api/chat/message \
  -H 'Content-Type: application/json' \
  -d '{"message":"Resume el estado de la cola","mode":"local"}'
curl -s http://127.0.0.1:8791/api/chat/state
```

The chat is a task console, not a multi-turn conversational memory: each
message is sent as an independent task prompt. History is for the human
operator. The front-end escapes all dynamic text and uses no external CDN.

The incident flow is deliberately gated:

```bash
curl -s http://127.0.0.1:8791/api/snapshot
curl -s -X POST http://127.0.0.1:8791/api/correlate -H 'Content-Type: application/json' -d '{"lane":"local"}'
curl -s -X POST http://127.0.0.1:8791/api/approve  -H 'Content-Type: application/json' -d '{"lane":"local_qwen","by":"operator"}'
# Only after approval:
curl -s -X POST http://127.0.0.1:8791/api/remediate -H 'Content-Type: application/json' -d '{"by":"operator"}'
```

`POST /api/remediate` without a matching approval receipt returns **409**. The
snapshot is frozen once approved, so a page reload cannot silently invalidate
the approval digest. Remediation only stops burner PIDs carrying the FlashOps
marker and removes the fill file created by `fault.start()`.

### Fault injection safety

`POST /api/inject` creates real CPU load and a real disk file. It is for an
**isolated Linux demo host only**:

- default caps: 120 s, up to 14 burner processes (never more than available
  CPUs), 900 MB fill, hard ceilings 300 s / 32 processes / 1024 MB;
- keeps a 256 MB free-space reserve and skips filling if that would cross it;
- persisted state is JSON; after a restart `stop()` only kills PIDs whose
  `/proc/<pid>/cmdline` contains `FLASHOPS_DEMO_BURNER_V1`;
- never run on production, a shared GPU host, or a host with customer data.

The server binds `127.0.0.1` by default and has **no authentication**. Do not
set `FLASHOPS_HOST=0.0.0.0` on an untrusted network. See [Security](SECURITY.md).

## Configuration

Copy `.env.example` as a reference; FlashOps reads environment variables only
and does not auto-load `.env`.

| Variable | Default | Purpose |
|---|---|---|
| `FLASHOPS_LOCAL_URL` | `http://127.0.0.1:8000/v1/chat/completions` | OpenAI-compatible local lane |
| `FLASHOPS_LOCAL_MODEL` | `QuantTrio/Qwen3-Coder-30B-A3B-Instruct-AWQ` | Model id sent to local lane |
| `FIREWORKS_API_KEY` | unset | Optional Nexus key; never commit |
| `FLASHOPS_NEXUS_AUTHORIZED` | `0` | Explicit owner gate for paid fallback |
| `FLASHOPS_NEXUS_URL` | Fireworks inference endpoint | Optional override |
| `FLASHOPS_NEXUS_MODEL` | `auto` | Nexus Auto model |
| `FLASHOPS_NEXUS_RESERVE_USD` | `0.05` | Pre-call reservation |
| `FLASHOPS_LOCAL_REFERENCE_USD_PER_TURN` | `0.00296` | Illustrative local-turn avoided-cost estimate for `/chat`; set `0` to disable |
| `INNEROS_PAID_DAILY_USD_FIREWORKS` | `2.0` | Daily USD cap |
| `INNEROS_PAID_MONTHLY_USD_FIREWORKS` | `20.0` | Monthly USD cap |
| `INNEROS_PAID_DAILY_CALLS_FIREWORKS` | `50` | Daily call cap |
| `INNEROS_PAID_API_GLOBAL_KILL_SWITCH` | `0` | Global stop for paid calls |
| `FLASHOPS_DATA` | `flashops/var` | SQLite directory |
| `FLASHOPS_QUEUE_DB` / `FLASHOPS_BUDGET_DB` | under `FLASHOPS_DATA` | Explicit DB paths |
| `FLASHOPS_HOST` / `FLASHOPS_PORT` | `127.0.0.1` / `8791` | Demo server bind |
| `FLASHOPS_RECEIPTS` | `./receipts` | Receipt output directory |
| `FLASHOPS_BURN_SECONDS` / `FLASHOPS_BURN_PROCS` / `FLASHOPS_FILL_MB` | `120` / `14` / `900` | Bounded fault parameters |
| `FLASHOPS_FILL_PATH` | `~/flashops-fill.bin` | Fill file (isolated host) |

## Repository layout

```text
src/flashops/        queue, budget, router, recovery, metrics, chat, ops_cli,
                     plus the original rule-correlator MVP
service/             lanes, telemetry, bounded fault, incident/ops/chat API server
static/              / incident console, /chat task chat, /ops dashboard
scripts/             offline lifecycle demo, opt-in lane benchmark
tests/               121 offline tests (unittest)
evidence/            redacted measured outputs
docs/                architecture, timeline/provenance, economics, rubric map,
                     measured evidence, demo script, submission text, limits
```

## Documentation

- [Judge quickstart (~10 minutes)](docs/JUDGE_QUICKSTART.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Front-end, voice and OAuth](docs/FRONTEND_OAUTH.md)
- [Public experience and trust boundaries](docs/PUBLIC_EXPERIENCE.md)
- [Ralfi IA live workspace (v0.7)](docs/LIVE_WORKSPACE.md)
- [Technologies](docs/TECHNOLOGIES.md)
- [Measured evidence](docs/MEASURED_EVIDENCE.md)
- [Timeline and provenance](docs/TIMELINE_PROVENANCE.md)
- [Nexus economics](docs/ECONOMICS_NEXUS.md)
- [Nexus model catalog snapshot (30 entries)](docs/NEXUS_MODEL_CATALOG.md)
- [Model routing policy](docs/MODEL_ROUTING_POLICY.md)
- [Business case](docs/BUSINESS_CASE.md)
- [Market readiness and pilot plan](docs/MARKET_READINESS.md)
- [Judge rubric alignment](docs/EVALUATION_MATRIX.md)
- [Four-minute demo script](docs/DEMO_SCRIPT.md)
- [Submission form texts](docs/SUBMISSION_FORM_TEXT.md)
- [Limitations](docs/LIMITATIONS.md)
- [Security](SECURITY.md)
- [MVP notes](docs/MVP.md)

## License and provenance

Apache License 2.0. Copyright 2026 InnerChispa LLC. See `LICENSE`, `NOTICE` and
[Timeline and provenance](docs/TIMELINE_PROVENANCE.md). This repository is a
sanitized staging export of the hackathon contributions; it does not contain
the private InnerOS platform, credentials, customer data or production
configuration.
