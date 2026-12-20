# Proyectos, chats persistentes, multimedia y límites de contexto

## Persistencia de chats y proyectos

Los datos de producción viven en SQLite:

`/home/rlopez/.local/state/inneros-ralfi-production/tenants.sqlite3`

Tablas principales:

- `projects`: proyectos por tenant, con nombre, descripción, autor y estado.
- `conversations`: conversaciones por `tenant_id` + `username`, opcionalmente asociadas a `project_id`.
- `messages`: mensajes de cada conversación con rol, contenido, metadatos y fecha.

Reglas:

- Un **proyecto** es visible para los miembros autenticados de su tenant.
- Un **chat** pertenece a un usuario y tenant; al volver a entrar se lista en **Proyectos → Chats guardados**.
- Al recargar la página, Ralfi IA recupera automáticamente la conversación más reciente del usuario.
- El título se genera con el primer mensaje del usuario.
- Se muestran hasta 80 mensajes por conversación; los antiguos permanecen en SQLite aunque no se rendericen todos.
- Cambiar de proyecto permite iniciar un chat nuevo asociado; abrir un chat recupera su proyecto activo.

## Contexto enviado al modelo

Límites de producción:

| Elemento | Límite |
|---|---|
| Prompt del usuario | 4,000 caracteres |
| Historial enviado al modelo | últimos **12 mensajes** / **8,000 caracteres** |
| Memoria autenticada | 3,000 caracteres |
| Archivos adjuntos | hasta 16,000 caracteres de contexto extraído |
| Salida máxima | 480 tokens |
| Mensajes mostrados al recuperar | hasta 80 |

El servidor valida nuevamente el historial; no se produce desbordamiento de buffer por conversaciones largas. Los mensajes antiguos quedan guardados, pero dejan de enviarse al modelo cuando exceden los límites.

### Recomendaciones de uso

- Usa un chat por objetivo o entregable; un proyecto puede tener varios chats.
- Inicia una conversación nueva al cambiar de tema, al pasar a otro proyecto o después de unas **20–30 interacciones** si notas respuestas repetitivas.
- Resume decisiones importantes en el primer mensaje del nuevo chat o en la descripción del proyecto.
- La interfaz muestra `Contexto: últimos 12 mensajes / 8.000 caracteres` para que sepas cuánto historial acompaña cada consulta.
- “Leer respuestas” solo activa TTS local Piper; no guarda ni amplía contexto.

## Multimedia en producción

La superficie de producción acepta además:

- Imágenes: JPG, PNG, GIF, WebP, BMP, HEIC/HEIF, TIFF.
- Videos cortos: MP4, WebM, MOV, MKV, M4V, AVI (máximo 30 s y 25 MB).

Procesamiento local:

- Imagen → `qwen2.5vl:7b` en Ollama CPU dedicado AMD (`:11435`, flash attention off).
- Video → hasta 3 frames representativos con `qwen2.5vl:7b`; audio opcional → Whisper local; si no hay voz, se conserva la descripción visual.
- El texto extraído se guarda como contexto del archivo y se envía solo al modelo local elegido.
- La superficie de jueces permanece limitada a texto/PDF/DOCX.

Cloudflare tiene una excepción acotada para `POST /api/live/*` en `ralfi.pcdoctor.ai` y `flashops.pcdoctor.ai`, y `/api/auth/logout`, para evitar desafíos interactivos en llamadas fetch autenticadas de la propia aplicación.

## MCP InnerOS

- `FLASHOPS_MCP_ENABLED=1` en producción.
- El router MCP está en `127.0.0.1:8250/mcp`, perfil acotado `chatgpt_compact`, `oauth_passthrough`.
- Solo una sesión **InnerAuth** con permisos puede activar MCP; el token de Google no es aceptado por ese gateway.
- En la UI, una sesión Google muestra la casilla deshabilitada con la explicación correspondiente.
- Las acciones operativas sensibles siguen siendo opt-in explícito del usuario.
