# Ralfi IA front-end, voz local, OAuth, Google, tenants y Nexus

## Estado vigente v0.9 (20 diciembre 2026)

- **Dos superficies:** `flashops.pcdoctor.ai` (jueces, anónima, Nexus Auto por
  defecto) y `ralfi.pcdoctor.ai` (producción con login obligatorio).
- **Proveedores de identidad:** InnerAuth OAuth2/PKCE y Google OAuth. La sesión
  reporta `providers.inneros=true` y `providers.google=true`.
- **Roles:** `admin` (tenant `innerchispa`, acceso total a archivos y catálogo),
  `employee` (tenant y archivos asignados) y `guest` (tenant aislado, sin
  memoria ni archivos de empresa). El admin se define solo con
  `RALFI_ADMIN_EMAILS` / `RALFI_ADMIN_USERNAMES`; no hay bypass hardcodeado.
- **Modelos:** jueces ven 4 opciones con `nexus-auto` por defecto; el admin de
  producción ve 33 modelos (30 Nexus + 3 locales) y puede elegir cualquiera.
  Empleados e invitados no ven Nexus directo.
- **Privacidad de inferencia:** memoria autenticada y archivos adjuntos solo con
  modelos locales. Si el modelo es Nexus, el servidor rechaza esa combinación
  con `private_context_requires_local_model`. Nexus usa solo persona pública.
- **UX de privacidad:** elegir Nexus con memoria marcada desactiva la memoria y
  muestra aviso; activar memoria o adjuntar archivos con Nexus cambia a
  Automático local. El bloqueo del servidor permanece como última defensa.
- **Personalidad:** la sesión incluye `persona` (`id=ralphi-ia-v1`, `scope`,
  `owner_profile`, rasgos públicos). La capa privada del fundador se carga
  únicamente para admin en producción desde `RALFI_PERSONA_FILE` (0600) y
  nunca se envía a Nexus ni se devuelve por API. Ver
  [RALFI_PERSONA.md](RALFI_PERSONA.md).
- **UI:** insignia «Ralfi IA · voz directa, criterio de sistemas» o «perfil
  fundador activo»; tarjeta de personalidad en Ajustes; chat `chat-active` con
  input sticky; responsive 390×844 y escritorio.
- **Endpoints admin:** `GET/POST /api/admin/users`,
  `POST /api/admin/files/assign`, `GET /api/live/files` y conversaciones
  persistentes por tenant.
- **Verificación:** 112 tests offline OK; navegador real en jueces con Nexus
  Auto; producción cargó en Chrome con ambos botones de login. El login manual
  con las cuentas reales de Rafael queda pendiente de aceptación humana.

## Histórico v0.7 — front-end, voz local y InnerAuth

The public front door is **https://flashops.pcdoctor.ai/** (`service/live_app.py`
and `static/live.*`). The legacy `/chat` task console and `/evidence` archive
remain available in their original form.

## Public Ralfi IA workspace (v0.7)

- **Text and local model selector:** sends a bounded question to the selected
  local model: `Automático local` (Qwen3-Coder-30B first, Qwen2.5-Coder-7B
  fallback), `Qwen3-Coder-30B` (AMD local) or `Qwen2.5-Coder-7B` (Intel local).
  Unknown model ids are rejected by the server. Answers show measured tokens,
  latency, speed, model badge and zero cloud calls.
- **3D workspace and conversation:** the hero is a CSS 3D glass cube with
  orbital rings, floating nodes, animated connectors, particles, pointer
  parallax and a motion pause button. Sending the first message adds
  `chat-active`: the hero becomes a fixed compact strip at the top, the
  conversation scrolls internally like ChatGPT and the latest answer is
  scrolled fully into view. **Nueva conversación** resets the thread without a
  page reload.
- **Preferences:** **Ajustes** opens a panel for local model, local voice
  replies and 3D effects; values persist in localStorage. Reduced-motion
  preferences disable animations.
- **Attachments:** **Adjuntar** accepts up to 3 files × 5 MB. The browser sends
  raw bytes to `/api/live/files`; the server calls the private `/extract`
  bridge and stores only metadata + extracted text in RAM. Supported formats:
  PDF, DOCX, text, Markdown, CSV, JSON, XML, YAML, logs and common code files.
  The browser receives `id`, `name`, `kind`, `chars`, `truncated`; extracted
  text is never returned and is marked as untrusted data in the prompt.
- **Voice input:** uses `navigator.mediaDevices.getUserMedia` and
  `MediaRecorder` in the browser. Recording stays in the browser until the user
  presses **Detener**; the audio blob is then posted to
  `/api/live/transcribe`. The returned transcript is placed in the composer as
  an editable draft and is **not** submitted automatically.
- **Local transcription:** the live service forwards the bounded audio only to
  a private loopback bridge. The bridge decodes with `ffmpeg` and calls
  Whisper `small` first (`faster-whisper`, CPU/int8), falling back to the
  existing shared `base` service only when `small` is unavailable. No browser
  speech-recognition cloud service is used.
- **Voice output:** `/api/live/speak` calls the private Piper bridge with the
  displayed answer. The WAV is returned as an audio response and played from a
  `blob:` URL. CSP explicitly permits `media-src 'self' blob:`. This is local
  TTS, not browser `speechSynthesis`.
- **Identity:** the header shows **Entrar con InnerOS** when OAuth is configured
  and the visitor is anonymous. After login it shows the verified name, a
  logout button and enables the **Memoria InnerOS** checkbox.
- **Authorized memory:** memory is off by default and can be enabled only by an
  authenticated user with memory permission. The frontend sends
  `with_memory: true`; the server then calls the private `/memory` bridge using
  the access token kept in server memory. The browser receives source titles and
  IDs, never the full private context or token.
