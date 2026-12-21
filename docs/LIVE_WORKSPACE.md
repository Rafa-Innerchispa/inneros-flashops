# v0.9 — Ralfi IA live: Nexus por defecto, tenants, Google y personalidad

**Jueces:** https://flashops.pcdoctor.ai/ · **Producción:** https://ralfi.pcdoctor.ai/

## Estado vigente v0.10 (21 diciembre 2026)

- **Medición de valor real:** después de una respuesta completada, la interfaz
  de producción muestra una tarjeta opcional para que el usuario declare la
  tarea, los minutos que le tomaba antes y los minutos que le toma ahora. No
  bloquea la conversación, puede omitirse y aparece una vez por chat en la
  sesión del navegador.
- **Persistencia aislada:** `task_outcomes` guarda en SQLite solo
  `tenant_id`, usuario, conversación, etiqueta acotada, minutos antes/después,
  minutos ahorrados y fecha. No copia prompt, respuesta ni archivos.
- **API acotada:** `POST /api/live/outcomes` existe solo en producción,
  requiere sesión verificada, acepta campos estrictos, rechaza NaN/infinity y
  rangos fuera de 0–10,080 minutos, valida que la conversión pertenezca al
  usuario/tenant y aplica rate limit por minuto.
- **KPIs de negocio:** el snapshot periodic agrega respuestas medidas,
  número de mediciones, promedio antes/después, minutos y horas ahorradas,
  porcentaje de mejora y base explícita “declarado por el usuario, no nómina”.
  La estimación anterior de 4 min/interacción sigue etiquetada como estimación,
  no como medición.
- **Seguridad y pruebas:** la tarjeta no existe en la superficie pública de
  jueces; suite completa **138 tests OK**, más `node --check`.

## Estado vigente v0.11 — flujo Contifico por voz/texto (21 dic 2026)

- **Entrada por voz:** el usuario dicta algo como “Factura para ACME por 2
  soportes remotos a 35”. Ralfi detecta el intento de factura, abre el panel
  **Facturación Contifico** y usa el modelo local para convertir el dictado en
  campos acotados: cliente, producto, descripción, cantidad, precio, IVA y tipo
  de documento.
- **Búsqueda real:** el backend llama a las capacidades MCP existentes
  `contifico.customer.search.v1` y `contifico.item.search.v1`, sin exponer la
  API key de Contifico al navegador. Si hay un único candidato, se selecciona;
  si hay varios, el usuario elige en la lista.
- **Alta de cliente:** un admin autenticado puede abrir **Nuevo cliente**,
  registrar razón social/nombre, cédula o RUC y datos de contacto. Requiere
  confirmación explícita; Contifico hace la comprobación de duplicados. No
  se crea cliente automáticamente desde la respuesta del modelo. El backend
  valida formato de ID/correo; el operador debe confirmar los datos fiscales
  con una fuente oficial.
- **Borrador seguro:** `contifico.invoice.draft.v1` con `dry_run=true` calcula
  y muestra subtotal, IVA y total. La creación real de **COT** exige marcar la
  confirmación explícita y usa idempotency key. El backend devuelve solo datos
  seguros (documento, número, estado, totales), nunca `payload_sent` ni el
  token POS.
- **FAC fiscal bloqueada:** la UI solo expone COT. `contifico.invoice.create.v1`
  exige `owner_approved=true`, `approved_by` y la bandera del gateway
  `CONTIFICO_FISCAL_EMIT_ENABLED`; no se activó en este despliegue.
- **Medición:** después de crear un COT real, el panel pide minutos antes y
  minutos ahora y guarda el resultado en `task_outcomes` con etiqueta
  “Factura Contifico: …”.
- **Transferencia:** las llamadas Nexus ahora registran bytes externos de
  request/response y el snapshot reporta KB/MB externos acumulados. Las llamadas
  locales registran transferencia interna pero external bytes en cero.

## Estado vigente v0.13 — COT seguro, IVA explícito y wrapper MCP (21 dic 2026)

