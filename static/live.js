"use strict";
const $=id=>document.getElementById(id);
let lang="es", busy=false, ready=false, elapsedTimer=null, mic=null;
let identity={authenticated:false,configured:false,user:null};
let models=[], selectedModel="auto", autoVoice=false, effectsPaused=false;
let recorder=null, mediaStream=null, chunks=[], recordingStarted=0, recording=false;
let attachments=[], history=[], fileLimits={max_files:8,max_bytes:26214400,accept:""};
let capabilities={surface:"judge"}, conversationId=null;

const strings={
  es:{
    evidence:"Evidencia",source:"Código y límites ↗",localIdentity:"RALFI IA · VOZ, TEXTO Y CONTEXTO",
    title:"¿Qué <em>resolvemos</em> hoy?",lead:"Habla, escribe o adjunta un archivo. Ralfi IA trabaja con modelos locales y memoria autorizada.",
    promptLabel:"Tu pregunta",placeholder:"Escribe o pulsa Voz para hablar…",ask:"Consultar",attach:"Adjuntar",
    exampleAlert:"Entender una alerta",examplePlan:"Preparar un plan",exampleExplain:"Explicar algo difícil",
    connecting:"Conectando con Ralfi IA…",idle:"Listo para consultar · Modelos locales",sending:"Enviando tu pregunta…",
    accepted:"Petición aceptada por el servidor",transcribing:"Transcribiendo tu voz en Whisper local…",
    memory:"Buscando contexto con tu permiso de InnerOS…",inference:"Ralfi IA está respondiendo con un modelo local…",
    validated:"Respuesta no vacía verificada",completed:"Respuesta recibida · Consulta local completada",
    failed:"El modelo local no respondió. No se llamó a la nube.",authenticated_context_unavailable:"No se pudo leer la memoria autenticada. No se envió ninguna pregunta al modelo.",
    network:"No se pudo completar la conexión. No reenviaremos tu pregunta automáticamente.",local_model_busy:"El modelo está atendiendo otra consulta. Inténtalo en un momento.",
    rate_limit:"Límite de solicitudes alcanzado. Espera antes de volver a intentar.",local_demo_quota:"Se alcanzó el cupo de esta demo local. No se habilitó ningún proveedor de pago.",
    session_required:"La sesión expiró. Recarga la página.",capacity:"La demo está ocupada. Prueba más tarde.",prompt_length:"Escribe una pregunta de hasta 1000 caracteres.",
    model_not_allowed:"Ese modelo no está permitido.",history_limit:"La conversación es demasiado larga; inicia una nueva.",history_fields:"Historial de conversación inválido.",
    copied:"Respuesta copiada.",micUnavailable:"La grabación no está disponible aquí. Usa HTTPS y un navegador actualizado.",
    micNotice:"Grabación local en tu navegador. El audio se envía a nuestro Whisper solo al detener.",listening:"Grabando… pulsa Detener cuando termines",
    noMic:"No se pudo usar el micrófono. Revisa el permiso del sitio.",draftReady:"Transcripción lista. Revisa el texto antes de consultar.",
    tooLong:"La consulta sigue pendiente. Recarga antes de iniciar otra; no se reenvió automáticamente.",recordingStop:"Detener",voiceStart:"Voz",
    voiceReply:"Responder con voz",voiceWorking:"Preparando voz local…",voiceReady:"Voz local lista. Reproduciendo…",ttsPressPlay:"Voz local lista. Pulsa reproducir.",
    ttsUnavailable:"No se pudo obtener la voz local. Puedes leer el texto.",micTooShort:"La grabación fue demasiado corta. Inténtalo de nuevo.",
    transcribeError:"No se pudo transcribir el audio. Puedes escribir tu pregunta.",tokenLabel:"Tokens de salida",latencyLabel:"Tiempo de inferencia",
    speedLabel:"Tokens / segundo",spendLabel:"Proveedor local",cloudLabel:"Llamadas a nube",answer:"Respuesta de Ralfi IA",
    truncated:"Respuesta limitada para proteger los recursos de esta demo pública.",read:"Escuchar respuesta",copy:"Copiar",
    trace:"Ver ejecución y medidas reales",traceNote:"Medido en esta consulta. No es una reproducción ni una garantía de rendimiento. El gasto de proveedor local excluye energía, hardware y operación.",
    inputNode:"Voz y texto",memoryNode:"Memoria InnerOS",checkNode:"Verificación",memoryLabel:"Memoria InnerOS",
    mcpLabel:"Herramientas InnerOS (MCP)",mcpOn:"MCP activo: correo, ops y capacidades autorizadas.",
    mcpLogin:"Inicia sesión para usar herramientas InnerOS.",mcpNeed:"Tu sesión no incluye permiso MCP.",
    identityAnon:"Modo público: sin memoria ni identidad. Consultas generales con modelos locales.",identityLogin:"Entrar con InnerOS",
    identityReady:"Sesión InnerOS: {name}. Puedes marcar Memoria InnerOS para consultar contexto autorizado.",
    identityLoggedOut:"Sesión cerrada. La memoria privada quedó bloqueada.",identityUnavailable:"El acceso InnerOS no está disponible ahora. La consulta general sigue funcionando sin memoria.",
    memoryLogin:"Inicia sesión con InnerOS para habilitar la consulta de memoria.",memoryNeed:"Tu sesión no tiene permiso de lectura de memoria.",
    memoryOn:"Memoria InnerOS activada para esta pregunta (lectura autorizada).",memoryOff:"Memoria InnerOS desactivada: consulta general.",
    memoryNone:"No se encontraron recuerdos relevantes; respondo sin inventar contexto.",loginFailed:"No se pudo iniciar sesión con InnerOS. No se concedió acceso a memoria.",
    you:"Tú",assistant:"Ralfi IA",defaultFilePrompt:"Analiza los archivos adjuntos y resume los puntos clave.",
    uploading:"Subiendo y extrayendo {name} localmente…",uploaded:"Archivo listo: {name}",uploadError:"No se pudo procesar el archivo. Prueba con PDF, DOCX, texto o código.",
    file_size:"El archivo supera el límite de 5 MB.",file_type:"Tipo de archivo no permitido.",file_name:"Nombre de archivo inválido.",
    file_count:"Puedes adjuntar hasta 3 archivos.",file_not_found:"El archivo adjunto expiró. Vuelve a adjuntarlo.",local_file_unavailable:"No se pudo extraer el archivo localmente.",
    local_service_unavailable:"El servicio local no está disponible ahora.",local_voice_busy:"La voz local está ocupada. Inténtalo en un momento.",
    local_file_busy:"El extractor local está ocupado. Inténtalo en un momento.",
    settingsTitle:"Preferencias",modelLabel:"Modelo local",modelHint:"Puedes elegir Automático o un modelo local concreto.",
    voiceSetting:"Responder con voz local",voiceSettingHint:"Piper sintetiza la respuesta en nuestros servidores.",
    effectsSetting:"Efectos 3D",effectsSettingHint:"Movimiento, profundidad y paralaje de la escena.",
    pauseEffects:"Pausar efectos",resumeEffects:"Activar efectos",
    settingsNote:"Todo el texto, la voz y los archivos adjuntos se procesan localmente. No hay fallback de pago ni envío de archivos a la nube.",
    newChat:"Nueva conversación"
  },
  en:{
    evidence:"Evidence",source:"Source & limitations ↗",localIdentity:"RALFI IA · VOICE, TEXT AND CONTEXT",
    title:"What shall we <em>solve</em> today?",lead:"Speak, write or attach a file. Ralfi IA runs on local models with authorized memory.",
    promptLabel:"Your question",placeholder:"Type or press Voice to speak…",ask:"Ask now",attach:"Attach",
    exampleAlert:"Understand an alert",examplePlan:"Prepare a plan",exampleExplain:"Explain something difficult",
    connecting:"Connecting to Ralfi IA…",idle:"Ready for your question · Local models",sending:"Sending your question…",
    accepted:"Request accepted by the server",transcribing:"Transcribing your voice with local Whisper…",
    memory:"Searching context with your InnerOS permission…",inference:"Ralfi IA is answering with a local model…",
    validated:"Non-empty output validated",completed:"Response received · Local request completed",
    failed:"Local model did not respond. No cloud fallback was called.",authenticated_context_unavailable:"Authenticated memory could not be read. No question was sent to the model.",
    network:"The connection did not complete. Your request will not be sent again automatically.",local_model_busy:"The local model is serving another request. Try again shortly.",
    rate_limit:"Request limit reached. Please wait before trying again.",local_demo_quota:"This local demo's quota was reached. No paid provider was enabled.",
    session_required:"Session expired. Reload this page.",capacity:"The demo is busy. Please try later.",prompt_length:"Enter a question of up to 1000 characters.",
    model_not_allowed:"That model is not allowed.",history_limit:"This conversation is too long; start a new one.",history_fields:"Invalid conversation history.",
    copied:"Response copied.",micUnavailable:"Recording is unavailable here. Use HTTPS and a current browser.",
    micNotice:"Local browser recording. Audio goes to our Whisper only after you stop.",listening:"Recording… press Stop when done",
    noMic:"Microphone unavailable. Check this site's permission.",draftReady:"Transcript ready. Review before asking.",
    tooLong:"This request is still pending. Reload before starting another; it was not automatically resent.",recordingStop:"Stop",voiceStart:"Voice",
    voiceReply:"Reply with voice",voiceWorking:"Preparing local voice…",voiceReady:"Local voice ready. Playing…",ttsPressPlay:"Local voice ready. Press play.",
    ttsUnavailable:"Local voice could not be prepared. You can still read the text.",micTooShort:"Recording was too short. Try again.",
    transcribeError:"Audio transcription failed. You can type your question.",tokenLabel:"Output tokens",latencyLabel:"Inference time",
    speedLabel:"Tokens / second",spendLabel:"Local provider",cloudLabel:"Cloud calls",answer:"Ralfi IA response",
    truncated:"Output capped to protect this public demo's resources.",read:"Read aloud",copy:"Copy",
    trace:"Inspect actual execution and measurements",traceNote:"Measured for this request. Not a replay or a performance guarantee. Local provider spend excludes hardware, power and operations.",
    inputNode:"Voice & text",memoryNode:"InnerOS memory",checkNode:"Validation",memoryLabel:"InnerOS memory",
    mcpLabel:"InnerOS tools (MCP)",mcpOn:"MCP enabled: mail, ops and authorized capabilities.",
    mcpLogin:"Sign in to use InnerOS tools.",mcpNeed:"Your session lacks MCP permission.",
    identityAnon:"Public mode: no memory or identity. General questions with local models.",identityLogin:"Sign in with InnerOS",
    identityReady:"InnerOS session: {name}. You may check InnerOS memory for authorized context.",
    identityLoggedOut:"Signed out. Private memory is locked again.",identityUnavailable:"InnerOS sign-in is unavailable now. General questions still work without memory.",
    memoryLogin:"Sign in with InnerOS to enable memory lookup.",memoryNeed:"Your session does not have memory read permission.",
    memoryOn:"InnerOS memory enabled for this question (authorized read).",memoryOff:"InnerOS memory off: general question.",
    memoryNone:"No relevant memories found; answering without invented context.",loginFailed:"InnerOS sign-in failed. No memory access was granted.",
    you:"You",assistant:"Ralfi IA",defaultFilePrompt:"Analyze the attached files and summarize the key points.",
    uploading:"Uploading and extracting {name} locally…",uploaded:"File ready: {name}",uploadError:"Could not process that file. Try PDF, DOCX, text or code.",
    file_size:"The file exceeds the 5 MB limit.",file_type:"File type not allowed.",file_name:"Invalid file name.",
    file_count:"You may attach up to 3 files.",file_not_found:"The attachment expired. Please attach it again.",local_file_unavailable:"The file could not be extracted locally.",
    local_service_unavailable:"The local service is unavailable right now.",local_voice_busy:"Local voice is busy. Try again shortly.",
    local_file_busy:"The local extractor is busy. Try again shortly.",
    settingsTitle:"Preferences",modelLabel:"Local model",modelHint:"Choose Automatic or a specific local model.",
    voiceSetting:"Reply with local voice",voiceSettingHint:"Piper synthesizes the answer on our servers.",
    effectsSetting:"3D effects",effectsSettingHint:"Scene motion, depth and parallax.",
    pauseEffects:"Pause effects",resumeEffects:"Enable effects",
    settingsNote:"Text, voice and attachments are processed locally. There is no paid fallback or cloud upload.",
    newChat:"New conversation"
  }
};
const examples={
  es:{alert:"Recibí una alerta de CPU alta en un servidor. Ayúdame a entender las posibles causas y dame 3 pasos de revisión. No ejecutes cambios.",plan:"Prepara un plan breve para revisar la salud de un servidor antes de una demostración, sin ejecutar nada.",explain:"Explícame con un ejemplo sencillo cuándo conviene usar IA local y cuándo conviene una API en la nube."},
  en:{alert:"I received a high CPU alert on a server. Explain possible causes and give three review steps. Do not execute changes.",plan:"Prepare a short checklist to review a server before a demonstration. Do not execute anything.",explain:"Explain with a simple example when local AI is useful and when a cloud API is useful."}
};
const t=key=>strings[lang][key]||key;
const h=(tag,className,text)=>{const node=document.createElement(tag);if(className)node.className=className;if(text!==undefined)node.textContent=text;return node;};

