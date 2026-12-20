# Registro trial del Hub mediante OAuth verificado

## Decisión de seguridad

El endpoint público anónimo `POST /api/public/register` del Hub sigue cerrado.
El alta gratuita se realiza únicamente para usuarios que ya completaron Google
OAuth o InnerAuth en Ralfi IA y quedaron aislados con rol `guest`.

## Flujo

1. La persona inicia sesión en Ralfi IA con Google o InnerAuth.
2. Ralfi valida el correo y la crea como `guest` aislado con cupo diario.
3. `scripts/oauth_trial_hub_sync.py` lee únicamente usuarios `role=guest`,
   `status=approved`, con email válido; excluye staff, dominios de prueba
   `.invalid/.test/.localhost` y deduplica por email.
4. Intel envía la lista por SSH al helper loopback de Vultr; el helper firma
   cada alta con HMAC y llama `POST /api/integrations/identity/verified-users`.
5. El Hub crea o recupera el tenant personal `trial_*` y concede únicamente
   `ralphi_ia/trial`. No concede Second Brain, Access One ni otros productos.

## Propiedades

- Idempotente por email.
- El secreto HMAC vive solo en `/etc/inneros-tenant-hub/hub.env`; Intel no lo
  almacena.
- El endpoint falla cerrado sin secreto (503) y rechaza firma inválida (401).
- No crea membresías en edificios existentes.
- No reemplaza el flujo de compra: Commerce sigue agregando el producto pagado.
- Timer Intel `inneros-oauth-hub-sync.timer`, cada 15 minutos.

## Verificación

- Hub: 18 pruebas OK, incluidas alta trial firmada, idempotencia, rechazo de
  firma y fallo cerrado.
- Ralfi: 131 pruebas OK, incluida selección exclusiva de invitados aprobados y
  deduplicación.
