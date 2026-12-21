# Second Brain multi-tenant en Ralfi IA

## Decisión de producto

Cada cliente de Second Brain debe tener su propio `tenant_id` y entrar por Ralfi IA.
El razonamiento general usa Nexus como prioridad; cuando crezca la demanda se amplía
la cuota de Nexus. Los trabajos avanzados o privados (video, audio, modelos propios)
se reservan para inferencia local.

La memoria autenticada, los archivos adjuntos y el contexto privado no se envían a
Nexus. Las reglas existentes de `private_context_requires_local_model` se conservan.

## Implementado el 20 de diciembre de 2026

- Tabla `tenant_entitlements` en el SQLite de producción con plan, estado, límites
  mensuales Nexus/local, almacenamiento, features y `external_ref`.
- Rol `tenant_admin` para el primer responsable de un tenant comprador. No es admin
  global, no recibe token owner MCP y no puede acceder a otros tenants.
- `TenantStore.provision_second_brain_tenant(...)`: creación idempotente por
  `external_ref`, crea tenant, usuario `tenant_admin` aprobado y entitlements.
- `POST /api/admin/tenants`: endpoint solo para el admin global de Ralfi IA.
  Campos: `name`, `owner_email`, `owner_name`, `tenant_id`, `plan_id`,
  `nexus_monthly_limit`, `local_monthly_limit`, `storage_mb`, `features`,
  `external_ref`.
- `tenant_admin` con Nexus disponible usa `nexus-auto` por defecto. Empleados e
  invitados mantienen la política previa.
- Límites iniciales provisionales configurables por entorno:
  `RALFI_SB_DEFAULT_PLAN`, `RALFI_SB_NEXUS_MONTHLY_LIMIT` (500),
  `RALFI_SB_LOCAL_MONTHLY_LIMIT` (100), `RALFI_SB_STORAGE_MB` (1024).
  Son topes internos de seguridad, no una tarifa comercial publicada.

## Estado de despliegue

- Release activo de producción: `releases/v36` (21 dic 2026).
- Rollback: `releases/v35`.
- `current` apunta a `releases/v36`; el despliegue es inmutable y la base de
  datos solo recibe la tabla nueva `task_outcomes` al iniciar.
- La migración creó `tenant_entitlements` sin alterar los tenants existentes.
- Pruebas locales: 138 OK.

## Medición de valor por tenant

`task_outcomes` permite diferenciar una estimación conservadora de una
medición declarada por el usuario. Cada registro está aislado por tenant y
usuario, puede asociarse a una conversación propia y guarda solo la etiqueta
de tarea y los minutos antes/después. El snapshot de KPIs agrega los valores
sin exponer textos de conversación.

## Pendiente para vender acceso Second Brain

1. ~~Puente real desde entitlements/suscripciones de Commerce hacia esta fábrica de
   tenants~~ — implementado el 20 dic 2026: Commerce→Hub solo procesa pagos
   `live/succeeded` y Hub→Ralfi sincroniza por worker; pagos siguen desactivados.
2. Onboarding e invitación de usuarios; identidad Google/InnerOS ligada al tenant.
3. Conector Notion por tenant con OAuth/token cifrado propio; nunca usar el token
   global de InnerChispa para clientes.
4. ~~Enforzar cuotas Nexus/local por tenant y por mes~~ — implementado y probado
   el 20 dic 2026; ver [ENTITLEMENTS_ENFORCEMENT.md](ENTITLEMENTS_ENFORCEMENT.md).
5. Ciclo de vida: active, pending, suspended, cancelled y grace period.
6. UI de administración de tenants y prueba de aislamiento con dos clientes reales.
7. Respaldos cifrados replicados en AWS S3 y Google Cloud Storage.
