# Architecture

FlashOps is two cooperating loops that share the same local-first principle.

1. **Incident loop** — telemetry becomes an evidence-backed hypothesis; a
   human approves the exact snapshot; only then can a bounded remediation run,
   and the result is verified by re-reading the host.
2. **Task loop** — work enters a persistent SQLite queue, is leased to one
   worker, runs on the local model first, is validated, and closes as `done`
   or `failed`. Paid Nexus fallback is a separate, explicitly gated branch.

```mermaid
flowchart TB
    subgraph Incident["Incident loop"]
        direction LR
        I1[collect telemetry] --> I2[derive alerts]
        I2 --> I3[build prompt]
        I3 --> I4[local / Nexus completion]
        I4 --> I5[parse strict JSON hypothesis]
        I5 --> I6[human approve snapshot]
        I6 --> I7[remediate bounded fault]
        I7 --> I8[re-read host + verified flag]
        I8 --> I9[(approved + remediation receipts)]
    end

    subgraph Tasks["Task loop"]
        direction LR
        T1[enqueue prompt] --> T2[(SQLite pending)]
        T2 --> T3[claim + lease]
        T3 --> T4[local lane first]
        T4 -->|ok + non-empty| T5[validate]
        T4 -->|failed and fallback allowed| T6[budget + owner gate]
        T6 -->|all pass| T7[Nexus Auto]
        T6 -->|denied| T8[failed / no cloud call]
        T5 --> T9[done + result JSON]
        T7 -->|ok + non-empty| T9
        T7 -->|failed| T10[failed + error]
        T4 -->|failed, no fallback| T10
        T11[expired lease] --> T12[recover → pending]
    end
```

## Components

| Component | File(s) | Responsibility |
|---|---|---|
| Telemetry collector | `service/telemetry.py` | Reads load, CPU, memory, root disk, SSH auth failures, Docker status, vLLM health; derives threshold and baseline-relative alerts |
| Fault injector | `service/fault.py` | Starts bounded CPU burners and a bounded disk fill; persists state as JSON; stops only its marked PIDs and removes its fill file |
| Inference lanes | `service/lanes.py` | Calls local OpenAI-compatible endpoint or optional Fireworks Nexus endpoint; measures wall latency, output tokens and tok/s |
| Incident server | `service/server.py` | Serves UI and API; enforces approval on remediation; freezes approved snapshot; caps request body; adds security headers |
| Ops API | `service/ops_api.py` | HTTP adapters over the SQLite queue, metrics and recovery |
| Chat API | `service/chat_api.py` | `/api/chat/*`: enqueues a chat message as a real task, claims that exact task, routes it in Local/Auto/Nexus mode, persists transcript and returns savings counters |
| Chat store | `src/flashops/chat.py` | `chat_messages` table in the same SQLite DB; local-vs-Nexus savings aggregation; configurable local reference estimate |
| Queue | `src/flashops/queue.py` | SQLite schema, atomic claim with `BEGIN IMMEDIATE`, lease timestamps, done/failed transitions, bounded input validation |
| Budget guard | `src/flashops/budget.py` | Fail-closed authorization, kill switch, daily/monthly USD and daily call limits, reservation and reconciliation ledger |
| Router | `src/flashops/router.py` | Local first, non-empty output validation, optional Nexus fallback after budget gate |
| Recovery | `src/flashops/recovery.py` | Requeues expired leases idempotently |
| Metrics | `src/flashops/metrics.py` | Aggregates queue counts and budget state; never returns an absolute DB path over HTTP |
| CLIs | `src/flashops/ops_cli.py`, `src/flashops/cli.py` | `flashops-ops` for queue/router; original rule-correlator demo CLI |
| Static UIs | `static/index.html`, `static/chat.html`, `static/ops.html` | Incident console, Chat Ops task chat with savings cards, and queue/budget dashboard; all dynamic text is escaped before HTML insertion |

## Incident state machine

```mermaid
stateDiagram-v2
    [*] --> Observed: GET /api/snapshot or POST /api/inject
    Observed --> Correlated: POST /api/correlate
    Correlated --> Approved: POST /api/approve (human, matching snapshot)
    Correlated --> Correlated: new correlation clears old approval
    Approved --> Remediating: POST /api/remediate
    Observed --> Remediating: rejected 409 — approval required
    Correlated --> Remediating: rejected 409 — approval required
    Remediating --> Verified: action effective + host recovered
    Remediating --> NotVerified: action ineffective or host not recovered
    Verified --> [*]
    NotVerified --> [*]
```

Important properties:

- **Approval binds the snapshot.** The receipt stores a SHA-256 prefix of the
  approved snapshot. Once approved, `GET /api/snapshot` returns that frozen
  snapshot so a page reload cannot change the digest before remediation.
- **Only failed runs cannot be approved.** `POST /api/approve` returns 409 for a
  run with `ok != true`.
- **Remediation is server-enforced.** Disabling a button in the browser is not
  the gate. Calling `/api/remediate` directly without a matching approval
  returns 409.
- **Verification is computed from the host.** `verified` requires both an
  effective stop action (burners killed or fill file removed) and recovery
  evidence (no critical alerts and either critical count dropped, free space
  increased, or CPU fell by at least 15 points).

