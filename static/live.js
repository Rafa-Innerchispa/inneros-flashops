"use strict";
const $=id=>document.getElementById(id);
let lang="en", busy=false, ready=false, elapsedTimer=null, mic=null;
let identity={authenticated:false,configured:false,user:null};
let models=[], selectedModel="auto", autoVoice=false, effectsPaused=false;
let persona={id:"ralphi-ia-v1",scope:"public",owner_profile:false,traits:[]};
let recorder=null, mediaStream=null, chunks=[], recordingStarted=0, recording=false;
let attachments=[], history=[], fileLimits={max_files:8,max_bytes:26214400,accept:""};
let capabilities={surface:"judge"}, conversationId=null;
let promptMax=1000;
let historyLimit={max_messages:6,max_chars:4000};
let projects=[], savedConversations=[], activeProjectId=null;
let invoiceCandidates={customers:[],items:[]}, invoicePreviewData=null;
let invoiceIdempotencyKey=null;

const strings={
  es:{
    evidence:"Evidencia",source:"Código y límites ↗",localIdentity:"RALFI IA · VOZ, TEXTO Y CONTEXTO",
    title:"Menos ruido. <br><em>Más claridad.</em>",lead:"Habla o escribe. Tu IA te ayuda a entender el problema y preparar el siguiente paso. Tú mantienes el control.",
    kicker:"INTELIGENCIA LOCAL. CONTROL HUMANO.",promptLabel:"Tu pregunta",placeholder:"Escribe o dicta una tarea…",ask:"Consultar",attach:"Adjuntar",
    exampleAlert:"Entender una alerta",examplePlan:"Preparar un plan",exampleExplain:"Explicar algo difícil",
    connecting:"Conectando con Ralfi IA…",idle:"Listo para consultar · Modelos locales",idleNexus:"Listo para consultar · Local + Nexus",sending:"Enviando tu pregunta…",
    accepted:"Petición aceptada por el servidor",transcribing:"Transcribiendo tu voz en Whisper local…",
    memory:"Buscando contexto con tu permiso de InnerOS…",inference:"Ralfi IA está respondiendo con un modelo local…",inferenceNexus:"Ralfi IA está respondiendo con Nexus…",
    validated:"Respuesta no vacía verificada",completed:"Respuesta recibida · Consulta local completada",completedNexus:"Respuesta recibida · Consulta Nexus completada",
    failed:"El modelo local no respondió. No se llamó a la nube.",authenticated_context_unavailable:"No se pudo leer la memoria autenticada. No se envió ninguna pregunta al modelo.",
    network:"No se pudo completar la conexión. No reenviaremos tu pregunta automáticamente.",local_model_busy:"El modelo está atendiendo otra consulta. Inténtalo en un momento.",
    rate_limit:"Límite de solicitudes alcanzado. Espera antes de volver a intentar.",local_demo_quota:"Se agotó el cupo gratuito de esta demo. Inicia sesión en Ralfi IA para continuar.",
    session_required:"La sesión expiró. Recarga la página.",capacity:"La demo está ocupada. Prueba más tarde.",prompt_length:"La pregunta es demasiado larga.",
    model_not_allowed:"Ese modelo no está permitido.",nexus_model_unavailable:"Nexus no respondió o el modelo no está disponible para esta cuenta.",nexus_quota:"Se alcanzó el límite mensual de Nexus de tu plan. Puedes seguir con un modelo local o ampliar tu plan.",history_limit:"La conversación es demasiado larga; inicia una nueva.",history_fields:"Historial de conversación inválido.",
    tenant_quota:"Se alcanzó el límite mensual de modelos locales de tu plan. Puedes ampliar tu plan o esperar al próximo periodo.",trial_daily_limit:"Ya usaste tu cupo diario de prueba. Vuelve mañana o conoce los planes de Ralfi IA.",entitlement_inactive:"Tu plan no está activo en este momento. Revisa tu suscripción o escríbenos para reactivarlo.",
    private_context_requires_local_model:"La memoria autorizada y los archivos adjuntos solo se procesan con modelos locales. Cambia a un modelo local o desactiva la memoria.",
    nexusMemoryOff:"Nexus no recibe memoria privada. Se desactivó Memoria InnerOS para esta consulta; si quieres incluirla, elige un modelo local.",
    memoryLocalModel:"Memoria InnerOS activada. Se eligió Automático local para mantener tus datos en servidores privados.",
    filesLocalModel:"Los archivos adjuntos solo se procesan con modelos locales. Se eligió Automático local.",
    mcp_requires_local_model:"Las herramientas InnerOS (MCP) solo se usan con modelos locales para proteger sus resultados.",
    nexusMcpOff:"Nexus no recibe resultados de herramientas InnerOS. Se desactivó MCP para esta consulta; usa un modelo local.",
    mcpLocalModel:"Herramientas InnerOS activadas. Se eligió Automático local para mantener los resultados en servidores privados.",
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
    mcpDisabled:"Las herramientas InnerOS están desactivadas por configuración del servidor (MCP).",
    mcpProvider:"MCP requiere una sesión InnerAuth (no Google) con permisos autorizados.",
    mcpOff:"Herramientas InnerOS desactivadas para esta pregunta.",
    identityAnon:"Modo público: sin memoria ni identidad. Consultas generales con modelos locales.",identityLogin:"Entrar con InnerOS",
    identityReady:"Sesión InnerOS: {name}. Puedes marcar Memoria InnerOS para consultar contexto autorizado.",
    identityLoggedOut:"Sesión cerrada. La memoria privada quedó bloqueada.",identityUnavailable:"El acceso InnerOS no está disponible ahora. La consulta general sigue funcionando sin memoria.",
    memoryLogin:"Inicia sesión con InnerOS para habilitar la consulta de memoria.",memoryNeed:"Tu sesión no tiene permiso de lectura de memoria.",
    memoryOn:"Memoria InnerOS activada para esta pregunta (lectura autorizada).",memoryOff:"Memoria InnerOS desactivada: consulta general.",
    memoryNone:"No se encontraron recuerdos relevantes; respondo sin inventar contexto.",loginFailed:"No se pudo iniciar sesión con InnerOS. No se concedió acceso a memoria.",
    you:"Tú",assistant:"Ralfi IA",defaultFilePrompt:"Analiza los archivos adjuntos y resume los puntos clave.",
    uploading:"Subiendo y extrayendo {name} localmente…",uploaded:"Archivo listo: {name}",uploadError:"No se pudo procesar el archivo. Prueba con PDF, DOCX, texto o código.",
    file_size:"El archivo supera el límite permitido.",file_type:"Tipo de archivo no permitido.",file_name:"Nombre de archivo inválido.",
    file_count:"Puedes adjuntar hasta 3 archivos.",file_not_found:"El archivo adjunto expiró. Vuelve a adjuntarlo.",local_file_unavailable:"No se pudo extraer el archivo localmente.",
    local_service_unavailable:"El servicio local no está disponible ahora.",local_voice_busy:"La voz local está ocupada. Inténtalo en un momento.",
    local_file_busy:"El extractor local está ocupado. Inténtalo en un momento.",
    settingsTitle:"Preferencias",modelLabel:"Modelo",modelHint:"Nexus Auto por defecto; el tenant admin puede elegir los modelos Nexus disponibles o modelos locales.",
    voiceSetting:"Responder con voz local",voiceSettingHint:"Piper sintetiza la respuesta en nuestros servidores.",
    effectsSetting:"Efectos 3D",effectsSettingHint:"Movimiento, profundidad y paralaje de la escena.",
    pauseEffects:"Pausar efectos",resumeEffects:"Activar efectos",
    settingsNote:"Texto, voz y archivos se procesan en servidores privados. Con Nexus, la pregunta general se envía a Fireworks; la memoria autenticada y los archivos adjuntos solo se usan con modelos locales.",
    googleLogin:"Entrar con Google",loginRequired:"Inicia sesión con InnerOS o Google para entrar a producción. Los invitados no acceden a información privada.",
    roleAdmin:"Admin",roleEmployee:"Empleado",roleGuest:"Invitado",
    filesTitle:"Archivos disponibles",filesEmpty:"No hay archivos asignados en tu tenant.",useFile:"Usar",filesLoadError:"No se pudieron cargar los archivos.",
    privacyNote:"Asistente en desarrollo · Las respuestas no ejecutan cambios por sí solas. Tú mantienes el control.",readToggle:"Leer respuestas",detailsBtn:"Detalles ↗",avatarYou:"TÚ",avatarAssistant:"RA",judgeNote:"Demo pública · Nexus Auto y modelos locales",
    outcomeTitle:"Mide el valor real de esta tarea",outcomeLabel:"Tarea o proceso",outcomeBefore:"Antes tardaba (min)",outcomeAfter:"Ahora tardo (min)",outcomeSave:"Guardar medición",outcomeSkip:"Omitir",outcomeSaved:"Guardado: {saved} min ahorrados ({percent}% más rápido).",outcomeInvalid:"Ingresa minutos entre 0 y 10080.",outcomeError:"No se pudo guardar la medición. Inténtalo de nuevo.",
    newChat:"Nueva conversación",personaEyebrow:"PERSONALIDAD ACTIVA",personaScopePublic:"PÚBLICA",personaScopeOwner:"FUNDADOR",
    personaBadgePublic:"Ralfi IA · voz directa, criterio de sistemas",personaBadgeOwner:"Ralfi IA · perfil fundador activo",
    personaDescPublic:"Voz curada: estratégica, directa, exigente con el detalle y centrada en evidencia.",
    personaDescOwner:"Voz pública + guía privada del fundador. Los detalles privados nunca se exponen.",
    quotaLoginCta:"Iniciar sesión en Ralfi IA →",
    invoiceBtn:"Facturar",invoiceTitle:"Facturación Contifico",invoiceHint:"Dicta o escribe la solicitud, revisa los datos y confirma. Primero se crea un borrador COT; la factura fiscal FAC queda bloqueada hasta aprobación explícita.",invoiceParse:"Interpretar dictado",invoiceSearch:"Buscar cliente y producto",invoiceCustomer:"Cliente",invoiceItem:"Producto o servicio",invoiceDescription:"Descripción",invoiceQuantity:"Cantidad",invoicePrice:"Precio unitario",invoiceIva:"IVA confirmado en Contifico",invoiceIvaSelect:"Selecciona tarifa confirmada…",invoiceTaxRequired:"Selecciona la tarifa IVA confirmada para este producto. La IA no la elige.",invoiceCustomerNoMatch:"No se encontró un cliente con ese nombre. Confirma el cliente destinatario o usa su RUC/cédula.",invoiceItemNoMatch:"No se encontró el producto. Revisa el nombre o ingresa el ID de Contifico.",invoiceNewCustomer:"Nuevo cliente",invoiceNewCustomerTitle:"Alta de cliente en Contifico",invoiceCustomerCreateHint:"Confirma los datos fiscales con una fuente oficial antes de guardar. Se comprobarán duplicados.",invoiceLegalName:"Razón social / nombre completo",invoiceTaxIdType:"Tipo de identificación",invoiceCedula:"Cédula",invoiceTaxId:"Cédula / RUC",invoiceEmail:"Correo",invoicePhone:"Teléfono",invoiceAddress:"Dirección",invoiceNewCustomerConfirm:"Confirmo que estos datos son correctos y autorizo crear el cliente en Contifico.",invoiceCreateCustomer:"Crear cliente",customer_confirmation_required:"Confirma expresamente el alta del cliente.",customer_tax_id_invalid:"Ingresa una cédula de 10 dígitos o un RUC de 13 dígitos.",customer_email_invalid:"El correo no tiene un formato válido.",duplicate_customer:"Contifico encontró un cliente existente con la misma identificación o correo. Revisa el resultado antes de continuar.",customer_create_incomplete:"Contifico no confirmó el ID del cliente. Busca por cédula/RUC antes de reintentar.",invoiceDocType:"Tipo de documento",invoicePreview:"Preparar borrador",invoiceConfirmLabel:"Confirmo que los datos son correctos",invoiceCreate:"Crear COT en Contifico",invoiceResult:"Resultado",invoiceCotOnly:"Modo seguro: solo borrador COT no fiscal.",invoiceFiscalBlocked:"FAC fiscal requiere aprobación del owner y bandera del servidor.",invoiceSelectCustomer:"Selecciona cliente…",invoiceSelectItem:"Selecciona producto…",invoiceNoPrompt:"Dicta o escribe primero la solicitud de factura.",invoiceParseError:"No se pudo interpretar la solicitud. Ajusta los campos manualmente.",invoiceSearchError:"No se pudo buscar en Contifico.",invoicePreviewError:"No se pudo preparar el borrador.",invoiceCreateError:"No se pudo crear el borrador en Contifico.",invoiceCreated:"Borrador COT creado en Contifico.",invoiceCustomerCreated:"Cliente creado en Contifico y seleccionado.",invoiceMeasureBefore:"Antes tardaba (min)",invoiceMeasureAfter:"Ahora tardo (min)",invoiceSaveOutcome:"Guardar medición",invoiceOutcomeSaved:"Medición de factura guardada.",invoiceOutcomeInvalid:"Ingresa minutos entre 0 y 10080.",invoiceOutcomeError:"No se pudo guardar la medición.",
    projectsBtn:"Proyectos",projectsTitle:"Proyectos y chats",projectNameLabel:"Nombre del proyecto",projectDescriptionLabel:"Descripción del proyecto",projectCreate:"Crear proyecto",activeProjectLabel:"Proyecto activo",projectNone:"Sin proyecto",projectsListTitle:"Mis proyectos",projectsEmpty:"Aún no hay proyectos en tu tenant.",chatsListTitle:"Chats guardados",chatsEmpty:"Aún no hay chats guardados.",projectsNote:"Los chats se guardan por usuario y tenant en SQLite. Un proyecto agrupa conversaciones y conserva su contexto.",projectCreated:"Proyecto creado y activado.",project_name:"Escribe un nombre para el proyecto.",project_not_found:"El proyecto ya no está disponible.",project_id:"Proyecto inválido.",conversationLoadError:"No se pudo cargar la conversación.",conversationsLoadError:"No se pudieron cargar los chats guardados.",projectsLoadError:"No se pudieron cargar los proyectos.",projectOpen:"Abrir",chatOpen:"Retomar",chatCurrent:"Actual",contextInfo:"Contexto: últimos {m} mensajes / {c} caracteres",historyRestored:"Conversación recuperada."
  },
  en:{
    evidence:"Evidence",source:"Source & limitations ↗",localIdentity:"RALFI IA · VOICE, TEXT AND CONTEXT",
    title:"Less noise. <br><em>More clarity.</em>",lead:"Speak or write. Your AI helps you understand the problem and prepare the next step. You stay in control.",
    kicker:"LOCAL INTELLIGENCE. HUMAN CONTROL.",promptLabel:"Your question",placeholder:"Type or dictate a task…",ask:"Ask now",attach:"Attach",
    exampleAlert:"Understand an alert",examplePlan:"Prepare a plan",exampleExplain:"Explain something difficult",
    connecting:"Connecting to Ralfi IA…",idle:"Ready for your question · Local models",idleNexus:"Ready · Local + Nexus",sending:"Sending your question…",
    accepted:"Request accepted by the server",transcribing:"Transcribing your voice with local Whisper…",
    memory:"Searching context with your InnerOS permission…",inference:"Ralfi IA is answering with a local model…",inferenceNexus:"Ralfi IA is answering through Nexus…",
    validated:"Non-empty output validated",completed:"Response received · Local request completed",completedNexus:"Response received · Nexus request completed",
    failed:"Local model did not respond. No cloud fallback was called.",authenticated_context_unavailable:"Authenticated memory could not be read. No question was sent to the model.",
    network:"The connection did not complete. Your request will not be sent again automatically.",local_model_busy:"The local model is serving another request. Try again shortly.",
    rate_limit:"Request limit reached. Please wait before trying again.",local_demo_quota:"This free demo quota is exhausted. Sign in to Ralfi IA to continue.",
    session_required:"Session expired. Reload this page.",capacity:"The demo is busy. Please try later.",prompt_length:"The question is too long.",
    model_not_allowed:"That model is not allowed.",nexus_model_unavailable:"Nexus did not respond or the model is unavailable for this account.",nexus_quota:"You reached your plan's monthly Nexus limit. Keep working with a local model or upgrade your plan.",history_limit:"This conversation is too long; start a new one.",history_fields:"Invalid conversation history.",
    tenant_quota:"You reached your plan's monthly local-model limit. Upgrade your plan or wait for the next period.",trial_daily_limit:"You used today's trial allowance. Come back tomorrow or explore Ralfi IA plans.",entitlement_inactive:"Your plan is not active right now. Check your subscription or contact us to reactivate it.",
    private_context_requires_local_model:"Authorized memory and attachments are processed only with local models. Switch to a local model or turn memory off.",
    nexusMemoryOff:"Nexus never receives private memory. InnerOS memory was turned off for this request; choose a local model if you want to include it.",
    memoryLocalModel:"InnerOS memory enabled. Local Auto was selected to keep your data on private servers.",
    filesLocalModel:"Attachments are processed only with local models. Local Auto was selected.",
    mcp_requires_local_model:"InnerOS tools (MCP) run only with local models to protect their results.",
    nexusMcpOff:"Nexus never receives InnerOS tool results. MCP was turned off for this request; use a local model.",
    mcpLocalModel:"InnerOS tools enabled. Local Auto was selected to keep results on private servers.",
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
    mcpDisabled:"InnerOS tools are disabled by server configuration (MCP).",
    mcpProvider:"MCP requires an InnerAuth session (not Google) with authorized permissions.",
    mcpOff:"InnerOS tools off for this question.",
    identityAnon:"Public mode: no memory or identity. General questions with local models.",identityLogin:"Sign in with InnerOS",
    identityReady:"InnerOS session: {name}. You may check InnerOS memory for authorized context.",
    identityLoggedOut:"Signed out. Private memory is locked again.",identityUnavailable:"InnerOS sign-in is unavailable now. General questions still work without memory.",
    memoryLogin:"Sign in with InnerOS to enable memory lookup.",memoryNeed:"Your session does not have memory read permission.",
    memoryOn:"InnerOS memory enabled for this question (authorized read).",memoryOff:"InnerOS memory off: general question.",
    memoryNone:"No relevant memories found; answering without invented context.",loginFailed:"InnerOS sign-in failed. No memory access was granted.",
    you:"You",assistant:"Ralfi IA",defaultFilePrompt:"Analyze the attached files and summarize the key points.",
    uploading:"Uploading and extracting {name} locally…",uploaded:"File ready: {name}",uploadError:"Could not process that file. Try PDF, DOCX, text or code.",
    file_size:"The file exceeds the allowed limit.",file_type:"File type not allowed.",file_name:"Invalid file name.",
    file_count:"You may attach up to 3 files.",file_not_found:"The attachment expired. Please attach it again.",local_file_unavailable:"The file could not be extracted locally.",
    local_service_unavailable:"The local service is unavailable right now.",local_voice_busy:"Local voice is busy. Try again shortly.",
    local_file_busy:"The local extractor is busy. Try again shortly.",
    settingsTitle:"Preferences",modelLabel:"Model",modelHint:"Nexus Auto by default; the admin tenant can select available Nexus models or local models.",
    voiceSetting:"Reply with local voice",voiceSettingHint:"Piper synthesizes the answer on our servers.",
    effectsSetting:"3D effects",effectsSettingHint:"Scene motion, depth and parallax.",
    pauseEffects:"Pause effects",resumeEffects:"Enable effects",
    settingsNote:"Text, voice and files are processed on private servers. With Nexus, a general question is sent to Fireworks; authorized memory and attachments are used only with local models.",
    googleLogin:"Sign in with Google",loginRequired:"Sign in with InnerOS or Google to enter production. Guests cannot access private information.",
    roleAdmin:"Admin",roleEmployee:"Employee",roleGuest:"Guest",
    filesTitle:"Available files",filesEmpty:"No files assigned in your tenant.",useFile:"Use",filesLoadError:"Could not load files.",
    privacyNote:"Assistant in development · Answers do not execute changes by themselves. You stay in control.",readToggle:"Read replies",detailsBtn:"Details ↗",avatarYou:"YOU",avatarAssistant:"RA",judgeNote:"Public demo · Nexus Auto and local models",
    outcomeTitle:"Measure the real value of this task",outcomeLabel:"Task or process",outcomeBefore:"Before it took (min)",outcomeAfter:"Now it takes (min)",outcomeSave:"Save measurement",outcomeSkip:"Skip",outcomeSaved:"Saved: {saved} min saved ({percent}% faster).",outcomeInvalid:"Enter minutes between 0 and 10080.",outcomeError:"Could not save the measurement. Try again.",
    newChat:"New conversation",personaEyebrow:"ACTIVE PERSONALITY",personaScopePublic:"PUBLIC",personaScopeOwner:"FOUNDER",
    personaBadgePublic:"Ralfi IA · direct voice, systems judgment",personaBadgeOwner:"Ralfi IA · active founder profile",
    personaDescPublic:"Curated voice: strategic, direct, detail-demanding and evidence-centered.",
    personaDescOwner:"Public voice + private founder guidance. Private details are never exposed.",
    quotaLoginCta:"Sign in to Ralfi IA →",
    invoiceBtn:"Invoice",invoiceTitle:"Contifico invoicing",invoiceHint:"Dictate or type the request, review the fields, and confirm. This first mode creates a non-fiscal COT draft; fiscal FAC remains blocked until explicit approval.",invoiceParse:"Interpret dictation",invoiceSearch:"Search customer and product",invoiceCustomer:"Customer",invoiceItem:"Product or service",invoiceDescription:"Description",invoiceQuantity:"Quantity",invoicePrice:"Unit price",invoiceIva:"VAT rate confirmed in Contifico",invoiceIvaSelect:"Select confirmed rate…",invoiceTaxRequired:"Select the VAT rate confirmed for this item. AI does not choose it.",invoiceCustomerNoMatch:"No customer found. Confirm the bill-to customer or search by RUC/ID.",invoiceItemNoMatch:"No product found. Check the name or enter the Contifico product ID.",invoiceNewCustomer:"New customer",invoiceNewCustomerTitle:"Add a customer to Contifico",invoiceCustomerCreateHint:"Verify tax details against an official source before saving. Duplicate checks run first.",invoiceLegalName:"Legal name / full name",invoiceTaxIdType:"Identification type",invoiceCedula:"National ID",invoiceTaxId:"National ID / RUC",invoiceEmail:"Email",invoicePhone:"Phone",invoiceAddress:"Address",invoiceNewCustomerConfirm:"I confirm these details are correct and authorize creating this customer in Contifico.",invoiceCreateCustomer:"Create customer",customer_confirmation_required:"Explicitly confirm customer creation.",customer_tax_id_invalid:"Enter a 10-digit national ID or 13-digit RUC.",customer_email_invalid:"Email format is invalid.",duplicate_customer:"Contifico found an existing customer with the same identification or email. Review it before continuing.",customer_create_incomplete:"Contifico did not confirm the customer ID. Search by ID before retrying.",invoiceDocType:"Document type",invoicePreview:"Prepare draft",invoiceConfirmLabel:"I confirm the data is correct",invoiceCreate:"Create COT in Contifico",invoiceResult:"Result",invoiceCotOnly:"Safe mode: non-fiscal COT draft only.",invoiceFiscalBlocked:"Fiscal FAC requires owner approval and the server flag.",invoiceSelectCustomer:"Select customer…",invoiceSelectItem:"Select product…",invoiceNoPrompt:"Dictate or type the invoice request first.",invoiceParseError:"Could not interpret the request. Adjust the fields manually.",invoiceSearchError:"Could not search Contifico.",invoicePreviewError:"Could not prepare the draft.",invoiceCreateError:"Could not create the Contifico draft.",invoiceCreated:"COT draft created in Contifico.",invoiceCustomerCreated:"Customer created in Contifico and selected.",invoiceMeasureBefore:"Before it took (min)",invoiceMeasureAfter:"Now it takes (min)",invoiceSaveOutcome:"Save measurement",invoiceOutcomeSaved:"Invoice measurement saved.",invoiceOutcomeInvalid:"Enter minutes between 0 and 10080.",invoiceOutcomeError:"Could not save the measurement.",
    projectsBtn:"Projects",projectsTitle:"Projects & chats",projectNameLabel:"Project name",projectDescriptionLabel:"Project description",projectCreate:"Create project",activeProjectLabel:"Active project",projectNone:"No project",projectsListTitle:"My projects",projectsEmpty:"No projects in your tenant yet.",chatsListTitle:"Saved chats",chatsEmpty:"No saved chats yet.",projectsNote:"Chats are stored per user and tenant in SQLite. A project groups conversations and keeps their context.",projectCreated:"Project created and activated.",project_name:"Enter a project name.",project_not_found:"That project is no longer available.",project_id:"Invalid project.",conversationLoadError:"Could not load the conversation.",conversationsLoadError:"Could not load saved chats.",projectsLoadError:"Could not load projects.",projectOpen:"Open",chatOpen:"Resume",chatCurrent:"Current",contextInfo:"Context: last {m} messages / {c} characters",historyRestored:"Conversation restored."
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
    const savedLang=localStorage.getItem("ralfi.lang");
    if(savedLang==="en"||savedLang==="es")lang=savedLang;
  }catch(_){}
  if(!localStorage.getItem("ralfi.settings")&&window.matchMedia?.("(prefers-reduced-motion: reduce)").matches)effectsPaused=true;
}
function applyMotion(){
  document.documentElement.classList.toggle("motion-paused",effectsPaused);
  document.documentElement.dataset.effects=effectsPaused?"paused":"running";
  const label=t(effectsPaused?"resumeEffects":"pauseEffects");
  if($("motionToggle"))$("motionToggle").textContent=label;
  $("settingsMotion").textContent=label;
}
function setEffectsPaused(value){effectsPaused=!!value;saveSettings();applyMotion();}
function status(key,isError=false){
  const actual=key==="inference"&&isNexusSelected()?"inferenceNexus":key==="completed"&&isNexusSelected()?"completedNexus":key;
  $("status").textContent=t(actual);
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
function updateCount(){$("count").textContent=$("prompt").value.length+" / "+promptMax;}
function isNexusSelected(){return models.some(m=>m.id===selectedModel&&m.provider==="nexus");}
function renderPersona(){
  const owner=!!persona.owner_profile;
  $("personaBadgeText").textContent=t(owner?"personaBadgeOwner":"personaBadgePublic");
  $("personaScope").textContent=t(owner?"personaScopeOwner":"personaScopePublic");
  $("personaDescription").textContent=t(owner?"personaDescOwner":"personaDescPublic");
  const traits=Array.isArray(persona.traits)?persona.traits:[];
  $("personaTraits").replaceChildren(...traits.map(item=>h("span","",item)));
}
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
  $("autoVoiceInline").checked=autoVoice;
}
function setModel(value){
  selectedModel=value;saveSettings();
  if(isNexusSelected()&&$("useMemory").checked){$("useMemory").checked=false;note("nexusMemoryOff");}
  if(isNexusSelected()&&$("useMcp").checked){$("useMcp").checked=false;note("nexusMcpOff");}
  if(isNexusSelected()&&attachments.length){selectedModel="auto";saveSettings();note("filesLocalModel");}
  renderModels();
}
function setAutoVoice(value){autoVoice=!!value;saveSettings();$("settingsAutoVoice").checked=autoVoice;$("autoVoiceInline").checked=autoVoice;}
function accessLocked(){return !!(capabilities.login_required&&!identity.authenticated);}
function renderIdentity(){
  const on=identity.authenticated,user=identity.user||{};
  const providers=identity.providers||{};
  $("login").hidden=on||!(providers.inneros||identity.configured);
  $("login").textContent=t("identityLogin");
  $("loginGoogle").hidden=on||!providers.google;
  $("loginGoogle").textContent=t("googleLogin");
  $("identityState").textContent=on?user.name:"Demo";
  $("logout").hidden=!on;
  $("projectsBtn").hidden=!(on&&capabilities.surface==="production"&&capabilities.persist_chats);
  $("useMemory").disabled=!on||busy||!user.memory_allowed;
  if(!on||!user.memory_allowed)$("useMemory").checked=false;
  const mcpOk=capabilities.mcp_inneros&&on&&user.mcp_allowed;
  $("mcpWrap").hidden=!capabilities.mcp_inneros;
  $("useMcp").disabled=!mcpOk||busy;
  if(!mcpOk)$("useMcp").checked=false;
  const invoiceOk=mcpOk&&capabilities.surface==="production";
  $("invoiceBtn").hidden=!invoiceOk;
  $("invoiceToolBtn").hidden=!invoiceOk;
  const roleLabel=user.role==="admin"?t("roleAdmin"):user.role==="employee"?t("roleEmployee"):t("roleGuest");
  if(capabilities.surface==="judge"){
    $("identityNote").textContent=t("judgeNote");
  }else if(accessLocked()){
    $("identityNote").textContent=t("loginRequired");
  }else if(on){
    $("identityNote").textContent=(user.memory_allowed?t("identityReady").replace("{name}",user.name):t("memoryNeed"))+
      " · "+roleLabel+(user.tenant_id?" · "+user.tenant_id:"");
  }else{
    $("identityNote").textContent=identity.configured?t("identityAnon"):t("identityUnavailable");
  }
  $("useMemory").title=on?(user.memory_allowed?t("memoryOn"):t("memoryNeed")):t("memoryLogin");
  $("useMcp").title=mcpOk?t("mcpOn"):(!on?t("mcpLogin"):(user.provider==="Google"?t("mcpProvider"):t("mcpDisabled")));
  setBusy(busy);
  if(on&&capabilities.surface==="production")loadFiles();
  else renderFiles([]);
  if(!on||capabilities.surface!=="production"){closeProjects();projects=[];savedConversations=[];renderProjects();renderConversations();}
}
function setBusy(value){
  busy=value;
  const locked=accessLocked();
  $("submit").disabled=value||!ready||locked;
  $("prompt").disabled=value||locked;
  $("mic").disabled=value||!mic||locked;
  $("attachBtn").disabled=value||locked;
  $("modelSelect").disabled=value||locked;
  $("settingsModel").disabled=value||locked;
  $("logout").disabled=value;
  $("newChat").disabled=value||locked;
  $("projectsBtn").disabled=value;
  ["invoiceParse","invoiceSearch","invoicePreview","invoiceCreate","invoiceSaveOutcome"].forEach(id=>{
    if($(id))$(id).disabled=value;
  });
  if($("invoiceCreate"))$("invoiceCreate").disabled=value||!invoicePreviewData||!$("invoiceConfirm").checked;
  $("projectCreate").disabled=value||!identity.authenticated;
  $("useMemory").disabled=value||!identity.authenticated||!((identity.user||{}).memory_allowed);
  $("useMcp").disabled=value||!identity.authenticated||!capabilities.mcp_inneros||!((identity.user||{}).mcp_allowed);
  document.querySelectorAll("[data-example]").forEach(button=>button.disabled=value||locked);
}
let availableFiles=[];
function renderFiles(files){
  availableFiles=Array.isArray(files)?files:[];
  const panel=$("filesPanel"),list=$("filesList");
  panel.hidden=!(capabilities.surface==="production"&&identity.authenticated);
  if(panel.hidden){list.replaceChildren();return;}
  if(!availableFiles.length){list.replaceChildren(h("div","settings-note",t("filesEmpty")));return;}
  list.replaceChildren(...availableFiles.map(item=>{
    const row=h("div","file-row");
    const info=h("span");
    info.append(h("b","",item.name),h("small","",`${item.kind} · ${item.chars} chars${item.assigned_to?.length?" · "+item.assigned_to.join(", "):""}`));
    const use=h("button","",t("useFile"));use.type="button";
    use.addEventListener("click",()=>{
      if(attachments.some(a=>a.id===item.id))return;
      if(attachments.length>=fileLimits.max_files){note("file_count");return;}
      attachments.push({id:item.id,name:item.name,kind:item.kind,chars:item.chars,truncated:item.truncated});
      renderAttachments();closeSettings();note("uploaded",item.name);
    });
    row.append(info,use);return row;
  }));
}
async function loadFiles(){
  if(!identity.authenticated||capabilities.surface!=="production"){renderFiles([]);return;}
  try{
    const data=await request("/api/live/files");
    renderFiles(data.files||[]);
  }catch(_){renderFiles([]);}
}
function saveActiveProject(){try{localStorage.setItem("ralfi.project",activeProjectId||"");}catch(_){}}
function updateContextInfo(){
  const el=$("contextInfo");if(!el)return;
  el.textContent=t("contextInfo").replace("{m}",historyLimit.max_messages).replace("{c}",historyLimit.max_chars.toLocaleString(lang==="es"?"es-EC":"en-US"));
}
function renderProjects(){
  const select=$("activeProjectSelect"),list=$("projectsList");
  if(!select||!list)return;
  const opts=[new Option(t("projectNone"),"")];
  projects.forEach(p=>opts.push(new Option(p.name,p.id)));
  select.replaceChildren(...opts);select.value=activeProjectId||"";
  if(!projects.length){list.replaceChildren(h("div","settings-note",t("projectsEmpty")));return;}
  list.replaceChildren(...projects.map(project=>{
    const row=h("div","project-row"+(project.id===activeProjectId?" active":""));
    const info=h("span");
    info.append(h("b","",project.name),h("small","",`${project.description||"Sin descripción"} · ${project.conversation_count||0} chats`));
    const open=h("button","",project.id===activeProjectId?t("chatCurrent"):t("projectOpen"));open.type="button";
    open.addEventListener("click",()=>{activeProjectId=project.id;saveActiveProject();renderProjects();renderConversations();resetConversation();closeProjects();});
    row.append(info,open);return row;
  }));
}
function renderConversations(){
  const list=$("conversationsList");if(!list)return;
  const rows=activeProjectId?savedConversations.filter(c=>c.project_id===activeProjectId):savedConversations;
  if(!rows.length){list.replaceChildren(h("div","settings-note",t("chatsEmpty")));return;}
  list.replaceChildren(...rows.map(conv=>{
    const row=h("div","conversation-row"+(conv.id===conversationId?" active":""));
    const info=h("span");
    const project=projects.find(p=>p.id===conv.project_id);
    const when=new Date(conv.updated_at).toLocaleString(lang==="es"?"es-EC":"en-US",{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
    info.append(h("b","",conv.title||"Nueva conversación"),h("small","",`${project?project.name+" · ":""}${conv.message_count||0} mensajes · ${when}`));
    const open=h("button","",conv.id===conversationId?t("chatCurrent"):t("chatOpen"));open.type="button";
    open.addEventListener("click",()=>loadConversation(conv.id));
    row.append(info,open);return row;
  }));
}
async function loadProjectData(autoResume=false){
  if(!identity.authenticated||capabilities.surface!=="production"||!capabilities.persist_chats){
    projects=[];savedConversations=[];renderProjects();renderConversations();return;
  }
  try{
    const [pd,cd]=await Promise.all([request("/api/live/projects"),request("/api/live/conversations")]);
    projects=pd.projects||[];savedConversations=cd.conversations||[];
    let stored="";try{stored=localStorage.getItem("ralfi.project")||"";}catch(_){}
    if(stored&&projects.some(p=>p.id===stored))activeProjectId=stored;
    else if(!activeProjectId||!projects.some(p=>p.id===activeProjectId))activeProjectId=null;
    renderProjects();renderConversations();
    if(autoResume&&savedConversations.length&&!conversationId){
      await loadConversation(savedConversations[0].id,true);
    }
  }catch(_){note("projectsLoadError");renderProjects();renderConversations();}
}
async function createProject(){
  const name=$("projectName").value.trim();const description=$("projectDescription").value.trim();
  if(!name){note("project_name");return;}
  try{
    const data=await request("/api/live/projects",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name,description})});
    const project=data.project;
    projects=[project,...projects.filter(p=>p.id!==project.id)];
    activeProjectId=project.id;saveActiveProject();
    $("projectName").value="";$("projectDescription").value="";
    renderProjects();renderConversations();resetConversation();note("projectCreated");
  }catch(e){note(e.code&&strings[lang][e.code]?e.code:"projectError");}
}
async function loadConversation(id,quiet=false){
  try{
    const data=await request("/api/live/conversations/"+encodeURIComponent(id)+"/messages");
    const rows=data.messages||[];const conv=savedConversations.find(c=>c.id===id);
    conversationId=id;attachments=[];renderAttachments();
    if(conv){activeProjectId=conv.project_id||null;saveActiveProject();renderProjects();renderConversations();}
    const box=$("conversation");box.replaceChildren();
    rows.forEach(row=>{
      if(row.role==="user"){box.append(createUserCard(row.content,[]));}
      else if(row.role==="assistant"){
        const card=createAssistantCard();
        const result={text:row.content,model:row.meta?.model_id||"historial",model_badge:"Historial",tokens_out:0,latency_ms:0,tokens_per_second:0,provider_spend_usd:0,provider_calls_cloud:0,truncated:false};
        completeAssistantCard(card,{created_at:row.created_at,events:[],result});
        box.append(card);
      }
    });
    history=rows.filter(r=>r.role==="user"||r.role==="assistant").map(r=>({role:r.role,content:r.content}));
    document.body.classList.add("chat-active");$("newChat").hidden=false;$("voiceNote").hidden=true;
    atom("idle");status("historyRestored");updateContextInfo();closeProjects();scrollLatest(box.lastElementChild||box);
  }catch(_){note("conversationLoadError");}
}
function boundedHistory(){
  const maxM=historyLimit.max_messages||6,maxC=historyLimit.max_chars||4000;
  const out=[];let total=0;
  for(let i=history.length-1;i>=0&&out.length<maxM;i--){
    const item=history[i],size=(item.content||"").length;
    if(size>maxC)continue;
    if(total+size>maxC&&out.length)break;
    out.unshift(item);total+=size;
  }
  return out;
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
      attachments.push(data);renderAttachments();
      if(isNexusSelected()){selectedModel="auto";saveSettings();renderModels();note("filesLocalModel");}
      else note("uploaded",file.name);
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
function openProjects(){closeSettings();$("projectsPanel").hidden=false;$("projectsBackdrop").hidden=false;renderProjects();renderConversations();}
function closeProjects(){$("projectsPanel").hidden=true;$("projectsBackdrop").hidden=true;}
function setupSettings(){
  $("settingsBtn").addEventListener("click",()=>$("settingsPanel").hidden?openSettings():closeSettings());
  $("settingsClose").addEventListener("click",closeSettings);
  $("settingsBackdrop").addEventListener("click",closeSettings);
  $("modelSelect").addEventListener("change",()=>setModel($("modelSelect").value));
  $("settingsModel").addEventListener("change",()=>setModel($("settingsModel").value));
  $("settingsAutoVoice").addEventListener("change",()=>setAutoVoice($("settingsAutoVoice").checked));
  $("autoVoiceInline").addEventListener("change",()=>setAutoVoice($("autoVoiceInline").checked));
  $("settingsMotion").addEventListener("click",()=>setEffectsPaused(!effectsPaused));
  if($("motionToggle"))$("motionToggle").addEventListener("click",()=>setEffectsPaused(!effectsPaused));
  $("projectsBtn").addEventListener("click",()=>$("projectsPanel").hidden?openProjects():closeProjects());
  $("projectsClose").addEventListener("click",closeProjects);
  $("projectsBackdrop").addEventListener("click",closeProjects);
  $("projectCreate").addEventListener("click",createProject);
  $("activeProjectSelect").addEventListener("change",()=>{activeProjectId=$("activeProjectSelect").value||null;saveActiveProject();renderProjects();renderConversations();});
}
function openInvoice(autoParse=false){
  closeSettings();closeProjects();
  $("invoicePanel").hidden=false;$("invoiceBackdrop").hidden=false;
  if(autoParse)parseInvoicePrompt();
}
function closeInvoice(){$("invoicePanel").hidden=true;$("invoiceBackdrop").hidden=true;}
function isInvoiceIntent(text){
  return /^(factura|facturar|cotiza|cotizaci[oó]n|crea(?:r)?\s+(?:una\s+)?(?:factura|cotizaci[oó]n))\b/i.test((text||"").trim());
}
function invoiceNumber(id,fallback=0){
  const value=Number($(id).value);return Number.isFinite(value)?value:fallback;
}
function fillInvoiceForm(data){
  $("invoiceCustomerQuery").value=data.customer_query||"";
  $("invoiceItemQuery").value=data.item_query||"";
  $("invoiceDescription").value=data.description||data.item_query||"";
  $("invoiceQuantity").value=data.quantity||1;
  $("invoiceUnitPrice").value=data.unit_price||0;
  // A model's tax guess is never an authorized fiscal setting. Only carry an
  // observed product rate from Contifico, otherwise require explicit selection.
  $("invoiceIva").value="";
  $("invoiceDocType").value="COT";
  $("invoicePersonaId").value="";$("invoiceProductoId").value="";
  $("invoiceCustomerSelect").replaceChildren(new Option(t("invoiceSelectCustomer"),""));
  $("invoiceItemSelect").replaceChildren(new Option(t("invoiceSelectItem"),""));
  $("invoiceConfirm").checked=false;$("invoiceResult").hidden=true;$("invoiceOutcome").hidden=true;
  $("invoiceCreate").disabled=true;
  invoiceCandidates={customers:[],items:[]};invoicePreviewData=null;invoiceIdempotencyKey=null;
}
async function parseInvoicePrompt(){
  const prompt=$("prompt").value.trim();
  if(!prompt){note("invoiceNoPrompt");$("prompt").focus();return;}
  setBusy(true);
  try{
    const data=await request("/api/live/invoice/parse",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({prompt,language:lang})});
    fillInvoiceForm(data.invoice||{});
    await searchInvoiceCandidates();
  }catch(e){
    note(e.code&&strings[lang][e.code]?e.code:"invoiceParseError");
  }finally{setBusy(false);}
}
function renderInvoiceCandidates(){
  const c=$("invoiceCustomerSelect"),i=$("invoiceItemSelect");
  c.replaceChildren(new Option(t("invoiceSelectCustomer"),""));
  invoiceCandidates.customers.forEach(row=>c.append(new Option(`${row.name||row.persona_id}${row.ruc?" · "+row.ruc:row.cedula?" · "+row.cedula:""}`,row.persona_id)));
  i.replaceChildren(new Option(t("invoiceSelectItem"),""));
  invoiceCandidates.items.forEach(row=>i.append(new Option(`${row.name}${row.unit_price!=null?" · $"+row.unit_price:""}`,row.producto_id)));
  if(invoiceCandidates.customers.length===1){c.value=invoiceCandidates.customers[0].persona_id;$("invoicePersonaId").value=c.value;}
  if(invoiceCandidates.items.length===1){
    i.value=invoiceCandidates.items[0].producto_id;$("invoiceProductoId").value=i.value;
    const item=invoiceCandidates.items[0];
    if(!$("invoiceDescription").value)$("invoiceDescription").value=item.name||"";
    if((!$("invoiceUnitPrice").value||Number($("invoiceUnitPrice").value)===0)&&item.unit_price!=null)$("invoiceUnitPrice").value=item.unit_price;
    if([0,5,8,13,15].includes(Number(item.iva_pct)))$("invoiceIva").value=String(Number(item.iva_pct));
  }
}
async function searchInvoiceCandidates(){
  const customerQuery=$("invoiceCustomerQuery").value.trim(),itemQuery=$("invoiceItemQuery").value.trim();
  if(!customerQuery&&!itemQuery){note("invoiceNoPrompt");return;}
  setBusy(true);
  try{
    const tasks=[];
    if(customerQuery)tasks.push(request("/api/live/invoice/customers",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({query:customerQuery,entity_id:"pcdoctor"})}));
    if(itemQuery)tasks.push(request("/api/live/invoice/items",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({query:itemQuery,entity_id:"pcdoctor"})}));
    const results=await Promise.allSettled(tasks);
    let idx=0;
    invoiceCandidates={customers:[],items:[]};
    let failed=false;
    if(customerQuery){
      const result=results[idx++];
      if(result.status==="fulfilled")invoiceCandidates.customers=result.value.customers||[];
      else failed=true;
    }
    if(itemQuery){
      const result=results[idx++];
      if(result.status==="fulfilled")invoiceCandidates.items=result.value.items||[];
      else failed=true;
    }
    renderInvoiceCandidates();
    if(customerQuery&&!invoiceCandidates.customers.length)note("invoiceCustomerNoMatch");
    if(itemQuery&&!invoiceCandidates.items.length)note("invoiceItemNoMatch");
    if(failed)note("invoiceSearchError");
  }catch(e){note("invoiceSearchError");}
  finally{setBusy(false);}
}
async function createInvoiceCustomer(){
  if(!$("invoiceNewCustomerConfirm").checked){note("customer_confirmation_required");return;}
  const payload={
    razon_social:$("invoiceNewCustomerName").value.trim(),
    tax_id:$("invoiceNewCustomerTaxId").value.trim(),
    tax_id_type:$("invoiceNewCustomerIdType").value,
    email:$("invoiceNewCustomerEmail").value.trim(),
    telefonos:$("invoiceNewCustomerPhone").value.trim(),
    direccion:$("invoiceNewCustomerAddress").value.trim(),
    entity_id:"pcdoctor",
    confirm:true
  };
  setBusy(true);
  try{
    const data=await request("/api/live/invoice/customers/create",{
      method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)
    });
    const row=data.customer||{};
    if(!row.persona_id){note("customer_create_incomplete");return;}
    invoiceCandidates.customers=invoiceCandidates.customers.filter(x=>x.persona_id!==row.persona_id);
    invoiceCandidates.customers.unshift({
      persona_id:row.persona_id,name:row.razon_social||payload.razon_social,
      ruc:row.ruc||"",cedula:row.cedula||"",email:row.email||payload.email
    });
    $("invoiceCustomerQuery").value=row.razon_social||payload.razon_social;
    renderInvoiceCandidates();
    $("invoiceCustomerSelect").value=row.persona_id;
    $("invoicePersonaId").value=row.persona_id;
    $("invoiceCustomerCreate").hidden=true;
    $("invoiceNewCustomerConfirm").checked=false;
    $("invoiceNewCustomerCreate").disabled=true;
    note("invoiceCustomerCreated");
  }catch(e){
    note(e.code&&strings[lang][e.code]?e.code:"invoiceCreateError");
  }finally{setBusy(false);}
}
function invoicePayload(dryRun){
  return {
    persona_id:$("invoicePersonaId").value.trim(),
    producto_id:$("invoiceProductoId").value.trim(),
    description:$("invoiceDescription").value.trim()||$("invoiceItemQuery").value.trim(),
    quantity:invoiceNumber("invoiceQuantity",1),
    unit_price:invoiceNumber("invoiceUnitPrice",0),
    iva_pct:$("invoiceIva").value===""?null:Number($("invoiceIva").value),
    entity_id:"pcdoctor",document_type:"COT",dry_run:dryRun,
    idempotency_key:dryRun?undefined:(invoiceIdempotencyKey||(invoiceIdempotencyKey="ralfi-cot-"+crypto.randomUUID()))
  };
}
async function previewInvoice(){
  if(!$("invoicePersonaId").value.trim()){note("invoiceSearchError");return;}
  if(!$("invoiceIva").value){note("invoiceTaxRequired");return;}
  setBusy(true);
  try{
    const data=await request("/api/live/invoice/draft",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(invoicePayload(true))});
    invoicePreviewData=data;
    const box=$("invoiceResult");box.hidden=false;
    box.replaceChildren(
      h("strong","",`${data.document_type} · ${data.entity_id}`),
      h("div","",`Subtotal $${data.totals.subtotal.toFixed(2)} · IVA $${data.totals.iva.toFixed(2)} · Total $${data.totals.total.toFixed(2)}`),
      h("div","",t("invoiceCotOnly"))
    );
    $("invoiceConfirm").checked=false;$("invoiceCreate").disabled=true;$("invoiceOutcome").hidden=true;
  }catch(e){note(e.code&&strings[lang][e.code]?e.code:"invoicePreviewError");}
  finally{setBusy(false);}
}
async function createInvoiceDraft(){
  if(!invoicePreviewData){await previewInvoice();return;}
  if(!$("invoiceConfirm").checked){note("invoiceConfirmLabel");return;}
  setBusy(true);
  try{
    const data=await request("/api/live/invoice/draft",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...invoicePayload(false),confirm:true})});
    const box=$("invoiceResult");box.hidden=false;
    box.replaceChildren(
      h("strong","",t("invoiceCreated")),
      h("div","",`${data.document_type} · ${data.document_number||data.document_id||""}`),
      h("div","",`Total $${data.totals.total.toFixed(2)}`)
    );
    $("invoiceOutcome").hidden=false;
  }catch(e){note(e.code&&strings[lang][e.code]?e.code:"invoiceCreateError");}
  finally{setBusy(false);}
}
async function saveInvoiceOutcome(){
  const before=invoiceNumber("invoiceBeforeMinutes",NaN),after=invoiceNumber("invoiceAfterMinutes",NaN);
  if(!Number.isFinite(before)||!Number.isFinite(after)||before<0||after<0||before>10080||after>10080){
    note("invoiceOutcomeInvalid");return;
  }
  setBusy(true);
  try{
    await request("/api/live/outcomes",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      task_label:"Factura Contifico: "+($("invoiceDescription").value.trim()||"servicio"),
      before_minutes:before,after_minutes:after,conversation_id:conversationId
    })});
    $("invoiceOutcome").replaceChildren(h("p","outcome-saved",t("invoiceOutcomeSaved")));
    note("invoiceOutcomeSaved");
  }catch(_){note("invoiceOutcomeError");}
  finally{setBusy(false);}
}
function setupInvoice(){
  $("invoiceBtn").addEventListener("click",()=>openInvoice(false));
  $("invoiceToolBtn").addEventListener("click",()=>openInvoice(true));
  $("invoiceClose").addEventListener("click",closeInvoice);
  $("invoiceBackdrop").addEventListener("click",closeInvoice);
  $("invoiceParse").addEventListener("click",parseInvoicePrompt);
  $("invoiceSearch").addEventListener("click",searchInvoiceCandidates);
  $("invoiceNewCustomerToggle").addEventListener("click",()=>{
    const form=$("invoiceCustomerCreate");
    form.hidden=!form.hidden;
  });
  $("invoiceNewCustomerConfirm").addEventListener("change",()=>{
    $("invoiceNewCustomerCreate").disabled=busy||!$("invoiceNewCustomerConfirm").checked;
  });
  $("invoiceNewCustomerCreate").addEventListener("click",createInvoiceCustomer);
  $("invoicePreview").addEventListener("click",previewInvoice);
  $("invoiceCreate").addEventListener("click",createInvoiceDraft);
  $("invoiceSaveOutcome").addEventListener("click",saveInvoiceOutcome);
  $("invoiceCustomerSelect").addEventListener("change",()=>{$("invoicePersonaId").value=$("invoiceCustomerSelect").value;});
  $("invoiceItemSelect").addEventListener("change",()=>{
    const id=$("invoiceItemSelect").value;$("invoiceProductoId").value=id;
    const item=invoiceCandidates.items.find(x=>x.producto_id===id);
    if(item){
      if(!$("invoiceDescription").value)$("invoiceDescription").value=item.name||"";
      if(item.unit_price!=null&&(!$("invoiceUnitPrice").value||Number($("invoiceUnitPrice").value)===0))$("invoiceUnitPrice").value=item.unit_price;
      $("invoiceIva").value=[0,5,8,13,15].includes(Number(item.iva_pct))?String(Number(item.iva_pct)):"";
    }
  });
  $("invoiceConfirm").addEventListener("change",()=>{$("invoiceCreate").disabled=busy||!invoicePreviewData||!$("invoiceConfirm").checked;});
  ["invoicePersonaId","invoiceProductoId","invoiceDescription","invoiceQuantity","invoiceUnitPrice","invoiceIva"].forEach(id=>{
    const invalidate=()=>{invoicePreviewData=null;invoiceIdempotencyKey=null;$("invoiceCreate").disabled=true;$("invoiceOutcome").hidden=true;};
    $(id).addEventListener("input",invalidate);
    $(id).addEventListener("change",invalidate);
  });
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
  const bubble=h("div","user-bubble");
  bubble.append(h("p","",text));
  if(fileNames.length){
    const row=h("div","file-sources");
    fileNames.forEach(name=>row.append(h("span","",name)));
    bubble.append(row);
  }
  card.append(bubble,h("span","avatar user-avatar",t("avatarYou")));
  return card;
}
function createAssistantCard(){
  const card=h("article","message assistant-message pending");
  card.append(h("span","avatar assistant-avatar",t("avatarAssistant")));
  const body=h("div","assistant-body");
  body.innerHTML=`<div class="answer-head"><span class="msg-label"></span><span class="result-badge"></span></div>
    <div class="thinking" aria-hidden="true"><i></i><i></i><i></i></div>
    <p class="response-text" hidden></p><p class="truncated" hidden></p>
    <div class="answer-actions" hidden><button type="button" class="read-btn"></button><button type="button" class="copy-btn"></button></div>
    <audio controls hidden preload="none"></audio><ul class="memory-sources" hidden></ul><div class="file-sources" hidden></div>
    <details class="trace" hidden><summary></summary><ol class="events"></ol><div class="measurements"></div><p class="trace-note"></p></details>`;
  card.append(body);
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
function outcomePromptKey(conversationId){
  return "ralfi.outcome:"+(conversationId||"session");
}
function outcomeAlreadyPrompted(conversationId){
  try{return !!sessionStorage.getItem(outcomePromptKey(conversationId));}catch(_){return false;}
}
function markOutcomePrompted(conversationId){
  try{sessionStorage.setItem(outcomePromptKey(conversationId),"1");}catch(_){}
}
function showOutcomePrompt(card,sourcePrompt,conversationId){
  if(!capabilities.persist_chats||!identity.authenticated)return;
  if(outcomeAlreadyPrompted(conversationId))return;
  const body=card.querySelector(".assistant-body");
  const panel=h("section","outcome-card");
  panel.setAttribute("aria-label",t("outcomeTitle"));
  const title=h("h4","",t("outcomeTitle"));
  const grid=h("div","outcome-grid");

  const labelField=h("label");
  labelField.append(h("span","",t("outcomeLabel")));
  const labelInput=h("input");
  labelInput.type="text";labelInput.maxLength=200;labelInput.value=sourcePrompt.slice(0,120);
  labelField.append(labelInput);

  const beforeField=h("label");
  beforeField.append(h("span","",t("outcomeBefore")));
  const beforeInput=h("input");
  beforeInput.type="number";beforeInput.min="0";beforeInput.max="10080";beforeInput.step="1";beforeInput.placeholder="30";
  beforeField.append(beforeInput);

  const afterField=h("label");
  afterField.append(h("span","",t("outcomeAfter")));
  const afterInput=h("input");
  afterInput.type="number";afterInput.min="0";afterInput.max="10080";afterInput.step="1";afterInput.placeholder="10";
  afterField.append(afterInput);
  grid.append(labelField,beforeField,afterField);

  const actions=h("div","outcome-actions");
  const error=h("p","outcome-error");error.hidden=true;
  const save=h("button","",t("outcomeSave"));save.type="button";save.className="primary";
  const skip=h("button","",t("outcomeSkip"));skip.type="button";
  actions.append(save,skip);
  panel.append(title,grid,error,actions);
  body.querySelector("details.trace")?.before(panel);

  const close=()=>{markOutcomePrompted(conversationId);panel.remove();};
  skip.addEventListener("click",close);
  save.addEventListener("click",async()=>{
    const before=Number(beforeInput.value),after=Number(afterInput.value);
    if(!Number.isFinite(before)||!Number.isFinite(after)||before<0||after<0||before>10080||after>10080){
      error.hidden=false;error.textContent=t("outcomeInvalid");return;
    }
    save.disabled=true;skip.disabled=true;error.hidden=true;
    try{
      await request("/api/live/outcomes",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
        task_label:labelInput.value.trim()||sourcePrompt.slice(0,120),
        before_minutes:before,after_minutes:after,conversation_id:conversationId
      })});
      const saved=Math.max(0,before-after),percent=before>0?Math.round(saved/before*100):0;
      panel.replaceChildren(h("p","outcome-saved",t("outcomeSaved").replace("{saved}",saved.toFixed(2)).replace("{percent}",String(percent))));
      markOutcomePrompted(conversationId);
    }catch(_){
      error.hidden=false;error.textContent=t("outcomeError");save.disabled=false;skip.disabled=false;
    }
  });
}
function showAssistantError(card,key){
  card.classList.remove("pending");card.querySelector(".thinking")?.remove();
  const body=card.querySelector(".assistant-body");
  const rp=card.querySelector(".response-text");rp.hidden=false;rp.textContent=t(key);
  body.querySelector(".quota-login-link")?.remove();
  if(capabilities.surface==="judge"&&["nexus_quota","local_demo_quota"].includes(key)){
    const cta=h("a","quota-login-link",t("quotaLoginCta"));
    cta.href="https://ralfi.pcdoctor.ai/";cta.target="_blank";cta.rel="noopener";
    rp.after(cta);
  }
}
async function run(event){
  event.preventDefault();
  const rawPrompt=$("prompt").value.trim();
  if((!rawPrompt&&!attachments.length)||busy||!ready||recording||accessLocked())return;
  if(isInvoiceIntent(rawPrompt)&&identity.authenticated&&capabilities.mcp_inneros&&(identity.user||{}).mcp_allowed){
    openInvoice(true);return;
  }
  if(isNexusSelected()&&($("useMemory").checked||attachments.length)){note("private_context_requires_local_model");return;}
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
    if(capabilities.persist_chats&&identity.authenticated&&!conversationId){
      try{
        const conv=await request("/api/live/conversations",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({title:prompt.slice(0,80),project_id:activeProjectId})});
        conversationId=conv.id;
      }catch(_){}
    }
    let task=await request("/api/live/tasks",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      prompt,language:lang,with_memory:$("useMemory").checked,with_mcp:$("useMcp").checked,
      model:modelAtSend,history:boundedHistory(),file_ids:fileIds,conversation_id:conversationId,project_id:activeProjectId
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
      showAssistantError(pending,task.error||"failed");
      status(task.error||"failed",true);atom("failed");return;
    }
    completeAssistantCard(pending,task);
    history.push({role:"user",content:prompt},{role:"assistant",content:task.result.text});
    attachments=[];renderAttachments();$("prompt").value="";updateCount();
    updateContextInfo();status("completed");atom("completed");scrollLatest(pending);
    if(capabilities.persist_chats&&identity.authenticated){loadProjectData(false);}
    showOutcomePrompt(pending,prompt,conversationId);
    if(autoVoice)await speakLocal(task.result.text,pending.querySelector("audio"),$("voiceNote"));
  }catch(e){
    const key=e.code&&strings[lang][e.code]?e.code:e.message==="tooLong"?"tooLong":"network";
    showAssistantError(pending,key);
    status(key,true);atom("failed");
  }finally{clearInterval(elapsedTimer);setBusy(false);if(!recording)$("prompt").focus({preventScroll:true});}
}
async function resetConversation(){
  $("conversation").replaceChildren();$("conversation").scrollTop=0;history=[];attachments=[];renderAttachments();
  document.body.classList.remove("chat-active");$("newChat").hidden=true;
  $("prompt").value="";updateCount();$("voiceNote").hidden=true;status("idle");atom("idle");
  conversationId=null;
  updateContextInfo();renderConversations();
  window.scrollTo({top:0,behavior:effectsPaused?"auto":"smooth"});
  if(ready)$("prompt").focus();
}
function setLanguage(){
  document.documentElement.lang=lang;$("language").textContent=lang==="es"?"EN":"ES";
  document.querySelectorAll("[data-t]").forEach(el=>{el.innerHTML=t(el.dataset.t);});
  $("prompt").placeholder=t("placeholder");$("newChat").textContent=t("newChat");$("projectsBtn").textContent=t("projectsBtn");
  $("login").textContent=t("identityLogin");$("loginGoogle").textContent=t("googleLogin");
  if(!recording)$("mic").textContent=t("voiceStart");
  if(!busy)status(ready?(capabilities.nexus_lane?"idleNexus":"idle"):"connecting");
  renderIdentity();renderModels();renderPersona();renderProjects();renderConversations();renderAttachments();updateContextInfo();applyMotion();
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
$("language").addEventListener("click",()=>{
  lang=lang==="es"?"en":"es";
  try{localStorage.setItem("ralfi.lang",lang);}catch(_){}
  $("language").setAttribute("aria-label",lang==="es"?"Switch to English":"Cambiar a español");
  setLanguage();
});
$("useMemory").addEventListener("change",()=>{
  if($("useMemory").checked&&isNexusSelected()){selectedModel="auto";saveSettings();renderModels();note("memoryLocalModel");}
  else note($("useMemory").checked?"memoryOn":"memoryOff");
});
$("useMcp").addEventListener("change",()=>{
  if($("useMcp").checked&&isNexusSelected()){selectedModel="auto";saveSettings();renderModels();note("mcpLocalModel");}
  else note($("useMcp").checked?"mcpOn":"mcpOff");
});
$("newChat").addEventListener("click",resetConversation);
$("logout").addEventListener("click",async()=>{
  if(!identity.authenticated)return;
  try{
    const data=await request("/api/auth/logout",{method:"POST"});
    identity=data.identity||{authenticated:false,configured:identity.configured,user:null};
    $("useMemory").checked=false;$("useMcp").checked=false;conversationId=null;renderFiles([]);
    renderIdentity();note("identityLoggedOut");
  }catch(_){}
});
async function boot(){
  loadSettings();setupSceneMotion();setupParticles();setupFileUpload();setupSettings();setupInvoice();
  setLanguage();await setupSpeech();setBusy(false);
  try{
    const session=await request("/api/live/session");
    models=session.models||[];fileLimits=session.file_limits||fileLimits;
    historyLimit=session.history_limits||historyLimit;
    persona=session.persona||persona;
    promptMax=session.max_prompt_chars||1000;$("prompt").maxLength=promptMax;updateCount();
    $("fileInput").accept=fileLimits.accept||"";
    let savedSettings=false;try{savedSettings=!!localStorage.getItem("ralfi.settings");}catch(_){}
    if(session.default_model&&(!savedSettings||!models.some(m=>m.id===selectedModel)))selectedModel=session.default_model;
    identity=session.identity||identity;
    capabilities=session.capabilities||capabilities;
    if(capabilities.surface==="judge"&&session.default_model)selectedModel=session.default_model;
    ready=true;setBusy(false);
    document.body.classList.add("ready");renderModels();renderIdentity();renderPersona();renderProjects();renderConversations();updateContextInfo();applyMotion();
    status(session.nexus_available?"idleNexus":"idle");
    if(new URLSearchParams(location.search).get("login")==="failed"){
      note("loginFailed");history.replaceState({},"","/");
    }
    if(identity.authenticated&&capabilities.persist_chats&&capabilities.surface==="production")await loadProjectData(true);
  }catch(_){status("network",true);}
}
boot();
