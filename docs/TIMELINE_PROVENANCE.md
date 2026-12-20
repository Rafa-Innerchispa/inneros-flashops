# Timeline and provenance

All timestamps below are from Git metadata, receipts, files or mail headers
observed during the audit. No commit date was rewritten and no retroactive
commit was created in the original repository.

## Original repository and refs

| Item | Value |
|---|---|
| Private source repository | `Rafa-Innerchispa/innerops-agentic-platform` |
| Local working copy audited | private Windows workstation (path redacted) |
| Local `main` HEAD at audit | `f46dd63c` (2026-12-15 14:12:19-05:00), behind `origin/main` by 28 commits |
| `origin/main` observed | `bcf5c5cc` (2026-12-16 14:07:41-05:00) |
| Existing FlashOps path | `flashops/` inside the private repository |
| Original FlashOps feature commit | `a9e826b5390b8947907f08399940deb06b693b51` — 2026-12-15T01:37:53-05:00 (06:37:53 UTC), PR #380, 20 files, +1458 |
| Nexus reconnect doc branch | `origin/cursor/nexus-cursor-reconnect-doc-7f6a`, `dbff2329fe732980e5e90d3118686de11616dfbc` — 2026-12-16T01:38:13Z |
| Challenge 03 local branch | `cursor/flashops-challenge03-demo` in Intel worktree; not present on GitHub at audit |

The private working tree had unrelated uncommitted changes from other
InnerChispa frentes. They were not modified, reset, cleaned or copied into this
export.

## Verified chronology

| Date (UTC) | Evidence | What happened |
|---|---|---|
| 2026-12-14 ~23:00–23:12 EC | Internal session note | Initial FlashOps MVP existed as untracked files on the Windows workstation; Nexus login/Cursor connection was established later that night |
| 2026-12-15 01:37:53-05:00 | Commit `a9e826b5` | `feat(flashops): commit the hackathon demo and its measured evidence (#380)` brings `flashops/` into version control with the first pinned AMD receipts |
| 2026-12-15 01:34:47-05:00 | Commit `365a0304` | Adjacent InnerOS coordination fix: ChatGPT claim lane added; `awaiting_chatgpt_claim` was missing from `CLAIM_STATUSES` and MCP had no ChatGPT claim tools. Internal verification reported claimable ChatGPT tasks 0 → 10 |
| 2026-12-15 01:49:53-05:00 | Commit `00a4fbda` | Adjacent coordination fix: delivery reports can close without a commit they cannot produce |
| 2026-12-15 02:27:46-05:00 | Commit `b0b86553` | Adjacent coordination fix: advisory observations no longer become executable orders; exact model-name handling allows `nexus-auto` while keeping real denials |
| 2026-12-15 04:26–04:28 | Private AMD receipts `502fc8ec…`, `f3b0fe46…`, `df153853…`, `e70f0a30…` | Direct Nexus Auto lane resolved DeepSeek/GLM models; final remediation in that batch was CPU 88.4% → 0.2%, `verified: true` |
| 2026-12-15 06:33:47–06:33:52 | Pinned receipts `3fdf5801…`, `1cb02dbc…` | AMD local Qwen3-Coder-30B CPU incident: 2.44 s, 64.3 tok/s, confidence 0.75; human approval then CPU 87.9% → 0.4%, free disk 199.8 → 200.8 GB, `verified: true` |
| 2026-12-15 06:37:54 | GitHub PR #380 merged | FlashOps commit `a9e826b5` merged to main |
| 2026-12-16 01:38:13 | Commit `dbff2329` | Nexus + Cursor reconnect guide on a side branch; README script path update |
| 2026-12-17 02:22:59 | Stripe receipt email #1434-2081 | Nexus Pro charge of **$8.00** for the shared account |
| 2026-12-18 18:01:58 | Commit `61a6ebcd` in Intel worktree | `feat(flashops): add local-first ops router MVP for Nexus buildathon` — 17 files, +1042/−1: SQLite queue, budget guard, router, recovery, metrics, `/ops` API/UI, 6 tests |
| 2026-12-18 19:09:15 | Commit `c906fee0` in Intel worktree | Challenge 03 demo pack, evidence and isolated run script |
| 2026-12-18 19:09:36 | Commit `752741f1` in Intel worktree | Evidence `commit_sha` synchronized to HEAD for the private completion gate |
| 2026-12-19 18:24–19:20 | AMD KPI dossier and receipts | Bounded fault CPU 2.2% → 89.1%; local Qwen 2.27 s / 65.2 tok/s / 148 tokens; Nexus blocked with no key; approval `c6b4f269…`; remediation `1efc2377…`, `verified: true` |
| 2026-12-19 21:28:53 | Fireworks AI Support email reply | Written billing clarification: closed-model costs are list-price estimates; Fireworks-hosted Nexus Auto turns count against Pro allowance; limits pause rather than become overages; separate Platform key/balance rules; exact quotas undisclosed; pending/credits not confirmed |
| 2026-12-20 01:37 | Intel Ollama live task output | Real `ops_cli run-once` against local `qwen2.5-coder:7b`: 0.64 s, 6 output tokens, `FLASHOPS_LIVE_OK`, task `done`, zero Nexus calls |
| 2026-12-20 01:38 | Intel live incident validation | Live telemetry + local Ollama correlation 3.19 s / 144 tokens / 45.1 tok/s + approval receipt `19cef1fcea60d2d1`; no fault injected, no remediation called |
| 2026-12-20 01:40 | Intel Chat Ops live run | `/chat` local message: 0.31 s, 4 output tokens, `CHAT_LOCAL_OK`, provider spend $0, avoided estimate $0.00296; Nexus mode failed closed with `FLASHOPS_NEXUS_AUTHORIZED is not set`; queue done 1 / failed 1 |
| 2026-12-20 ~01:35–01:48 | Read-only Nexus web/docs inspection | Pro 9% used; 95% cache hit; account-wide Savings $1,034 estimated vs Claude Opus 5.5 baseline; Analytics closed-model $19 list estimate; Pro $8, $0 credits, Auto Reload off; Anthropic/OpenAI/Bedrock provider keys not connected; plans/open-models/auto/spend-limits/metrics docs reviewed |
| 2026-12-20 ~01:43–01:55 | AMD GPU scheduler diagnosis and restoration | Found automatic 23:00–07:00 UTC video window retrying a failing ComfyUI (`comfy_aimdo`) and interrupting vLLM; chat pinned via GPU switch, automatic video window disabled with backup of schedule; vLLM loaded in 614.2 s and `/v1/models` returned 200 |
| 2026-12-20 01:54–01:55 | AMD live local validation | `ops_cli` task 0.12 s / 5 tokens; `/chat` local 0.66 s / 6 tokens, provider spend $0, Nexus blocked; live telemetry + local Qwen3 correlation 3.27 s / 177 tokens / 54.2 tok/s + approval receipt `382b40f5c5fd0b93` |
| 2026-12-20 ~01:35–02:00 | This staging audit | Code hardening, Chat Ops front-end, regression tests (34 passing at that point), redacted evidence, independent repository preparation |
| 2026-12-20 ~02:05–02:15 | Commits `a7fe772`, `e6da79f` | Startup rubric/business-case reinforcement, Fireworks routing policy and 178-character submission description |
| 2026-12-20 ~02:20–02:40 | Repository publication | Sanitized `Rafa-Innerchispa/inneros-flashops` made public with Rafael's explicit approval; raw README HTTP 200; CI green |
| 2026-12-20 ~03:00 | Commit `b7459fe` | Animated Fireworks-lane hero and glass finish for `/chat`; CI green on Python 3.10 and 3.12 |
| 2026-12-20 ~03:00–03:20 | Front-end v0.3 implementation | Animated task-console rewrite with voice controls, local thread view, safe Markdown, OIDC/Google session gate, cross-origin POST blocking and `FIREWORKS_API_KEY_FILE` support; 44 offline tests |
| 2026-12-20 ~03:05–03:15 | AMD live browser smoke of v0.3 | Real local Qwen3 turn `UI_V030_OK`: 0.15 s, 7 output tokens, 47.6 tok/s, provider spend $0, estimated local avoided $0.00296; queue done 3 / failed 0; new-thread view and full-history restore verified |
| 2026-12-20 ~03:15 | Commit `621c2f5` | `feat(chat): add voice console, OIDC gate and Nexus key-file support` |