- **MCP wrapper corregido:** Ralfi llama `capability_invoke` con el
  `capability_id` y `parameters`; no intenta llamar directamente una
  capability como si fuera una herramienta MCP. Esto corrigió el
  `ToolNotAllowedError` que impedía la búsqueda desde la UI.
- **Tarifa IVA no inferida:** el modelo ya no define la tarifa. El formulario
  arranca sin valor y exige que el operador la confirme; si Contifico devuelve
  `porcentaje_iva` en el producto, se puede preseleccionar ese dato. El
  formulario muestra opciones fiscales conocidas y bloquea **Preparar borrador**
  hasta que haya tarifa explícita. La IA no preselecciona 12%/15% ni otra tarifa.
- **FAC bloqueada en la UI/API:** el endpoint público de Ralfi solo acepta COT.
  No permite que el navegador envíe `owner_approved` o `approved_by` para
  saltarse el control. La emisión fiscal queda pendiente de un paso aparte con
  autorización explícita y bandera del servidor.
- **Cálculo del núcleo Contifico corregido en código local:** IVA se suma por
  línea y por tarifa; 0% queda en base cero, las demás tarifas en base gravable.
  La tarifa ausente, no finita o fuera de rango falla cerrada. Pruebas
  específicas **4/4 OK**.
- **Idempotencia y UX:** la acción de crear COT se mantiene deshabilitada hasta
  que exista preview dry-run y el operador marque la confirmación. Un
  idempotency key se crea por solicitud y se conserva en reintentos; cambiar
  campos invalida preview y clave.
- **Estado de publicación:** commit FlashOps `f263c3f` está en GitHub; release
  producción `v40` activo en Intel (`inneros-ralfi-production`, puerto
  `18793`). Se hizo backup SQLite con API de backup antes del despliegue.
  El cambio no alteró datos ni creó clientes.
- **Prueba del producto:** FlashOps **152/152 tests OK** y Contifico core **4/4**
  tests OK. El POST de alta sin sesión fue rechazado con `401 login_required`.
  La ruta autenticada requiere confirmación y llamada MCP con token server-side.
  No se creó cliente, COT ni FAC real durante la verificación.
- **Transferencia:** los bytes medidos son request/response del proveedor de
  inferencia (Nexus/Fireworks), no todo el egress de Vultr, Contifico o correo.
  El snapshot no debe presentarse como medición de la red completa.

## Estado vigente v0.9 (20 diciembre 2026)

- **Corte v0.9.4 / releases v23:** la interfaz abre en **inglés por defecto**
  con botón `ES` para español; la preferencia se guarda en `localStorage`
  (`ralfi.lang`). Jueces sigue siendo público sin credenciales y con Nexus Auto
  preseleccionado. Producción añade fábrica de tenants Second Brain
  (`tenant_entitlements`, rol `tenant_admin`) y gateway MCP propietario
  `ralfi_owner` (27 herramientas acotadas, resultados MCP solo en modelos
  locales). Suite offline vigente: **121 tests OK**.
- **Jueces:** `FLASHOPS_SURFACE=judge`, sin login ni memoria, con **Nexus Auto
  por defecto**. `GET /api/live/session` devuelve
  `default_model=nexus-auto`, `nexus_available=true`, 4 modelos
  (`auto`, `qwen3-coder-30b`, `qwen2.5-coder-7b`, `nexus-auto`) y
  `persona.scope=public`. Una consulta real completó por
  `deepseek-v4p1-flash-1214-ultrafast` con la voz pública de Ralfi IA.
- **Producción:** `FLASHOPS_SURFACE=production` en `ralfi.pcdoctor.ai`.
  Login obligatorio con InnerAuth y Google; tenants y archivos en SQLite.
  Admin en tenant `innerchispa`; empleados solo con archivos asignados;
  invitados aislados sin memoria ni archivos de empresa.
- **Catálogo admin:** 33 modelos = 30 Nexus + 3 locales; `nexus-auto` por
  defecto. Los no-admin no ven modelos Nexus directos.