- **States:** the 3D scene reacts to `listening`, `transcribing`, `memory`,
  `inference`, `validated`, `completed` and `failed`, plus `speaking` while
  local audio is being prepared/played.

## OAuth flow and security properties

The live workspace uses the existing InnerAuth authorization server:

1. `GET /api/auth/login` creates a signed, expiring OAuth state and PKCE S256
   verifier, stores the verifier in an HttpOnly `SameSite=Lax` flow cookie
   scoped to `/api/auth`, and redirects to
   `https://auth.pcdoctor.ai/authorize` with the registered public client ID
   and memory scopes.
2. InnerAuth authenticates the user and redirects the authorization code back
   to `https://flashops.pcdoctor.ai/api/auth/callback`.
3. The callback validates the browser-bound flow cookie, one-use state and PKCE
   verifier, exchanges the code server-to-server at
   `http://127.0.0.1:8103/token`, and reads `/userinfo`.
4. The verified username, scopes and profile are stored in server RAM keyed by
   a **new** live session cookie. The previous anonymous session is revoked.
   The flow cookie is cleared.
5. Logout removes the server profile, revokes the live session and rotates to a
   new anonymous session cookie.

Security properties:

- OAuth state is HMAC-signed and bound to an expiring HttpOnly browser flow
  cookie. A bounded one-use state ledger rejects callback replay before
  contacting the provider.
- The access token never appears in HTML, JavaScript, JSON API responses,
  cookies, logs or the repository. Only the server-side `/memory` bridge uses
  it.
- The public client uses `token_endpoint_auth_method=none` with PKCE S256; no
  client secret is stored in the browser or repo.
- The live session cookie is `__Host-flashops_live`, `HttpOnly`, `Secure`,
  `SameSite=Strict`, `Path=/` and one-hour TTL. Memory access additionally
  requires the server-side surface client ID, `ralfia:read`,
  `ralfia:memory:read`, an approved voice profile and, for private personal
  memory, the owner identity plus `ralfia:private_memory`.
- State-changing POSTs reject cross-site `Origin` or `Sec-Fetch-Site:
  cross-site`; missing/extra JSON fields are rejected; voice bodies are bounded
  and MIME-checked; all dynamic output is inserted with `textContent`.
- Missing identity configuration fails closed for login/memory while general
  anonymous Qwen text continues to work.

## Environment contract for `service.live_app`

| Variable | Purpose |
|---|---|
| `FLASHOPS_SESSION_SECRET` | Random secret ≥32 chars for signing OAuth state and the browser flow cookie; deployment-only, mode 0600 |
| `FLASHOPS_OIDC_CLIENT_ID` | Registered public PKCE client ID for FlashOps |
| `FLASHOPS_OIDC_REDIRECT_URI` | Exact callback: `https://flashops.pcdoctor.ai/api/auth/callback` |
| `FLASHOPS_INNERAUTH_PUBLIC_URL` | Browser-facing issuer base; default `https://auth.pcdoctor.ai` |
| `FLASHOPS_INNERAUTH_INTERNAL_URL` | Server-to-server token/userinfo base; default `http://127.0.0.1:8103` |
| `FLASHOPS_OIDC_SCOPES` | `openid profile email ralfia:read ralfia:memory:read ralfia:private_memory` |
| `RALFI_SURFACE_CLIENT_ID` | Same client ID, set only on the private memory bridge |
| `FLASHOPS_LIVE_LOCAL_URL` | Fixed AMD/local OpenAI-compatible Qwen3 30B completion URL (loopback/RFC1918 only) |
| `FLASHOPS_LIVE_OLLAMA_URL` | Fixed Intel/local Ollama OpenAI-compatible completion URL; default `http://127.0.0.1:11434/v1/chat/completions` for Qwen2.5-Coder-7B |
| `FLASHOPS_LIVE_ORIGIN` | Canonical public origin for POST origin checks |
| `RALFI_WHISPER_SMALL_URL` | Optional private bridge override; default `http://127.0.0.1:19001/asr` |
| `RALFI_WHISPER_FALLBACK_URL` | Optional fallback; default `http://127.0.0.1:9001/asr` |
| `RALFI_PIPER_MODEL` / `RALFI_PIPER_PYTHON` | Local Piper ONNX voice and Python runtime used by the private bridge |

InnerAuth's redirect-host allowlist must include `flashops.pcdoctor.ai`.
Do not put the generated session secret, tokens or provider credentials in Git,
Notion, chat or browser-visible files.

## Verification performed on 20 December 2026

- Offline suite: **97 tests OK**, including OAuth callback session rotation,
  logout, token non-exposure, CSP `media-src`, memory gating, private-memory
  exclusion for non-owners, model allowlist/routing, history validation and
  attachment privacy.
- Public browser: v0.6 UI loaded, text query answered by local Qwen, and local
  Piper audio played from the returned blob.
- Controlled OAuth + memory E2E: callback created a new session, identity was
  authenticated as the owner with memory permission, memory task completed
  with four source titles, logout removed identity and test tokens were revoked.
- v0.7 local file + model E2E: Qwen2.5-Coder-7B analyzed a text attachment and
  answered `ZAFIRO-42`; the next Auto request used Qwen3-Coder-30B with history
  and answered `ZAFIRO-42` (7 tokens / 197 ms / 35.5 tok/s / 0 cloud calls).
- Real synthetic WAV: Whisper `small` returned HTTP 200 through the private
  bridge; warm calls were about 4.6–4.9 s. Accuracy on the synthetic sample had
  minor errors; no cloud speech service was called.

Physical microphone permission and human speech in the remote browser remain a
manual acceptance test. The Fireworks submission is still a draft and must not
be marked ready or submitted until Rafael reviews it and records the video.