## Challenge 03 commits not on GitHub at audit time

The Intel worktree
`.../worktrees/Rafa-Innerchispa__innerops-agentic-platform/cursor__flashops-challenge03-demo`
contains commits `61a6ebcd`, `c906fee0`, and `752741f1` on top of `bcf5c5cc`.
At audit time:

- the branch was not present in `git ls-remote origin`;
- GitHub API returned `No commit found` for `61a6ebcd` and `c906fee0`;
- the worktree had one uncommitted modification: `flashops/static/index.html`
  (the same newer UI that was present uncommitted in the Windows working tree).

To preserve the evidence without touching the original repository, a read-only
`git bundle` and three `git format-patch` files were exported to the private
workspace at `work/provenance/` during this audit. They are not included in the
public repository.

## What was new during the buildathon vs pre-existing

### Pre-existing InnerOS infrastructure (not included)

- Private InnerOS Agentic Platform, MongoDB coordination stores, Temporal,
  NATS/Qdrant, Owner Vault, MCP server, service units, AMD vLLM deployment,
  backups, commerce, DNS and production hosts.
- Existing agent fleet (AG-01…AG-55), model router and paid API guard from
  which the standalone FlashOps budget env contract was mirrored.

### New hackathon contributions represented here

- `flashops/` incident pipeline: live telemetry, bounded fault injection,
  measured local/Nexus lanes, hypothesis parsing, approval receipt,
  remediation and before/after verification.
- Local-first ops router MVP (18 Dec): SQLite queue, leases, recovery, budget
  guard, router, metrics, CLI, `/ops` API/UI, unit tests.
- Measured evidence and documentation from the buildathon week.
- Staging-only hardening performed during this audit: atomic claims, input
  bounds, failed-task semantics, server-enforced approval, frozen approved
  snapshot, XSS escaping, security headers, bounded fault caps and safer
  PID/fill cleanup.

### Adjacent coordination fixes documented but not copied

PRs #379, #381 and #389 fixed real InnerOS coordination defects during the same
week. They are documented in the timeline because they explain the
“coordination between agents” story, but they depend on the private platform
and are **not** part of this standalone public export.

## Licensing and publication checks

- The private source repository root contains Apache License 2.0 and a NOTICE
  file attributing copyright 2026 InnerChispa LLC.
- The existing private `public-export/inneros-nebius-nvidia-physical-ai-2026`
  uses the same Apache-2.0 pattern.
- This staging repository keeps the Apache-2.0 license and a FlashOps-specific
  NOTICE.
- No secret, API key, token, password, private IP, internal hostname, private
  filesystem path or customer data is included. Raw receipts with an internal
  hostname and the original `.bat` scripts with a personal email/Windows path
  were intentionally excluded.
- Publication target `Rafa-Innerchispa/inneros-flashops` is **public** with
  Rafael's explicit approval. Rafael recorded the human-voice demo and
  submitted the project on 20 Dec 2026 at 20:47:23 UTC; Fireworks submission
  ID `420c7383-14d1-476d-810b-a71dac6e99e8` is submitted and locked.
