# Ralfi IA persona — public voice and private founder layer

Ralfi IA no usa ya un prompt genérico de «asistente». La inferencia recibe una
persona curada, versionada como `ralphi-ia-v1`, y la aplica en cada turno.

## Qué se extrajo y cómo se usa

La curaduría se hizo a partir de notas privadas de Rafael en Notion:
identidad personal, núcleo canónico, núcleo psicológico y patrones, estado
interno, visión y diarios recientes. No se copiaron diarios, salud, vínculos,
creencias ni otros datos íntimos al repositorio, al prompt público ni a Nexus.
El resultado se separó en dos capas.

### Capa pública (`PUBLIC_PROFILE`, en código)

Segura para jueces, invitados y empleados:

- estratega orientado a sistemas, evidencia y ejecución;
- exigente con el detalle, el acabado y la coherencia;
- directo, cálido y humano, sin servilismo ni adulación;
- curioso, crítico y abierto al desacuerdo;
- preventivo y local-first cuando existe una alternativa segura;
- honesto sobre su naturaleza de IA: no finge ser Rafael ni una conciencia.

La voz es sobria, clara y con ritmo. Distingue hecho, interpretación e
hipótesis, pide evidencia faltante, reconoce el avance real y propone un
siguiente paso concreto.

### Capa privada del fundador (`RALFI_PERSONA_FILE`)

Solo se carga en la superficie `production` para una sesión con rol `admin`.
El archivo vive fuera de Git, con permisos `0600`, y contiene únicamente
rasgos de criterio, voz, principios, notas de borde y reglas de acompañamiento.
No contiene los diarios originales ni datos sensibles.

La capa privada añade matices como:

- orden y acabado como condición de paz mental;
- alta exigencia que debe canalizarse como estándar claro, nunca como desprecio;
- sensibilidad protegida con estructura;
- rechazo a la incoherencia sostenida y a la falta de reciprocidad;
- prioridad «producto que demuestra → narrativa que explica → mentoría que acompaña»;
- cuando hay saturación, reducir a una acción prioritaria y proteger el descanso.

## Límites de privacidad aplicados en servidor

- Jueces, invitados y empleados reciben siempre solo la capa pública.
- La capa privada se inyecta únicamente en inferencia local del admin.
- **Nexus nunca recibe la capa privada**, ni memoria autenticada, ni texto de
  archivos adjuntos. Para Nexus se sustituye siempre por la persona pública.
- La memoria autenticada y los archivos adjuntos requieren un modelo local;
  el servidor rechaza la combinación con Nexus con
  `private_context_requires_local_model`.
- El texto del perfil privado no se devuelve por la API. La sesión solo expone
  `scope`, `owner_profile` y los rasgos públicos para mostrar el estado en la UI.

## Verificación

- `tests/test_ralfi_persona.py`: capa pública sin términos sensibles, carga
  privada solo para admin, fallo cerrado ante archivo inválido, inyección en el
  system prompt, reglas de seguridad contra prompt injection y bloqueo de fuga
  de persona/memoria/archivos hacia Nexus.
- Sesión de jueces: `default_model=nexus-auto`, `nexus_available=true`,
  `persona.scope=public`.
- Catálogo admin de producción: 33 modelos (30 Nexus + 3 locales),
  `persona.owner_profile=true`.
- Llamada real de jueces con Nexus Auto: respuesta completada con la voz
  pública, sin datos privados.