- **Personalidad:** `ralphi-ia-v1` se inyecta en cada turno. Capa pública segura
  para jueces/invitados/empleados; capa privada del fundador solo para admin en
  modelos locales. Nexus nunca recibe la capa privada, memoria ni adjuntos.
  Ver [RALFI_PERSONA.md](RALFI_PERSONA.md).
- **UI:** orbe/planeta con anillos y paralaje, hero «Menos ruido. Más claridad.»,
  insignia de personalidad activa, tarjeta de rasgos en Ajustes, chat con input
  siempre visible y responsive verificado a 390×844 y escritorio.
- **Seguridad:** se eliminaron usuarios admin hardcodeados; los roles elevados
  salen solo de variables privadas. Memoria/archivos con Nexus se rechazan en
  handler y manager; fallback de identidad falla cerrado. El prompt público
  incluye reglas de máxima prioridad contra prompt injection, exfiltración de
  secretos, suplantación de sistema y uso de herramientas inexistentes.
- **Demo pública sin abuso:** además del cupo global Nexus (20/h, 100/día), cada
  visitante de jueces recibe un cupo básico de **5/h y 15/día**. Al agotarlo, la
  UI muestra un mensaje claro con botón **Iniciar sesión en Ralfi IA →** hacia
  producción. Suite offline **113 tests OK**.
- **Memoria/archivos vs. Nexus en la UI:** si el usuario elige un modelo Nexus
  con **Memoria InnerOS** marcada, la memoria se desactiva automáticamente y se
  avisa; si activa memoria o adjunta archivos estando en Nexus, la UI cambia a
  **Automático local**. Así una consulta Nexus general no queda bloqueada en
  silencio y los datos privados permanecen en modelos locales.
- **Proyectos y continuidad:** producción guarda proyectos, conversaciones y
  mensajes en SQLite por tenant/usuario, los lista en **Proyectos** y recupera
  automáticamente el último chat al recargar. Ver
  [PROJECTS_AND_CONTEXT.md](PROJECTS_AND_CONTEXT.md).
- **Multimedia local:** producción acepta imágenes y videos cortos (30 s/25 MB)
  con visión `qwen2.5vl:7b` en Ollama CPU AMD y Whisper/Piper locales; jueces
  mantiene solo texto/PDF/DOCX.
- **Contexto acotado:** producción envía al modelo los últimos 12 mensajes /
  8,000 caracteres; el historial completo queda en SQLite. La UI muestra el
  límite y recomienda iniciar un chat nuevo tras 20–30 interacciones o cambio
  de tema/proyecto.
- **Estado DNS:** `ralfi.pcdoctor.ai` resolvió y cargó en Chrome; Cloudflare
  DoH devuelve los IPs del túnel. Algunos resolvers locales conservaron caché
  negativa; no se modificó DNS ni Cloudflare en esta iteración.

## Histórico v0.7 — 3D workspace, modelos locales, archivos, voz y memoria

**Public entry:** https://flashops.pcdoctor.ai/

The public page exposes **Ralfi IA** as a living 3D workspace. It accepts text,
real browser recordings and local file attachments, can choose between local
models, transcribes with Whisper locally, answers with Piper speech, and can
optionally read authorized InnerOS memory after an InnerAuth OAuth login. The
recorded walkthrough remains at `/evidence`.

## v0.7 changes

- **3D scene:** glass cube core, three orbital rings, floating voice/memory/
  validation nodes, animated connectors, particles, pointer parallax and an
  explicit **Pausar efectos** control inspired by the CreatorCore motion system.
  The scene reacts to real stages (`listening`, `transcribing`, `memory`,
  `inference`, `completed`, `failed`, `speaking`).
- **ChatGPT-like conversation:** the first message switches to `chat-active`:
  the hero compresses to a fixed 170px strip at the top, the conversation
  becomes an internal scroll area, the composer stays at the bottom and the
  latest answer is scrolled fully into view. The top scene no longer scrolls
  away. **Nueva conversación** resets the thread without reloading the page.
- **Local model selector:** `Automático local` (Qwen3-Coder-30B first, Qwen2.5-
  Coder-7B fallback), `Qwen3-Coder-30B` (AMD local) and `Qwen2.5-Coder-7B`
  (Intel local). The server allowlist rejects any other model id; there is no
  paid or cloud route in this process.