function saveSettings(){
  try{localStorage.setItem("ralfi.settings",JSON.stringify({model:selectedModel,autoVoice,effectsPaused}));}catch(_){}
}
function loadSettings(){
  try{
    const raw=JSON.parse(localStorage.getItem("ralfi.settings")||"{}");
    if(typeof raw.model==="string")selectedModel=raw.model;
    autoVoice=!!raw.autoVoice;
    effectsPaused=raw.effectsPaused===true;
  }catch(_){}
  if(!localStorage.getItem("ralfi.settings")&&window.matchMedia?.("(prefers-reduced-motion: reduce)").matches)effectsPaused=true;
}
function applyMotion(){
  document.documentElement.classList.toggle("motion-paused",effectsPaused);
  document.documentElement.dataset.effects=effectsPaused?"paused":"running";
  const label=t(effectsPaused?"resumeEffects":"pauseEffects");
  $("motionToggle").textContent=label;
  $("settingsMotion").textContent=label;
}
function setEffectsPaused(value){effectsPaused=!!value;saveSettings();applyMotion();}
function status(key,isError=false){
  $("status").textContent=t(key);
  $("statusLight").className="status-light"+(isError?" error":busy?" active":"");
}
function atom(stage){
  const scene=$("scene");
  const active=["sending","accepted","memory","inference","listening","transcribing","speaking"].includes(stage);
  scene.dataset.stage=stage;
  scene.classList.toggle("scene-active",active);
  scene.classList.toggle("scene-complete",stage==="completed");
  scene.classList.toggle("scene-failed",stage==="failed");
}
async function request(path,options={}){
  const r=await fetch(path,{cache:"no-store",credentials:"same-origin",...options});
  const d=await r.json();
  if(!r.ok){const e=new Error(d.error||"network");e.code=d.error||"network";throw e;}
  return d;
}
function note(key,arg){
  const el=$("voiceNote");el.hidden=false;
  el.textContent=t(key).replace("{name}",arg||"");
}
function updateCount(){$("count").textContent=$("prompt").value.length+" / 1000";}
function renderModels(){
  const list=models.length?models:[{id:"auto",label_es:"Automático local",label_en:"Local auto",desc_es:"",desc_en:""}];
  if(!list.some(m=>m.id===selectedModel))selectedModel="auto";
  for(const select of [$("modelSelect"),$("settingsModel")]){
    select.replaceChildren(...list.map(model=>{
      const option=document.createElement("option");
      option.value=model.id;
      option.textContent=lang==="es"?model.label_es:model.label_en;
      option.title=lang==="es"?model.desc_es:model.desc_en;
      return option;
    }));
    select.value=selectedModel;
  }
  $("settingsAutoVoice").checked=autoVoice;
}
function setModel(value){selectedModel=value;saveSettings();renderModels();}
function setAutoVoice(value){autoVoice=!!value;saveSettings();$("settingsAutoVoice").checked=autoVoice;}
function renderIdentity(){
  const on=identity.authenticated,user=identity.user;
  $("login").hidden=!identity.configured||on;
  $("login").textContent=t("identityLogin");
  $("identityState").textContent=on?user.name:"Demo";
  $("logout").hidden=!on;
  $("useMemory").disabled=!on||busy;
  if(!on)$("useMemory").checked=false;
  const mcpOk=capabilities.mcp_inneros&&on&&user.mcp_allowed;
  $("mcpWrap").hidden=!capabilities.mcp_inneros;
  $("useMcp").disabled=!mcpOk||busy;
  if(!mcpOk)$("useMcp").checked=false;
  $("identityNote").textContent=on?(user.memory_allowed?t("identityReady").replace("{name}",user.name):t("memoryNeed")):
    identity.configured?t("identityAnon"):t("identityUnavailable");
  $("useMemory").title=on?(user.memory_allowed?t("memoryOn"):t("memoryNeed")):t("memoryLogin");
  $("useMcp").title=mcpOk?t("mcpOn"):t("mcpLogin");
}
function setBusy(value){
  busy=value;
  $("submit").disabled=value||!ready;
  $("prompt").disabled=value;
  $("mic").disabled=value||!mic;
  $("attachBtn").disabled=value;
  $("modelSelect").disabled=value;
  $("settingsModel").disabled=value;
  $("logout").disabled=value;
  $("newChat").disabled=value;
  $("useMemory").disabled=value||!identity.authenticated;
  $("useMcp").disabled=value||!identity.authenticated||!capabilities.mcp_inneros;
  document.querySelectorAll("[data-example]").forEach(button=>button.disabled=value);
}
function formatBytes(n){
  if(!Number.isFinite(n))return "";
  if(n<1024)return n+" B";
  if(n<1024*1024)return (n/1024).toFixed(1)+" KB";
  return (n/(1024*1024)).toFixed(1)+" MB";
}
function renderAttachments(){
  const tray=$("attachmentTray");
  tray.hidden=!attachments.length;
  tray.replaceChildren(...attachments.map(item=>{
    const chip=h("div","attachment-chip");
    chip.title=item.preview||item.name;
    chip.append(h("b","",item.name),h("small","",`${item.kind} · ${formatBytes(item.chars||0)}`));
    const remove=h("button","","×");remove.type="button";remove.setAttribute("aria-label","Quitar "+item.name);
    remove.addEventListener("click",()=>{attachments=attachments.filter(x=>x.id!==item.id);renderAttachments();});
    chip.append(remove);
    return chip;
  }));
}
async function uploadFiles(fileList){
  for(const file of Array.from(fileList||[])){
    if(attachments.length>=fileLimits.max_files){note("file_count");break;}
    if(file.size>fileLimits.max_bytes){note("file_size");continue;}
    note("uploading",file.name);
    try{
      const r=await fetch("/api/live/files",{method:"POST",credentials:"same-origin",
        headers:{"Content-Type":file.type||"application/octet-stream","X-File-Name":encodeURIComponent(file.name)},body:file});
      const data=await r.json();
      if(!r.ok){const e=new Error(data.error||"uploadError");e.code=data.error||"uploadError";throw e;}
      attachments.push(data);renderAttachments();note("uploaded",file.name);
    }catch(e){
      const key=e.code&&strings[lang][e.code]?e.code:"uploadError";
      note(key,file.name);
    }
  }
}
function setupFileUpload(){
  $("attachBtn").addEventListener("click",()=>$("fileInput").click());
  $("fileInput").addEventListener("change",async()=>{await uploadFiles($("fileInput").files);$("fileInput").value="";});
  const shell=$("composerShell");
  shell.addEventListener("dragover",event=>{event.preventDefault();shell.classList.add("drag-over");});
  shell.addEventListener("dragleave",()=>shell.classList.remove("drag-over"));
  shell.addEventListener("drop",async event=>{event.preventDefault();shell.classList.remove("drag-over");await uploadFiles(event.dataTransfer?.files);});
}
function setupParticles(){
  const host=$("particles");
  const colors=["#8df0d1","#66d9e7","#b7a2ff","#ff9daa"];
  for(let i=0;i<18;i++){
    const dot=document.createElement("i");
    dot.style.setProperty("--x",(6+Math.random()*88).toFixed(1)+"%");
    dot.style.setProperty("--y",(10+Math.random()*78).toFixed(1)+"%");
    dot.style.setProperty("--s",(2+Math.random()*3).toFixed(1)+"px");
    dot.style.setProperty("--c",colors[i%colors.length]);
    dot.style.setProperty("--d",(5+Math.random()*7).toFixed(1)+"s");
    dot.style.setProperty("--delay",(-Math.random()*8).toFixed(1)+"s");
    dot.style.setProperty("--dx",((Math.random()-.5)*36).toFixed(1)+"px");
    dot.style.setProperty("--dy",(-18-Math.random()*40).toFixed(1)+"px");
    dot.style.setProperty("--dz",(Math.random()*50).toFixed(1)+"px");
    host.append(dot);
  }
}
function setupSceneMotion(){
  const scene=$("scene");let raf=null;
  scene.addEventListener("pointermove",event=>{
    if(effectsPaused||!window.matchMedia("(hover: hover) and (pointer: fine)").matches)return;
    const rect=scene.getBoundingClientRect();
    const x=(event.clientX-rect.left)/rect.width-.5;
    const y=(event.clientY-rect.top)/rect.height-.5;
    if(raf)return;
    raf=requestAnimationFrame(()=>{
      raf=null;
      scene.style.setProperty("--rx",(-y*8).toFixed(2)+"deg");
      scene.style.setProperty("--ry",(x*10).toFixed(2)+"deg");
      scene.style.setProperty("--mx",(x*22).toFixed(1)+"px");
      scene.style.setProperty("--my",(y*16).toFixed(1)+"px");
    });
  });
  scene.addEventListener("pointerleave",()=>{
    scene.style.setProperty("--rx","0deg");scene.style.setProperty("--ry","0deg");
    scene.style.setProperty("--mx","0px");scene.style.setProperty("--my","0px");
  });
}
function openSettings(){$("settingsPanel").hidden=false;$("settingsBackdrop").hidden=false;$("settingsBtn").setAttribute("aria-expanded","true");}
function closeSettings(){$("settingsPanel").hidden=true;$("settingsBackdrop").hidden=true;$("settingsBtn").setAttribute("aria-expanded","false");}
function setupSettings(){
  $("settingsBtn").addEventListener("click",()=>$("settingsPanel").hidden?openSettings():closeSettings());
  $("settingsClose").addEventListener("click",closeSettings);
  $("settingsBackdrop").addEventListener("click",closeSettings);
  $("modelSelect").addEventListener("change",()=>setModel($("modelSelect").value));
  $("settingsModel").addEventListener("change",()=>setModel($("settingsModel").value));
  $("settingsAutoVoice").addEventListener("change",()=>setAutoVoice($("settingsAutoVoice").checked));
  $("settingsMotion").addEventListener("click",()=>setEffectsPaused(!effectsPaused));
  $("motionToggle").addEventListener("click",()=>setEffectsPaused(!effectsPaused));
}
function scrollLatest(el){
  const behavior=effectsPaused?"auto":"smooth";
  const conv=$("conversation");
  const move=()=>{
    if(document.body.classList.contains("chat-active")&&conv.scrollHeight>conv.clientHeight+2){
      conv.scrollTo({top:Math.max(0,conv.scrollHeight-conv.clientHeight),behavior});
    }else{
      el.scrollIntoView({behavior,block:"start"});
    }
  };
  requestAnimationFrame(()=>{
    move();
    setTimeout(move,260);
  });
}
function createUserCard(text,fileNames){
  const card=h("article","message user-message");
  card.append(h("span","msg-label",t("you")),h("p","",text));
  if(fileNames.length){
    const row=h("div","file-sources");
    fileNames.forEach(name=>row.append(h("span","",name)));
    card.append(row);
  }
  return card;
}
function createAssistantCard(){
  const card=h("article","message assistant-message pending");
  card.innerHTML=`<div class="answer-head"><span class="msg-label"></span><span class="result-badge"></span></div>
    <div class="thinking" aria-hidden="true"><i></i><i></i><i></i></div>
    <p class="response-text" hidden></p><p class="truncated" hidden></p>
    <div class="answer-actions" hidden><button type="button" class="read-btn"></button><button type="button" class="copy-btn"></button></div>
    <audio controls hidden preload="none"></audio><ul class="memory-sources" hidden></ul><div class="file-sources" hidden></div>
    <details class="trace" hidden><summary></summary><ol class="events"></ol><div class="measurements"></div><p class="trace-note"></p></details>`;
  card.querySelector(".msg-label").textContent=t("assistant");
  return card;
}
function fillMeasurements(container,result){
  const list=[
    [result.tokens_out,"tokenLabel"],
    [(result.latency_ms/1000).toFixed(2)+" s","latencyLabel"],
    [result.tokens_per_second,"speedLabel"],
    ["$"+result.provider_spend_usd,"spendLabel"],
    [result.provider_calls_cloud,"cloudLabel"]
  ];
  container.replaceChildren(...list.map(([value,key])=>{
    const box=h("div");box.append(h("strong","",String(value)),h("small","",t(key)));return box;
  }));
}
function completeAssistantCard(card,task){
  card.classList.remove("pending");
  const result=task.result;
  const badge=card.querySelector(".result-badge");
  badge.textContent=(result.model_badge||result.model||"")+" · "+new Date(task.created_at).toLocaleTimeString(lang==="es"?"es-EC":"en-US");
  card.querySelector(".thinking")?.remove();
  const response=card.querySelector(".response-text");response.hidden=false;response.textContent=result.text;
  const truncated=card.querySelector(".truncated");truncated.hidden=!result.truncated;truncated.textContent=t("truncated");
  const actions=card.querySelector(".answer-actions");actions.hidden=false;
  const read=card.querySelector(".read-btn");read.textContent=t("read");
  const copy=card.querySelector(".copy-btn");copy.textContent=t("copy");
  const audio=card.querySelector("audio");
  read.addEventListener("click",()=>speakLocal(result.text,audio,$("voiceNote")));
  copy.addEventListener("click",async()=>{try{await navigator.clipboard.writeText(result.text);status("copied");}catch(_){}});
  const sources=card.querySelector(".memory-sources");
  if(result.memory_backend){
    const items=result.memory_sources||[];
    sources.hidden=false;
    sources.replaceChildren(...(items.length?items:[{title:t("memoryNone"),id:""}]).map(source=>{
      const li=document.createElement("li");li.append(h("strong","",String(source.title||source.id||"—")));return li;
    }));
  }
  const fileSources=card.querySelector(".file-sources");
  if((result.file_sources||[]).length){
    fileSources.hidden=false;
    fileSources.replaceChildren(...result.file_sources.map(file=>h("span","",`${file.name} · ${file.kind}`)));
  }
  const details=card.querySelector("details.trace");details.hidden=false;
  details.querySelector("summary").textContent=t("trace");
  details.querySelector(".events").replaceChildren(...task.events.map(event=>{
    const li=document.createElement("li");li.append(document.createTextNode(t(event.stage)));li.append(h("span","","+"+event.at_ms+" ms"));return li;
  }));
  fillMeasurements(details.querySelector(".measurements"),result);
  details.querySelector(".trace-note").textContent=t("traceNote");
}
async function run(event){
  event.preventDefault();
  const rawPrompt=$("prompt").value.trim();
  if((!rawPrompt&&!attachments.length)||busy||!ready||recording)return;
  const prompt=rawPrompt||t("defaultFilePrompt");
  const fileNames=attachments.map(item=>item.name);
  const fileIds=attachments.map(item=>item.id);
  const modelAtSend=selectedModel;
  const conversation=$("conversation");
  conversation.append(createUserCard(prompt,fileNames));
  const pending=createAssistantCard();
  conversation.append(pending);
  document.body.classList.add("chat-active");
  window.scrollTo(0,0);
  $("newChat").hidden=false;
  $("voiceNote").hidden=true;
  setBusy(true);status("sending");atom("sending");scrollLatest(pending);
  let start=Date.now();clearInterval(elapsedTimer);
  elapsedTimer=setInterval(()=>{$("elapsed").textContent=((Date.now()-start)/1000).toFixed(1)+" s";},100);
  try{
    let task=await request("/api/live/tasks",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      prompt,language:lang,with_memory:$("useMemory").checked,with_mcp:$("useMcp").checked,
      model:modelAtSend,history:history.slice(-6),file_ids:fileIds,conversation_id:conversationId
    })});
    atom(task.status);status(task.status);
    let polls=0;
    while(["accepted","inference","memory"].includes(task.status)){
      if(++polls>160)throw new Error("tooLong");
      await new Promise(resolve=>setTimeout(resolve,500));
      task=await request("/api/live/tasks/"+encodeURIComponent(task.id));
      atom(task.status);status(task.status);
    }
    if(task.status!=="completed"||!task.result){
      pending.classList.remove("pending");pending.querySelector(".thinking")?.remove();
      const rp=pending.querySelector(".response-text");rp.hidden=false;rp.textContent=t(task.error||"failed");
      status(task.error||"failed",true);atom("failed");return;
    }
    completeAssistantCard(pending,task);
    history.push({role:"user",content:prompt},{role:"assistant",content:task.result.text});
    if(history.length>6)history=history.slice(-6);
    attachments=[];renderAttachments();$("prompt").value="";updateCount();
    status("completed");atom("completed");scrollLatest(pending);
    if(autoVoice)await speakLocal(task.result.text,pending.querySelector("audio"),$("voiceNote"));
  }catch(e){
    const key=e.code&&strings[lang][e.code]?e.code:e.message==="tooLong"?"tooLong":"network";
    pending.classList.remove("pending");pending.querySelector(".thinking")?.remove();
    const rp=pending.querySelector(".response-text");rp.hidden=false;rp.textContent=t(key);
    status(key,true);atom("failed");
  }finally{clearInterval(elapsedTimer);setBusy(false);if(!recording)$("prompt").focus({preventScroll:true});}
}
async function resetConversation(){
  $("conversation").replaceChildren();$("conversation").scrollTop=0;history=[];attachments=[];renderAttachments();
  document.body.classList.remove("chat-active");$("newChat").hidden=true;
  $("prompt").value="";updateCount();$("voiceNote").hidden=true;status("idle");atom("idle");
  conversationId=null;
  if(capabilities.persist_chats&&identity.authenticated){
    try{
      const conv=await request("/api/live/conversations",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});
      conversationId=conv.id;
    }catch(_){}
  }
  window.scrollTo({top:0,behavior:effectsPaused?"auto":"smooth"});
  if(ready)$("prompt").focus();
}
function setLanguage(){
  document.documentElement.lang=lang;$("language").textContent=lang==="es"?"EN":"ES";
  document.querySelectorAll("[data-t]").forEach(el=>{el.innerHTML=t(el.dataset.t);});
  $("prompt").placeholder=t("placeholder");$("newChat").textContent=t("newChat");
  if(!recording)$("mic").textContent=t("voiceStart");
  if(!busy)status(ready?"idle":"connecting");
  renderIdentity();renderModels();renderAttachments();applyMotion();
}
function stopTracks(){if(mediaStream){mediaStream.getTracks().forEach(track=>track.stop());mediaStream=null;}}
async function transcribe(){
  note("transcribing");atom("transcribing");
  try{
    const blob=new Blob(chunks,{type:recorder.mimeType||"audio/webm"});
    if(blob.size<1500)throw new Error("micTooShort");
    const res=await request("/api/live/transcribe",{method:"POST",headers:{"Content-Type":blob.type},body:blob});
    $("prompt").value=res.text;updateCount();note("draftReady");atom("idle");$("prompt").focus();
  }catch(e){
    const key=e.message==="micTooShort"?"micTooShort":(e.code&&strings[lang][e.code]?e.code:"transcribeError");
    atom("idle");note(key);
  }finally{setBusy(false);}
}
async function stopRecording(){
  if(!recorder||recorder.state==="inactive")return;
  const duration=performance.now()-recordingStarted;
  recorder.stop();stopTracks();recording=false;setBusy(true);
  if(duration<300){chunks=[];note("micTooShort");atom("idle");setBusy(false);return;}
  await transcribe();
}
async function setupSpeech(){
  const supported=!!(navigator.mediaDevices?.getUserMedia&&window.MediaRecorder&&window.isSecureContext);
  if(!supported){$("mic").disabled=true;return;}
  mic=true;
  $("mic").addEventListener("click",async()=>{
    if(recorder&&recorder.state==="recording"){await stopRecording();return;}
    if(busy)return;
    note("micNotice");
    try{
      mediaStream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1}});
      chunks=[];const types=["audio/webm;codecs=opus","audio/mp4","audio/ogg;codecs=opus","audio/webm"];
      const mime=types.find(type=>MediaRecorder.isTypeSupported(type))||"";
      recorder=mime?new MediaRecorder(mediaStream,{mimeType:mime}):new MediaRecorder(mediaStream);
      recorder.ondataavailable=event=>{if(event.data.size)chunks.push(event.data);};
      recorder.onstop=()=>{$("mic").textContent=t("voiceStart");$("mic").classList.remove("listening");};
      recorder.onerror=()=>{note("transcribeError");atom("idle");stopTracks();recording=false;setBusy(false);};
      recorder.start(250);recordingStarted=performance.now();recording=true;$("submit").disabled=true;
      atom("listening");$("mic").classList.add("listening");$("mic").textContent=t("recordingStop");note("listening");
    }catch(_){stopTracks();recording=false;atom("idle");note("noMic");$("mic").textContent=t("voiceStart");setBusy(false);}
  });
}
async function speakLocal(text,audioEl,noteEl){
  if(!text)return;
  noteEl.hidden=false;noteEl.textContent=t("voiceWorking");atom("speaking");
  try{
    const r=await fetch("/api/live/speak",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify({text})});
    if(!r.ok)throw Error("tts");
    if(audioEl.dataset.url){URL.revokeObjectURL(audioEl.dataset.url);delete audioEl.dataset.url;}
    const url=URL.createObjectURL(await r.blob());audioEl.dataset.url=url;audioEl.src=url;audioEl.hidden=false;
    audioEl.onended=()=>{URL.revokeObjectURL(url);delete audioEl.dataset.url;atom("completed");noteEl.textContent=t("completed");};
    noteEl.textContent=t("voiceReady");
    try{await audioEl.play();}catch(_){noteEl.textContent=t("ttsPressPlay");}
  }catch(_){atom("completed");noteEl.textContent=t("ttsUnavailable");}
}
$("askForm").addEventListener("submit",run);
$("prompt").addEventListener("input",updateCount);
$("prompt").addEventListener("keydown",event=>{if(event.key==="Enter"&&!event.shiftKey){event.preventDefault();$("askForm").requestSubmit();}});
document.querySelectorAll("[data-example]").forEach(button=>button.addEventListener("click",()=>{
  $("prompt").value=examples[lang][button.dataset.example];updateCount();$("prompt").focus();
}));
$("language").addEventListener("click",()=>{lang=lang==="es"?"en":"es";setLanguage();});
$("useMemory").addEventListener("change",()=>note($("useMemory").checked?"memoryOn":"memoryOff"));
$("newChat").addEventListener("click",resetConversation);
$("logout").addEventListener("click",async()=>{
  if(!identity.authenticated)return;
  try{
    const data=await request("/api/auth/logout",{method:"POST"});
    identity=data.identity||{authenticated:false,configured:identity.configured,user:null};
    $("useMemory").checked=false;renderIdentity();note("identityLoggedOut");
  }catch(_){}
});
async function boot(){
  loadSettings();setupSceneMotion();setupParticles();setupFileUpload();setupSettings();
  setLanguage();await setupSpeech();setBusy(false);
  try{
    const session=await request("/api/live/session");
    models=session.models||[];fileLimits=session.file_limits||fileLimits;
    $("fileInput").accept=fileLimits.accept||"";
    identity=session.identity||identity;
    capabilities=session.capabilities||capabilities;
    if(capabilities.surface==="judge"){$("login").hidden=true;}
    ready=true;setBusy(false);
    document.body.classList.add("ready");renderModels();renderIdentity();applyMotion();status("idle");
    if(new URLSearchParams(location.search).get("login")==="failed"){
      note("loginFailed");history.replaceState({},"","/");
    }
  }catch(_){status("network",true);}
}
boot();
