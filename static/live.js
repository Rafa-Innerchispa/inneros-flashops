"use strict";
const $=id=>document.getElementById(id);
let lang="es", busy=false, ready=false, result=null, elapsedTimer=null, mic=null;
let identity={authenticated:false,configured:false,user:null};
let recorder=null, mediaStream=null, chunks=[], recordingStarted=0, recording=false, playbackUrl=null;
const strings={
 es:{evidence:"Evidencia",localIdentity:"RALFI IA · VOZ Y TEXTO · MOTOR LOCAL",title:"¿Qué <em>resolvemos</em> hoy?",lead:"Habla o escribe. Ralfi IA te ayuda con Qwen en nuestros servidores.",promptLabel:"Tu pregunta",ask:"Consultar",exampleAlert:"Entender una alerta",examplePlan:"Preparar un plan",exampleExplain:"Explicar algo difícil",connecting:"Conectando con Ralfi IA…",answer:"Respuesta de Ralfi IA",truncated:"Respuesta limitada para proteger los recursos de esta demo pública.",read:"Escuchar respuesta",copy:"Copiar",trace:"Ver ejecución y medidas reales",traceNote:"Medido en esta consulta. No es una reproducción ni una garantía de rendimiento. El gasto de proveedor local excluye energía, hardware y operación.",privacy:"No pegues secretos ni datos personales. La voz se transcribe en nuestro Whisper local. El contexto privado solo se consulta tras iniciar sesión y marcarlo expresamente; esta interfaz no ejecuta comandos ni cambios.",source:"Código y límites ↗",inputNode:"Voz y texto",checkNode:"Verificación",idle:"Listo para consultar · Solo IA local",sending:"Enviando tu pregunta…",accepted:"Petición aceptada por el servidor",transcribing:"Transcribiendo tu voz en Whisper local…",memory:"Buscando contexto con tu permiso de InnerOS…",inference:"Ralfi IA está respondiendo con Qwen local…",validated:"Respuesta no vacía verificada",completed:"Respuesta recibida · Consulta local completada",failed:"El modelo local no respondió. No se llamó a la nube.",authenticated_context_unavailable:"No se pudo leer la memoria autenticada. No se envió ninguna pregunta al modelo.",network:"No se pudo completar la conexión. No reenviaremos tu pregunta automáticamente.",local_model_busy:"El modelo está atendiendo otra consulta. Inténtalo en un momento.",rate_limit:"Límite de 3 solicitudes por minuto. Espera antes de volver a intentar.",local_demo_quota:"Se alcanzó el cupo de esta demo local. No se habilitó ningún proveedor de pago.",session_required:"La sesión expiró. Recarga la página.",capacity:"La demo está ocupada. Prueba más tarde.",prompt_length:"Escribe una pregunta de hasta 1000 caracteres.",copied:"Respuesta copiada.",micUnavailable:"La grabación no está disponible aquí. Usa HTTPS y un navegador actualizado.",micNotice:"Grabación local en tu navegador. El audio se envía a nuestro Whisper solo al detener.",listening:"Grabando… pulsa Detener cuando termines",transcribing:"Transcribiendo…",noMic:"No se pudo usar el micrófono. Revisa el permiso del sitio.",draftReady:"Transcripción lista. Revisa el texto antes de consultar.",tooLong:"La consulta sigue pendiente. Recarga antes de iniciar otra; no se reenvió automáticamente.",tokenLabel:"Tokens de salida",latencyLabel:"Tiempo de inferencia",speedLabel:"Tokens / segundo",spendLabel:"Proveedor local",cloudLabel:"Llamadas a nube",placeholder:"Escribe o pulsa Voz para hablar…",ttsUnavailable:"No se pudo obtener la voz local. Puedes leer el texto.",ttsPlaying:"Ralfi IA está hablando…",identityAnon:"Modo público: sin memoria ni identidad. Consultas generales con Qwen local.",identityLogin:"Entrar con InnerOS",identityReady:"Sesión InnerOS: {name}. Puedes marcar Memoria InnerOS para consultar contexto autorizado.",identityLoggedOut:"Sesión cerrada. La memoria privada quedó bloqueada.",identityUnavailable:"El acceso InnerOS no está disponible ahora. La consulta general sigue funcionando sin memoria.",memoryLogin:"Inicia sesión con InnerOS para habilitar la consulta de memoria.",memoryNeed:"Tu sesión no tiene permiso de lectura de memoria.",memoryOn:"Memoria InnerOS activada para esta pregunta (lectura autorizada).",memoryOff:"Memoria InnerOS desactivada: consulta general.",memorySources:"Fuentes de memoria consultadas",memoryNone:"No se encontraron recuerdos relevantes; respondo sin inventar contexto.",recordingStop:"Detener",voiceStart:"Voz",autoVoice:"Responder también con voz local",voiceReply:"Responder con voz",voiceWorking:"Preparando voz local…",voiceReady:"Voz local lista. Reproduciendo…",loginFailed:"No se pudo iniciar sesión con InnerOS. No se concedió acceso a memoria.",micTooShort:"La grabación fue demasiado corta. Mantén pulsado y vuelve a intentar.",transcribeError:"No se pudo transcribir el audio. Puedes escribir tu pregunta."},
 en:{evidence:"Evidence",localIdentity:"RALFI IA · VOICE AND TEXT · LOCAL ENGINE",title:"What shall we <em>solve</em> today?",lead:"Speak or type. Ralfi IA helps using Qwen on our own servers.",promptLabel:"Your question",ask:"Ask now",exampleAlert:"Understand an alert",examplePlan:"Prepare a plan",exampleExplain:"Explain something difficult",connecting:"Connecting to Ralfi IA…",answer:"Ralfi IA response",truncated:"Output capped to protect this public demo's resources.",read:"Read aloud",copy:"Copy",trace:"Inspect actual execution and measurements",traceNote:"Measured for this request. Not a replay or a performance guarantee. Local provider spend excludes hardware, power and operations.",privacy:"Do not paste secrets or personal data. Voice is transcribed on our local Whisper. Private context is read only after sign-in and explicit selection; this interface executes no commands or changes.",source:"Source & limitations ↗",inputNode:"Voice & text",checkNode:"Validation",idle:"Ready for your question · Local AI only",sending:"Sending your question…",accepted:"Request accepted by the server",transcribing:"Transcribing your voice with local Whisper…",memory:"Searching context with your InnerOS permission…",inference:"Ralfi IA is responding with local Qwen…",validated:"Non-empty output validated",completed:"Response received · Local request completed",failed:"Local model did not respond. No cloud fallback was called.",authenticated_context_unavailable:"Authenticated memory could not be read. No question was sent to the model.",network:"The connection did not complete. Your request will not be sent again automatically.",local_model_busy:"The local model is serving another request. Try again shortly.",rate_limit:"Three requests per minute. Please wait before trying again.",local_demo_quota:"This local demo's quota was reached. No paid provider was enabled.",session_required:"Session expired. Reload this page.",capacity:"The demo is busy. Please try later.",prompt_length:"Enter a question of up to 1000 characters.",copied:"Response copied.",micUnavailable:"Recording is unavailable here. Use HTTPS and a current browser.",micNotice:"Local browser recording. Audio goes to our Whisper only after you stop.",listening:"Recording… press Stop when done",transcribing:"Transcribing…",noMic:"Microphone unavailable. Check this site's permission.",draftReady:"Transcript ready. Review before asking.",tooLong:"This request is still pending. Reload before starting another; it was not automatically resent.",tokenLabel:"Output tokens",latencyLabel:"Inference time",speedLabel:"Tokens / second",spendLabel:"Local provider",cloudLabel:"Cloud calls",placeholder:"Type or press Voice to speak…",ttsUnavailable:"Local voice could not be prepared. You can still read the text.",ttsPlaying:"Ralfi IA is speaking…",identityAnon:"Public mode: no memory or identity. General questions with local Qwen.",identityLogin:"Sign in with InnerOS",identityReady:"InnerOS session: {name}. You may check InnerOS memory for authorized context.",identityLoggedOut:"Signed out. Private memory is locked again.",identityUnavailable:"InnerOS sign-in is unavailable now. General questions still work without memory.",memoryLogin:"Sign in with InnerOS to enable memory lookup.",memoryNeed:"Your session does not have memory read permission.",memoryOn:"InnerOS memory enabled for this question (authorized read).",memoryOff:"InnerOS memory off: general question.",memorySources:"Memory sources consulted",memoryNone:"No relevant memories found; answering without invented context.",recordingStop:"Stop",voiceStart:"Voice",autoVoice:"Also reply with local voice",voiceReply:"Reply with voice",voiceWorking:"Preparing local voice…",voiceReady:"Local voice ready. Playing…",loginFailed:"InnerOS sign-in failed. No memory access was granted.",micTooShort:"Recording was too short. Press and try again.",transcribeError:"Audio transcription failed. You can type your question."}
};
const examples={
 es:{alert:"Recibí una alerta de CPU alta en un servidor. Ayúdame a entender las posibles causas y dame 3 pasos de revisión. No ejecutes cambios.",plan:"Prepara un plan breve para revisar la salud de un servidor antes de una demostración, sin ejecutar nada.",explain:"Explícame con un ejemplo sencillo cuándo conviene usar IA local y cuándo conviene una API en la nube."},
 en:{alert:"I received a high CPU alert on a server. Explain possible causes and give three review steps. Do not execute changes.",plan:"Prepare a short checklist to review a server before a demonstration. Do not execute anything.",explain:"Explain with a simple example when local AI is useful and when a cloud API is useful."}
};
const t=key=>strings[lang][key]||key;
function status(key,isError=false){
 $("status").textContent=t(key);
 $("statusLight").className="status-light"+(isError?" error":busy?" active":"");
}
function atom(stage){
 const active=["sending","accepted","memory","inference","listening","transcribing","speaking"].includes(stage);
 $("atom").className="atom "+(active?"processing":stage==="completed"?"completed":stage==="failed"?"failed":"");
 $("atom").dataset.stage=stage;
}
async function request(path,options={}){
 const r=await fetch(path,{cache:"no-store",credentials:"same-origin",...options});
 const d=await r.json();
 if(!r.ok){const e=new Error(d.error||"network");e.code=d.error||"network";throw e;}
 return d;
}
function metrics(task){
 const r=task.result;
 if(!r)return;
 const list=[[r.tokens_out,"tokenLabel"],[(r.latency_ms/1000).toFixed(2)+" s","latencyLabel"],[r.tokens_per_second,"speedLabel"],["$"+r.provider_spend_usd,"spendLabel"],[r.provider_calls_cloud,"cloudLabel"]];
 $("measurements").replaceChildren(...list.map(([value,key])=>{
  const div=document.createElement("div"),strong=document.createElement("strong"),small=document.createElement("small");
  strong.textContent=value;small.textContent=t(key);div.append(strong,small);return div;
 }));
 $("events").replaceChildren(...task.events.map(event=>{
  const li=document.createElement("li"),span=document.createElement("span");
  li.append(document.createTextNode(t(event.stage)));span.textContent="+"+event.at_ms+" ms";li.append(span);return li;
 }));
 const backend=r.memory_backend, sources=r.memory_sources||[];
 $("memorySources").hidden=!backend||!sources.length;
 $("memorySources").replaceChildren(...sources.map(source=>{
  const li=document.createElement("li"),strong=document.createElement("strong");
  strong.textContent=String(source.title||source.id||"—").slice(0,100);
  li.append(strong);
  if(source.id)li.append(document.createTextNode(" · "+String(source.id).slice(0,80)));
  return li;
 }));
}
function setBusy(value){
 busy=value;$("submit").disabled=value||!ready;$("prompt").disabled=value;
 document.querySelectorAll("[data-example]").forEach(b=>b.disabled=value);
 $("mic").disabled=value||!mic;
 $("logout").disabled=value;
 $("useMemory").disabled=value||!identity.authenticated;
}
async function run(event){
 event.preventDefault();
 const prompt=$("prompt").value.trim();if(!prompt||busy||!ready||recording)return;
 setBusy(true);result=null;$("answer").hidden=true;$("trace").open=false;$("playback").hidden=true;$("playback").removeAttribute("src");$("memorySources").hidden=true;$("voiceNote").hidden=true;
 status("sending");atom("sending");let start=Date.now();
 clearInterval(elapsedTimer);
 elapsedTimer=setInterval(()=>{$("elapsed").textContent=((Date.now()-start)/1000).toFixed(1)+" s";},100);
 try{
  let task=await request("/api/live/tasks",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({prompt,language:lang,with_memory:$("useMemory").checked})});
  atom(task.status);status(task.status);
  let polls=0;
  while(task.status==="accepted"||task.status==="inference"||task.status==="memory"){
   if(++polls>120)throw new Error("tooLong");
   await new Promise(resolve=>setTimeout(resolve,500));
   task=await request("/api/live/tasks/"+encodeURIComponent(task.id));atom(task.status);status(task.status);
  }
  if(task.status!=="completed"||!task.result){status("failed",true);atom("failed");return;}
  result=task;$("response").textContent=task.result.text;
  $("answer").dataset.taskId=task.id;$("answer").hidden=false;
  $("truncated").hidden=!task.result.truncated;
  $("resultBadge").textContent="Qwen · "+new Date(task.created_at).toLocaleTimeString(lang==="es"?"es-EC":"en-US");
  metrics(task);status("completed");atom("completed");
  if(result.result.memory_backend && !(result.result.memory_sources||[]).length){$("voiceNote").hidden=false;$("voiceNote").textContent=t("memoryNone");}
  if($("autoVoice").checked)await speakLocal();
 }catch(e){status(e.code&&strings[lang][e.code]?e.code:e.message==="tooLong"?"tooLong":"network",true);atom("failed");}
 finally{clearInterval(elapsedTimer);setBusy(false);$("prompt").focus();}
}
function setLanguage(){
 document.documentElement.lang=lang;$("language").textContent=lang==="es"?"EN":"ES";
 document.querySelectorAll("[data-t]").forEach(el=>{el.innerHTML=t(el.dataset.t);});
 $("prompt").placeholder=t("placeholder");
 if(!busy)status(result?"completed":ready?"idle":"connecting");
 if(result)metrics(result);
 renderIdentity();
}
function renderIdentity(){
 const on=identity.authenticated, user=identity.user;
 $("login").hidden=!identity.configured||on;
 $("login").textContent=t("identityLogin");
 $("identityState").textContent=on?user.name:"Demo";
 $("logout").hidden=!on;
 $("useMemory").disabled=!on||busy;
 if(!on)$("useMemory").checked=false;
 $("identityNote").textContent=on?(user.memory_allowed?t("identityReady").replace("{name}",user.name):t("memoryNeed")):
  identity.configured?t("identityAnon"):t("identityUnavailable");
 $("useMemory").title=on?(user.memory_allowed?t("memoryOn"):t("memoryNeed")):t("memoryLogin");
}
function stopTracks(){if(mediaStream){mediaStream.getTracks().forEach(track=>track.stop());mediaStream=null;}}
async function transcribe(){
 $("voiceNote").hidden=false;$("voiceNote").textContent=t("transcribing");atom("transcribing");
 try{
  const blob=new Blob(chunks,{type:recorder.mimeType||"audio/webm"});
  if(blob.size<1500)throw new Error("micTooShort");
  const res=await request("/api/live/transcribe",{method:"POST",headers:{"Content-Type":blob.type},body:blob});
  $("prompt").value=res.text;$("prompt").dispatchEvent(new Event("input"));
  $("voiceNote").textContent=t("draftReady");atom("idle");$("prompt").focus();
 }catch(e){
  const key=e.message==="micTooShort"?"micTooShort":(e.code&&strings[lang][e.code]?e.code:"transcribeError");
  atom("idle");$("voiceNote").textContent=t(key);
 }
 finally{setBusy(false);}
}
async function stopRecording(){
 if(!recorder||recorder.state==="inactive")return;
 const duration=performance.now()-recordingStarted;
 recorder.stop();stopTracks();setBusy(true);
 recording=false;
 if(duration<300){chunks=[];$("voiceNote").textContent=t("micTooShort");atom("idle");setBusy(false);return;}
 await transcribe();
}
async function setupSpeech(){
 const supported=!!(navigator.mediaDevices?.getUserMedia&&window.MediaRecorder&&window.isSecureContext);
 if(!supported){$("mic").disabled=true;return;}
 mic=true;
 $("mic").addEventListener("click",async()=>{
  if(recorder&&recorder.state==="recording"){await stopRecording();return;}
  if(busy)return;
  $("voiceNote").hidden=false;$("voiceNote").textContent=t("micNotice");
  try{
   mediaStream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1}});
   chunks=[];const types=["audio/webm;codecs=opus","audio/mp4","audio/ogg;codecs=opus","audio/webm"];
   const mime=types.find(type=>MediaRecorder.isTypeSupported(type))||"";
   recorder=mime?new MediaRecorder(mediaStream,{mimeType:mime}):new MediaRecorder(mediaStream);
   recorder.ondataavailable=event=>{if(event.data.size)chunks.push(event.data);};
  recorder.onstop=()=>{$("mic").textContent=t("voiceStart");$("mic").classList.remove("listening");};
  recorder.onerror=()=>{$("voiceNote").textContent=t("transcribeError");atom("idle");stopTracks();recording=false;setBusy(false);};
   recorder.start(250);recordingStarted=performance.now();recording=true;$("submit").disabled=true;atom("listening");
   $("mic").classList.add("listening");$("mic").textContent=t("recordingStop");$("voiceNote").textContent=t("listening");
   window.speechSynthesis?.cancel();
  }catch(_){stopTracks();recording=false;atom("idle");$("voiceNote").textContent=t("noMic");$("mic").textContent=t("voiceStart");setBusy(false);}
 });
}
async function speakLocal(){
 if(!result)return;
 if(playbackUrl){URL.revokeObjectURL(playbackUrl);playbackUrl=null;}
 $("playback").hidden=true;$("playback").removeAttribute("src");
 $("voiceNote").hidden=false;$("voiceNote").textContent=t("voiceWorking");atom("speaking");
 try{
  const r=await fetch("/api/live/speak",{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify({text:result.result.text})});
  if(!r.ok)throw Error("tts");
  playbackUrl=URL.createObjectURL(await r.blob());$("playback").src=playbackUrl;$("playback").hidden=false;
  $("playback").onended=()=>{URL.revokeObjectURL(playbackUrl);playbackUrl=null;atom("completed");$("voiceNote").textContent=t("completed");};
  $("voiceNote").textContent=t("voiceReady");await $("playback").play();
 }catch(_){atom("completed");$("voiceNote").textContent=t("ttsUnavailable");}
}
$("askForm").addEventListener("submit",run);
$("prompt").addEventListener("input",()=>{$("count").textContent=$("prompt").value.length+" / 1000";});
$("prompt").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();$("askForm").requestSubmit();}});
document.querySelectorAll("[data-example]").forEach(button=>button.addEventListener("click",()=>{
 $("prompt").value=examples[lang][button.dataset.example];$("prompt").dispatchEvent(new Event("input"));$("prompt").focus();
}));
$("language").addEventListener("click",()=>{lang=lang==="es"?"en":"es";setLanguage();});
$("read").addEventListener("click",()=>{speakLocal();});
$("useMemory").addEventListener("change",()=>{$("voiceNote").hidden=false;$("voiceNote").textContent=t($("useMemory").checked?"memoryOn":"memoryOff");});
$("logout").addEventListener("click",async()=>{
 if(!identity.authenticated)return;
 try{const d=await request("/api/auth/logout",{method:"POST"});identity=d.identity||{authenticated:false,configured:identity.configured,user:null};$("useMemory").checked=false;result=null;$("answer").hidden=true;$("voiceNote").hidden=false;$("voiceNote").textContent=t("identityLoggedOut");renderIdentity();}catch(_){}
});
$("copy").addEventListener("click",async()=>{if(result){try{await navigator.clipboard.writeText(result.result.text);status("copied");}catch(_){}}});
async function boot(){
 setLanguage();await setupSpeech();setBusy(false);
 try{const session=await request("/api/live/session");identity=session.identity||identity;ready=true;setBusy(false);document.body.classList.add("ready");renderIdentity();status("idle");
  if(new URLSearchParams(location.search).get("login")==="failed"){$("voiceNote").hidden=false;$("voiceNote").textContent=t("loginFailed");history.replaceState({},"","/");}}
 catch(_){status("network",true);}
}
boot();
