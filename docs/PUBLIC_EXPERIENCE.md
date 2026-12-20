# Public product experience and private operator workspace — v0.4 archive

**Superseded entry behavior:** v0.5 now serves real local-model questions at
the public root. The read-only experience described below is preserved at
`/evidence`; the old cloud deployment remains a rollback artifact. See
[LIVE_WORKSPACE.md](LIVE_WORKSPACE.md) for current scope and availability.

## Two surfaces, two trust boundaries

**Public experience:** https://flashops.pcdoctor.ai/

The public page introduces the product in English or Spanish, with an animated
mint/violet sculptural interface and two interactive recorded workflows. It
is not an arbitrary-prompt chat or a live agent execution service.

1. **Incident, 15 December:** observe → understand → review → verify. Numbers
   come from the historical AMD receipts in `MEASURED_EVIDENCE.md`; replay
   navigation cannot grant an approval or trigger remediation.
2. **Budget guard, 20 December:** request → check → protect → continue.
   This shows the actual blocked Nexus request and separate successful local
   turn in `evidence/live_amd_chat_20261220.json`. It does not imply a successful
   cloud call happened in that run.

The public surface runs independently on the existing cloud host through a
dedicated Cloudflare Tunnel. Local AMD/Intel inference servers are not in its
request path. This improves public-demo availability, but it is **not** a
tested failover system for private conversations.

**Private operator workspace:** `/chat` on the isolated demo server. Its v0.4
product view hides model names, queue counts, budget controls and raw turn
metrics behind **Detalles**. Existing `/`, `/ops`, the transcript, SQLite
queue, budget and receipts are preserved. A live local Qwen smoke returned
`STUDIO_V04_OK`: 0.15 s, 7 output tokens, 47.5 tok/s, zero cloud calls.

## Public security boundary

The public process is `python -m service.showcase`, **not** `service.server`.
It imports no router, telemetry, authentication, task database or inference
lane. Its fixed route map serves only `/`, `/showcase.css`, `/showcase.js`
and `/health`.

- Private chat/voice/ops APIs, `.env`, receipts and arbitrary filesystem paths:
  `404`.
- POST, PUT, PATCH, DELETE and OPTIONS: `405`.
- Strict CSP: self-hosted scripts/styles, no inline scripts, no API connections,
  no frames, forms or embedded objects.
- Microphone, camera and geolocation permissions are disabled on the public
  replay. Voice belongs to the private console.
- Bounded server threads and socket timeouts; dedicated non-root system user,
  memory/task limits, read-only system and no access to the private runtime
  or secret directories.
- Tunnel credentials belong to a separate tunnel service account. No Nexus
  key is configured in the public process. No new paid inference was needed.

These are implemented controls, **not** a claim of invulnerability, a DDoS
guarantee, or a full external penetration test. Cloudflare may show its
automatic visitor check; the normal browser passed it without a manual bypass.
Command-line clients can still receive an edge challenge.

## Voice and identity: honest status

The private UI feature-detects secure-context browser dictation, keeps reading
aloud off by default, and leaves dictated text for review before sending.
Browser speech services are not claimed to be entirely local. No microphone
audio was captured during automated validation.

The older Ralphi voice implementation was found and its existing private
service is alive. Its public hostname currently routes to a different
VoiceOps app. It has **not** been replaced, migrated, or securely merged into
this FlashOps UI. Its legacy OAuth redirect, user sessions, voice pipelines,
history and paid-provider fallback need an independent integration review.

The optional auth module includes a browser-bound expiring HttpOnly flow
cookie, S256 PKCE and bounded one-use state consumption before code exchange.
It also rechecks the email allowlist for existing sessions, rejects spoofed
forwarded origins and strips callback queries from logs. These flows are
unit-tested, not production-certified. End-to-end Google/InnerAuth login
and external identity review are still pending. Do not expose the operational server merely
because the offline auth tests pass. The private cloud runtime remains
loopback-only and fail-closed.

## Local reproduction

```bash
python -m service.showcase
# Open http://127.0.0.1:8792/
```

Run all tests without GPU or paid provider calls:

```bash
PYTHONPATH=src:. python -m unittest discover -s tests -p "test_*.py" -v
```

The v0.4 suite has **57 tests**, including five public-boundary tests. Browser
checks covered the public incident and budget paths, language switching,
the private details drawer and real local inference. The private workspace
also passed a 390px no-horizontal-overflow check.

## Submission

No project was submitted as part of the v0.4 release. The human demo video and
owner's final review are still required. The new public URL, screenshots and
this distinction between replay and live execution must be reviewed before
being copied into the event form.