## Task lifecycle state machine

```mermaid
stateDiagram-v2
    [*] --> pending: enqueue(prompt, allow_nexus_fallback)
    pending --> leased: claim_next(worker_id, lease_seconds)
    leased --> done: route_prompt → ok + non-empty text
    leased --> failed: local failed and fallback denied/not allowed
    leased --> failed: local/nexus error or empty text
    leased --> pending: recover_stale_leases (lease expired)
    done --> [*]
    failed --> [*]
```

- A claim is an exclusive `BEGIN IMMEDIATE` transaction; two workers cannot
  claim the same pending row.
- `complete()` and `fail_task()` only update rows in `leased` state. A pending
  task cannot be closed directly.
- A failed inference is never marked `done`. The router returns `ok: false`
  with a concrete error, and the CLI/API closes the task as `failed`.
- Recovery is at-least-once: a task whose worker died can be re-run. There is
  no exactly-once side-effect guarantee (see [Limitations](LIMITATIONS.md)).

## Chat Ops is a view, not a second orchestrator

`/chat` exists so a human can work with the queue without using the terminal.
It does not bypass the queue or router:

```mermaid
sequenceDiagram
    participant U as User (/chat)
    participant API as chat_api
    participant Q as SQLite queue
    participant R as router
    participant L as Local model (AMD vLLM / Ollama)
    participant N as Optional Nexus Auto
    U->>API: POST /api/chat/message {message, mode}
    API->>Q: enqueue(prompt, allow_nexus_fallback=mode != local)
    API->>Q: claim_task(exact task_id, lease)
    alt mode = local or auto
        API->>R: route_prompt(preferred_lane=local)
        R->>L: POST /chat/completions
        opt local failed and mode = auto
            R->>N: only if owner gate + key + budget
        end
    else mode = nexus
        API->>R: route_prompt(preferred_lane=nexus, allow=True)
        R->>N: only if owner gate + key + budget; no local fallback
    end
    R-->>API: ok / error + lane metrics
    API->>Q: complete() or fail_task()
    API->>API: append assistant row to chat_messages
    API-->>U: message + lane/model/latency/tokens + savings
```

- Each chat message is an independent task prompt; history is not automatically
  sent as multi-turn context.
- The chat message is tied to the exact `task_id`; it cannot accidentally claim
  an earlier pending task from `/ops` or CLI.
- Local turns record `cost_usd = 0` and an optional avoided estimate
  (`FLASHOPS_LOCAL_REFERENCE_USD_PER_TURN`). Nexus turns record the lane's
  reported list-price estimate when available. They are displayed separately.
- `mode=nexus` is explicit and fail-closed: if owner authorization, key or
  budget is missing, the task becomes `failed` and no local model is silently
  substituted.

## Budget and paid-lane control

```mermaid
sequenceDiagram
    participant R as router.route_prompt
    participant B as budget.reserve_usd
    participant L as Nexus lane
    participant DB as SQLite ledger
    R->>R: local lane failed? if no → return
    R->>R: task allow_nexus_fallback?
    R->>B: reserve_usd(0.05)
    B->>B: kill switch off? owner authorized? limits?
    alt denied
        B-->>R: BudgetDenied (no HTTP call)
        R-->>Caller: ok=false, nexus_skipped=budget_or_authorization
    else allowed
        B->>DB: BEGIN IMMEDIATE; increment day/month/calls; ledger reserve
        B-->>R: reserved
        R->>L: POST /chat/completions
        L-->>R: response + usage.cost (if reported)
        R->>B: confirm_actual_usd(reserved, actual)
        B->>DB: adjust totals + ledger confirm
    end
```

The guard mirrors the private InnerOS `paid_api_guard` environment contract for
provider `fireworks` without importing private platform code or MongoDB:
`INNEROS_PAID_DAILY_USD_FIREWORKS`, `INNEROS_PAID_MONTHLY_USD_FIREWORKS`,
`INNEROS_PAID_DAILY_CALLS_FIREWORKS`, and
`INNEROS_PAID_API_GLOBAL_KILL_SWITCH`.

## Relationship to the private InnerOS platform

The private InnerOS platform (MongoDB, Temporal, NATS/Qdrant, vLLM service
units, Owner Vault, MCP tooling) is **not** included and is not required to run
this repository. FlashOps is a standalone extraction with local adapters:

| Private InnerOS concern | Standalone FlashOps adapter |
|---|---|
| Ops task store in MongoDB | SQLite `tasks` table in `queue.py` |
| Temporal workflow authority | Local lease state machine; no workflow engine |
| Owner Vault / service env | Process environment variables; no vault |
| Paid API guard with Mongo ledger | SQLite budget ledger with same env names |
| vLLM on AMD host | Configurable OpenAI-compatible URL (`vLLM`, Ollama, etc.) |
| Receipt/evidence archive | Local JSON files under `FLASHOPS_RECEIPTS` |

To offer this to customers later, the queue and receipt layers would be mapped
to the chosen customer task store and evidence store, authentication/SSO would
be added in front of the local demo, and multi-node worker coordination would
replace single-host SQLite. Those are roadmap steps, not claims about the
current prototype.
