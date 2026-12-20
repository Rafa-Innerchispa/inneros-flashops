# Dos superficies: jueces vs Ralfi IA producción

## Superficie jueces (`FLASHOPS_SURFACE=judge`)

- URL típica: `https://flashops.pcdoctor.ai/`
- Sin `InnerOSIdentity` (no OAuth, no memoria, no MCP).
- Solo modelos locales + adjuntos extraídos en RAM.
- Cuotas relajadas para demo, pero **sin acceso a Mongo, correo ni OPS**.

## Superficie producción (`FLASHOPS_SURFACE=production`)

- URL dedicada (ej. `ralfi.pcdoctor.ai` o subpath interno).
- OAuth PC Doctor / InnerAuth (`/api/auth/login` → PKCE, sin clave en la UI).
- **Tenant** por usuario (`tenant_id` en token o `user_<username>`).
- Chats en SQLite (`tenants.sqlite3`): conversaciones + mensajes por tenant.
- Opcional: **Memoria InnerOS** (`with_memory`) y **MCP** (`with_mcp`).

### MCP Small

1. Router: `FLASHOPS_MCP_ROUTER_URL` → `http://127.0.0.1:8250/mcp` (o `https://mcp.pcdoctor.ai/router/mcp`).
2. Perfil router: `MCP_ROUTER_PROFILE=ralfi_production` (ver `services/mcp-router-gateway/profiles.json`).
3. El token OAuth del usuario se reenvía al router (`oauth_passthrough`); el backend valida scopes.
4. Bucle acotado en `service/ralfi_orchestrator.py` (máx. `FLASHOPS_MCP_MAX_STEPS`).

### Nexus

En producción, el mismo stack FlashOps privado (`/chat`, `lanes.lane_nexus`) puede añadirse tras el gate de presupuesto; la UI live v0.8 prioriza **local + MCP**; Nexus se cablea en la siguiente iteración del selector de modo.

## Despliegue

```ini
# Judge (público buildathon)
Environment=FLASHOPS_SURFACE=judge

# Producción (operadores)
Environment=FLASHOPS_SURFACE=production
Environment=FLASHOPS_MCP_ROUTER_URL=http://127.0.0.1:8250/mcp
EnvironmentFile=/home/rlopez/.local/share/inneros-flashops-live/identity.env
```

OAuth: `identity.env` con `FLASHOPS_OIDC_CLIENT_ID`, `FLASHOPS_OIDC_REDIRECT_URI`, `FLASHOPS_SESSION_SECRET`, scopes con `ralfia:read ralfia:memory:read` (+ write/agents según política).