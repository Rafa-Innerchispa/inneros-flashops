# Handoff Codex — revisión exhaustiva tras cruce Cursor / Codex (2026-12-20)

## Qué pasó

Rafael mezcló dos hilos:

1. **Codex** — producto **inneros-flashops** (Ralfi IA v0.7): UI 3D, OAuth, archivos PDF/DOCX, hero 170px en `chat-active`, 97 tests, evidencia `evidence/live_public_v07_20261220.json`.
2. **Cursor** — (a) coordinación InnerOS (`innerops-agentic-platform`: gates Temporal, RCA overlay, FlashOps demo AMD); (b) por error también parches en **live_app** (v0.8 judge/MCP/tenant/adjuntos) desplegados encima del live de Codex sin copiar `live.css`.

**Canonical Codex tree (Windows):**
`C:\Users\hrlg\Documents\Codex\2026-12-16\soy-rafael-l-pez-contin-a\outputs\inneros-flashops`

**Runtime Intel:**
`~/.local/share/inneros-flashops-live/releases/v{05,06,07,08}` — `current` debe apuntar a release coherente (ver recuperación abajo).

**No confundir con:** `~/flashops` en AMD = demo SRE correlate (`index.html` viejo), **no** es Ralfi live.

---

## Lectura obligatoria para Codex (orden)

| # | Archivo | Por qué |
|---|---------|--------|
| 1 | `docs/LIVE_WORKSPACE.md` | Contrato UI v0.7 (hero 170px, chat-active, modelos, límites originales) |
| 2 | `docs/FRONTEND_OAUTH.md` | OAuth InnerAuth, sin secretos en browser |
| 3 | `evidence/live_public_v07_20261220.json` | Criterios de aceptación browser medidos |
| 4 | `SECURITY.md` + `docs/PUBLIC_EXPERIENCE.md` | Trust boundary juez vs ops |
| 5 | `docs/TWO_SURFACES_RALFI_MCP.md` | **Cursor** — dos superficies; no mezclar con v0.7 juez sin reconciliar |
| 6 | `service/live_app.py` | Diff v07 vs v08: surface, tenant, MCP, cuotas |
| 7 | `static/live.css` + `live.js` + `live.html` | **Nunca desplegar sin los tres + showcase** |
| 8 | `tests/test_live_app.py` | Regresión; re-ejecutar suite completa |

**Repo platform (solo si toca MCP profile):**
`innerops-agentic-platform/services/mcp-router-gateway/profiles.json` — perfil `ralfi_production` añadido por Cursor (revisar whitelist vs política).

---

## Cursor vs Codex — matriz

| Área | Codex (autoridad UI v0.7) | Cursor (esta sesión) | Acción |
|------|---------------------------|----------------------|--------|
| Hero 3D / cubo vidrio | Sí, documentado LIVE_WORKSPACE | No rediseñó CSS; pidió planeta → **pendiente Codex** | Restaurar `live.css` v0.7 |
| chat-active 170px | Sí, evidencia browser | v08 no incluyó CSS → **rotura** | Rollback static v07 |
| OAuth memoria | Sí | Judge mode desactiva identity en público | `FLASHOPS_SURFACE=judge` en URL jueces |
| Archivos PDF/DOCX | 3×5MB | 8×25MB + imagen/video en bridge | **Elegir merge**: ampliar tipos pero revertir layout |
| Rate limit 3/min | Sí (demo) | Subido a 20/min | Decidir política juez |
| MCP + tenant + chats SQLite | No en v0.7 | `surface.py`, `tenant_store.py`, orchestrator | **Solo producción**, otro deploy |
| Coordinación ops Temporal | No | `innerops-agentic-platform` overlay RCA | Independiente de Ralfi UI |
| Intel release v08 | — | Deploy parcial sin static completo | **Corregido**: v07 static + backend judge opcional |

---

## Plan de recuperación (sin perder mejoras)

### Inmediato (presentación jueces)

1. `current` → **v07 static completo** (css/js/html/showcase).
2. Backend: o **live_app v07** puro, o v08 con `FLASHOPS_SURFACE=judge` **solo** si tests pasan y UI idéntica.
3. Arreglar systemd `20-surface.conf`: una línea `Environment=FLASHOPS_SURFACE=judge`.
4. Verificar en browser: hero 170px al chatear, composer visible, sin 404 en `/live.css`.

### Mejoras Cursor a conservar (fase 2)

- Modo `production` en **otro host/URL** con OAuth + MCP + `tenants.sqlite3`.
- Adjuntos imagen/vídeo en `ralfi_bridge.py` tras prueba LLaVA/ffmpeg.
- Perfil router `ralfi_production` tras revisión de seguridad.

### No mezclar

- Tareas Baires / matrix ops / FlashOps AMD correlate — carril Cursor platform, no Codex flashops UI.

---

## Comandos verificación (Intel)

```bash
curl -sS http://127.0.0.1:18792/api/live/session | python3 -m json.tool | head -30
curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:18792/live.css
cd ~/.local/share/inneros-flashops-live/current && python3 -m unittest discover -s /path/to/tests -q
```

---

## Checklist revisión Codex

- [ ] `live.css` servido 200 en producción
- [ ] Evidencia v0.7 browser reproducible
- [ ] Diff `releases/v07` vs `v08` service documentado
- [ ] Judge: login oculto, sin memoria/MCP
- [ ] Tests ≥ 97 OK tras merge
- [ ] Notion Buildathon page actualizado (bloque 2026-12-20)
- [ ] Decisión explícita: cubo vs planeta con anillos (diseño Rafael)

---

## Contacto de continuidad

- Notion FlashOps Buildathon page: `437cb2de-eb0f-8116-9210-fd1bb5930135`
- URL pública: https://flashops.pcdoctor.ai/