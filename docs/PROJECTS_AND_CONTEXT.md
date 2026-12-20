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
- Producción usa el gateway acotado `127.0.0.1:8253/mcp`, perfil `ralfi_owner`,
  `oauth_passthrough`, con backend canónico InnerOS (`127.0.0.1:8102`).
  El gateway público de `127.0.0.1:8250` y su perfil `chatgpt_compact` se conservan intactos.
- Para el **admin**, el servidor usa un token owner de InnerAuth guardado fuera de Git en
  `~/.local/share/inneros-ralfi-production/mcp_owner.key` (modo 0600). El navegador nunca lo recibe.
  Así el admin puede usar MCP aunque haya entrado con Google; el token de Google no se envía al router.
- Empleados e invitados conservan mínimo privilegio y no reciben el token owner.
- MCP se ejecuta solo con **modelos locales** para que los resultados de herramientas no salgan a Nexus.
- `ralfi_owner` expone 27 herramientas acotadas: `capability_search`, `capability_describe`,
  `capability_invoke`, `capability_execution`, coordinación y creación de tareas,
  lectura/escritura Notion disponible en el bridge (`search_notion_pages`, `add_notion_page_comment`,
  `notion_push_doc`, `notion_upsert_doc_metadata`, entre otras), y Bright Data
  (`brightdata_status`, `brightdata_balance`, `brightdata_mcp_list_tools`,
  `brightdata_search_engine`, `brightdata_scrape_as_markdown`).
- El catálogo de capacidades incluye Contifico/contabilidad, audiovisual/studio, correo, coordinación,
  proyecto, cloud y otras integraciones registradas.
- Las acciones de mutación siguen siendo opt-in explícito y deben confirmarse antes de ejecutarse.

## Bright Data y Notion (2026-12-20)

- El token de Bright Data se actualizó en `owner_vault:brightdata/api_token`; nunca se imprime ni se
  devuelve al navegador. La cuenta abre con `rafagye@gmail.com`.
- El adaptador `inneros_core_runtime/brightdata_provider.py` se corrigió para aceptar MCP stateless
  (Bright Data no devuelve `Mcp-Session-Id`), usar `country` en `search_engine`, exponer `web_fetch`
  y reportar por separado el estado del MCP frente al endpoint REST de saldo.
- Pruebas reales: `brightdata_status` con `account_reachable=true`, `brightdata_search_engine` real
  con Google devolvió resultados y el bucle MCP de Ralfi IA ejecutó `brightdata_status` como herramienta.
- El endpoint REST `/customer/balance` de Bright Data devolvió 403 para la clave MCP actual; el saldo
  debe consultarse en el panel de Bright Data. La búsqueda y el fetch por MCP sí funcionan.
- `search_notion_pages` devolvió páginas reales del workspace. La lectura del cuerpo de una página
  y la escritura de páginas arbitrarias siguen siendo un frente separado a validar antes de prometerlas.
