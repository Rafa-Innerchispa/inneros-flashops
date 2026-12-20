"""Idempotent source transformation for the v0.4 product-view upgrade."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
p = root / "static/chat.html"
s = p.read_text(encoding="utf-8")
if 'href="/studio.css"' not in s:
    s = s.replace("</head>", '<link rel="stylesheet" href="/studio.css">\n</head>', 1)
    s = s.replace('<aside class="sidebar">', '<aside class="sidebar" aria-label="Detalles de ejecución" inert>\n<button class="detail-toggle" id="closeDetails" type="button">Cerrar detalles ×</button>', 1)
    s = s.replace('<header class="topbar">', '<header class="topbar">', 1)
    s = s.replace('<div class="top-pills">', '<button class="detail-toggle" id="toggleDetails" type="button" aria-expanded="false">Detalles ↗</button>\n<div class="top-pills">', 1)
    s = s.replace("Orquestación con evidencia", "Inteligencia local. Control humano.")
    s = s.replace("Pregunta. El <span>queue local</span> decide. Tú ves el costo.", "Menos ruido.<br>Más <span>claridad.</span>")
    s = s.replace("Cada mensaje es una tarea real: se encola en SQLite, se reclama con un lease, se ejecuta primero en tu modelo local y solo puede salir a Fireworks Nexus Auto si el dueño lo autoriza y el presupuesto lo permite.",
        "Habla o escribe. Tu IA te ayuda a entender el problema y preparar el siguiente paso. Tú mantienes el control.")
    s = s.replace("Tu centro de mando", "Tu espacio de trabajo")
    s = s.replace("Pregunta lo que necesites. El queue local ejecuta, el modelo responde y tú ves latencia, tokens y costo estimado sin perder el control de la nube.",
        "¿Qué te gustaría resolver hoy? Empieza con una pregunta o elige un ejemplo.")
    s = s.replace('data-prompt="Dame un plan de 3 pasos para investigar una alerta de CPU alta." type="button">Plan para una alerta', 'data-prompt="Ayúdame a entender una alerta de CPU alta. Dame 3 pasos claros, sin ejecutar nada." type="button">Entender una alerta')
    s = s.replace('data-prompt="Explica en 3 líneas qué significa un lease en una cola de tareas." type="button">¿Qué es un lease?', 'data-prompt="Ayúdame a organizar mi trabajo: propón un plan de revisión de infraestructura de 3 pasos, sin ejecutar nada." type="button">Preparar un plan')
    s = s.replace('data-prompt="Escribe una consulta SQLite para listar las tareas pendientes de la tabla tasks." type="button">Consulta SQLite', 'data-prompt="Explica brevemente qué ventajas tiene usar IA local y cuándo conviene escalar a la nube." type="button">Local o nube')
    s = s.replace('<input id="voiceOut" type="checkbox" checked>', '<input id="voiceOut" type="checkbox">')
    s = s.replace('LS.get("flashops.voiceOut", "1") === "1"', 'LS.get("flashops.voiceOut", "0") === "1"')
    s = s.replace("Enter envía · Shift+Enter nueva línea · El dictado usa el reconocimiento de voz del navegador. La voz se sintetiza en tu dispositivo. Los costos locales son estimaciones configurables, no una factura.",
        "Asistente en desarrollo · Las respuestas no ejecutan cambios por sí solas. El dictado y las voces pueden usar servicios del navegador.")
    s = s.replace('const state = {', 'const safeThreadId = (() => {try{return Number(sessionStorage.getItem("flashops.startId")||0)||0;}catch(_){return 0;}})();\nconst state = {')
    s = s.replace('Number(sessionStorage.getItem("flashops.startId") || 0) || 0', 'safeThreadId')
    # Dictation prepares a draft; never auto-submits a possibly misheard task.
    s = s.replace('if(!SR){', 'if(!SR || !window.isSecureContext){')
    s = s.replace('const text = state.voiceFinal.trim();', 'const text = (state.voiceBase + " " + state.voiceFinal).trim();')
    s = s.replace('      send(text);', '      $("message").focus();\n      toast("Dictado listo. Revisa el texto y pulsa enviar.");')
    s = s.replace('function setupEvents(){', '''function setupEvents(){
  const drawer = document.querySelector(".sidebar");
  function details(open){
    document.body.classList.toggle("details-open", open);
    drawer.inert = !open;
    $("toggleDetails").setAttribute("aria-expanded", String(open));
    (open ? $("closeDetails") : $("toggleDetails")).focus();
  }
  $("toggleDetails").addEventListener("click", () => details(!document.body.classList.contains("details-open")));
  $("closeDetails").addEventListener("click", () => details(false));
  document.addEventListener("keydown", e => {if(e.key==="Escape") details(false);});''')
    s = s.replace('    await refresh();\n    if(res && res.ok', '    state.loading = false;\n    await refresh();\n    if(res && res.ok')
    s = s.replace('  } finally {\n    state.loading = false;', '  } finally {\n    document.querySelectorAll(".typing-row").forEach(el => el.remove());\n    state.loading = false;')
    p.write_text(s, encoding="utf-8")
    print("Studio refinement applied")
else:
    print("Already refined")
