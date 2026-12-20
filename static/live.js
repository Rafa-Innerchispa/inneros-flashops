"use strict";
const $=id=>document.getElementById(id);
let lang="es", busy=false, ready=false, result=null, elapsedTimer=null, mic=null;
const strings={
 es:{evidence:"Evidencia",localIdentity:"IA LOCAL · CONSULTA REAL",title:"¿Qué <em>resolvemos</em> hoy?",lead:"Escribe una pregunta. Qwen responde desde nuestros servidores.",promptLabel:"Tu pregunta",ask:"Consultar",exampleAlert:"Entender una alerta",examplePlan:"Preparar un plan",exampleExplain:"Explicar algo difícil",connecting:"Conectando con el espacio local…",answer:"Respuesta local",truncated:"Respuesta limitada para proteger los recursos de esta demo pública.",read:"Escuchar respuesta",copy:"Copiar",trace:"Ver ejecución y medidas reales",traceNote:"Medido en esta consulta. No es una reproducción ni una garantía de rendimiento. El gasto de proveedor local excluye energía, hardware y operación.",privacy:"No pegues secretos ni datos personales. Consulta pública acotada: sin acceso a archivos, memoria de clientes ni ejecución de comandos. Nube y cobros externos desactivados. Respuesta retenida en memoria hasta 10 minutos.",source:"Código y límites ↗",inputNode:"Entrada",checkNode:"Verificación",idle:"Listo para consultar · Solo IA local",sending:"Enviando tu pregunta…",accepted:"Petición aceptada por el servidor",inference:"Qwen local está respondiendo…",validated:"Respuesta no vacía verificada",completed:"Respuesta recibida · Consulta local completada",failed:"El modelo local no respondió. No se llamó a la nube.",network:"No se pudo completar la conexión. No reenviaremos tu pregunta automáticamente.",local_model_busy:"El modelo está atendiendo otra consulta. Inténtalo en un momento.",rate_limit:"Límite de 3 consultas por minuto. Espera antes de volver a consultar.",local_demo_quota:"Se alcanzó el cupo de esta demo local. No se habilitó ningún proveedor de pago.",session_required:"La sesión expiró. Recarga la página.",capacity:"La demo está ocupada. Prueba más tarde.",prompt_length:"Escribe una pregunta de hasta 1000 caracteres.",copied:"Respuesta copiada.",micUnavailable:"El dictado no está disponible aquí. Puedes escribir tu pregunta.",micNotice:"El dictado puede usar servicios del navegador. Al terminar, revisa el texto y pulsa Consultar.",listening:"Escuchando…",noMic:"No se pudo usar el micrófono. Revisa el permiso de este sitio.",draftReady:"Dictado listo. Revisa antes de consultar.",ttsUnavailable:"Este navegador no ofrece lectura en voz alta.",tooLong:"La consulta sigue pendiente. Recarga antes de iniciar otra; no se reenvió automáticamente.",tokenLabel:"Tokens de salida",latencyLabel:"Tiempo de inferencia",speedLabel:"Tokens / segundo",spendLabel:"Proveedor local",cloudLabel:"Llamadas a nube",placeholder:"Cuéntame qué necesitas resolver…"},
 en:{evidence:"Evidence",localIdentity:"LOCAL AI · REAL REQUEST",title:"What shall we <em>solve</em> today?",lead:"Ask a question. Qwen replies from our own servers.",promptLabel:"Your question",ask:"Ask now",exampleAlert:"Understand an alert",examplePlan:"Prepare a plan",exampleExplain:"Explain something difficult",connecting:"Connecting to the local workspace…",answer:"Local response",truncated:"Output capped to protect this public demo's resources.",read:"Read aloud",copy:"Copy",trace:"Inspect actual execution and measurements",traceNote:"Measured for this request. Not a replay or a performance guarantee. Local provider spend excludes hardware, power and operations.",privacy:"Do not paste secrets or personal data. Bounded public demo: no file access, customer memory or command execution. Cloud and external paid providers are disabled. Response held in RAM for up to 10 minutes.",source:"Source & limitations ↗",inputNode:"Input",checkNode:"Validation",idle:"Ready for your question · Local AI only",sending:"Sending your question…",accepted:"Request accepted by the server",inference:"Local Qwen is responding…",validated:"Non-empty output validated",completed:"Response received · Local request completed",failed:"Local model did not respond. No cloud fallback was called.",network:"The connection did not complete. Your request will not be sent again automatically.",local_model_busy:"The local model is serving another request. Try again shortly.",rate_limit:"Three requests per minute. Please wait before trying again.",local_demo_quota:"This local demo's quota was reached. No paid provider was enabled.",session_required:"Session expired. Reload this page.",capacity:"The demo is busy. Please try later.",prompt_length:"Enter a question of up to 1000 characters.",copied:"Response copied.",micUnavailable:"Dictation is unavailable here. You can type your question.",micNotice:"Dictation may use browser speech services. Review the text before pressing Ask now.",listening:"Listening…",noMic:"Microphone unavailable. Check this site's permission.",draftReady:"Dictation ready. Review before sending.",ttsUnavailable:"This browser does not offer speech output.",tooLong:"This request is still pending. Reload before starting another; it was not automatically resent.",tokenLabel:"Output tokens",latencyLabel:"Inference time",speedLabel:"Tokens / second",spendLabel:"Local provider",cloudLabel:"Cloud calls",placeholder:"What would you like help with?"}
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
 $("atom").className="atom "+(stage==="accepted"||stage==="inference"?"processing":stage==="completed"?"completed":stage==="failed"?"failed":"");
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
}
function setBusy(value){
 busy=value;$("submit").disabled=value||!ready;$("prompt").disabled=value;
 document.querySelectorAll("[data-example]").forEach(b=>b.disabled=value);
 $("mic").disabled=value||!mic;
}
async function run(event){
 event.preventDefault();
 const prompt=$("prompt").value.trim();if(!prompt||busy||!ready)return;
 setBusy(true);result=null;$("answer").hidden=true;$("trace").open=false;
 status("sending");atom("sending");let start=Date.now();
 clearInterval(elapsedTimer);
 elapsedTimer=setInterval(()=>{$("elapsed").textContent=((Date.now()-start)/1000).toFixed(1)+" s";},100);
 try{
  let task=await request("/api/live/tasks",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({prompt,language:lang})});
  atom(task.status);status(task.status);
  let polls=0;
  while(task.status==="accepted"||task.status==="inference"){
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
 }catch(e){status(e.code&&strings[lang][e.code]?e.code:e.message==="tooLong"?"tooLong":"network",true);atom("failed");}
 finally{clearInterval(elapsedTimer);setBusy(false);$("prompt").focus();}
}
function setLanguage(){
 document.documentElement.lang=lang;$("language").textContent=lang==="es"?"EN":"ES";
 document.querySelectorAll("[data-t]").forEach(el=>{el.innerHTML=t(el.dataset.t);});
 $("prompt").placeholder=t("placeholder");
 if(!busy)status(result?"completed":ready?"idle":"connecting");
 if(result)metrics(result);
}
function setupSpeech(){
 const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
 if(!SR||!window.isSecureContext){$("mic").disabled=true;return;}
 mic=new SR();mic.interimResults=false;mic.continuous=false;
 mic.onstart=()=>{$("mic").classList.add("listening");$("voiceNote").textContent=t("listening");};
 mic.onend=()=>{$("mic").classList.remove("listening");$("voiceNote").textContent=t("draftReady");};
 mic.onerror=()=>{$("voiceNote").textContent=t("noMic");};
 mic.onresult=event=>{
  $("prompt").value=($("prompt").value+" "+event.results[0][0].transcript).trim().slice(0,1000);
  $("count").textContent=$("prompt").value.length+" / 1000";$("prompt").focus();
 };
 $("mic").addEventListener("click",()=>{
  $("voiceNote").hidden=false;$("voiceNote").textContent=t("micNotice");
  mic.lang=lang==="es"?"es-EC":"en-US";
  try{mic.start();}catch(_){}
 });
}
$("askForm").addEventListener("submit",run);
$("prompt").addEventListener("input",()=>{$("count").textContent=$("prompt").value.length+" / 1000";});
$("prompt").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();$("askForm").requestSubmit();}});
document.querySelectorAll("[data-example]").forEach(button=>button.addEventListener("click",()=>{
 $("prompt").value=examples[lang][button.dataset.example];$("prompt").dispatchEvent(new Event("input"));$("prompt").focus();
}));
$("language").addEventListener("click",()=>{lang=lang==="es"?"en":"es";setLanguage();});
$("read").addEventListener("click",()=>{
 if(!result)return;
 if(!window.speechSynthesis){status("ttsUnavailable",true);return;}
 window.speechSynthesis.cancel();
 const speech=new SpeechSynthesisUtterance(result.result.text);speech.lang=lang==="es"?"es-EC":"en-US";
 window.speechSynthesis.speak(speech);
});
$("copy").addEventListener("click",async()=>{if(result){try{await navigator.clipboard.writeText(result.result.text);status("copied");}catch(_){}}});
async function boot(){
 setLanguage();setupSpeech();setBusy(false);
 try{await request("/api/live/session");ready=true;setBusy(false);document.body.classList.add("ready");status("idle");}
 catch(_){status("network",true);}
}
boot();