- **Client preferences:** model, local voice replies and 3D effects can be
  changed from the **Ajustes** panel and persist in browser localStorage.
- **Local file analysis:** up to 3 files, 5 MB each, extracted by the private
  loopback bridge. Supports PDF (pypdf), DOCX (stdlib ZIP/XML), text, code,
  JSON, CSV, XML, YAML, logs and similar text formats. Extracted text stays in
  server RAM only and is never returned to the browser; the browser receives
  metadata (`name`, `kind`, `chars`, `truncated`). File content is marked as
  untrusted data in the prompt.
- **Conversation history:** the browser sends at most 6 bounded turns (4,000
  characters total); the server rejects invalid roles/fields and passes valid
  history to the selected local model.

## What actually runs

```text
Text:   Browser -> Cloudflare -> isolated loopback live service on Intel
        -> allowlisted local router -> AMD vLLM Qwen3 30B or Intel Ollama Qwen 7B
        -> validation -> measured result

Files:  Browser attachment -> /api/live/files -> private loopback /extract
        -> PDF/DOCX/text extraction -> RAM only -> file_context in selected local model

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

- **v0.7 backend:** Qwen2.5-Coder-7B local analyzed a text attachment and
  answered `ZAFIRO-42`; the attachment metadata did not contain the secret text.
  The next `auto` request used Qwen3-Coder-30B with conversation history and also
  answered `ZAFIRO-42` (`7 tokens / 197 ms / 35.5 tok/s / 0 cloud calls`).
- **v0.7 file formats:** text, DOCX and PDF extraction were verified locally;
  PDF upload through `/api/live/files` returned `kind=PDF`, `chars=14` without
  returning extracted text.
- **v0.7 browser:** the new 3D hero rendered; after sending a message the hero
  stayed fixed at the top (170px), the conversation used internal scrolling and
  the assistant answer was fully visible. Settings panel, model selector and
  file attachment chip were exercised in the public page.
- **v0.7 regression:** offline suite **97 tests OK**; `node --check`,
  `compileall` and `git diff --check` OK.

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
- No arbitrary model/URL/provider selection. Only server-allowlisted local
  models are selectable; endpoints are fixed by the server and must be loopback
  or RFC1918 HTTP with the exact completion path.
- File uploads are bounded to 3 files × 5 MB, type-checked, extracted locally
  and kept in RAM for 10 minutes. No macros, scripts or embedded objects are
  executed; no file content is returned to the browser.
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
| File uploads | 3 files × 5 MB max; PDF/DOCX/text/code; extracted text capped at 12,000 chars/file and 16,000 total; RAM only |
| File quota | separate 5/IP/minute; 40/hour and 200/day global, UTC |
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
- The Fireworks buildathon project was recorded and submitted by Rafael on
  20 Dec 2026 at 20:47:23 UTC; submission ID
  `420c7383-14d1-476d-810b-a71dac6e99e8` is submitted and locked.

## Tests and reproducibility

```bash
PYTHONPATH=src:. python -m unittest discover -s tests -p "test_*.py" -q
node --check static/live.js
python -m compileall -q service tests
```

`tests/test_live_app.py` covers task lifecycle, session isolation, concurrency,
quotas, input bounds, expiry, no prompt/result persistence, refusal of cloud
URLs, OAuth session rotation, logout, CSP/media playback permission, explicit
memory gating, server-side token use, source-only memory results, model
allowlist/routing, history validation, file upload/extraction gating and
attachment privacy. `tests/test_ralfi_bridge.py` covers Whisper small
preference/fallback, bad audio rejection, surface-client and scope checks,
non-owner private-memory exclusion, owner private-memory access and local
text/DOCX/PDF extraction.

The project submission was sent by the owner on 20 Dec 2026 at 20:47:23 UTC
(Fireworks ID `420c7383-14d1-476d-810b-a71dac6e99e8`, submitted and locked).
The public URL and evidence do not imply automatic cloud failover or full
product migration.
