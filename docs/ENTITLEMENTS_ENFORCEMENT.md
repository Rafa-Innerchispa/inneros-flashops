# Ralfi IA — aplicación de entitlements, cuotas y rol instalador

Estado: 20 de diciembre de 2026. Implementado en el repositorio y cubierto por
pruebas; el release de jueces no se modifica.

## Regla aplicada

- El propietario global (`admin`) conserva acceso completo y no consume cupo de
  tenant.
- Un `tenant_admin`, `employee` o `installer` solo entra al tenant de empresa
  cuando su registro de entitlement existe y está `active`.
- Si el entitlement se suspende, cancela o expira, el login de ese usuario cae
  a un tenant invitado aislado. Una sesión ya abierta también queda bloqueada
  en el siguiente envío porque el estado se consulta de nuevo antes de inferir.
- Los tenants históricos sin fila de entitlement conservan su acceso anterior
  para no romper instalaciones existentes. Los tenants nuevos creados por la
  fábrica de Second Brain siempre reciben su fila.
- El rol `installer` no es administrador global: no recibe memoria privada, no
  recibe MCP y solo ve archivos propios o asignados dentro de su tenant.

## Cuotas persistentes

- Invitado/prueba: 15 mensajes por día UTC por tenant invitado, configurable
  con `RALFI_TRIAL_DAILY_MESSAGES`. No incluye memoria, archivos de empresa ni
  productos pagados.
- Empresa: el límite mensual UTC de `nexus_monthly_limit` se aplica solo a
  modelos Nexus y el de `local_monthly_limit` solo a modelos locales. Son
  cubetas independientes.
- Un límite en cero deniega ese carril. Los contadores se guardan sin prompts,
  respuestas, IP ni identidad en `quota.sqlite3`, tabla `tenant_usage`, y
  sobreviven reinicios.
- Errores públicos: `trial_daily_limit`, `tenant_quota`, `nexus_quota` y
  `entitlement_inactive`. La interfaz los muestra en español o inglés sin
  revelar costos, márgenes ni configuración interna.

## Verificación

`tests/test_entitlements.py` cubre: login bloqueado al suspender, restauración
al reactivar, aislamiento y archivos asignados para instalador, cuota local
mensual persistente entre reinicios, suspensión en caliente de una sesión
cacheada, cubetas Nexus/local independientes, cupo diario de invitado y bypass
del propietario global. La suite completa queda en 126 pruebas OK.

## Siguiente integración

El hub multi-producto de Vultr sigue siendo la fuente de compra y el adaptador
de eventos Commerce está probado. Falta conectar el webhook real de Commerce al
hub y sincronizar el entitlement de Ralfi IA desde ese hub. Hasta entonces, las
altas de tenants Ralfi se hacen con `POST /api/admin/tenants` y los cambios de
ciclo de vida con la misma fábrica/registro local.
