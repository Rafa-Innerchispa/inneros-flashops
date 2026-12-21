# Ralfi IA cloud warm standby

Fecha: 20 diciembre 2026.

## Objetivo

Mantener una entrada alternativa de trabajo con Nexus si los servidores locales
Intel/AMD no están disponibles. No sustituye la memoria privada ni los tenants
de producción; es un standby anónimo de inferencia con Nexus y cuotas.

## Implementación

- Nodo: Vultr `inneros-cloud-core`.
- Código: `/opt/inneros-ralfi-cloud/current` → release `20261220-1` basado en
  Ralfi `v30`.
- Servicio systemd: `inneros-ralfi-cloud.service`, activo.
- Bind: `172.18.0.1:8796` (solo alcanzable desde el ingress Docker; firewall
  UFW permite únicamente `172.18.0.2 → 172.18.0.1:8796` por `br-5ad7f230d2f3`).
- Entrada pública: `https://ralfi-cloud.pcdoctor.ai` vía Caddy TLS
  Let's Encrypt; DNS A `45.32.171.62` en Cloudflare.
- Superficie: `judge` anónima, sin login, sin memoria privada, sin MCP, sin
  archivos privados. Modelo por defecto `nexus-auto`.
- Clave Nexus: `/etc/inneros-ralfi-cloud/nexus.key` modo 600; no está en Git ni
  Notion.
- Cuotas: 5/h y 15/día por visitante; 20/h y 100/día globales.
- Datos locales: solo `quota.sqlite3` en `/var/lib/inneros-ralfi-cloud`.

## Verificación real

- `GET https://ralfi-cloud.pcdoctor.ai/health` → HTTP 200:
  `{"ok":true,"mode":"local_live","cloud_enabled":true,"nexus_available":true}`.
- `GET /` → HTTP 200 con CSP estricta de Ralfi.
- `GET /api/live/session` → `default_model=nexus-auto`.
- Tarea real con `model=nexus-auto`: completada por
  `Nexus Auto · Fireworks · deepseek-v4p1-flash-1214-ultrafast`,
  texto exacto `CLOUD_STANDBY_OK`, `provider_calls_cloud=1`.

## Uso y límites

- Si `ralfi.pcdoctor.ai` no responde, usar `https://ralfi-cloud.pcdoctor.ai/`.
- Es failover manual por URL alternativa; no cambia DNS automáticamente.
- La conmutación automática de `ralfi.pcdoctor.ai` requiere Load Balancer o un
  Worker/API token de Cloudflare y no se activó para no arriesgar el tráfico
  principal.
- Para restaurar memoria/tenant completos hace falta levantar la superficie de
  producción con OAuth y una réplica SQLite restaurada; este standby cubre
  continuidad de consulta con Nexus, no acceso privado.

## Actualización: standby autenticado, espejo y MCP de continuidad

- El standby ya usa `FLASHOPS_SURFACE=production` con Google OAuth admin y una
  copia restaurada de la base. El redirect
  `https://ralfi-cloud.pcdoctor.ai/api/auth/google/callback` está registrado.
- `inneros-ralfi-mirror.timer` en Intel cada 2 minutos: primero fusiona filas
  nuevas creadas en Vultr hacia la base primaria (proyectos, conversaciones,
  mensajes, archivos) y después publica una copia consistente en Vultr de forma
  atómica. No sobrescribe mensajes nuevos sin haberlos fusionado antes.
- `inneros-continuity-mcp.service` en Vultr (loopback `127.0.0.1:8254`) expone
  un subconjunto de coordinación: `continuity_status`, `create_task`,
  `list_tasks`, `update_task_status`, `post_message`, `poll_inbox`,
  `attach_note` y `search_history`. Usa SQLite propio y token de owner modo 600.
- El standby tiene MCP habilitado apuntando a ese gateway cloud. No usa Bright
  Data, shell, filesystem ni herramientas destructivas.
- Verificación real: 2 mensajes creados durante la prueba en Vultr se fusionaron
  a Intel y ambas bases quedaron en 6 conversaciones / 64 mensajes. El MCP cloud
  respondió `continuity_status` y listó sus 8 herramientas.
