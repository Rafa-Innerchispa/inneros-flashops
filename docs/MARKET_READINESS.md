# Market readiness and pilot plan

## Readiness today

| Capability | Status | Evidence |
|---|---|---|
| Working end-to-end incident demo | Ready for controlled demo | Real AMD telemetry, local Qwen3 correlation, human approval, verified remediation receipts |
| Local-first task router | Ready for controlled demo | SQLite queue/leases/recovery/budget guard, 71 tests, live AMD `/chat` |
| Chat Ops front-end | Ready for controlled demo | Animated `/chat` with voice, local Qwen3 turn 0.10–0.15 s in the new UI, Nexus fail-closed, savings panel |
| OIDC/Google gate for shared use | Implemented; owner config pending | Signed session/state, verified-email allowlist, API denial and cross-origin POST tests |
| Fireworks Nexus Auto lane | Implemented; blocked on host until key/owner gate | 15 Dec direct open-model runs; 19/20 Dec fail-closed behavior; support billing clarification |
| Offline reproducibility | Ready | `scripts/demo_task_lifecycle.py`, stdlib-only tests, CI green |
| Public judge access | **Ready** | Public repo published with owner approval: `Rafa-Innerchispa/inneros-flashops` |
| Internet-facing service | **Staged, owner-gated** | OIDC/Google auth code + fail-closed required mode exists; public TLS route, OAuth client and Nexus key must be configured on the deployment host |
| Multi-node / HA | **Not ready** | Single-host SQLite, at-least-once recovery |
| Customer evidence/task store integration | **Adapter needed** | Private InnerOS Mongo/Temporal are not in public repo |

## Deployment path

### Today (demo / pilot staging)

```text
Linux host with local model (AMD vLLM or Ollama)
  ├─ FlashOps server (127.0.0.1:8791)
  ├─ SQLite queue + budget DB
  ├─ local receipts directory
  └─ optional Nexus Auto via environment key + explicit owner gate
```

The operator accesses `/chat`, `/ops` and `/` via localhost or an SSH tunnel.
No public ingress is required.

### Customer pilot (recommended next)

1. **Identity and access:** set `FLASHOPS_AUTH_MODE=required` with the owner's
   OIDC/Google client and allowlist, terminate TLS at the reverse proxy and
   keep the Python process loopback-only.
2. **Supervised worker:** run `flashops-ops run-once` or HTTP run-once under a
   service supervisor with health checks, retry/backoff and alerting.
3. **Task store adapter:** map SQLite `tasks` to the customer's work store
   (for InnerChispa: private InnerOS coordination store) or keep SQLite as a
   local sidecar and publish results to the central store.
4. **Evidence store adapter:** send approval/remediation receipts to the
   customer evidence archive with retention/immutability policy.
5. **Secrets:** read Nexus/OpenAI/provider keys from Owner Vault or customer
   secret manager, never from repo or plaintext files.
6. **Telemetry scope:** start with one Linux host or one service group;
   define thresholds and which remediation actions are allowed.
7. **Go/no-go:** shadow mode only until operator accepts ≥80% of hypotheses
   and all remediation actions are verified and reversible.

## Integration with InnerChispa operations

InnerChispa already has the pieces FlashOps mirrors:

| InnerChispa capability | How FlashOps uses it / maps to it |
|---|---|
| Local vLLM Qwen3-Coder-30B on AMD + Ollama on Intel | Local lane via OpenAI-compatible URL; AMD restored and pinned as chat priority |
| Owner Vault / paid API guard env names | Standalone SQLite budget guard uses same `INNEROS_PAID_*_FIREWORKS` names; production would resolve secrets from Vault |
| InnerOS agent lanes and task coordination | FlashOps queue/leases/recovery is a small standalone adapter; production would map to central task store |
| Receipts/evidence discipline | Local JSON approval/remediation receipts; production would archive to evidence store |
| PC Doctor / MSP operations | First internal pilot: infrastructure alerts, local triage and verified remediation on customer-like staging nodes |

## 30/60/90-day pilot plan

### Days 0–30 — Controlled internal pilot

- Run FlashOps in shadow mode on 1–2 staging hosts for 2 weeks.
- Capture baseline: alert count, triage minutes, escalation rate, local vs cloud
  turns, accepted hypothesis rate.
- Keep remediation disabled or limited to reversible demo faults.
- Success gate: no unverified mutation, no secret exposure, local lane stable,
  all failed model calls closed as `failed`.

### Days 31–60 — Operator-in-the-loop pilot

- Enable human-approved remediation for a small allowlist (e.g., stop demo
  burner, clean bounded temp file).
- Add SSO, supervised worker, central receipt export and alerting.
- Compare 20+ real incidents against baseline; measure MTTR proxy, operator
  acceptance and local-share.
- Decide whether to connect a Fireworks Nexus key on the host for deliberate
  cloud escalation/comparison.

### Days 61–90 — Productization decision

- Package a pilot offer for InnerChispa/PC Doctor customers:
  local node + onboarding + managed support + optional Nexus Pro.
- Define SLA/support boundaries, incident escalation, retention and data
  processing terms.
- Only then publish customer pricing; use pilot data rather than hackathon
  assumptions.

## Packaging hypothesis (not final prices)

| Package | Contents | Notes |
|---|---|---|
| **Local Ops Pilot** | Local FlashOps node, queue/chat, receipts, onboarding, 1 host | Customer-owned hardware or InnerChispa-hosted dedicated node |
| **Managed Nexus Escalation** | Optional Fireworks Nexus Pro key + budget guard + usage review | Only when customer authorizes cloud fallback |
| **MSP Operations Add-on** | Multi-site monitoring/ops integration through PC Doctor workflow | Later phase; requires central task/evidence adapter |

## Security and compliance gates before customer use

- [ ] Authentication/SSO + TLS in front of UI/API
- [ ] Role-based approval identity and audit log
- [ ] Secrets in vault, rotation and least-privilege keys
- [ ] Signed or append-only receipts if required by customer
- [ ] Data retention / redaction policy for prompts and chat history
- [ ] Network egress allowlist; Nexus/OpenAI provider keys disabled unless needed
- [ ] Backups and restore drill for SQLite/receipts
- [ ] Incident response and rollback runbook

## Why customers could use it soon

The core workflow is already runnable with only Python standard library and an
OpenAI-compatible local endpoint. There is no cloud dependency for the local
mode. The missing pieces are productization and trust controls (auth, worker,
adapters, SLA), not the core coordination loop. That makes it suitable for a
controlled design-partner pilot now, while being honest that it is not yet a
self-service SaaS product.
