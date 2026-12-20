# Known limitations

This is a hackathon prototype prepared for controlled demos and a future
customer pilot. It is not a production service.

## Deployment and security

- The local demo runs without authentication by default, has no built-in TLS
  and no rate limiting. It binds `127.0.0.1` by default. A shared deployment
  must set `FLASHOPS_AUTH_MODE=required`, configure OIDC/Google login and an
  allowlist, and put HTTPS in front. Until then it must not be exposed
  publicly.
- Fault injection is intended for an isolated Linux demo host. It creates real
  CPU load and a real disk file; caps and a free-space reserve reduce risk but
  do not make it suitable for a production or shared customer host.
- Chat history is local SQLite; there is no user/tenant isolation or retention
  policy yet.
- Receipts are local JSON files. `receipt_id` is a hash prefix identifier, not a
  cryptographic signature; files are not tamper-evident.

## Telemetry and incident reasoning

- Telemetry targets Linux `/proc`, `journalctl`, Docker and a root-filesystem
  `disk_usage`. It does not monitor every mount, network, GPU health or all
  service logs.
- The auth-failure fallback (`grep -c` on `/var/log/auth.log`) counts matches
  in the whole file if `journalctl` is unavailable; treat that fallback as
  best-effort, not a 15-minute window.
- Correlation JSON parsing is best-effort (fenced block or first `{`…last `}`);
  malformed output is surfaced to the human, not repaired by another model.
- The model's confidence is self-reported and not calibrated.
- The incident pipeline was validated live on AMD on 15, 19 and 20 Dec. On
  20 Dec the first staging attempt found vLLM being interrupted by a local GPU
  scheduler that repeatedly tried a failing video mode. The automatic video
  window was disabled, chat/Qwen was pinned, vLLM finished loading in 614.2 s,
  and AMD live task/chat/incident checks then succeeded (section 4.4 of
  `MEASURED_EVIDENCE.md`). Video generation remains a separate on-demand mode;
  its `comfy_aimdo` import failure is not fixed by this repository.

## Task queue and router

- SQLite queue is single-host. Multiple processes are protected by SQLite
  transactions, but there is no distributed coordinator.
- Recovery is at-least-once: a task whose worker dies after causing a side
  effect may run again after its lease expires. There are no idempotency keys
  or exactly-once guarantees.
- `run-once` is manual; there is no supervised background worker daemon,
  retry/backoff policy, priority queue or dead-letter workflow yet.
- Each `/chat` message is an independent task prompt. The chat transcript is
  not automatically fed back as multi-turn model context.
- The local lane is one OpenAI-compatible endpoint configured by environment.
  It does not yet automatically choose the “best” among AMD vLLM, Intel Ollama
  and other local servers; the operator configures which endpoint/model is
  live. The default is AMD vLLM Qwen3-Coder-30B.

## Nexus and cost accounting

- The 19 Dec AMD run could not call Nexus because `FIREWORKS_API_KEY` was not
  set on that host. Earlier 15 Dec direct Nexus Auto calls did work and are
  recorded in private receipts.
- Nexus Auto routing is controlled by Fireworks; resolved model names are
  recorded from responses. The code does not enumerate or guarantee every
  “free” or included Nexus model. Only Nexus Auto is implemented as the cloud
  lane; model-specific allowlists/quotas are not built.
- Exact Nexus Pro quotas and rolling-window duration were not disclosed by
  support. The SQLite budget guard is an application-level cap on FlashOps
  calls, not a provider-enforced dollar cap. Closed-model provider keys can
  still incur third-party charges outside this guard.
- Budget reservation defaults to `$0.05` and is reconciled from
  `usage.cost` when reported. Spend reporting can lag; if the provider call
  fails after reservation, the reservation remains conservative.
- FlashOps receipts record output tokens, latency, tok/s and optional cost; they
  do **not** record prompt tokens, cached tokens or cache hit rate. Cache
  savings cannot be quantified from this repo.
- The chat “local avoided estimate” defaults to `$0.00296` per local turn from
  an internal benchmark note. It is illustrative/configurable, not a bill and
  not cash saved; set it to `0` to disable. Electricity, GPU amortization and
  operations are excluded from the local $0 provider-spend claim.
- Account-wide Nexus dashboards include other projects. Do not attribute their
  tokens, closed-model list estimates or savings to FlashOps.

## Evidence and publication

- Raw historical receipts contain an internal hostname and are kept private;
  this repo includes redacted evidence and SHA-256 references.
- The 3-run internal benchmark note (Nexus Auto mean 1.53 s / 600 tokens /
  $0.00296; local mean 6.53 s / 440 tokens) was not reproduced from raw files
  during this audit and is labeled as an internal note.
- The two Nexus screenshots, Account ID, social profiles and final human demo
  video are owner actions and were not fabricated or auto-submitted.
- The public GitHub repository was explicitly approved and published by the
  owner. Rafael recorded the human-voice demo and submitted the project on
  20 Dec 2026 at 20:47:23 UTC; Fireworks submission ID
  `420c7383-14d1-476d-810b-a71dac6e99e8` is submitted and locked.
- Voice input relies on the browser Speech Recognition API and needs HTTPS or
  localhost plus microphone permission; voice output relies on
  `speechSynthesis`. A browser without those APIs falls back to text.
- A Vultr/cloud deployment cannot use the local AMD GPU lane unless a private
  network route is configured. Its purpose is gated Nexus fallback; it still
  requires owner-provided OIDC registration, allowlist, TLS hostname and a
  Nexus key mounted on that host. Those production credentials were not
  fabricated or copied into the repository.
