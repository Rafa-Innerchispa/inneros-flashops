# v0.5: a live local-Qwen workspace

**Public entry:** https://flashops.pcdoctor.ai/

The default public page now accepts a question and produces a **new response
from local Qwen**. It is no longer the recorded walkthrough. The previous
walkthrough is preserved at `/evidence` and remains labeled as recorded.

## What actually runs

```text
Browser question → Cloudflare → isolated loopback web service on Intel
                 → local AMD vLLM / Qwen3-Coder-30B
                 → non-empty-output check → result + measured telemetry
```

The task stages are server events, not a timed animation:

1. `accepted`: request validated, quota reserved, task created;
2. `inference`: the local worker starts;
3. `validated`: actual non-empty model output received;
4. `completed` or `failed`: truthful terminal state.

The atom's three orbits animate only for a server-accepted pending task.
They stop on completion, failure or a lost connection. No fake token stream,
agent messages, host-health values, or replayed answers are used.

### Public browser measurement — 20 December 2026

The user-facing public form asked for help understanding a high CPU alert.
The new local response gave possible causes and three review steps:

- local inference **1.946 s** (UI rounds to 1.95 s);
- **128 output tokens**, **65.8 tok/s**;
- overall browser wait about **2.2 s**, including request/polling;
- **zero cloud provider calls**, **$0 local provider API spend**;
- server events `accepted → inference → validated → completed`;
- atom observed at `accepted`, then `completed`;
- browser error log empty in this smoke.

A preceding loopback integration check was also real Qwen: 68 output tokens,
1.130 s, 60.2 tok/s. Neither measurement is an SLA. Power, hardware and operations
are excluded from provider spend.

## Strictly bounded public scope

This is a live inference demo, **not the complete private InnerOS product**:

- No shell, filesystem tool, customer memory, MCP tools or remediation.
- No arbitrary model/URL/provider selection. Server-side endpoint must be
  loopback or RFC1918 HTTP with the exact completion path.
- No Nexus/OpenAI/AWS key, provider client or paid fallback in this process.
- Questions are independent turns; it is not a multi-turn personal memory.
- No public exposure of `/api/chat/state`, `/api/voice/health`, `/api/inject`,
  private authentication endpoints or environment files.
- The visitor cookie only isolates anonymous tasks; it is **not** Google SSO
  or owner identity. Private tools must stay behind real identity controls.

### Resource and privacy boundaries

| Control | Enforced value |
|---|---|
| Input | 1,000 characters; 4 KB JSON body |
| Output | 240 generated tokens |
| Concurrent local requests | 1 |
| Per visitor IP | 3 accepted requests/minute |
| Persistent global quota | 20/hour and 100/day, UTC |
| Model HTTP timeout | 45 seconds |
| Prompts/results | RAM only; results expire after 10 minutes |
| Disk persistence | Aggregate hourly/daily call counters only |
| Process | Non-root, loopback-only, systemd memory/task/CPU limits |

The web process has no access to SSH credentials, Cloudflare credentials,
private configuration or private InnerOS worktrees through systemd namespace
restrictions. The tunnel is a different service. CSP permits only self-hosted
scripts/styles and same-origin API calls; output is inserted with `textContent`.
Cross-site POSTs and unsupported write methods are denied.

These controls limit exposure and load. They do not constitute a full pentest,
make an anonymous public endpoint invulnerable, or guarantee availability
against abuse.

## Availability tradeoff

The live endpoint now depends on the Intel gateway and AMD model being up.
If the model is down, the job fails visibly; no paid provider is silently called.
The old Vultr read-only deployment and tunnel remain intact for rollback,
but **automatic Vultr/Nexus conversational failover is not implemented**.

## Voice

The HTTPS page includes optional browser dictation and read-aloud controls.
Dictation prepares text for review and does not automatically submit it.
Those browser services may use remote speech infrastructure. Microphone
permission and audible output were not exercised in the automated smoke.
This does **not** complete migration of the older Ralphi voice/memory app.

## Tests and reproducibility

Run the offline suite; test inference is explicitly a stub and never a benchmark:

```bash
PYTHONPATH=src:. python -m unittest discover -s tests -p "test_*.py" -q
```

`tests/test_live_app.py` covers lifecycle, session isolation, generic failure,
single concurrency, rate limits, persistent quota, input bounds, expiry,
absence of prompt/result storage in the quota DB, refusal of cloud URLs,
HTTP input validation, CSRF origin checks and operational-route isolation.

Run on a local-model host:

```bash
export FLASHOPS_LIVE_LOCAL_URL=http://127.0.0.1:8000/v1/chat/completions
export FLASHOPS_LIVE_DATA=./var/live-demo
python -m service.live_app
```

The service binds `127.0.0.1:18792`. Put HTTPS in front for browser session
cookies; never expose the original operational server in its place.

The project submission remains unsent. The new public URL and screenshots are
ready for the owner's review, not a reason to claim SSO, voice migration,
private tools or cloud failover are complete.
