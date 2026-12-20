# v0.6 — Ralfi IA live: local voice, InnerOS identity and authorized memory

**Public entry:** https://flashops.pcdoctor.ai/

The public page now exposes **Ralfi IA** over local Qwen. It accepts text or a
real browser recording, transcribes locally with Whisper, can answer with local
Piper speech, and can optionally read authorized InnerOS memory after an
InnerAuth OAuth login. The recorded walkthrough remains at `/evidence`.

## What actually runs

```text
Text:   Browser -> Cloudflare -> isolated loopback live service on Intel
        -> local AMD vLLM / Qwen3-Coder-30B -> validation -> measured result

Voice:  MediaRecorder -> /api/live/transcribe -> private loopback bridge
        -> ffmpeg 16 kHz mono -> Whisper small (fallback: shared base)
        -> editable transcript -> explicit Consultar

Output: /api/live/speak -> private loopback bridge -> Piper voice WAV
        -> blob URL -> browser audio element

Memory: InnerAuth OAuth2 code + PKCE S256 -> token kept only in server RAM
        -> explicit Memoria InnerOS checkbox -> private /memory bridge
        -> canonical daily_memory read -> source titles returned, context not exposed
```

The public text task stages are real server events:
`accepted -> inference -> validated -> completed` (or `failed`). With memory
enabled, the stages are `accepted -> memory -> inference -> validated ->
completed`. The atom reacts to those states; it does not replay a scripted
animation.

## Verified on 20 December 2026

- **Public browser v0.6:** loaded through Cloudflare after the automatic
  browser verification, showed the InnerAuth login link, Whisper-local notice
  and disabled memory checkbox in anonymous mode.
- **Public Qwen request:** the browser asked "¿Qué es Ralfi IA?" and displayed
  a new local response in about **1.5 s** including polling.
- **Loopback live endpoint:** Qwen returned **44 output tokens** in **749 ms**
  (**58.7 tok/s**), **0 cloud calls**, **$0 provider spend**.
- **Whisper small local:** a synthetic 3.1 s Spanish clip sent through the
  bridge returned HTTP 200 in **4.89 s** with engine
  `Whisper local · faster-whisper small`. Warm small calls took about
  4.6–4.8 s; the older shared `base` took about 3.1 s. On the synthetic clip
  `small` recognized "Ralfi" while `base` produced "Ralphie"; both rendered
  "ayudarme" imperfectly as "aldarme". This is local CPU inference, not a
  claim of perfect dictation.
- **Piper local output:** `/api/live/speak` returned HTTP 200,
  `audio/wav`, 126,508 bytes for a short sentence. In the public browser the
  returned blob played for about 11.55 s with no CSP error.
- **Controlled InnerAuth + memory E2E:** OAuth callback returned 302 with a new
  session cookie, identity `rafagye` was authenticated with memory permission,
  no access token appeared in browser JSON, and a memory-enabled task completed
  with stages `accepted -> memory -> inference -> validated -> completed`,
  backend `InnerOS canonical daily_memory`, and four source titles. The model
  answer did not expose private context fields. Logout removed identity; the
  test access/refresh tokens were revoked.
- **Security regression:** offline suite **87 tests OK**; `node --check
  static/live.js`, `compileall` and `git diff --check` OK.

These are measurements from this deployment, not an SLA. Provider spend
excludes hardware, power and operations.

## Strictly bounded public scope

- No shell, filesystem tool, MCP tool, agent execution or remediation.
- No arbitrary model/URL/provider selection. The inference URL is fixed by the
  server and must be loopback or RFC1918 HTTP with the exact completion path.
- No Nexus/OpenAI/AWS key, provider client or paid fallback in this process.
- Anonymous visitors have no memory. The memory checkbox is enabled only after
  a verified InnerAuth login, and the backend independently checks client ID,
  scopes, approved voice profile and owner-only private-memory scope.
- Access tokens stay in server process memory. The browser receives only
  identity status (`name`, `username`, `provider`, `memory_allowed`).
- Questions remain independent turns; memory sources are displayed, not the
  full private context.
- `/api/chat/state`, `/api/inject`, `/api/voice/health`, `.env` and private
  filesystem paths are not exposed by `live_app`.

### Resource and privacy boundaries

| Control | Enforced value |
|---|---|
| Text input | 1,000 characters; 4 KB JSON body |
| Output | 240 generated tokens |
| Concurrent local text requests | 1 |
| Text quota | 3/IP/minute; 20/hour and 100/day global, UTC |
| Voice quota | separate 3/IP/minute; 20/hour and 100/day global, UTC |
| Audio upload | 2 MB max; WebM/MP4/Ogg/WAV; decoded to at most 45 s |
| Model/voice bridge | loopback only; private bridge services under systemd limits |
| Prompts/results/audio | RAM/temp files only; task results expire after 10 minutes |
| Disk persistence | aggregate hourly/daily call counters only |
| Browser security | self-only CSP plus `media-src 'self' blob:`; output via `textContent`; cross-site POST denied |
| Session cookies | `__Host-` prefix, `HttpOnly`, `Secure`, `SameSite=Strict` |

These controls reduce exposure and load. They do not make an anonymous public
endpoint invulnerable or guarantee availability against abuse.

## Identity and memory configuration

The deployment uses a public OAuth client with `token_endpoint_auth_method=none`
and S256 PKCE. Its exact callback is
`https://flashops.pcdoctor.ai/api/auth/callback`. InnerAuth must allow that host
in its redirect allowlist. The live service uses the public authorization URL
`https://auth.pcdoctor.ai/authorize` and the internal token/userinfo endpoint
`http://127.0.0.1:8103` for server-to-server exchange.

The private memory bridge receives only a validated bearer token, calls the
canonical `daily_memory.search_memory` read path, and enforces:

- expected surface `client_id`;
- `ralfia:read` and `ralfia:memory:read`;
- approved `ralfia_voice_users` profile;
- `PRIVATE_PERSONAL` only for the verified owner with
  `ralfia:private_memory`.

Secrets and the generated session secret live only in a mode-0600 deployment
environment file and are not present in Git, Notion or browser responses.

## Pending and honest limits

- The physical microphone permission prompt and a human speaking into the
  remote browser were not exercised in this automated session. The browser
  MediaRecorder code path and the server Whisper path were tested separately;
  the synthetic WAV path through the bridge was real local inference.
- Whisper `small` runs on Intel CPU and has modest transcription errors on the
  synthetic sample; no audio is sent to a cloud speech service.
- The live endpoint depends on Intel and AMD. The Vultr read-only deployment
  remains intact for rollback, but **automatic Vultr/Nexus conversational
  failover is not implemented**. Vultr is a cloud server; Bolt is an editor.
- The Fireworks buildathon form remains a draft. It has not been marked ready
  or submitted; Rafael must review and record the human video.

## Tests and reproducibility

```bash
PYTHONPATH=src:. python -m unittest discover -s tests -p "test_*.py" -q
node --check static/live.js
python -m compileall -q service tests
```

`tests/test_live_app.py` covers task lifecycle, session isolation, concurrency,
quotas, input bounds, expiry, no prompt/result persistence, refusal of cloud
URLs, OAuth session rotation, logout, CSP/media playback permission, explicit
memory gating, server-side token use and source-only memory results.
`tests/test_ralfi_bridge.py` covers Whisper small preference/fallback, bad audio
rejection, surface-client and scope checks, non-owner private-memory exclusion
and owner private-memory access.

The project submission remains unsent. The public URL and v0.6 evidence are
ready for owner review, not a reason to claim cloud failover or full product
migration are complete.