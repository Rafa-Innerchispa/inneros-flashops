# Hub → Ralfi IA sync

## Regla

El Hub de Vultr es la fuente de compra y entitlements. Un worker en Intel lee
un snapshot read-only del Hub por SSH y aplica en la base privada de Ralfi IA
solo tenants con producto `second_brain` o `ralphi_ia` y plan distinto de
`trial`. El tenant interno `innerchispa` está protegido y no se sobrescribe.

El sync usa `TenantStore.provision_second_brain_tenant(...)`, por lo que:

- es idempotente por `tenant_id` y `external_ref`;
- usa el mismo `tenant_id` del Hub;
- convierte al comprador en `tenant_admin` del tenant pagado;
- si ya había entrado antes como invitado, el login pasa a elegir la membresía
  pagada en lugar de la membresía invitada;
- conserva límites `nexus_monthly_limit`, `local_monthly_limit` y `storage_mb`
  cuando vienen en el Hub;
- mapea `active/pending/suspended/cancelled/expired` al ciclo de vida de Ralfi
  (`expired` se registra como `cancelled`);
- no expone ni guarda secretos, no cobra y no llama a Stripe.

Además, los usuarios del Hub con rol global `installer` (sin `platform_owner`)
se registran en el tenant `innerchispa` de Ralfi como `installer`. No reciben
memoria privada ni MCP; solo archivos propios o asignados. El owner global
existente no se sobrescribe.

## Despliegue

- Worker: `scripts/hub_ralfi_sync.py`.
- Timer Intel: `inneros-hub-ralfi-sync.timer`, cada 10 minutos con retardo
  aleatorio.
- Env no secreto: `INNEROS_HUB_SYNC_SSH_TARGET`, ruta de la DB de Ralfi y
  tenants protegidos.

## Verificación

`tests/test_hub_ralfi_sync.py` cubre: preferencia de Second Brain sobre Ralfi
paid, upgrade de un usuario que antes era invitado, límites heredados,
suspensión que bloquea acceso y idempotencia. La suite completa queda en 129
pruebas OK.
