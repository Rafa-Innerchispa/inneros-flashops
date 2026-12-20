# Dos superficies: jueces y Ralfi IA producción

## Superficie jueces — `https://flashops.pcdoctor.ai/`

- `FLASHOPS_SURFACE=judge`.
- Sin OAuth, sin memoria, sin MCP y sin archivos persistentes.
- **Nexus Auto está activo por defecto** (`default_model=nexus-auto`) con clave
  servida por archivo privado `FIREWORKS_API_KEY_FILE`; la UI muestra Nexus
  Auto, Qwen local y el estado «Local + Nexus».
- La sesión de jueces expone 4 opciones: `auto`, `qwen3-coder-30b`,
  `qwen2.5-coder-7b` y `nexus-auto`. No expone los modelos directos de Nexus.
- Límites: prompt 1,000 chars, 3 archivos × 5 MB, cuotas 3/min, 20/h y 100/día;
  Nexus con cupo global 20/h y 100/día y cupo básico por visitante 5/h y 15/día.
  Al agotarlo, la UI invita a iniciar sesión en producción.
- La persona es siempre la capa pública `ralphi-ia-v1`; nunca se carga el
  perfil privado del fundador.
- Adjuntos y memoria privada no se envían a Nexus. Los adjuntos de jueces se
  extraen localmente; si se elige Nexus con archivos, el servidor lo rechaza.

## Superficie producción — `https://ralfi.pcdoctor.ai/`

- `FLASHOPS_SURFACE=production`, login obligatorio.
- OAuth InnerAuth (PKCE S256) y Google OAuth; proveedores verificados en
  `GET /api/live/session`.
- Roles y tenants en `tenants.sqlite3`:
  - `admin`: tenant `innerchispa`; acceso a los archivos y catálogo completo.
  - `employee`: solo tenant y archivos asignados.
  - `guest`: tenant aislado, sin memoria ni archivos de empresa.
- La identidad admin se configura solo por variables privadas
  `RALFI_ADMIN_EMAILS` / `RALFI_ADMIN_USERNAMES`; no hay usuarios elevados
  hardcodeados en el código.
- El admin ve **33 modelos**: 30 Nexus directos + 3 locales. Los no-admin ven
  solo modelos locales y `nexus-auto` cuando está disponible.
- `nexus-auto` es el modelo por defecto del tenant admin; el admin puede
  seleccionar cualquier modelo Nexus disponible o un modelo local.
- Memoria autenticada y archivos adjuntos solo se procesan con modelos locales.
  Nexus recibe únicamente pregunta general, historial acotado y persona pública.
- La persona del admin añade la capa privada `RALFI_PERSONA_FILE` (modo 0600,
  fuera de Git) solo en inferencia local. La API nunca devuelve el texto del
  perfil privado.

## Endpoints de producción

| Ruta | Uso |
|---|---|
| `GET /api/live/session` | Modelos, default, capabilities, proveedores y estado de persona |
| `GET/POST /api/live/conversations` | Conversaciones persistentes por tenant/usuario |
| `GET /api/live/files` | Archivos visibles según rol y asignación |
| `POST /api/live/files` | Extracción local y almacenamiento por tenant |
| `GET/POST /api/admin/users` | Admin: alta y consulta de empleados |
| `POST /api/admin/files/assign` | Admin: asignación de archivo a empleados del tenant |

## Despliegue Intel

```ini
# Jueces
Environment=FLASHOPS_SURFACE=judge
Environment=FLASHOPS_NEXUS_ENABLED=1
Environment=FIREWORKS_API_KEY_FILE=/home/operator/.local/share/.../nexus.key

# Producción
Environment=FLASHOPS_SURFACE=production
EnvironmentFile=/home/operator/.local/share/inneros-ralfi-production/production.env
```

Los secretos, `production.env`, `nexus.key`, `persona.owner.json` y bases
SQLite no están en Git. El túnel Cloudflare enruta ambos hostnames a puertos
loopback separados (`18792` jueces, `18793` producción).

## Estado verificado

- Jueces: `nexus_available=true`, `default_model=nexus-auto`, 4 modelos y
  persona pública. Llamada real completada por
  `deepseek-v4p1-flash-1214-ultrafast`.
- Producción: `nexus_available=true`, OAuth InnerOS y Google configurados,
  `login_required=true`; el catálogo admin calculado con el entorno real es
  33 modelos y `persona.owner_profile=true`.
- La página de producción cargó en Chrome con los botones **Entrar con InnerOS**
  y **Entrar con Google**. El login manual con cuentas reales queda para
  aceptación de Rafael.
