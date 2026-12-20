# FlashOps front-end, voice and OAuth

The `/chat` console is the user-facing front door for FlashOps. It is a
single-file, dependency-free web app served by the same stdlib Python process
as the queue and router.

## What the console includes

- **ChatGPT-like task workspace**: sidebar, conversation-style transcript,
  optimistic user bubble, real queue/model/latency/token/cost metadata, safe
  Markdown code blocks and quick prompts.
- **Three explicit lanes**: Local-first (never calls Nexus), Auto (local first,
  then gated Nexus fallback) and Nexus explicit. The selected lane is persisted
  in browser storage and sent to `/api/chat/message`.
- **Live economics**: local provider spend is shown as `$0` on owned hardware;
  local avoided value is labeled as a configurable estimate, never as cash.
- **Animated orchestration identity**: gradient core, orbit nodes for local,
  Nexus and human approval, plus accessible reduced-motion behavior.
- **Local thread view**: “Nuevo hilo” hides older transcript rows in this
  browser; it does not delete SQLite history. “Ver historial completo”
  restores the full view.
- **Voice input**: microphone button uses the browser Speech Recognition API
  (`SpeechRecognition` / `webkitSpeechRecognition`, Chrome or Edge) in Spanish.
  The final transcript is left in the composer for review before sending. Microphone access requires HTTPS or a
  trusted localhost origin and browser permission.
- **Voice output**: each assistant reply has a speaker button and an optional
  “Leer respuestas” switch that uses browser `speechSynthesis` (local or remote voices depend on the browser). FlashOps does not persist browser audio. Browser speech services may process
  audio remotely.

Voice support is feature-detected. If a browser does not expose the API, the
mic is marked unavailable and text chat still works.

## Authentication (optional, fail-closed when required)

`service/auth.py` implements an OIDC authorization-code login with signed,
stateless cookies. It is compatible with Google OAuth/OpenID Connect and can
be pointed at an InnerOS/InnerAuth OIDC endpoint through environment settings.
The code uses only the Python standard library.

Security properties:

- OAuth state is HMAC-signed and bound to an expiring HttpOnly browser flow
  cookie. S256 PKCE protects the code exchange. A bounded one-use state ledger
  rejects callback replay before contacting the provider. Real provider E2E
  and independent review remain required before production exposure.
- The provider email must be present and `email_verified`; access additionally
  requires an explicit server-side email allowlist.
- Session cookie is `HttpOnly`, `SameSite=Lax`, `Secure` by default, and signed
  with HMAC-SHA256 using a server secret of at least 32 characters.
- When `FLASHOPS_AUTH_MODE=required`, `/api/*` is denied without a valid session
  (except `/api/auth/status`, `/api/auth/login`, `/api/auth/callback` and
  `/api/auth/logout`). Missing configuration fails closed.
- State-changing `/api/*` POSTs reject a cross-site `Origin` header. SameSite
  cookies plus this check provide CSRF defense in depth.
- Provider client secrets and API keys are read only on the server; they never
  appear in HTML, JavaScript, API responses, logs or the repository.

### Environment contract

| Variable | Purpose |
|---|---|
| `FLASHOPS_AUTH_MODE` | `off` for an isolated local demo; `required` for any shared/public deployment |
| `FLASHOPS_SESSION_SECRET` | Random secret ≥32 chars for signing sessions and OAuth state |
| `FLASHOPS_OIDC_CLIENT_ID` | OIDC client ID (Google or InnerAuth) |
| `FLASHOPS_OIDC_CLIENT_SECRET` | OIDC client secret (server-side only) |
| `FLASHOPS_OIDC_REDIRECT_URI` | Exact registered callback, e.g. `https://<host>/api/auth/callback` |
| `FLASHOPS_ALLOWED_EMAILS` | Comma-separated verified emails allowed to enter |
| `FLASHOPS_OIDC_AUTH_URL` | Optional; defaults to Google authorization endpoint |
| `FLASHOPS_OIDC_TOKEN_URL` | Optional; defaults to Google token endpoint |
| `FLASHOPS_OIDC_USERINFO_URL` | Optional; defaults to Google userinfo endpoint |
| `FLASHOPS_OIDC_SCOPES` | Optional; default `openid email profile` |
| `FLASHOPS_COOKIE_SECURE` | Default `1`; keep enabled behind HTTPS |
| `FLASHOPS_PUBLIC_ORIGIN` | Optional canonical HTTPS origin for Origin checks |
| `FLASHOPS_SESSION_TTL_SECONDS` | Session lifetime, default 7 days |

The redirect URI must match the identity provider configuration exactly. For
Google, add the deployed callback URL to the OAuth web client before enabling
`required`. For InnerAuth/InnerOS OAuth, register FlashOps as a client and set
the three OIDC endpoint variables to the issuer's discovery endpoints.

### Nexus fallback secrets

`service/lanes.py` accepts either `FIREWORKS_API_KEY` or
`FIREWORKS_API_KEY_FILE` (a root/service-readable file). The file form avoids
placing the key in command lines or environment dumps. Nexus still requires
`FLASHOPS_NEXUS_AUTHORIZED=1`, a non-zero budget and the kill switch off.

## Vultr deployment shape

A Vultr web fallback must run as an isolated service, not inside the existing
Commerce/Access One ingress:

1. Copy this repository to a dedicated directory (for example
   `/opt/inneros-flashops`).
2. Run `python3 -m service.server` bound to `127.0.0.1:8791` under a dedicated
   system user and systemd unit.
3. Put TLS and a hostname in front of it (existing ingress or a dedicated
   reverse proxy). Never publish port 8791 directly.
4. Set `FLASHOPS_AUTH_MODE=required`, OIDC settings, allowlist and session
   secret in a root-readable environment file.
5. If the host has no GPU, use Auto or Nexus explicit. The local lane will fail
   closed and Auto will attempt Nexus only when authorized and keyed. Never
   point it at an unapproved paid endpoint.
6. Verify `/health`, `/api/auth/status`, an unauthenticated `401` on
   `/api/chat/state`, Google login, a local/Nexus task, logout, and that no
   secrets appear in responses.

The public deployment is owner-gated: OAuth client registration, an allowlist,
the public hostname/TLS route and a Nexus key mounted on the host must be
provided by the owner. Until then the service must remain loopback-only or
disabled. Local LAN testing does not require those production secrets.

## Verification

```bash
PYTHONPATH=src:. python -m unittest discover -s tests -p "test_*.py" -v
```

The auth suite covers signed-session round trips, tamper/expiry rejection,
OAuth authorize URL construction, required-mode API denial, authenticated
access and cross-origin POST blocking. The chat page is checked by serving
`/chat`, executing the inline script with `node --check`, and a live browser
smoke test against the local model lane.
