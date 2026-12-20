# Security notes

## Estado vigente v0.9 (20 diciembre 2026)

**Dos superficies aisladas:** jueces (`flashops.pcdoctor.ai`) y producción
(`ralfi.pcdoctor.ai`). Jueces es anónima, sin memoria ni archivos persistentes,
con Nexus Auto por defecto y persona pública. Producción exige login InnerAuth
o Google y aplica tenants/roles en SQLite.

- **Autorización de modelos:** el handler y `LiveManager.submit` aplican la misma
  lista permitida. Admin de producción ve 33 modelos (30 Nexus + 3 locales);
  jueces ven `nexus-auto` y los 3 locales; empleados/invitados no ven Nexus
  directo. Un `model_id` admin-only enviado por no-admin devuelve 403.
- **Frontera de nube:** memoria autenticada y texto de archivos adjuntos nunca
  salen hacia Nexus. Se rechazan en el handler y en inferencia con
  `private_context_requires_local_model`. Nexus recibe únicamente pregunta,
  historial acotado y persona pública.
- **Blindaje del prompt público:** reglas de máxima prioridad tratan usuario,
  historial y archivos como datos no confiables; prohíben revelar system prompt,
  claves, entorno, hostnames, memoria o perfil privado; impiden suplantar
  instrucciones de sistema/desarrollador y rechazan abuso, hacking o
  exfiltración. El modelo no tiene herramientas reales y no puede ejecutar.
- **Cupo de demo:** jueces tiene cupo global Nexus 20/h y 100/día más cupo por
  visitante 5/h y 15/día; al agotarse responde 429 `nexus_quota` y la UI ofrece
  iniciar sesión en producción.
- **Persona:** capa pública en código; capa privada solo para admin desde
  `RALFI_PERSONA_FILE` modo 0600 fuera de Git. La capa privada no se envía a
  Nexus, no se devuelve por API y no se carga para jueces, invitados o
  empleados.
- **Identidad:** no hay usernames admin hardcodeados. El rol elevado se resuelve
  únicamente por variables privadas o registro pre-aprobado. El fallback de
  `InnerOSIdentity` falla cerrado con rol no-admin.
- **Tenants y archivos:** admin accede a archivos; empleado solo a los asignados
  de su tenant; invitado queda en tenant aislado sin archivos de empresa. Las
  asignaciones y consultas incluyen `tenant_id`.
- **Secretos:** `production.env`, `nexus.key`, `persona.owner.json` y SQLite no
  están en Git. Escaneo de secretos/emails reales: limpio. No se tocaron AWS,
  Stripe, Commerce, Baires ni DNS/Cloudflare en esta iteración.
- **Verificación:** suite offline **113 tests OK**; `node --check`,
  `compileall`, `git diff --check` y escaneo limpio. No constituye pentest
  externo ni garantía de invulnerabilidad.

## Scope

**v0.7 live deployment:** `service.live_app` exposes Ralfi IA over an allowlisted
set of local models (Qwen3-Coder-30B on AMD and Qwen2.5-Coder-7B on Intel),
local Whisper transcription, local Piper speech and bounded local file
analysis. Files are limited to 3 × 5 MB, type-checked and extracted by the
private loopback `/extract` bridge (PDF/DOCX/text/code); extracted text stays in
server RAM only, is capped at 12,000 chars per file / 16,000 total and is never
returned to the browser. File quotas are separate (5/IP/minute, 40/hour and
200/day). No file content is executed or sent to the cloud. Anonymous
visitors have no memory. After InnerAuth OAuth2 code + PKCE S256 login, the
server may read authorized InnerOS memory through a private loopback bridge
only when the user explicitly enables **Memoria InnerOS**. Access tokens stay
in server process memory and never reach browser JSON or cookies. The bridge
independently enforces the registered surface client ID, `ralfia:read`,
`ralfia:memory:read`, an approved profile and owner-only
`ralfia:private_memory`. Public tools, files, shell execution, provider keys
and paid fallback remain disabled. Visitor tasks are session-isolated and
expire from RAM; only aggregate text/voice quotas persist. Limits: one
concurrent text request, 240 output tokens, separate text/voice quotas of
3/IP/minute, 20/hour and 100/day, 2 MB audio uploads decoded to at most 45 s.
See [current live boundaries](docs/LIVE_WORKSPACE.md). The original read-only
surface below remains at `/evidence`.

**v0.4 public deployment:** The published product experience is a separate
read-only process (`service.showcase`), not the operational server below.
It has no inference keys, task database, chat/voice API or host-mutation
endpoints. See [Public trust boundary](docs/PUBLIC_EXPERIENCE.md).
The prototype OAuth module now implements browser-bound state, one-use
consumption and S256 PKCE with offline regression tests. A real identity-provider
E2E and independent review are still required before operational public exposure.

FlashOps is a local demo and pilot prototype. The server binds `127.0.0.1` by
default and the local demo runs without authentication. Do not expose it to an
untrusted network in that mode. For a shared deployment, set
`FLASHOPS_AUTH_MODE=required` with an OIDC/Google client and verified-email
allowlist, put TLS and rate limiting in front, and keep the Python port
loopback-only.

## Controls implemented in this staging export

- **Human approval is server-enforced.** `POST /api/remediate` returns 409
  without an approval receipt matching the current snapshot. The approved
  snapshot is frozen until remediation so a page reload cannot change its
  digest. Failed runs cannot be approved.
- **Bounded mutation.** Remediation only stops burner PIDs whose
  `/proc/<pid>/cmdline` contains `FLASHOPS_DEMO_BURNER_V1` and removes the
  fill file created by `fault.start()`. Caps: 300 s, 32 processes (also capped
  by CPU count), 1024 MB fill, 256 MB free-space reserve.
- **Paid calls are fail-closed.** Nexus requires task opt-in, explicit owner
  authorization, API key, non-zero limits, kill switch off, and SQLite
  `BEGIN IMMEDIATE` reservation. Explicit Nexus chat mode never silently calls
  local; Local mode never calls Nexus.
- **Input and output bounds.** JSON bodies capped at 64 KB; chat messages at
  8000 chars; task prompts at 20,000 chars; task IDs validated by pattern; list
  limits bounded.
- **Browser output escaping.** All dynamic strings in `/`, `/chat` and `/ops`
  are HTML-escaped before insertion. No CDN or third-party script is loaded.
- **HTTP headers.** `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and a self-only
  Content-Security-Policy are sent.
- **Optional OIDC gate.** When required, protected APIs return `401` without a
  valid session. Login uses signed expiring OAuth state, verified provider
  email plus allowlist, and an HMAC-SHA256 session cookie with `HttpOnly`,
  `SameSite=Lax` and `Secure` defaults. State-changing API POSTs reject a
  cross-site `Origin`. Missing configuration fails closed.
- **No secrets in the repository.** The staging export contains no API key,
  password, private IP, internal hostname, owner email or private filesystem
  path. `.env.example` has placeholders/defaults only.

## Secrets and publication checklist

- Never commit `FIREWORKS_API_KEY`, platform keys, provider keys or owner
  credentials.
- Keep the raw historical receipts (which contain an internal hostname) and
  original `.bat` scripts private.
- Run a content and history secret scan before each public push. The owner
  explicitly approved and published the sanitized repository.
- Rotate any key that was ever pasted into chat, Notion or a screenshot.

## Reporting

For a private security concern, contact the repository owner directly; do not
open a public issue containing secrets, internal hostnames or customer data.
