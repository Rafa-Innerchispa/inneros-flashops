"use strict";
const $=id=>document.getElementById(id);
let language="en", scenario="incident", step=0;
const source="https://github.com/Rafa-Innerchispa/inneros-flashops/blob/main/docs/MEASURED_EVIDENCE.md";
// These are edited summaries of the referenced archived measurements, NOT live
// telemetry, newly executed model output, or a fictional autonomous-agent feed.
const cases={
 incident:{
  en:[
   {name:"Observe",title:"One host. A real CPU incident.",body:"On 15 December 2026, a bounded fault on an isolated demo host raised CPU usage to 87.9%. FlashOps collected host signals for review.",metrics:[["87.9%","CPU before recovery"]],evidence:"Historical AMD run, 15 December, 06:33 UTC. The reversible fault was deliberately injected for testing. This page does not inject anything.",next:"See the AI assessment"},
   {name:"Understand",title:"An explanation. Not an automatic command.",body:"Local Qwen correlated the recorded signals and returned a hypothesis with four evidence items. Its confidence was self-reported, not calibrated.",metrics:[["2.44 s","Recorded local correlation"],["64.3","Output tokens / second"]],evidence:"Local model: Qwen3-Coder-30B-A3B-Instruct-AWQ via vLLM. Approval receipt: 3fdf5801cc8c6da6. Raw host identity remains private.",next:"Review the approval"},
   {name:"Review",title:"The human stays in the loop.",body:"A human approved the current snapshot. Only then could the bounded remediation stop the test processes and remove the test file. AI text alone did not authorize a change.",metrics:[["Human","Approval required"]],evidence:"Recorded approval at 06:33:47 UTC. The service enforces this gate on the server, not just in the interface. This button only advances a replay; it grants no new approval.",next:"See the measured outcome"},
   {name:"Verify",title:"Recovery, measured.",body:"The recorded remediation stopped 14 marked test processes and removed the test file. FlashOps re-read the host and recorded verified recovery.",metrics:[["87.9 → 0.4%","CPU before → after"],["+1.0 GB","Free disk space"]],evidence:"Remediation receipt 1cb02dbc73d1f1b4 at 06:33:52 UTC. Free disk: 199.8 → 200.8 GB; verified: true. These are one demo run's results, not a production SLA. Earlier runs also recorded verification failures.",next:"Explore cloud cost control"}
  ],
  es:[
   {name:"Observar",title:"Un servidor. Un incidente real de CPU.",body:"El 15 de diciembre de 2026, una falla acotada en un servidor de demostración elevó el uso de CPU al 87,9%. FlashOps recogió las señales para revisarlas.",metrics:[["87,9%","CPU antes de recuperar"]],evidence:"Caso histórico AMD, 15 de diciembre, 06:33 UTC. La falla reversible se inyectó deliberadamente para la prueba. Esta página no inyecta nada.",next:"Ver el análisis de IA"},
   {name:"Entender",title:"Una explicación. No una orden automática.",body:"Qwen local relacionó las señales y devolvió una hipótesis con cuatro evidencias. La confianza fue declarada por el modelo; no está calibrada.",metrics:[["2,44 s","Análisis local registrado"],["64,3","Tokens de salida / segundo"]],evidence:"Modelo local Qwen3-Coder-30B-A3B-Instruct-AWQ vía vLLM. Comprobante de aprobación: 3fdf5801cc8c6da6. La identidad del servidor sigue siendo privada.",next:"Revisar la aprobación"},
   {name:"Revisar",title:"La decisión sigue siendo humana.",body:"Una persona aprobó la captura de estado. Solo entonces pudo ejecutarse la corrección acotada: detener los procesos de prueba y retirar el archivo de prueba. El texto de la IA no autorizó cambios por sí solo.",metrics:[["Humana","Aprobación requerida"]],evidence:"Aprobación archivada a las 06:33:47 UTC. El servicio exige este control en el servidor, no solo en la interfaz. Este botón avanza el recorrido; no concede una aprobación nueva.",next:"Ver el resultado medido"},
   {name:"Verificar",title:"Recuperación comprobada.",body:"La corrección registrada detuvo 14 procesos de prueba identificados y eliminó el archivo de prueba. FlashOps volvió a medir el servidor y registró la recuperación.",metrics:[["87,9 → 0,4%","CPU antes → después"],["+1,0 GB","Espacio liberado"]],evidence:"Comprobante 1cb02dbc73d1f1b4 a las 06:33:52 UTC. Disco libre: 199,8 → 200,8 GB; verified: true. Es una prueba, no un SLA de producción. También existen intentos previos con verificación fallida.",next:"Explorar el control de gasto"}
  ]
 },
 budget:{
  en:[
   {name:"Request",title:"Cloud requested. Control comes first.",body:"In the recorded 20 December check, an explicit Nexus request reached the router. The host did not have owner authorization or a Nexus key.",metrics:[["Nexus Auto","Requested cloud lane"]],evidence:"Source: evidence/live_amd_chat_20261220.json. Mode: nexus. This public replay does not call the router or any inference API.",next:"Inspect the guard"},
   {name:"Check",title:"Four checks. No silent detour.",body:"The cloud lane needs task opt-in, owner authorization, a server-side key and budget headroom. Missing authorization blocks it before a provider request.",metrics:[["Fail closed","Missing permission blocks execution"]],evidence:"Recorded denial: FLASHOPS_NEXUS_AUTHORIZED is not set. The application budget is an estimate-based guard, not a provider-enforced guarantee of zero overage.",next:"See the result"},
   {name:"Protect",title:"No cloud call was made.",body:"The request was marked failed, not done. No successful cloud response was invented and no paid provider call was made in this check.",metrics:[["0","Cloud calls"],["Failed","Honest task result"]],evidence:"The recorded task ops_ceb4fc050ec7 failed before any Nexus inference. Account-wide savings and list-price estimates are not treated as FlashOps-only cash savings.",next:"See local execution"},
   {name:"Continue",title:"Local intelligence remains useful.",body:"The separate local check in the same evidence file returned a real Qwen response on owned AMD hardware. Local provider spend was $0; hardware, power and operations are not free.",metrics:[["0.66 s","Recorded local reply"],["$0","Local provider spend"]],evidence:"Local reply: FLASHOPS_AMD_CHAT_OK; 6 output tokens. The $0.00296 avoided-value figure is a configurable estimate, not a bill or cash saved. Nexus is supported in code; this cloud check was intentionally blocked.",next:"Return to the incident"}
  ],
  es:[
   {name:"Solicitar",title:"Pides nube. El control va primero.",body:"En la prueba registrada del 20 de diciembre, una petición explícita de Nexus llegó al enrutador. Faltaban autorización del propietario y clave de Nexus.",metrics:[["Nexus Auto","Carril de nube solicitado"]],evidence:"Fuente: evidence/live_amd_chat_20261220.json. Modo: nexus. Este recorrido público no llama al enrutador ni a ninguna API de inferencia.",next:"Revisar los controles"},
   {name:"Comprobar",title:"Cuatro controles. Sin desvíos ocultos.",body:"El carril de nube requiere permiso de la tarea, autorización del propietario, clave en el servidor y presupuesto disponible. Sin autorización, se bloquea antes de llamar al proveedor.",metrics:[["Falla cerrada","Sin permiso no se ejecuta"]],evidence:"Rechazo registrado: FLASHOPS_NEXUS_AUTHORIZED is not set. El presupuesto es un control estimado de la aplicación, no una garantía de cobro cero del proveedor.",next:"Ver el resultado"},
   {name:"Proteger",title:"Cero llamadas a la nube.",body:"La tarea quedó como fallida, no completada. No se inventó una respuesta de nube exitosa ni se hizo una llamada de pago en esta prueba.",metrics:[["0","Llamadas a la nube"],["Fallida","Estado honesto de la tarea"]],evidence:"La tarea ops_ceb4fc050ec7 falló antes de cualquier inferencia Nexus. El ahorro general de la cuenta y sus estimaciones no se presentan como ahorro monetario exclusivo de FlashOps.",next:"Ver la ejecución local"},
   {name:"Continuar",title:"La inteligencia local sigue disponible.",body:"La prueba local separada, del mismo archivo, devolvió una respuesta real de Qwen en AMD propio. Gasto de proveedor local: $0. Hardware, energía y operación no son gratis.",metrics:[["0,66 s","Respuesta local registrada"],["$0","Gasto de proveedor local"]],evidence:"Respuesta: FLASHOPS_AMD_CHAT_OK; 6 tokens. El valor evitado de $0,00296 es una estimación configurable, no una factura. Nexus está implementado; esta comprobación de nube se bloqueó deliberadamente.",next:"Volver al incidente"}
  ]
 }
};
function render(){
 const items=cases[scenario][language], d=items[step];
 $("journey").replaceChildren(...items.map((item,i)=>{
  const li=document.createElement("li"),btn=document.createElement("button"),num=document.createElement("span");
  li.className=i===step?"active":"";
  btn.type="button";num.textContent=String(i+1).padStart(2,"0");btn.append(num,document.createTextNode(item.name));
  if(i===step)btn.setAttribute("aria-current","step");
  btn.addEventListener("click",()=>{step=i;render();});li.append(btn);return li;
 }));
 $("runType").textContent=scenario==="incident"?"AMD · 15 DEC 2026":"AMD · 20 DEC 2026";
 $("runKicker").textContent=`0${step+1} / ${d.name}`;
 $("runTitle").textContent=d.title;$("runBody").textContent=d.body;
 $("runMetrics").replaceChildren(...d.metrics.map(([value,label])=>{
  const div=document.createElement("div"),strong=document.createElement("strong"),small=document.createElement("small");
  strong.textContent=value;small.textContent=label;div.append(strong,small);return div;
 }));
 const p=document.createElement("p"),a=document.createElement("a");
 p.textContent=d.evidence;a.href=source;a.target="_blank";a.rel="noopener";a.textContent=language==="en"?"Open source evidence ↗":"Abrir evidencia fuente ↗";
 const p2=document.createElement("p");p2.append(a);$("runEvidence").replaceChildren(p,p2);$("evidenceDetails").open=false;
 $("next").textContent=d.next+"  →";
 $("caseIncident").setAttribute("aria-pressed",String(scenario==="incident"));$("caseBudget").setAttribute("aria-pressed",String(scenario==="budget"));
}
function selectCase(value){scenario=value;step=0;render();}
$("explore").addEventListener("click",()=>{$("experience").hidden=false;render();$("experience").scrollIntoView({behavior:"smooth",block:"start"});});
$("caseIncident").addEventListener("click",()=>selectCase("incident"));
$("caseBudget").addEventListener("click",()=>selectCase("budget"));
$("next").addEventListener("click",()=>{if(step<3){step++;render();}else selectCase(scenario==="incident"?"budget":"incident");});
$("reset").addEventListener("click",()=>{step=0;render();});
$("lang").addEventListener("click",()=>{
 language=language==="en"?"es":"en";document.documentElement.lang=language;
 document.querySelectorAll("[data-en]").forEach(el=>{el.innerHTML=el.dataset[language];});
 $("lang").textContent=language==="en"?"ES":"EN";$("lang").setAttribute("aria-label",language==="en"?"Cambiar a español":"Switch to English");render();
});
render();
