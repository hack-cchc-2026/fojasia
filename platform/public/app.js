(() => {
  "use strict";

  const app = document.querySelector("#app");
  const route = "/v1/cn-00";
  const propertyRoute = route + "/mis-propiedades";
  const parcelRolePattern = "[0-9]{2,12}|[0-9]{1,6}-[0-9]{1,6}";
  const pilotParcel = {commune: "Buin", block: 123, lot: 45};
  const pilotRole = `${pilotParcel.block}-${pilotParcel.lot}`;
  // Códigos Únicos Territoriales de SUBDERE · CUT_2018_v04.xls.
  // https://www.subdere.gov.cl/sites/default/files/documentos/CUT_2018_v04.xls
  const territorialRegions = [
    {code: "15", name: "Arica y Parinacota", communes: [
      "Arica", "Camarones", "General Lagos", "Putre",
    ]},
    {code: "01", name: "Tarapacá", communes: [
      "Alto Hospicio", "Camiña", "Colchane", "Huara", "Iquique", "Pica", "Pozo Almonte",
    ]},
    {code: "02", name: "Antofagasta", communes: [
      "Antofagasta", "Calama", "María Elena", "Mejillones", "Ollagüe", "San Pedro de Atacama", "Sierra Gorda",
      "Taltal", "Tocopilla",
    ]},
    {code: "03", name: "Atacama", communes: [
      "Alto del Carmen", "Caldera", "Chañaral", "Copiapó", "Diego de Almagro", "Freirina", "Huasco",
      "Tierra Amarilla", "Vallenar",
    ]},
    {code: "04", name: "Coquimbo", communes: [
      "Andacollo", "Canela", "Combarbalá", "Coquimbo", "Illapel", "La Higuera", "La Serena", "Los Vilos",
      "Monte Patria", "Ovalle", "Paiguano", "Punitaqui", "Río Hurtado", "Salamanca", "Vicuña",
    ]},
    {code: "05", name: "Valparaíso", communes: [
      "Algarrobo", "Cabildo", "Calera", "Calle Larga", "Cartagena", "Casablanca", "Catemu", "Concón",
      "El Quisco", "El Tabo", "Hijuelas", "Isla de Pascua", "Juan Fernández", "La Cruz", "La Ligua",
      "Limache", "Llaillay", "Los Andes", "Nogales", "Olmué", "Panquehue", "Papudo", "Petorca", "Puchuncaví",
      "Putaendo", "Quillota", "Quilpué", "Quintero", "Rinconada", "San Antonio", "San Esteban", "San Felipe",
      "Santa María", "Santo Domingo", "Valparaíso", "Villa Alemana", "Viña del Mar", "Zapallar",
    ]},
    {code: "13", name: "Metropolitana de Santiago", communes: [
      "Alhué", "Buin", "Calera de Tango", "Cerrillos", "Cerro Navia", "Colina", "Conchalí", "Curacaví",
      "El Bosque", "El Monte", "Estación Central", "Huechuraba", "Independencia", "Isla de Maipo",
      "La Cisterna", "La Florida", "La Granja", "La Pintana", "La Reina", "Lampa", "Las Condes",
      "Lo Barnechea", "Lo Espejo", "Lo Prado", "Macul", "Maipú", "María Pinto", "Melipilla", "Ñuñoa",
      "Padre Hurtado", "Paine", "Pedro Aguirre Cerda", "Peñaflor", "Peñalolén", "Pirque", "Providencia",
      "Pudahuel", "Puente Alto", "Quilicura", "Quinta Normal", "Recoleta", "Renca", "San Bernardo",
      "San Joaquín", "San José de Maipo", "San Miguel", "San Pedro", "San Ramón", "Santiago", "Talagante",
      "Tiltil", "Vitacura",
    ]},
    {code: "06", name: "Libertador General Bernardo O'Higgins", communes: [
      "Chépica", "Chimbarongo", "Codegua", "Coinco", "Coltauco", "Doñihue", "Graneros", "La Estrella",
      "Las Cabras", "Litueche", "Lolol", "Machalí", "Malloa", "Marchihue", "Mostazal", "Nancagua", "Navidad",
      "Olivar", "Palmilla", "Paredones", "Peralillo", "Peumo", "Pichidegua", "Pichilemu", "Placilla",
      "Pumanque", "Quinta de Tilcoco", "Rancagua", "Rengo", "Requínoa", "San Fernando", "San Vicente",
      "Santa Cruz",
    ]},
    {code: "07", name: "Maule", communes: [
      "Cauquenes", "Chanco", "Colbún", "Constitución", "Curepto", "Curicó", "Empedrado", "Hualañé",
      "Licantén", "Linares", "Longaví", "Maule", "Molina", "Parral", "Pelarco", "Pelluhue", "Pencahue",
      "Rauco", "Retiro", "Río Claro", "Romeral", "Sagrada Familia", "San Clemente", "San Javier",
      "San Rafael", "Talca", "Teno", "Vichuquén", "Villa Alegre", "Yerbas Buenas",
    ]},
    {code: "16", name: "Ñuble", communes: [
      "Bulnes", "Chillán", "Chillán Viejo", "Cobquecura", "Coelemu", "Coihueco", "El Carmen", "Ninhue",
      "Ñiquén", "Pemuco", "Pinto", "Portezuelo", "Quillón", "Quirihue", "Ranquil", "San Carlos", "San Fabián",
      "San Ignacio", "San Nicolás", "Treguaco", "Yungay",
    ]},
    {code: "08", name: "Biobío", communes: [
      "Alto Biobío", "Antuco", "Arauco", "Cabrero", "Cañete", "Chiguayante", "Concepción", "Contulmo",
      "Coronel", "Curanilahue", "Florida", "Hualpén", "Hualqui", "Laja", "Lebu", "Los Alamos", "Los Angeles",
      "Lota", "Mulchén", "Nacimiento", "Negrete", "Penco", "Quilaco", "Quilleco", "San Pedro de la Paz",
      "San Rosendo", "Santa Bárbara", "Santa Juana", "Talcahuano", "Tirúa", "Tomé", "Tucapel", "Yumbel",
    ]},
    {code: "09", name: "La Araucanía", communes: [
      "Angol", "Carahue", "Cholchol", "Collipulli", "Cunco", "Curacautín", "Curarrehue", "Ercilla", "Freire",
      "Galvarino", "Gorbea", "Lautaro", "Loncoche", "Lonquimay", "Los Sauces", "Lumaco", "Melipeuco",
      "Nueva Imperial", "Padre Las Casas", "Perquenco", "Pitrufquén", "Pucón", "Purén", "Renaico", "Saavedra",
      "Temuco", "Teodoro Schmidt", "Toltén", "Traiguén", "Victoria", "Vilcún", "Villarrica",
    ]},
    {code: "14", name: "Los Ríos", communes: [
      "Corral", "Futrono", "La Unión", "Lago Ranco", "Lanco", "Los Lagos", "Máfil", "Mariquina", "Paillaco",
      "Panguipulli", "Río Bueno", "Valdivia",
    ]},
    {code: "10", name: "Los Lagos", communes: [
      "Ancud", "Calbuco", "Castro", "Chaitén", "Chonchi", "Cochamó", "Curaco de Vélez", "Dalcahue", "Fresia",
      "Frutillar", "Futaleufú", "Hualaihué", "Llanquihue", "Los Muermos", "Maullín", "Osorno", "Palena",
      "Puerto Montt", "Puerto Octay", "Puerto Varas", "Puqueldón", "Purranque", "Puyehue", "Queilén",
      "Quellón", "Quemchi", "Quinchao", "Río Negro", "San Juan de la Costa", "San Pablo",
    ]},
    {code: "11", name: "Aysén del General Carlos Ibáñez del Campo", communes: [
      "Aysén", "Chile Chico", "Cisnes", "Cochrane", "Coyhaique", "Guaitecas", "Lago Verde", "O'Higgins",
      "Río Ibáñez", "Tortel",
    ]},
    {code: "12", name: "Magallanes y de la Antártica Chilena", communes: [
      "Antártica", "Cabo de Hornos", "Laguna Blanca", "Natales", "Porvenir", "Primavera", "Punta Arenas",
      "Río Verde", "San Gregorio", "Timaukel", "Torres del Paine",
    ]},
  ];
  const publicDemoUrl = "https://fojasia.layontronic.com/";
  const publicWhatsAppUrl = "https://wa.me/56978188928";
  // WhatsApp glyph from Simple Icons v16.0.0 (CC0-1.0).
  const whatsAppIconPath = "M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z";
  // QR Model 2, level Q, generated locally for publicDemoUrl.
  const publicDemoQr = [
    "11111110010010111010101111111",
    "10000010111001010111001000001",
    "10111010010111100010001011101",
    "10111010111001111100101011101",
    "10111010101000011011001011101",
    "10000010011111100000101000001",
    "11111110101010101010101111111",
    "00000000110100110010000000000",
    "01011110101000111100011011010",
    "00011000111101100011010110110",
    "11101011001111111110011111100",
    "11000000011111000100000011001",
    "01000011101111110000111000010",
    "10010101000000111000001010101",
    "01011111000011110111011101001",
    "01101100010101011001000011101",
    "11011010001011100000100001001",
    "10011101111010001111100010100",
    "11101010001111110011100100101",
    "11010000001010011000011100100",
    "11001110101101001100111111111",
    "00000000111000011110100011100",
    "11111110001101111001101010100",
    "10000010101010101101100011000",
    "10111010101001011001111110000",
    "10111010101111110110000100001",
    "10111010011001010010110110111",
    "10000010101110000000010011101",
    "11111110011000100001101110000",
  ];
  const publicDemoCanvas = drawPublicDemoQr();
  const officialPortals = {
    sii: {label: "SII · Avalúo fiscal", url: "https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC"},
    tgr: {label: "TGR · Certificado de contribuciones", url: "https://tgr.gob.cl/tramites-tgr/certificado-de-deuda-de-contribuciones/"},
    cbr: {label: "CBR Buin–Paine · Índice de propiedad", url: "https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php"},
    cbrSantiago: {label: "CBR de Santiago · Índice de propiedad",
      url: "https://www.conservador.cl/consultas-en-linea/indices/indice-del-registro-de-propiedad"},
  };
  const santiagoJurisdiction = {label: "CBR de Santiago · Verificar jurisdicción",
    url: "https://www.conservador.cl/informacion/acerca/jurisdiccion"};
  const santiagoCommunes = new Set([
    "CERRILLOS", "CERRO NAVIA", "COLINA", "CONCHALÍ", "ESTACIÓN CENTRAL", "HUECHURABA",
    "INDEPENDENCIA", "LA REINA", "LAMPA", "LAS CONDES", "LO BARNECHEA", "LO PRADO",
    "MACUL", "MAIPÚ", "ÑUÑOA", "PEÑALOLÉN", "PROVIDENCIA", "PUDAHUEL", "QUILICURA",
    "QUINTA NORMAL", "RECOLETA", "RENCA", "SANTIAGO", "TIL-TIL", "TILTIL", "VITACURA",
  ]);

  function santiagoPortal(url) {
    if (url === officialPortals.cbrSantiago.url) return officialPortals.cbrSantiago;
    return url === santiagoJurisdiction.url ? santiagoJurisdiction : null;
  }

  function propertyRegistry(region, commune) {
    const name = commune.toUpperCase();
    if (region !== "13") return null;
    if (name === "BUIN" || name === "PAINE") return officialPortals.cbr;
    if (name === "LA FLORIDA") return santiagoJurisdiction;
    return santiagoCommunes.has(name) ? officialPortals.cbrSantiago : null;
  }
  const productMenu = [["agente", "Agente"], ["mis-propiedades", "Propiedades"], ["cero-reparo", "Cero Reparo"], ["llaves", "Llaves"]];
  const sampleDocuments = [
    ["Dominio vigente", "Conservador de Bienes Raíces", "Acredita quién figura como titular de la inscripción."],
    ["Avalúo fiscal", "Servicio de Impuestos Internos", "Identifica el predio y el avalúo del período consultado."],
    ["Contribuciones", "Tesorería General de la República", "Permite revisar el estado de las contribuciones."],
  ];
  const currency = new Intl.NumberFormat("es-CL", {style: "currency", currency: "CLP"});
  const periodFormat = new Intl.DateTimeFormat("es-CL", {month: "long", year: "numeric", timeZone: "UTC"});
  const period = date => periodFormat.format(new Date(date + "T00:00:00Z"));
  const steps = [
    ["expediente", "Expediente"], ["checklist", "Checklist"],
    ["solicitud", "Fuentes y solicitud"], ["aprobacion", "Aprobación"],
    ["recepcion", "Recepción"], ["evidencia", "Evidencia"],
    ["revision", "Revisión profesional"], ["fuji", "Verificar evidencia"],
  ];
  const pilotPreparedInventory = {
    scenarioLabel: "Modo piloto · evidencia preparada",
    items: [
      {id: "ev-doc-fj0001-v3", title: "Estudio de títulos sintético (Buin)", kind: "document", acquisition: "sintético",
        status: "disponible", version: "v3", sha256: "82b825d3f82119fcbd392d0c050195e47f976adb19fb4d9bcc0169f83805ffc2",
        permission: "lectura", deliverable: true, nextStep: "Elegible para posta documental (QR)"},
      {id: "ev-sii-structured-001", title: "Avalúo fiscal SII", kind: "structured", acquisition: "asistido",
        status: "disponible", statusNote: "Dato estructurado persistido; no equivale a certificado PDF.", deliverable: false,
        structured: {amountClp: 18_425_000, period: "2025", observedAt: "2026-12-18T15:00:00Z"}},
      {id: "ev-tgr-cert-pending", title: "Certificado de deudas TGR", kind: "requirement", acquisition: "asistido",
        status: "pendiente", statusNote: "Requisito visible; consulta institucional no repetida en modo piloto.", deliverable: false},
    ],
  };
  const scenarios = {
    "cn-00-piloto": "CN-00 · Piloto (evidencia preparada)",
    "cn-00": "CN-00 · Estudio de títulos",
    "cn-01": "CN-01 · Compraventa",
    "cn-02": "CN-02 · Proyecto SERVIU",
    "cn-03": "CN-03 · Financiamiento privado",
    "cn-04": "CN-04 · Energía e infraestructura",
  };
  const roadmap = {
    "cn-02": "Expediente del terreno matriz, factibilidad, resoluciones y unidades.",
    "cn-03": "Carpeta jurídica, técnica y financiera, con hitos y garantías.",
    "cn-04": "Expedientes por predio, servidumbres, factibilidad y permisos.",
  };
  const roles = {gestor: "Gestor documental", aprobador: "Aprobador", profesional: "Profesional revisor"};
  const decisions = {approved: "Aprobada", rejected: "Rechazada", pending: "Pendiente"};
  const outcomes = {match: "Coincide", mismatch: "No coincide", not_verifiable: "No verificable"};
  const verificationNotes = {
    REGISTRATION_PENDING: "Pendiente de confirmación.",
    RECEIPT_UNAVAILABLE: "Recibo no disponible.",
    EVIDENCE_UNREGISTERED: "Evidencia no registrada.",
    ORIGIN_UNKNOWN: "Origen inválido o desconocido.",
    ORIGIN_INCOMPLETE: "Origen inválido o desconocido.",
    EVIDENCE_MISMATCH: "La evidencia persistida no corresponde a este documento.",
    RPC_TIMEOUT: "No verificable por un error de infraestructura.",
    RPC_UNAVAILABLE: "No verificable por un error de infraestructura.",
    RPC_HTTP_ERROR: "No verificable por un error de infraestructura.",
    RPC_CHAIN_MISMATCH: "No verificable por un error de infraestructura.",
  };
  const eventNames = {"expediente.created": "Expediente creado", "document.received": "Documento registrado",
    "approval.requested": "Solicitud en revisión", "approval.decided": "Decisión registrada",
    "case.received": "Recepción registrada", "case.reviewed": "Manifiesto fijado"};
  const eventDate = new Intl.DateTimeFormat("es-CL", {dateStyle: "short", timeStyle: "short", timeZone: "America/Santiago"});
  const escape = value => String(value ?? "").replace(/[&<>"']/g, char => (
    {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[char]
  ));

  const workspaceSessionKey = "fojasia-workspace-session";
  let credential = sessionStorage.getItem(workspaceSessionKey) || "";
  let caseRole = "";
  let assessmentQuery = null;
  let publicRegistry = null;
  let assessment = null;
  let assessmentNavigation = null;
  let assessmentPdf = null;
  let publicAssessmentPdfUrl = null;
  let contributionNavigation = null;
  let contribution = null;
  let publicBrowserTool = "sii";
  const browserSelections = new Map();
  let liveBrowser = null;
  let showPublicBrowser = false;
  let publicParcel = {};
  let publicFuji = null;
  let fujiLoading = false;
  let serviceStatus = "Comprobando conexión…";
  let dossier = null;
  let step = 0;
  let scenario = "inicio";
  let busy = false;
  let message = "";
  let evidence = null;
  let verification = null;
  let receiptEvidence = null;
  let draftProposal = null;
  let sourcePreview = null;
  let tgrPreview = null;
  let siiEvidence = null;
  let conversationState = null;
  let conversationPoll = null;
  let diagnosisRequest = null;
  let toolBlock = null;
  let proposalKey = null;
  let query = "";
  let properties = null;
  let propertyRole = "";
  let propertiesRequested = false;
  let participantOps = false;
  let opsCatalog = null;
  let opsMessage = "";
  let wallet = {provider: null, account: "", chainId: 0, role: null, reason: "", core: false, bound: false};
  let selectedPilotEvidenceId = "";
  const FUJI_CHAIN = "0xa869";
  const opsRoute = route + "/institutional";

  function selection() {
    const [path, stage] = location.hash.slice(1).split("/");
    const publicPage = productMenu.some(([id]) => path === id) || ["inicio", "roadmap", "consulta", "area-de-trabajo", "conversacion"].includes(path);
    scenario = Object.hasOwn(scenarios, path) || publicPage || (participantOps && path === "operaciones") ? path : "inicio";
    step = Math.max(0, steps.findIndex(([id]) => id === stage));
  }

  const isPilotPrepared = () => scenario === "cn-00-piloto";
  const inDossier = () => scenario === "cn-00" || scenario === "cn-01" || isPilotPrepared();

  function applyPilotPreparedState() {
    if (!isPilotPrepared() || !dossier) return;
    const structured = pilotPreparedInventory.items.find(item => item.structured);
    if (structured && !siiEvidence) {
      siiEvidence = {status: "ok", pilotPrepared: true, ...structured.structured};
    }
  }

  function renderPilotPreparedInventory() {
    if (!isPilotPrepared() || !dossier) return "";
    const rows = pilotPreparedInventory.items.map(item => {
      const badge = item.status === "pendiente" ? "orange" : item.kind === "structured" ? "blue" : "green";
      const selected = selectedPilotEvidenceId === item.id;
      const select = item.deliverable ? button(selected ? "Seleccionado para posta" : "Seleccionar para posta",
        "select-pilot-evidence", false, item.id) : "";
      return `<li class="pilot-evidence-item"><div class="rowflex between wrap gap">
        <div><strong>${escape(item.title)}</strong><p>${escape(item.statusNote || item.nextStep || "")}</p>
        <dl class="proof-list"><dt>Modo</dt><dd>${escape(item.acquisition)}</dd>
        <dt>Estado</dt><dd>${escape(item.status)}</dd>
        ${item.version ? `<dt>Versión</dt><dd>${escape(item.version)}</dd>` : ""}
        ${item.sha256 ? `<dt>SHA-256</dt><dd><code>${escape(item.sha256)}</code></dd>` : ""}
        <dt>ID evidencia</dt><dd><code>${escape(item.id)}</code></dd></dl></div>
        <span class="badge ${badge}">${item.deliverable ? "Entregable" : item.kind === "structured" ? "Estructurado" : "Pendiente"}</span>
      </div>${select}</li>`;
    }).join("");
    const selectedItem = pilotPreparedInventory.items.find(item => item.id === selectedPilotEvidenceId);
    return `<section class="card pilot-evidence-inventory" aria-labelledby="pilot-evidence-title">
      <h3 id="pilot-evidence-title">Evidencia ya registrada</h3>
      <p><span class="badge blue">${escape(pilotPreparedInventory.scenarioLabel)}</span></p>
      <p><span class="badge neutral">Inventario fixture · no es persistencia del servidor</span></p>
      <p>Reanuda FJ-0001 con antecedentes del ensayo local (sintéticos). Las consultas institucionales no se repiten al entrar aquí. La selección para posta no equivale a una entrega realizada.</p>
      <ul class="pilot-evidence-list">${rows}</ul>
      ${selectedItem?.deliverable ? `<p class="callout info" role="status">Referencia previa para una futura posta (sin transferencia) · <code>${escape(selectedItem.id)}</code> · versión ${escape(selectedItem.version)} · huella de ensayo <code>${escape(selectedItem.sha256.slice(0, 12))}…</code></p>` : ""}</section>`;
  }

  function renderRoadmap() {
    if (scenario === "roadmap") {
      return `<section class="card"><h2 id="screen-title" tabindex="-1">Roadmap</h2>
        <ul class="roadmap-list">${Object.keys(roadmap).map(id => `<li><a href="#${id}">${scenarios[id]}</a></li>`).join("")}</ul>
        <a href="#cn-00">Volver a CN-00</a></section>`;
    }
    return `<section class="card"><h2 id="screen-title" tabindex="-1">${scenarios[scenario]}</h2>
      <p class="badge neutral">Roadmap</p><p>${roadmap[scenario]}</p>
      <a href="#cn-00">Volver a CN-00</a></section>`;
  }

  const institutionalTimeout = 75_000;
  const siiToTgrDelay = 5_000;

  async function api(path, {method = "GET", body, key, timeout = 25000, authenticated = true, accept = "application/json"} = {}) {
    const headers = {Accept: accept};
    if (authenticated && credential) headers.Authorization = "Bearer " + credential;
    if (key) headers["Idempotency-Key"] = key;
    const fileBody = body instanceof Blob;
    if (body !== undefined) headers["Content-Type"] = fileBody ? "application/pdf" : "application/json";
    const response = await fetch(path, {
      method, headers, body: fileBody || body === undefined ? body : JSON.stringify(body),
      cache: "no-store", credentials: "omit", redirect: "error",
      signal: AbortSignal.timeout(timeout),
    });
    if (!response.ok) {
      let error;
      try { error = await response.json(); } catch { error = {}; }
      throw Object.assign(new Error("Solicitud fallida"), {status: response.status, code: error.code});
    }
    return response;
  }

  async function refresh() {
    dossier = await (await api(route)).json();
    draftProposal = null;
    sourcePreview = null;
    tgrPreview = null;
    siiEvidence = null;
    receiptEvidence = null;
  }

  async function loadProperties() {
    properties = (await (await api(propertyRoute)).json()).properties;
  }

  function button(text, action, disabled = false, operation = "", attempt = "") {
    return `<button type="button" class="btn primary" data-action="${action}" ${operation ? `data-operation="${operation}"` : ""}
      ${attempt ? `data-attempt="${escape(attempt)}"` : ""} ${busy || disabled ? "disabled" : ""}>${text}</button>`;
  }

  function section(title, body) {
    return `<section class="card"><h3>${title}</h3>${body}</section>`;
  }

  function matchesParcelRole(value, {block, lot}) {
    const role = value.includes("-") ? value.split("-").map(Number).join("-") : value;
    return role === `${block}-${lot}` || role === `${block}${lot}`;
  }

  function renderDossierEntry() {
    if (matchesParcelRole(caseRole, pilotParcel)) {
      return section(`Rol ${pilotRole} · ${pilotParcel.commune}`, `
        <p>Predio de ejemplo del piloto.</p>
        <div class="rowflex wrap gap">
          <a class="btn primary case-result" href="#cero-reparo">Ver ficha de ejemplo</a>
          ${button("Cambiar rol", "edit-case-role")}
        </div>`);
    }
    return section("Buscar expediente", `
      ${caseRole ? `<p role="status">El piloto no tiene un expediente para el rol ${escape(caseRole)}.</p>` : ""}
      <form id="case-role-form">
        <label class="field"><span>Rol predial</span>
          <input name="case-role" type="text" value="${escape(caseRole)}" autocomplete="off" required
            pattern="${parcelRolePattern}" maxlength="13" aria-describedby="case-role-help">
        </label>
        <p id="case-role-help">Ingresa la manzana y el predio, con o sin guion.</p>
        <div class="rowflex wrap gap">
          <button class="btn primary search-action" ${busy ? "disabled" : ""}>Buscar expediente</button>
          <a class="btn secondary" href="#cero-reparo">Ver un ejemplo</a>
        </div>
      </form>`);
  }

  function selectCaseRole(value) {
    caseRole = value;
    message = "";
    render();
    app.querySelector("#case-role-form input, .case-result")?.focus();
  }

  function renderWorkspaceEntry() {
    return `<section class="card"><h2 id="screen-title" tabindex="-1">Área de trabajo</h2>
      <p>Abre el enlace personal que te entrega el equipo para acceder a los expedientes y avisos de tu cuenta.</p>
      <a class="btn secondary" href="#agente">Consultar un avalúo público</a>
    </section>`;
  }

  function renderEntry(feedback) {
    const shortcuts = [
      ["checklist", "Antecedentes del predio", "Revisa documentos disponibles, faltantes y próximos pasos."],
      ["evidencia", "Evidencia del expediente", "Consulta al agente y revisa las fuentes de su respuesta."],
      ["fuji", "Integridad del manifiesto", "Comprueba el original o compara una copia."],
    ];
    return `<section class="product-intro"><p class="product-kicker">FojasIA</p>
      <h2 id="screen-title" tabindex="-1">¿Qué necesitas de una propiedad?</h2>
      <p id="service-status" class="page-sub" role="status">${escape(serviceStatus)}</p>
    </section>
    ${feedback}${renderConversationPanels()}
    <div class="product-grid">
      <section class="product-stack" aria-label="Antecedentes y evidencia">
        <nav aria-label="Accesos al expediente" class="entry-shortcuts">${shortcuts.map(([id, title, detail]) => `
          <a class="card" href="#cn-00/${id}"><strong>${title}</strong><span>${detail}</span></a>`).join("")}</nav>
      </section>
      <aside class="product-stack" aria-label="Gemelo digital">
        <section class="card product-feature"><h3>Cada documento, un nodo verificable</h3>
          <p>Revisa de dónde viene un documento y qué acredita.</p>
          <a class="btn secondary" href="#cero-reparo">Ver un gemelo digital</a>
        </section>
      </aside>
    </div>`;
  }

  function renderAssessmentCommunes(region, selected) {
    const communes = territorialRegions.find(item => item.code === region)?.communes ?? [];
    return `<option value="">${communes.length ? "Selecciona la comuna" : "Selecciona primero la región"}</option>
      ${communes.map(commune => `<option value="${escape(commune)}"${commune === selected ? " selected" : ""}>${escape(commune)}</option>`).join("")}`;
  }

  function renderAssessmentForm() {
    return `
      <form id="assessment-form">
        <div class="rowflex wrap gap assessment-fields">
          <label class="field"><span>Rol predial</span><input name="role" type="text" value="${escape(publicParcel.role)}"
            autocomplete="off" required pattern="[0-9]{1,6}-[0-9]{1,6}" maxlength="13" aria-describedby="case-role-help"></label>
          <div class="field"><label for="assessment-region"><span>Región</span></label>
            <select id="assessment-region" name="region" required>
              <option value="">Selecciona la región</option>
              ${territorialRegions.map(({code, name}) => `<option value="${code}"${code === publicParcel.region ? " selected" : ""}>${escape(name)}</option>`).join("")}
            </select></div>
          <div class="field"><label for="assessment-commune"><span>Comuna</span></label>
            <select id="assessment-commune" name="commune" required ${publicParcel.region ? "" : "disabled"}>
              ${renderAssessmentCommunes(publicParcel.region, publicParcel.commune)}
            </select></div>
        </div>
        <p id="case-role-help">Separa manzana y predio con un guion, por ejemplo, 123-45.</p>
        <button class="btn primary search-action" ${busy ? "disabled" : ""}>Consultar con el agente</button>
      </form>`;
  }

  function renderAssessmentResult() {
    if (!assessment) return "";
    const status = {
      not_found: "El SII informó que no encontró el predio.",
      manual_required: "El portal requiere una verificación en el navegador. Abre la fuente para continuar.",
      layout_changed: "El agente no pudo confirmar la respuesta del SII. Revisa la fuente oficial.",
      source_unavailable: "El SII no respondió al agente. Puedes volver a intentar o abrir el portal oficial.",
      busy: "El agente está consultando al SII. Intenta nuevamente en unos segundos.",
    };
    return `<div class="assessment-result" role="status">
        ${assessment.status === "ok" ? `<p><strong>Avalúo fiscal vigente · ${currency.format(assessment.amountClp)} CLP</strong></p>`
          : `<p>${status[assessment.status] ?? status.source_unavailable}</p>`}
        <p><a href="${officialPortals.sii.url}" target="_blank" rel="noreferrer">${assessment.status === "ok" && !publicAssessmentPdfUrl ? "Obtener el PDF en el SII" : "Fuente oficial · SII"}</a>
          ${assessment.observedAt ? ` · ${eventDate.format(new Date(assessment.observedAt))}` : ""}</p>
        ${assessment.status === "ok" ? `<div class="rowflex wrap gap">
          ${publicAssessmentPdfUrl ? `
            <a class="btn primary" href="${escape(publicAssessmentPdfUrl)}" target="_blank" rel="noopener noreferrer">Abrir PDF del SII</a>
            <a class="btn secondary" href="${escape(publicAssessmentPdfUrl)}" download="certificado-avaluo-sii.pdf">Descargar PDF del SII</a>
          ` : ""}
          <a class="btn secondary" href="#cero-reparo">Ver avalúo en Cero Reparo</a>
        </div>` : ""}
      </div>`;
  }

  function receivePublicAssessmentPdf(certificate) {
    if (typeof certificate !== "string" || certificate.length > 699_052) return;
    try {
      const contents = atob(certificate);
      if (contents.length > 512 * 1024 || !contents.startsWith("%PDF-") || !contents.trimEnd().endsWith("%%EOF")) return;
      const pdf = new Blob([Uint8Array.from(contents, character => character.charCodeAt(0))], {type: "application/pdf"});
      publicAssessmentPdfUrl = URL.createObjectURL(pdf);
    } catch {
      // The assessment still renders if a certificate could not be decoded.
    }
  }

  async function consultPublicSource(endpoint, body, navigation, receiveCertificate) {
    const response = await api(route + endpoint, {
      method: "POST", body, timeout: institutionalTimeout, authenticated: false,
      accept: "text/event-stream",
    });
    if (!response.headers.get("Content-Type")?.startsWith("text/event-stream")) {
      const result = await response.json();
      return result.mode === "live" ? result : {status: "source_unavailable"};
    }
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    const maxEventSize = receiveCertificate ? 710_000 : 70_000;
    let buffer = "";
    try {
      for (let count = 0; count < 4;) {
        const {done, value} = await reader.read();
        if (done) break;
        buffer += value;
        let end;
        while ((end = buffer.indexOf("\n\n")) >= 0 && count < 4) {
          if (end > maxEventSize || !buffer.startsWith("data: ")) throw new Error("Evento de navegación inválido");
          const event = JSON.parse(buffer.slice(6, end));
          buffer = buffer.slice(end + 2);
          count++;
          if (event.result) {
            if (event.result.mode === "live" && event.result.status === "ok") receiveCertificate?.(event.certificate);
            return event.result.mode === "live" ? event.result : {status: "source_unavailable"};
          }
          if (Object.hasOwn(browserStages, event.stage)) {
            navigation.phase = event.stage;
            navigation.stages.push(event.stage);
            if (event.preview) navigation.frames[event.stage] = event.preview;
            updateBrowserPane();
          }
        }
        if (buffer.length > maxEventSize) break;
      }
      return {status: "source_unavailable"};
    } finally {
      await reader.cancel().catch(() => {});
    }
  }

  function consultPropertyStatus(parcel, region) {
    Object.assign(publicParcel, parcel);
    assessmentQuery = {...parcel, region};
    publicRegistry = propertyRegistry(region, parcel.commune);
    assessment = null;
    if (publicAssessmentPdfUrl) URL.revokeObjectURL(publicAssessmentPdfUrl);
    publicAssessmentPdfUrl = null;
    assessmentNavigation = null;
    contributionNavigation = null;
    contribution = null;
    publicBrowserTool = "sii";
    browserSelections.clear();
    void perform(async () => {
      if (showingCaseConversation()) {
        if (diagnosisRequest?.role !== parcel.role || diagnosisRequest?.commune !== parcel.commune) {
          diagnosisRequest = {...parcel, requestId: crypto.randomUUID(), assistTgr: true};
        }
        try {
          conversationState = await (await api(route + "/conversacion/diagnostico", {
            method: "POST", body: diagnosisRequest,
          })).json();
          showPublicBrowser = false;
          diagnosisRequest = null;
          return;
        } catch (error) {
          if (error.code !== "workspace_diagnosis_forbidden") throw error;
          diagnosisRequest = null;
        }
      }
      showPublicBrowser = true;
      assessmentNavigation = {phase: "starting", frames: {}, stages: [], running: true};
      render();
      try {
        assessment = await consultPublicSource("/avaluo-publico?includeCertificate=true", parcel, assessmentNavigation,
                                               receivePublicAssessmentPdf);
      } catch {
        assessment = {status: "source_unavailable"};
      } finally {
        assessmentNavigation.running = false;
      }
      contributionNavigation = {phase: "after_assessment", frames: {}, stages: [], running: false};
      updateBrowserPane();
      await new Promise(resolve => setTimeout(resolve, siiToTgrDelay));
      Object.assign(contributionNavigation, {phase: "starting", running: true});
      publicBrowserTool = "tgr";
      updateBrowserPane();
      try {
        const result = await consultPublicSource("/contribuciones-publicas",
          {...parcel, region: Number(region), prepareOnly: true}, contributionNavigation);
        const reviewReason = result.reviewReason === "awaiting_search" ? "awaiting_search" : "open_portal";
        contribution = {...result, status: "manual_required", reviewReason, certificateAvailable: null};
      } catch {
        contribution = {status: "manual_required", reviewReason: "open_portal"};
      } finally {
        contributionNavigation.running = false;
      }
    });
  }

  async function loadPublicFuji() {
    if (fujiLoading) return;
    fujiLoading = true;
    updatePublicTrustCard();
    try { publicFuji = await (await api(route + "/fuji-publico", {authenticated: false})).json(); }
    catch { publicFuji = {status: "not_verifiable"}; }
    finally {
      fujiLoading = false;
      updatePublicTrustCard();
    }
  }

  function updatePublicTrustCard() {
    const host = app.querySelector("#public-trust-card");
    if (host) host.replaceWith(renderPublicTrustCard());
  }

  function publicInfrastructureUx() {
    const infra = infrastructureView(null, {publicFuji});
    if (publicFuji?.status !== "observed" && !fujiLoading) {
      infra.uxState = publicFuji?.status === "busy" ? "pendiente" : "desconocido";
      infra.explanation = publicFuji?.status === "busy"
        ? "Hay una lectura en curso. Intenta actualizar en unos segundos."
        : "No pudimos confirmar ahora si la infraestructura de pruebas responde.";
    } else if (fujiLoading) {
      infra.uxState = "pendiente";
      infra.explanation = "Consultando disponibilidad de la red de pruebas institucional.";
    }
    return infra;
  }

  function renderPublicTrustTechnicalPanel(infra) {
    const contracts = publicFuji?.contracts || {};
    const verification = publicFuji?.verification || {};
    const chainId = publicFuji?.chainId;
    const contractExplorerLinks = renderInstitutionalContractExplorerLinks(contracts, chainId);
    const explorer = fujiExplorerHref({...verification, chainId, rpcProfileId: "fuji-fojasia-institutional",
      deploymentKind: "institutional"});
    const smokeNote = verification.status === "match"
      ? "Comprobante de infraestructura disponible (lectura de despliegue)."
      : verification.status ? "Comprobante de infraestructura no confirmado." : "Sin comprobante en esta lectura.";
    return `<dl class="proof-list">
      <dt>Red blockchain</dt><dd>Avalanche Fuji C-Chain · entorno de pruebas</dd>
      <dt>Chain ID</dt><dd>${escape(publicFuji?.chainId ?? "—")}</dd>
      ${publicFuji?.blockNumber != null ? `<dt>Número de bloque</dt><dd>${escape(publicFuji.blockNumber)}</dd>` : ""}
      ${publicFuji?.freshness ? `<dt>Despliegue</dt><dd>${escape(publicFuji.freshness)}</dd>` : ""}
      <dt>Perfil RPC</dt><dd><code>fuji-fojasia-institutional</code></dd>
      <dt>Comprobantes</dt><dd>${escape(smokeNote)}</dd>
      ${verification.txHash ? `<dt>txHash (humo)</dt><dd><code>${escape(verification.txHash)}</code></dd>` : ""}
    </dl>
    ${contractExplorerLinks}
    ${verificationTechnical({
      chainId: publicFuji?.chainId,
      rpcProfileId: "fuji-fojasia-institutional",
      deploymentKind: "institutional",
      txHash: verification.txHash,
      receipt: {blockNumber: publicFuji?.blockNumber},
    })}
    ${explorer ? `<p><a class="btn secondary" href="${escape(explorer)}" target="_blank" rel="noopener noreferrer">Ver comprobante en Snowtrace (Fuji)</a></p>` : ""}
    <p class="trust-card-disclaimer">La infraestructura disponible no acredita dominio, avalúo, contribuciones ni el expediente FJ-0001.</p>`;
  }

  function renderPublicTrustCard() {
    const refreshAction = button(fujiLoading ? "Consultando…" : "Actualizar disponibilidad", "public-fuji", fujiLoading);
    const infra = publicInfrastructureUx();
    const meta = uxStateMeta[infra.uxState] || uxStateMeta.desconocido;
    const el = document.createElement("section");
    el.className = "card trust-card-horizontal";
    el.id = "public-trust-card";
    el.setAttribute("aria-labelledby", "public-trust-title");
    el.innerHTML = `
      <div class="trust-card-row">
        <div class="trust-card-copy">
          <p class="product-kicker">Disponibilidad de infraestructura · no es evidencia del predio</p>
          <h3 id="public-trust-title">Confianza y trazabilidad digital</h3>
          <p class="trust-card-status"><span class="badge ${meta.badge}">${escape(meta.label)}</span>
            ${escape(infra.explanation)}</p>
          <p class="trust-card-disclaimer">Revisa recibos y vinculación del expediente en el área de trabajo.</p>
        </div>
        <div class="trust-card-actions rowflex wrap gap">${refreshAction}
          <a class="btn secondary" href="#area-de-trabajo">Ir al área de trabajo</a></div>
      </div>
      <details class="blockchain-infra-panel trust-technical-panel">
        <summary>Detalles técnicos de infraestructura</summary>
        ${renderPublicTrustTechnicalPanel(infra)}
      </details>`;
    return el;
  }

  function renderPublicPropertyAntecedents() {
    const nodes = sampleDocuments.map(([name, source, description]) => `
      <details class="product-node property-antecedent-node">
        <summary><strong>${escape(name)}</strong><span>${escape(source)}</span></summary>
        <p>${escape(description)}</p>
      </details>`).join("");
    return `<section class="card property-antecedents" aria-labelledby="property-antecedents-title">
      <h3 id="property-antecedents-title">Dominio, avalúo y contribuciones</h3>
      <div class="product-nodes property-antecedent-nodes">${nodes}</div></section>`;
  }

  function renderLanding() {
    return `<section class="landing-hero" aria-labelledby="screen-title">
      <div class="landing-copy"><p class="product-kicker">FojasIA</p>
        <h2 id="screen-title" tabindex="-1">Estudio de títulos, documento por documento</h2>
        <p>Busca un predio con el agente y revisa de dónde viene cada antecedente.</p>
        <div class="rowflex wrap gap">
          <a class="btn primary search-action" href="#agente">Iniciar el agente</a>
          <a class="btn secondary" href="#cero-reparo">Ver el gemelo digital</a>
        </div>
      </div>
      <video autoplay loop controls playsinline muted preload="metadata" poster="portada-predial.jpg" aria-label="Video del proceso de estudio de títulos">
        <source src="video-proceso.mp4" type="video/mp4">
      </video>
    </section>`;
  }

  function renderPublicConsultation() {
    const title = {"cero-reparo": "Gemelo digital", llaves: "Llaves de consulta", consulta: "Consulta de propiedad"}[scenario];
    const header = `<div class="product-intro"><p class="product-kicker">Ejemplo de diseño</p>
      <h2 id="screen-title" tabindex="-1">${title}</h2><p>Rol ${pilotRole} · ${pilotParcel.commune}</p></div>`;
    if (scenario === "llaves") return `<div class="product-grid">
      <section class="product-stack">${header}
        ${section("Vista de quien recibe el enlace", `<p>Explora el formato de solo consulta con el predio sintético.</p>
          <a class="btn primary" href="#consulta">Abrir ejemplo de consulta</a>`)}</section>
      <aside class="card product-panel"><h3>Solo consulta</h3><p>La emisión de llaves privadas está pendiente.</p></aside>
    </div>`;
    const documents = sampleDocuments.map(([name, source, description]) => `<details class="product-node">
      <summary><strong>${name}</strong><span>${source}</span></summary><p>${description}</p></details>`).join("");
    const twin = scenario === "cero-reparo";
    const linkedAssessment = twin && assessment?.status === "ok" && assessmentQuery;
    const gridClass = twin ? " product-grid-single" : scenario === "consulta" ? " consultation-preview" : "";
    return `<div class="product-grid${gridClass}">
      <section class="product-stack product-stack-full">${twin ? `<div class="product-intro">
        <h2 id="screen-title" tabindex="-1">Gemelo digital</h2><p>Rol ${pilotRole} · ${pilotParcel.commune}</p></div>` : header}
      ${linkedAssessment ? section("Avalúo oficial del SII", `<p>${escape(assessmentQuery.commune)} · Rol ${escape(assessmentQuery.role)}</p>
        <p><strong>${currency.format(assessment.amountClp)} CLP</strong> · ${escape(eventDate.format(new Date(assessment.observedAt)))}</p>`) : ""}
      ${twin ? renderPublicPropertyAntecedents() : ""}
      ${twin ? renderPublicTrustCard().outerHTML : ""}
      ${twin ? "" : `<section class="card">
        <h3>Documentos del ejemplo</h3><div class="product-nodes">${documents}</div>
      </section>`}${twin && dossier ? renderInstitutional(dossier.institutional, false) + renderProof(dossier.review, {trustPanel: false}) : ""}</section>
      ${twin ? "" : `<aside class="product-stack">
        ${section("Origen y vigencia", '<p>Abre un documento para conocer su fuente y qué acredita.</p><a class="btn secondary" href="#llaves">Volver a Llaves</a>')}</aside>`}
    </div>`;
  }

  function renderProgress() {
    const {document, approval, receptionStatus, review} = dossier;
    const approvalLabel = !approval ? "Por solicitar"
      : approval.status === "pending" && Date.parse(approval.expiresAt) <= Date.now() ? "Vencida"
      : decisions[approval.status] || "Pendiente";
    const milestones = [
      ["expediente", "Inscripción", document ? "Registrada" : "Pendiente", document ? "green" : "orange"],
      ["aprobacion", "Decisión humana", approvalLabel, approval?.status === "approved" ? "green"
        : approval?.status === "rejected" ? "red" : "orange"],
      ["recepcion", "Recepción documental", receptionStatus === "received" ? "Registrada"
        : receptionStatus === "pending_reception" ? "Por registrar" : "Bloqueada", receptionStatus === "received" ? "green" : "orange"],
      ["revision", "Manifiesto", review?.manifest_sha256 ? "Registrado" : "Pendiente", review?.manifest_sha256 ? "green" : "orange"],
    ];
    return `<section class="card" aria-labelledby="case-progress-title"><h3 id="case-progress-title">Progreso del expediente</h3>
      <ul class="case-progress">${milestones.map(([id, label, state, tone]) => `
        <li><a href="#${scenario}/${id}">${label}</a><span class="badge ${tone}">${escape(state)}</span></li>`).join("")}</ul></section>`;
  }

  function renderProperties() {
    const heading = `<h2 class="page-title" id="screen-title" tabindex="-1">Mis propiedades</h2>`;
    if (!dossier) return `<div class="product-grid">
      <section class="product-stack"><div class="product-intro">${heading}</div>
        ${section("Propiedad de ejemplo", `<a class="product-record" href="#cero-reparo"><strong>${pilotParcel.commune}</strong><span>Rol ${pilotRole} · Ejemplo de diseño</span></a>`)}</section>
      <aside class="card product-panel"><h3>Seguimiento predial</h3><p>Consulta tus predios y avisos desde tu enlace personal.</p>
        <a class="btn secondary" href="#area-de-trabajo">Área de trabajo</a></aside>
    </div>`;
    if (!properties) return heading;
    if (properties.length === 0) return heading + "<p>Esta cuenta no tiene predios autorizados.</p>";

    const results = propertyRole ? properties.filter(property => matchesParcelRole(propertyRole, property)) : properties;

    return heading + `<form id="property-role-form" class="card property-filter">
        <label class="field"><span>Rol predial</span>
          <input name="property-role" value="${escape(propertyRole)}" autocomplete="off"
            pattern="${parcelRolePattern}" maxlength="13" aria-describedby="property-role-help">
        </label>
        <button class="btn primary" ${busy ? "disabled" : ""}>Filtrar predios</button>
        ${propertyRole ? '<button type="button" class="btn secondary" data-action="clear-property-role">Quitar filtro</button>' : ""}
        <p id="property-role-help">Escribe la manzana y el predio, con o sin guion.</p>
      </form>
      ${results.length === 0 ? '<p role="status">Ningún predio autorizado coincide con ese rol.</p>' : ""}
      ${results.map(property => section(escape(property.commune), `
        <p>Rol ${escape(property.block)}-${escape(property.lot)} · Manzana ${escape(property.block)}, predio ${escape(property.lot)}</p>
        <p><span class="badge neutral">Simulación</span>
        <span class="badge ${property.active ? "green" : "neutral"}">${property.active ? "Seguimiento activo" : "Seguimiento inactivo"}</span></p>
        <button class="btn secondary" type="button" data-action="tracking" data-property="${escape(property.id)}" ${busy ? "disabled" : ""}>
          ${property.active ? "Pausar seguimiento" : "Activar seguimiento"}</button>
        ${property.latest ? `<p>Último avalúo simulado · ${currency.format(property.latest.amount_clp)} CLP · ${period(property.latest.period)}</p>`
          : "<p>Aún no hay una observación de referencia.</p>"}
        ${property.last_review_status === "failed" ? "<p>La revisión se reintentará. Se conserva el último avalúo válido.</p>" : ""}
        <h4>Avisos</h4>
        ${property.alerts.length ? `<ul class="property-alerts">${property.alerts.map(notice => `
          <li><strong>Cambio de avalúo · Simulación</strong>
            <dl><dt>Anterior</dt><dd>${currency.format(notice.previous.amount_clp)} CLP · ${period(notice.previous.period)}</dd>
            <dt>Nuevo</dt><dd>${currency.format(notice.current.amount_clp)} CLP · ${period(notice.current.period)}</dd></dl>
            <p>Origen · ${escape(notice.current.source)}</p>
            <p>Próximo paso · ${escape(notice.next_step)}</p>
          </li>`).join("")}</ul>` : "<p>Aún no hay avisos de cambio.</p>"}`)).join("")}`;
  }

  function setPropertyRole(value) {
    propertyRole = value;
    render();
    app.querySelector('[name="property-role"]')?.focus();
  }

  function deliveryDetails(delivery) {
    const states = {pending: "Pendiente", blocked: "Bloqueado", review: "Revisión humana", expired: "Vencido", valid: "Vigente"};
    return `<ul class="delivery-checklist">${delivery.items.map(item => `
      <li class="delivery-item">
        <strong>${escape(item.label)}</strong> <span class="badge ${item.state === "valid" ? "green" : "orange"}">${states[item.state]}</span>
        <p>${escape(item.source)} · ${escape(item.version)}</p>
        <p>Responsable · ${escape(item.owner)}</p>
        ${item.started ? "<p>Formulario iniciado</p>" : ""}
        ${item.missing.length ? `<p>Datos faltantes · ${escape(item.missing.join(" y "))}</p>` : ""}
        <p>Próximo paso · ${escape(item.nextStep)}</p>
      </li>`).join("")}</ul>
      ${delivery.findings.length ? `<ul>${delivery.findings.map(finding => `<li>${escape(finding)}</li>`).join("")}</ul>` : ""}
      <p>Objetivo del expediente · preparar la entrega para revisión y aprobación por rol.</p>`;
  }

  function institutionalSources() {
    return section("Fuentes institucionales", `
      <p>Comprobaciones del 19 de diciembre de 2026 en los portales oficiales.</p>
      ${dossier.conversationalWorkspace ? '<p><a href="#conversacion">Ver la interacción del agente</a></p>' : ""}
      <ul class="delivery-checklist">
        <li class="delivery-item"><strong><a href="${officialPortals.sii.url}" rel="noreferrer">SII</a></strong>
          <span class="badge neutral">Lectura asistida</span><p>Se observó avalúo vigente. El listado dejó el período fiscal sin informar.</p></li>
        <li class="delivery-item"><strong><a href="${officialPortals.cbr.url}" rel="noreferrer">CBR de Buin</a></strong>
          <span class="badge orange">Intervención humana</span><p>El índice requiere un control interactivo. La coincidencia registral sigue pendiente.</p></li>
        <li class="delivery-item"><strong><a href="${officialPortals.tgr.url}" rel="noreferrer">TGR</a></strong>
          <span class="badge orange">Revisión asistida</span><p>Confirmación pendiente del certificado.</p></li>
      </ul>${dossier.browserLookup ? button("Consultar fuente de prueba con el agente", "preview-source") : ""}
      ${renderSourcePreview()}`);
  }

  function renderSourcePreview() {
    if (!sourcePreview) return "";
    const summary = {
      not_found: "El portal de prueba indicó que no encontró el predio.",
      manual_required: "La consulta requiere intervención de un operador.",
      layout_changed: "El flujo no pudo confirmar el resultado. Revisa el portal con un operador.",
      source_unavailable: "La fuente de prueba no está disponible. Vuelve a intentar más tarde.",
    };
    const result = sourcePreview.status === "ok"
      ? `Avalúo de prueba · ${currency.format(sourcePreview.amountClp)} CLP. ${eventDate.format(new Date(sourcePreview.observedAt))}`
      : summary[sourcePreview.status] ?? summary.source_unavailable;
    return `<div class="callout info" role="status"><div>
      <p><strong>Simulación · Portal ficticio SII</strong></p><p>${escape(result)}</p></div></div>`;
  }

  function timeline() {
    const events = [...(dossier.timeline ?? [])];
    if (dossier.receptionStatus === "received") {
      const source = {documentVersion: dossier.document.version, simulated: true};
      events.push({...source, kind: "case.received", at: dossier.review.received_at, role: "gestor"});
      if (dossier.review.reviewed_at) events.push({...source, kind: "case.reviewed", at: dossier.review.reviewed_at, role: "profesional"});
    }
    events.sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
    const items = events.map(event => {
      const decision = event.kind === "approval.decided" ? decisions[event.state] : null;
      const title = decision ? `Solicitud ${decision.toLowerCase()}` : eventNames[event.kind] || event.kind;
      return `<li><strong>${escape(title)}</strong>
        <div>${escape(roles[event.role] || "Sistema")} · ${escape(eventDate.format(new Date(event.at)))}</div>
        ${event.documentVersion ? `<div>Versión del documento ${escape(event.documentVersion)}</div>` : ""}
        ${event.simulated ? "<div>Simulación</div>" : ""}
        ${event.destination ? `<details class="audit-disclosure inline-audit"><summary>Destino técnico</summary><code>${escape(event.destination)}</code></details>` : ""}</li>`;
    }).join("");
    return `<details class="card" ${[3, 7].includes(step) ? "open" : ""}><summary>Historial del expediente</summary>
      ${items ? `<ol class="timeline-list">${items}</ol>` : "<p>Aún no hay eventos registrados.</p>"}</details>`;
  }

  function approvalDestinationLabel(destination) {
    if (!destination) return "Sin destino definido";
    if (/cbr|cn00-cbr/i.test(destination)) return "Conservador de Bienes Raíces de Buin (simulación)";
    if (/^synthetic:/i.test(destination)) return "Institución de prueba del piloto";
    return escape(destination);
  }

  function approvalNextActivity(approval, expired) {
    if (!approval) return "";
    if (expired) return "Solicitar una nueva aprobación con alcance vigente.";
    if (approval.status === "rejected") return "Corregir antecedentes o solicitar una nueva aprobación.";
    if (approval.status === "approved") return "Registrar la recepción documental con el gestor.";
    if (approval.status === "pending") return "El rol aprobador debe aprobar o rechazar la solicitud.";
    return "";
  }

  function renderApproval(approval, role) {
    if (!approval) return section("Bandeja de aprobación", "<p>La solicitud todavía no se ha ingresado.</p>");
    const pending = approval.status === "pending";
    const expired = pending && Date.parse(approval.expiresAt) <= Date.now();
    const status = expired ? "Vencida" : pending ? "En pausa para aprobación" : decisions[approval.status];
    const next = approvalNextActivity(approval, expired);
    const audit = `<dl class="proof-list">
      <dt>Identificador del evento</dt><dd><code>${escape(approval.eventId)}</code></dd>
      <dt>Huella del alcance (SHA-256)</dt><dd><code>${escape(approval.scopeSha256)}</code></dd>
      <dt>Destino técnico</dt><dd><code>${escape(approval.destination)}</code></dd>
      <dt>Versión interna del flujo</dt><dd>${escape(approval.workflowVersion)}</dd></dl>`;
    return section("Bandeja de aprobación", `
      <p class="pilot-notice"><span class="badge neutral">Piloto sintético</span> Solicitud de prueba; no reemplaza trámites reales ante el CBR.</p>
      <dl class="proof-list operational-summary">
        <dt>Estado</dt><dd><strong>${escape(status)}</strong></dd>
        <dt>Solicitud</dt><dd>Antecedente registral simulado · Buin</dd>
        <dt>Solicitante</dt><dd>Gestor documental</dd>
        <dt>Destinatario</dt><dd>${approvalDestinationLabel(approval.destination)}</dd>
        <dt>Vigencia</dt><dd>${escape(eventDate.format(new Date(approval.expiresAt)))}</dd>
        ${next ? `<dt>Próxima actividad</dt><dd>${escape(next)}</dd>` : ""}</dl>
      <details class="audit-disclosure"><summary>Detalles de auditoría</summary>${audit}</details>
      ${approval.status === "rejected" ? "<p>La recepción documental permanece bloqueada hasta una nueva aprobación.</p>" : ""}
      ${pending && !expired ? `<div class="rowflex wrap gap">
        ${button("Aprobar", "approve", role !== "aprobador")}${button("Rechazar", "reject", role !== "aprobador")}</div>` : ""}`);
  }

  function renderProposal() {
    if (!draftProposal) return "";
    const {status, citation, action, responsible, decision, workflowVersion} = draftProposal;
    const nextSteps = {register_inscription: "Registrar la inscripción de prueba", request_approval: "Solicitar aprobación al rol aprobador",
      review_sources: "Revisar las fuentes del expediente con el profesional"};
    return `<div class="card" role="status"><p><strong>${status === "proposed" ? "Propuesta simulada" : "Propuesta en pausa"}</strong></p>
      <p>Responsable · ${escape(roles[responsible])} · Versión del flujo ${escape(workflowVersion)}</p>
      ${citation ? `<p><q>${escape(citation.quote)}</q> · ${escape(citation.source)} · pág. ${escape(citation.page)} · <code>${escape(citation.version.slice(0, 12))}</code></p>` : ""}
      <p>${decision ? `Decisión registrada · ${escape(decisions[decision.status])}` : `Próximo paso · ${escape(nextSteps[action])}`}</p></div>`;
  }

  function verificationNote(result) {
    return verificationNotes[result?.reason] || "";
  }

  const uxStateMeta = {
    verificado: {badge: "green", label: "Verificado"},
    disponible: {badge: "blue", label: "Disponible"},
    pendiente: {badge: "orange", label: "Pendiente"},
    desconocido: {badge: "neutral", label: "Desconocido"},
    "no-habilitado": {badge: "neutral", label: "No habilitado"},
  };

  const blockchainDimensionTitles = {
    certification: "Certificación blockchain",
    integrity: "Integridad documental",
    infrastructure: "Infraestructura blockchain",
    binding: "Vinculación del expediente",
    handoff: "Transferencia y acuse documental",
  };

  function pilotSyntheticNotice(compact = false) {
    const text = "Documentos y decisiones de Buin son de ejemplo (CN-00 / FJ-0001).";
    return compact ? `<p class="pilot-notice"><span class="badge neutral">Piloto sintético</span> ${text}</p>`
      : `<div class="callout subtle pilot-notice" role="note"><p><strong>Piloto sintético</strong> · ${text}</p></div>`;
  }

  function isAnvilLabTrace(trace) {
    const profile = trace?.rpcProfileId || "";
    return /anvil|lab/i.test(profile) || trace?.environment === "anvil-lab";
  }

  function isCaseUnbound(trace) {
    return !trace || trace.binding === "unbound" || trace.case?.status === "unbound"
      || trace.case?.confirmed === false;
  }

  const INSTITUTIONAL_CONTRACT_ORDER = [
    "ParticipantRegistry", "CaseRegistry", "HandoffRegistry",
    "DocumentRegistry", "ApprovalRegistry", "ManifestRegistry",
  ];
  const institutionalContractLabels = {
    ParticipantRegistry: "Registro de participantes",
    CaseRegistry: "Registro de casos",
    HandoffRegistry: "Registro de entregas y acuses",
    DocumentRegistry: "Registro documental",
    ApprovalRegistry: "Registro de aprobaciones",
    ManifestRegistry: "Registro de manifiestos",
  };

  function fujiExplorerHref(result) {
    if (!result || isAnvilLabTrace({rpcProfileId: result.rpcProfileId, environment: result.environment})) return "";
    if (result.chainId !== 43113 || !/^0x[a-f0-9]{64}$/i.test(result.txHash || "")) return "";
    return `https://testnet.snowtrace.io/tx/${result.txHash}`;
  }

  function fujiContractExplorerHref(chainId, address) {
    if (Number(chainId) !== 43113) return "";
    const normalized = typeof address === "string" ? address.trim() : "";
    if (!/^0x[a-fA-F0-9]{40}$/.test(normalized)) return "";
    return `https://testnet.snowtrace.io/address/${normalized}`;
  }

  function renderInstitutionalContractExplorerLinks(contracts, chainId) {
    if (!contracts || Number(chainId) !== 43113) return "";
    const items = INSTITUTIONAL_CONTRACT_ORDER.map((technicalName) => {
      const address = contracts[technicalName];
      const href = fujiContractExplorerHref(chainId, address);
      if (!href) return "";
      const label = institutionalContractLabels[technicalName] || technicalName;
      return `<li class="contract-explorer-item">
        <p class="contract-explorer-heading"><strong>${escape(label)}</strong>
          <span class="contract-explorer-technical">(<code>${escape(technicalName)}</code>)</span></p>
        <p class="contract-explorer-address"><code>${escape(address)}</code></p>
        <p><a class="btn secondary contract-explorer-link" href="${escape(href)}"
          target="_blank" rel="noopener noreferrer">Ver contrato en Snowtrace (Fuji)</a></p>
      </li>`;
    }).filter(Boolean).join("");
    if (!items) return "";
    return `<section class="contract-explorer-block" aria-labelledby="contract-explorer-title">
      <h4 id="contract-explorer-title">Información técnica avanzada</h4>
      <p class="trust-card-disclaimer">Cada enlace abre el <strong>contrato desplegado</strong> en Avalanche Fuji.
        No demuestra por sí solo <strong>código fuente verificado</strong> ni <strong>evidencia documental</strong>
        del expediente FJ-0001.</p>
      <ul class="contract-explorer-list">${items}</ul>
    </section>`;
  }

  function renderBlockchainDimension({dimension, uxState, explanation, nextStep = "", summaryRows = [], auditRows = [],
    technicalHtml = "", explorerHref = "", operational = false, title: customTitle = ""} = {}) {
    const meta = uxStateMeta[uxState] || uxStateMeta.desconocido;
    const title = customTitle || blockchainDimensionTitles[dimension] || dimension;
    const audit = (auditRows.length ? auditRows : summaryRows)
      .map(([label, value]) => `<dt>${escape(label)}</dt><dd>${value}</dd>`).join("");
    const technicalBlock = technicalHtml || explorerHref
      ? `<details class="blockchain-technical"><summary>Información técnica blockchain</summary>
        ${technicalHtml}${explorerHref ? `<p><a class="btn secondary" href="${escape(explorerHref)}" target="_blank" rel="noopener noreferrer">Ver transacción en Snowtrace (Fuji)</a></p>` : ""}</details>`
      : "";
    if (operational) {
      return `<article class="blockchain-dimension ux-${uxState}" data-dimension="${escape(dimension)}" role="status">
        <div class="rowflex between wrap gap"><div><h4 class="blockchain-title">${escape(title)}</h4></div>
        <span class="badge ${meta.badge}">${escape(meta.label)}</span></div>
        <p class="blockchain-lead">${escape(explanation)}</p>
        ${nextStep ? `<p class="blockchain-next"><strong>Próxima actividad:</strong> ${escape(nextStep)}</p>` : ""}
        ${audit ? `<details class="audit-disclosure"><summary>Detalles de auditoría</summary><dl class="proof-list">${audit}</dl></details>` : ""}
        ${technicalBlock}</article>`;
    }
    return `<article class="blockchain-dimension ux-${uxState}" data-dimension="${escape(dimension)}" role="status">
      <div class="rowflex between wrap gap"><div><h4 class="blockchain-title">${escape(title)}</h4></div>
      <span class="badge ${meta.badge}">${escape(meta.label)}</span></div>
      <p class="blockchain-lead">${escape(explanation)}</p>
      ${nextStep ? `<p class="blockchain-next"><strong>Próxima actividad:</strong> ${escape(nextStep)}</p>` : ""}
      ${audit ? `<dl class="proof-list blockchain-summary">${audit}</dl>` : ""}
      ${technicalBlock}</article>`;
  }

  function verificationTechnical(result, extraRows = "") {
    if (!result) return extraRows;
    const registered = result.registeredAt || result.receipt?.registeredAt;
    const deploymentLabel = result.deploymentKind === "institutional" ? "Despliegue institucional"
      : result.deploymentKind === "historical" ? "Despliegue histórico" : "Origen informado por el servidor";
    const note = verificationNote(result);
    return `<dl class="proof-list">
      ${result.environment ? `<dt>Entorno</dt><dd>${escape(result.environment)}</dd>` : ""}
      <dt>Despliegue</dt><dd>${escape(deploymentLabel)}</dd>
      ${result.rpcProfileId ? `<dt>Perfil RPC</dt><dd><code>${escape(result.rpcProfileId)}</code></dd>` : ""}
      ${result.chainId ? `<dt>Chain ID</dt><dd>${escape(result.chainId)}</dd>` : ""}
      ${result.contractAddress ? `<dt>DocumentRegistry</dt><dd><code>${escape(result.contractAddress)}</code></dd>` : ""}
      ${result.txHash ? `<dt>txHash</dt><dd><code>${escape(result.txHash)}</code></dd>` : ""}
      ${result.receipt?.blockNumber != null ? `<dt>Bloque</dt><dd>${escape(result.receipt.blockNumber)}</dd>` : ""}
      ${registered ? `<dt>Registro</dt><dd>${escape(eventDate.format(new Date(registered)))}</dd>` : ""}
      ${note ? `<dt>Nota</dt><dd>${escape(note)}</dd>` : ""}
      ${extraRows}
    </dl>`;
  }

  function documentIntegrityView(review, verification) {
    const trace = dossier?.institutional;
    const unbound = isCaseUnbound(trace);
    if (!review?.manifest_sha256) {
      return {uxState: "pendiente",
        explanation: "Aún no hay manifiesto profesional. Sin él no puedes contrastar integridad documental.",
        nextStep: "Registrar la revisión y el manifiesto en el expediente.",
        summaryRows: [], technicalHtml: ""};
    }
    const auditRows = [["Huella del manifiesto (SHA-256)", `<code>${escape(review.manifest_sha256)}</code>`]];
    if (!verification) {
      return {uxState: "disponible",
        explanation: "Manifiesto registrado en el expediente. La huella digital está disponible para comparar copias; aún no hay comprobación contra la red.",
        nextStep: "Descargar el manifiesto o verificar una copia cuando corresponda.",
        auditRows, summaryRows: [["Integridad", "Huella calculada · solo expediente"]], technicalHtml: ""};
    }
    if (verification.status === "match" && !unbound) {
      return {uxState: "verificado",
        explanation: "Integridad comprobada: la huella coincide con un registro confirmado en la red de pruebas.",
        auditRows: [...auditRows, ["Resultado", "Coincide con registro Fuji"]],
        summaryRows: [["Integridad", "Comprobada en red de pruebas"]],
        technicalHtml: verificationTechnical(verification)};
    }
    if (verification.status === "match" && unbound) {
      return {uxState: "disponible",
        explanation: "Integridad del archivo comprobada en la red de pruebas, sin vinculación institucional del expediente completo.",
        nextStep: "Completar vinculación institucional cuando esté habilitada.",
        auditRows: [...auditRows, ["Recibo en red", "Coincide · expediente no vinculado"]],
        summaryRows: [["Integridad", "Archivo comprobado · caso pendiente de anclaje"]],
        technicalHtml: verificationTechnical(verification)};
    }
    return {uxState: verification.status === "mismatch" ? "desconocido" : "pendiente",
      explanation: verificationNote(verification) || "La comprobación en la red no pudo completarse o no coincide.",
      nextStep: "Revisar la copia del manifiesto o reintentar la lectura.",
      auditRows, summaryRows: [["Integridad", "Pendiente o no verificable"]],
      technicalHtml: verificationTechnical(verification)};
  }

  function infrastructureView(trace, {publicFuji = null} = {}) {
    if (isAnvilLabTrace(trace)) {
      return {uxState: "disponible",
        explanation: "Lectura del laboratorio Anvil. Es un ensayo sintético: no uses estos datos como evidencia Fuji de demo ni como vínculo de FJ-0001.",
        summaryRows: [["Entorno", "Anvil LAB"]], technicalHtml: trace ? verificationTechnical({rpcProfileId: trace.rpcProfileId, chainId: trace.chainId}) : ""};
    }
    const observed = publicFuji?.status === "observed" || (trace && trace.status !== "not_verifiable");
    const smoke = trace?.documents?.smoke || publicFuji?.verification || {};
    if (!observed) {
      return {uxState: "desconocido",
        explanation: "No pudimos confirmar ahora la lectura de contratos en Fuji. El expediente local sigue operativo.",
        nextStep: "Actualizar la lectura de infraestructura o reintentar más tarde."};
    }
    if (smoke.verification === "mismatch" || smoke.status === "mismatch") {
      return {uxState: "desconocido", explanation: "La lectura de infraestructura no coincide con lo esperado. Requiere revisión técnica."};
    }
    const smokeOk = smoke.confirmed || smoke.status === "match";
    return {uxState: smokeOk ? "disponible" : "pendiente",
      explanation: smokeOk
        ? "La red de pruebas Fuji responde. La disponibilidad de infraestructura no acredita documentos ni decisiones de FJ-0001."
        : "La red de pruebas Fuji está parcialmente disponible; la lectura de contratos sigue pendiente.",
      auditRows: [
        ["Red", `Avalanche Fuji · pruebas (${escape(trace?.chainId || publicFuji?.chainId || 43113)})`],
        ["Verificación de despliegue", smokeOk ? "Disponible" : "Pendiente"],
      ],
      summaryRows: [
        ["Red de pruebas", smokeOk ? "Disponible" : "Pendiente"],
      ],
      technicalHtml: trace ? verificationTechnical(smoke, [
        trace.blockNumber ? `<dt>Bloque observado</dt><dd>${escape(trace.blockNumber)}</dd>` : "",
      ].join("")) : "",
      explorerHref: fujiExplorerHref(smoke)};
  }

  function caseBindingView(trace) {
    if (!trace) {
      return {uxState: "desconocido", explanation: "No hay lectura institucional para este expediente en esta sesión."};
    }
    if (trace.status === "not_verifiable") {
      return {uxState: "desconocido",
        explanation: verificationNotes[trace.reason] || "La vinculación on-chain no pudo consultarse."};
    }
    if (isAnvilLabTrace(trace)) {
      return {uxState: "pendiente",
        explanation: "FJ-0001 aún no está integrado como caso institucional en el ensayo Anvil LAB.",
        nextStep: "Completar integración pendiente; hasta entonces opera como piloto local."};
    }
    if (isCaseUnbound(trace)) {
      return {uxState: "pendiente",
        explanation: trace.note || "El expediente FJ-0001 aún no está anclado al caso institucional en la red.",
        nextStep: "No interpretar infraestructura disponible ni huellas locales como vinculación efectiva del caso.",
        summaryRows: [["Vinculación", "Pendiente de anclaje institucional"]],
        auditRows: [["Lectura on-chain", stageLabel(trace.case)]]};
    }
    if (trace.case?.confirmed) {
      return {uxState: "verificado",
        explanation: "El caso institucional aparece confirmado en la red para este expediente.",
        summaryRows: [["Vinculación", "Confirmada en red de pruebas"]],
        auditRows: [["Caso on-chain", stageLabel(trace.case)]],
        technicalHtml: verificationTechnical({chainId: trace.chainId, rpcProfileId: trace.rpcProfileId})};
    }
    return {uxState: "desconocido",
      explanation: "Hay lectura parcial, pero no es posible afirmar vinculación completa del expediente.",
      summaryRows: [["Vinculación", "Parcial o desconocida"]],
      auditRows: [["Caso on-chain", stageLabel(trace.case)]]};
  }

  function handoffView(trace, receipt) {
    if (!receipt || receipt.status !== "received") {
      return {uxState: "pendiente",
        explanation: "Todavía no hay recepción documental registrada para contrastar entrega y acuse.",
        nextStep: "Completar aprobación, recepción y registro del documento."};
    }
    const {document: source, verification: result} = receipt;
    const unbound = isCaseUnbound(trace);
    const auditRows = [
      ["Documento recibido", `Versión ${escape(source.version)}`],
      ["Huella SHA-256", `<code>${escape(source.sha256)}</code>`],
    ];
    const operationalRows = (local, chain) => [
      ["Recepción en expediente", local],
      ["Entrega en red de pruebas", chain],
    ];
    if (result?.status === "match" && !unbound) {
      return {uxState: "verificado",
        explanation: "Recepción registrada en el expediente y entrega confirmada en la red de pruebas.",
        auditRows,
        summaryRows: operationalRows("Registrada", "Confirmada"),
        technicalHtml: verificationTechnical(result),
        explorerHref: fujiExplorerHref(result)};
    }
    if (result?.status === "match" && unbound) {
      return {uxState: "disponible",
        explanation: "Recepción local registrada; la red confirma el archivo recibido, pero el expediente FJ-0001 sigue sin anclaje institucional.",
        nextStep: "No confundir acuse del archivo con vínculo institucional del caso.",
        auditRows,
        summaryRows: operationalRows("Registrada", "Archivo confirmado · caso sin anclar"),
        technicalHtml: verificationTechnical(result),
        explorerHref: fujiExplorerHref(result)};
    }
    return {uxState: result ? "desconocido" : "pendiente",
      explanation: verificationNote(result) || "Recepción local disponible; falta confirmar registro en la red.",
      nextStep: "Comprobar registro del documento en la red cuando la recepción esté lista.",
      auditRows,
      summaryRows: operationalRows("Registrada", result ? "Desconocido" : "Pendiente"),
      technicalHtml: verificationTechnical(result)};
  }

  function blockchainCertificationSummary(trace, review, verification, receipt) {
    const unbound = isCaseUnbound(trace);
    const anvil = isAnvilLabTrace(trace);
    const hasManifest = Boolean(review?.manifest_sha256);
    const receivedLocal = dossier?.receptionStatus === "received";
    const integrity = documentIntegrityView(review, verification);
    const binding = caseBindingView(trace);
    const handoff = handoffView(trace, receipt);
    if (anvil) {
      return {uxState: "pendiente",
        explanation: "Ensayo de laboratorio (Anvil): opera como piloto local; no usar como certificación Fuji de demo.",
        nextStep: "Continuar flujo documental en la plataforma; integración institucional pendiente."};
    }
    if (!dossier?.document) {
      return {uxState: "pendiente",
        explanation: "Aún no hay documento asociado al expediente.",
        nextStep: "Registrar la inscripción de prueba."};
    }
    if (integrity.uxState === "verificado" && handoff.uxState === "verificado" && binding.uxState === "verificado") {
      return {uxState: "verificado",
        explanation: "Documento, vinculación y recepción alineados según lecturas disponibles en la red de pruebas.",
        nextStep: "Conservar evidencia de auditoría desplegable para revisión especializada."};
    }
    if (unbound) {
      return {uxState: receivedLocal || hasManifest ? "disponible" : "pendiente",
        explanation: "Documento y actividades disponibles en el expediente. La vinculación institucional on-chain de FJ-0001 permanece pendiente (mensaje único).",
        nextStep: binding.nextStep || "No inferir éxito del caso por la sola disponibilidad de la red de pruebas."};
    }
    const states = [integrity.uxState, binding.uxState, handoff.uxState];
    if (states.includes("desconocido")) {
      return {uxState: "desconocido",
        explanation: "Hay lecturas incompletas o contradictorias; revisa auditoría antes de decidir.",
        nextStep: "Abrir detalles de auditoría y comprobar pendientes."};
    }
    return {uxState: "pendiente",
      explanation: "Certificación parcial: faltan pasos documentales o registros en la red.",
      nextStep: integrity.nextStep || handoff.nextStep || binding.nextStep || ""};
  }

  function renderBlockchainClarityOverview({trace, review, verification, receipt, publicFuji = null,
    includeInfrastructure = true, operational = false} = {}) {
    const wrap = view => renderBlockchainDimension({...view, operational});
    const dims = [
      wrap({dimension: "integrity", ...documentIntegrityView(review, verification)}),
      wrap({dimension: "binding", ...caseBindingView(trace)}),
      wrap({dimension: "handoff", ...handoffView(trace, receipt)}),
      includeInfrastructure ? wrap({dimension: "infrastructure", ...infrastructureView(trace, {publicFuji})}) : "",
    ].filter(Boolean);
    return `<div class="blockchain-overview" aria-label="Detalle blockchain por dimensión">${dims.join("")}</div>`;
  }

  function renderWeb3TrustPanel({trace, review, verification, receipt, publicFuji = null, includeInfrastructure = true} = {}) {
    const cert = blockchainCertificationSummary(trace, review, verification, receipt);
    const infra = infrastructureView(trace, {publicFuji});
    return `${pilotSyntheticNotice()}
      ${renderBlockchainDimension({dimension: "certification", operational: true, ...cert})}
      <details class="audit-disclosure blockchain-audit-bundle"><summary>Detalles de auditoría blockchain</summary>
        ${renderBlockchainClarityOverview({trace, review, verification, receipt, publicFuji, includeInfrastructure: false, operational: true})}
      </details>
      ${includeInfrastructure ? `<details class="blockchain-infra-panel"><summary>Infraestructura de red (técnico)</summary>
        ${renderBlockchainDimension({dimension: "infrastructure", operational: true, ...infra})}</details>` : ""}`;
  }

  function renderOrigin(result, options = {}) {
    const trace = options.trace || dossier?.institutional;
    return renderBlockchainDimension({
      dimension: "integrity",
      ...documentIntegrityView(dossier?.review, result),
      explorerHref: fujiExplorerHref(result),
    });
  }

  function renderReceptionManual() {
    const {document: original, review, role} = dossier;
    const hasReceipt = dossier.receptionStatus === "received";
    if (!hasReceipt) {
      return section("Recepción manual", `<p>La recepción del documento de prueba requiere una aprobación de la versión vigente.</p>
        ${button("Registrar recepción", "recepcion", dossier.receptionStatus !== "pending_reception" || role !== "gestor")}`);
    }
    const receipt = receiptEvidence?.status === "received" ? receiptEvidence : null;
    const handoff = handoffView(dossier?.institutional, receipt);
    const onChainLabel = receipt?.verification?.status === "match" ? "Confirmada en red de pruebas"
      : receipt?.verification ? "No verificada o pendiente" : "Sin consultar aún";
    const fingerprint = original?.sha256 ? "Disponible para auditoría" : "No disponible";
    const next = handoff.nextStep || (receipt ? "Revisar detalles de auditoría si hay dudas." : "Comprobar registro en la red.");
    const receivedAt = review?.received_at
      ? eventDate.format(new Date(review.received_at)) : "fecha no registrada";
    const receiptStatus = !receiptEvidence ? ""
      : receiptEvidence.status !== "received"
        ? `<p role="status">La versión vigente requiere una recepción y aprobación asociadas.</p>`
        : `<p role="status"><strong>${escape(outcomes[receiptEvidence.verification.status])}</strong> · Documento versión ${escape(receiptEvidence.document.version)}</p>
        ${verificationNote(receiptEvidence.verification) ? `<p>${escape(verificationNote(receiptEvidence.verification))}</p>` : ""}`;
    return section("Recepción manual", `
      ${receiptStatus}
      <dl class="proof-list operational-summary">
        <dt>Documento</dt><dd>Inscripción de prueba · Buin</dd>
        <dt>Versión documental</dt><dd>${escape(original.version)}</dd>
        <dt>Estado de recepción</dt><dd>Registrada en el expediente · ${escape(receivedAt)}</dd>
        <dt>Huella digital</dt><dd>${fingerprint}</dd>
        <dt>Registro en blockchain</dt><dd>${escape(onChainLabel)}</dd>
        <dt>Próxima actividad</dt><dd>${escape(next)}</dd></dl>
      <p class="reception-note">La recepción en el expediente no equivale por sí sola a entrega confirmada en la red.</p>
      <div class="rowflex wrap gap">${button("Descargar original custodiado", "download")}
        ${button("Comprobar registro en la red", "verify-reception")}</div>
      <details class="audit-disclosure"><summary>Detalles de auditoría</summary>
        ${original?.sha256 ? `<p>Huella del archivo custodiado</p><code>${escape(original.sha256)}</code>` : ""}
        ${renderBlockchainDimension({dimension: "handoff", operational: true, ...handoff})}</details>`);
  }

  function renderProof(review, {trustPanel = true} = {}) {
    const trace = dossier?.institutional;
    const receipt = receiptEvidence?.status === "received" ? receiptEvidence : null;
    const verifyTools = review?.manifest_sha256
      ? `<div class="rowflex wrap gap">${button("Descargar manifiesto", "download-manifest")}${button("Verificar original", "verify-original")}</div>
      <form id="verify-form"><label class="field"><span>Copia del manifiesto</span><input type="file" name="candidate" accept=".json,application/json"></label>
        <label class="field"><span>Huella SHA-256 (auditoría)</span><input name="digest" pattern="[0-9a-f]{64}" value="${escape(review.manifest_sha256)}"></label>
        <button class="btn primary" ${busy ? "disabled" : ""}>Verificar copia en la red de pruebas</button></form>` : "";
    const panel = trustPanel ? `<p>Resumen operativo por defecto; auditoría y blockchain técnica bajo demanda.</p>
      ${renderWeb3TrustPanel({trace, review, verification, receipt})}` : "";
    const verifyStatus = verification ? `<p role="status"><strong>${escape(outcomes[verification.status])}</strong></p>
      ${verificationNote(verification) ? `<p>${escape(verificationNote(verification))}</p>` : ""}` : "";
    return section("Verificar evidencia", `${panel}${verifyStatus}${verifyTools}`);
  }

  function stageLabel(item) {
    if (!item) return "No disponible";
    if (item.status === "mismatch") return "No coincide";
    if (item.status === "unbound") return "Sin vinculación institucional";
    if (item.status === "pending_registration") return "Pendiente de registro";
    if (item.status === "not_verifiable") return "No verificable";
    if (item.confirmed === false) return "Pendiente de registro";
    const names = {open: "Abierto", closed: "Cerrado", delivered: "Entregado", acknowledged: "Acusado",
      rejected: "Rechazado", approved: "Aprobado", inactive: "Inactivo", expired: "Expirado"};
    return names[item.status] || item.status;
  }

  function freshnessLabel(trace) {
    if (trace.freshness === "stale") return "Desactualizado";
    if (trace.freshness === "not_verifiable" || trace.status === "not_verifiable") return "No verificable";
    return "Vigente";
  }

  function renderInstitutional(trace, includeInfrastructure = true) {
    if (!trace) return "";
    const receipt = receiptEvidence?.status === "received" ? receiptEvidence : null;
    const detailRows = [
      ["Caso institucional", stageLabel(trace.case)],
      ["Transferencia / entrega", stageLabel(trace.handoff)],
      ["Documento en registro", stageLabel(trace.documents?.expediente)],
      ["Decisión humana on-chain", stageLabel(trace.approval)],
      ["Manifiesto on-chain", stageLabel(trace.manifest)],
      ["Observación en red", `${freshnessLabel(trace)}${trace.observedAt ? " · " + trace.observedAt : ""}${trace.blockNumber ? " · bloque " + trace.blockNumber : ""}`],
    ];
    const contracts = trace.contracts || {};
    const contractLines = Object.entries(contracts).map(([name, address]) =>
      `<dt>${escape(name)}</dt><dd><code>${escape(address)}</code></dd>`).join("");
    return section("Registro digital del expediente", `
      <p>Orientado a documentos y decisiones; la red de pruebas se consulta solo si la necesitas.</p>
      ${renderWeb3TrustPanel({trace, review: dossier?.review, verification, receipt, includeInfrastructure})}
      <details class="audit-disclosure"><summary>Lectura institucional (tabla técnica)</summary>
      <dl class="proof-list">${detailRows.map(([label, value]) => `<dt>${escape(label)}</dt><dd>${escape(value)}</dd>`).join("")}${contractLines}</dl></details>`);
  }

  function renderEvidenceCitation(citation) {
    const version = `<code>${escape(citation.version.slice(0, 12))}</code>`;
    if (citation.observedAt) {
      const time = new Date(citation.observedAt).toLocaleString("es-CL", {timeZone: "America/Santiago"});
      const source = Object.values(officialPortals).some(portal => portal.url === citation.officialUrl)
        ? `<a href="${escape(citation.officialUrl)}" rel="noreferrer">${escape(citation.source)}</a>`
        : escape(citation.source);
      const mode = citation.sourceMode === "assisted" ? "Consulta asistida" : "Consulta oficial";
      const flow = citation.sourceFlowVersion ? ` · Flujo ${escape(citation.sourceFlowVersion)}` : "";
      return `<li>${escape(citation.quote)} · ${source} · ${mode} ${escape(time)} (Chile)${flow} · ${version}</li>`;
    }
    return `<li><q>${escape(citation.quote)}</q> · ${escape(citation.source)} · pág. ${escape(citation.page)} · ${version}</li>`;
  }

  function renderAgentEvidence() {
    return section("Consultar evidencia con el agente", `
      <form id="evidence-form">
        <label class="field"><span>Pregunta sobre el expediente</span><input name="question" maxlength="256" required value="${escape(query)}" placeholder="certificado"></label>
        <button class="btn primary" ${busy ? "disabled" : ""}>Consultar evidencia</button>
      </form>
      ${evidence ? `<p><strong>${evidence.status === "abstained" ? "Abstención" : "Revisión humana requerida"}</strong> · ${escape(evidence.answer)}</p>
      <p>Recuperación extractiva${evidence.citations.length ? (evidence.citations.some(citation => citation.observedAt) ? " · Evidencia institucional" : " · Corpus sintético") : ""}</p>
      <ul>${evidence.citations.map(renderEvidenceCitation).join("")}</ul>` : ""}`);
  }

  function renderTgrLookup() {
    if (!dossier?.tgrLookup) return "";
    const messages = {
      ok: "TGR confirmó que el certificado está disponible.",
      not_found: "TGR no encontró un resultado para el predio autorizado.",
      manual_required: "Revisión asistida. TGR requiere intervención para continuar.",
      layout_changed: "El lector no pudo confirmar la respuesta de TGR.",
      source_unavailable: "TGR no respondió al lector.",
    };
    return section("Certificado de contribuciones", `
      ${button("Consultar certificado TGR", "consult-tgr")}
      ${tgrPreview ? `<div class="callout info" role="status">
        <p>${messages[tgrPreview.status] ?? messages.source_unavailable}</p>
        <p><a href="${officialPortals.tgr.url}" rel="noreferrer">Fuente oficial de TGR</a>
        ${tgrPreview.observedAt ? ` · ${escape(eventDate.format(new Date(tgrPreview.observedAt)))}` : ""}</p></div>` : ""}`);
  }

  function renderSiiEvidence() {
    if (!dossier?.siiEvidenceLookup) return "";
    const messages = {
      not_found: "El SII no encontró un resultado para el predio autorizado.",
      manual_required: "Revisión asistida. El SII requiere intervención para continuar.",
      layout_changed: "El lector no pudo confirmar la respuesta del SII.",
      source_unavailable: "El SII no respondió al lector. Reintenta o consulta el portal oficial.",
    };
    const summary = siiEvidence?.status === "ok"
      ? `${currency.format(siiEvidence.amountClp)} CLP · ${siiEvidence.period || "Período fiscal sin informar"}`
      : messages[siiEvidence?.status] ?? messages.source_unavailable;
    const pilotSiiReady = isPilotPrepared() && siiEvidence?.pilotPrepared;
    return section("Avalúo SII del expediente", `
      ${pilotSiiReady ? `<p><span class="badge blue">Avalúo preparado del piloto</span> · no se repetirá la consulta SII.</p>`
        : button("Consultar avalúo del expediente", "consult-sii-evidence")}
      ${siiEvidence ? `<div class="callout info" role="status">
        <p>${escape(summary)}</p>
        <p><a href="${officialPortals.sii.url}" rel="noreferrer">Fuente oficial · SII</a>
        ${siiEvidence.observedAt ? ` · ${escape(eventDate.format(new Date(siiEvidence.observedAt)))}` : ""}</p></div>` : ""}`);
  }

  const workspaceLabels = {
    planned: "Por ejecutar", running: "En curso", starting: "Iniciando consulta",
    portal: "Portal abierto", form: "Formulario abierto", waiting: "Esperando respuesta",
    after_assessment: `Comienza en ${siiToTgrDelay / 1000} segundos`,
    between_sources: "Pausa de 5 segundos antes de la consulta",
    ok: "Lectura confirmada", not_found: "Sin resultado", source_unavailable: "Fuente indisponible",
    manual_required: "Revisión asistida", layout_changed: "Respuesta sin confirmar",
    permission_required: "Falta un vínculo autorizado", rejected: "Descartado", not_applicable: "Ya no aplica",
    busy: "Lector ocupado", review_confirmed: "Revisión confirmada por la cuenta",
    review_expired: "Confirmación de revisión vencida",
    awaiting_search: "Esperando que presiones Buscar", search_confirmed: "Búsqueda confirmada por la cuenta",
    certificate_uploaded: "Certificado adjuntado",
  };
  const workspaceNext = {
    manual_required: "Continúa por el canal oficial con un operador autorizado. Puedes consultar de nuevo después de la revisión.",
    layout_changed: "Revisa si el portal cambió antes de repetir la consulta.",
    permission_required: "El operador debe confirmar el vínculo entre el predio, el expediente y tu cuenta.",
    source_unavailable: "Vuelve a ejecutar la lectura cuando la fuente esté disponible.",
    not_found: "Revisa los antecedentes autorizados del predio antes de repetir la lectura.",
  };
  const institutionalTitles = {
    tgr: "TGR · Consultar certificado de contribuciones",
  };
  const browserStages = {portal: "Portal", form: "Formulario", waiting: "Espera"};
  const browserPreviewSize = {width: 920, height: 444};
  const browserVideoSize = {width: 640, height: 340};
  const browserReplayHold = 1600;
  const canRecordBrowser = typeof MediaRecorder === "function" && typeof HTMLCanvasElement.prototype.captureStream === "function";

  function showingCaseConversation() {
    return (scenario === "agente" || scenario === "conversacion") && dossier?.conversationalWorkspace === true;
  }

  function renderConversation() {
    return `<section class="case-banner"><h2 id="screen-title" tabindex="-1">Estudio con el agente</h2>
      ${showingCaseConversation() ? `<p>${escape(dossier.reference)} · <a href="#cn-00/expediente">Ver expediente</a></p>` : ""}
      </section>${renderConversationPanels()}`;
  }

  function renderConversationPanels() {
    return `<div class="conversation-grid">
        <section class="card" aria-labelledby="conversation-left"><h3 id="conversation-left">Consultar status</h3>
          ${renderAssessmentForm()}</section>
        <section class="card agent-browser-panel" aria-labelledby="conversation-center"><h3 id="conversation-center">Interacción del agente</h3>
          <section id="conversation-interaction" class="agent-browser" aria-labelledby="agent-browser-title">
            <div class="agent-browser-toolbar"><h4 id="agent-browser-title">Navegador del agente</h4></div>
            <div id="agent-browser-empty" class="agent-browser-screen">
              <p class="agent-browser-status" role="status">Esperando una consulta</p>
              <p class="agent-browser-placeholder">Las pantallas y los resultados aparecerán aquí.</p>
            </div>
            <div id="agent-browser-entries"></div>
          </section>
          <div id="property-status" aria-live="polite"></div>
          <nav class="conversation-portals" aria-labelledby="conversation-portals-title">
            <h4 id="conversation-portals-title">Portales oficiales</h4>
            <ul>${Object.values(officialPortals).map(({label, url}) =>
              `<li><a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a></li>`).join("")}</ul>
          </nav></section>
        <aside class="card" aria-labelledby="conversation-right"><h3 id="conversation-right">Plan y actividad</h3>
          <div id="conversation-plan"></div></aside>
      </div>`;
  }

  function renderCaseAssessment(step, active) {
    if (!step.result) return "";
    const result = agentResult(step);
    if (step.status !== "ok") return result;
    return `${result}${step.certificateReady
      ? `<div class="agent-certificate-preview"></div><div class="rowflex wrap gap">
        ${button("Abrir PDF del SII", "conversation-open-certificate", busy, step.id)}
        ${button("Descargar certificado de avalúo SII", "conversation-certificate", busy, step.id)}
        </div>`
      : `<p>PDF del certificado pendiente.</p><div class="rowflex wrap gap">
        ${button("Volver a buscar certificado SII", "conversation-execute", active, step.id)}
        <a href="${officialPortals.sii.url}" target="_blank" rel="noopener noreferrer">Obtener el PDF en el SII</a></div>`}`;
  }

  function agentResult(step, detail) {
    if (!step.result) return "";
    const result = step.result;
    const handoff = santiagoPortal(result?.sourceUrl);
    if (handoff) return `<p><a href="${handoff.url}" target="_blank" rel="noopener noreferrer">${handoff.label}</a></p>`;
    return `${step.tool === "tgr" && step.status === "ok" ? renderTgrDelivery(step) : ""}
      ${step.tool === "cbr" && step.status === "ok" ? "<p>El índice confirmó una coincidencia para la inscripción autorizada.</p>" : ""}
      ${Number.isSafeInteger(result?.amountClp) ? `<p>${escape(currency.format(result.amountClp))} CLP · ${escape(result.period || "Período fiscal sin informar")}</p>` : ""}
      ${result?.flowVersion ? `<p>Flujo ${escape(result.flowVersion)}${result.observedAt ? ` · ${escape(eventDate.format(new Date(result.observedAt)))}` : ""}</p>` : ""}
      ${detail || workspaceNext[step.status] ? `<p>${escape(detail || workspaceNext[step.status])}</p>` : ""}`;
  }

  function renderTgrDelivery(step) {
    const result = step.result;
    if (step.certificateReady) {
      return `${result.documentOrigin === "user_upload" ? "" : "<p>PDF recibido · Copia temporal disponible.</p>"}
        <div class="rowflex wrap gap">
          ${button("Abrir PDF de TGR", "conversation-open-certificate", false, step.id)}
          ${button("Descargar certificado TGR", "conversation-certificate", false, step.id)}
        </div>`;
    }
    if (result.documentOrigin === "user_upload") return "";
    const pdfExpired = result.nextAction === "download_pdf";
    const emailOffered = !pdfExpired && (result.nextAction === "use_official_email" || result.certificateEmailOffered === true);
    if (emailOffered || result.nextAction === "view_official_certificate") {
      const detail = emailOffered ? "El portal ofrece enviarte una copia por correo." : "Puedes revisar el documento en el portal oficial.";
      const label = emailOffered ? "Abrir TGR para solicitar la copia" : "Abrir certificado en TGR";
      return `<p>Certificado visible en TGR. ${detail}</p>
        <a class="btn secondary" href="${officialPortals.tgr.url}" target="_blank" rel="noopener noreferrer">${label}</a>`;
    }
    const detail = pdfExpired ? "La copia temporal venció o ya no está disponible."
      : result.certificateAvailable === true ? "El portal confirmó la disponibilidad del certificado." : "";
    return `${detail ? `<p>${detail}</p>` : ""}
      ${button("Obtener nueva copia TGR", "conversation-execute", false, step.id)}`;
  }

  function tgrSearchPending(result) {
    return result?.status === "manual_required" && ["awaiting_search", "open_portal"].includes(result.reviewReason);
  }

  function tgrPhase(result, fallback) {
    if (tgrSearchPending(result)) return "awaiting_search";
    if (result?.documentOrigin === "user_upload") return "certificate_uploaded";
    return result?.reviewReason === "search_confirmed" ? "search_confirmed" : fallback;
  }

  function renderTgrHandoff(parcel, confirmation, instruction = "En el portal oficial, ingresa estos datos y presiona Buscar. Luego vuelve aquí para confirmarlo.") {
    const region = territorialRegions.find(item => item.code === parcel.region) ?? territorialRegions.find(item =>
      item.communes.some(commune => commune.toLocaleUpperCase("es-CL") === parcel.commune.toLocaleUpperCase("es-CL")));
    return `<p>${escape([region?.name, parcel.commune, `Rol ${parcel.role}`].filter(Boolean).join(" · "))}</p>
      <p>${escape(instruction)}</p>
      <div class="rowflex wrap gap">
        <a class="btn secondary" href="${officialPortals.tgr.url}" target="_blank" rel="noopener noreferrer">Abrir portal oficial de TGR</a>
        ${confirmation}
      </div>`;
  }

  function caseSourceResult(item, detail, active) {
    const diagnosis = conversationState?.diagnosis;
    if (item.tool !== "tgr" || !diagnosis?.assistTgr) return agentResult(item, detail);
    const pending = tgrSearchPending(item.result) && item.review;
    const confirmed = item.result?.reviewReason === "search_confirmed";
    const expiredCopy = item.result?.documentOrigin === "user_upload" && !item.certificateReady;
    if (!pending && !confirmed && !expiredCopy) return agentResult(item, detail);
    const upload = `<form id="tgr-certificate-form" data-step="${escape(item.id)}" data-attempt="${escape(item.attempt)}">
      <label class="field"><span>PDF del certificado de TGR</span>
        <input name="certificate" type="file" accept=".pdf,application/pdf" required ${busy || active ? "disabled" : ""}>
      </label>
      <button class="btn primary" type="submit" ${busy || active ? "disabled" : ""}>Adjuntar certificado de TGR</button>
    </form>`;
    if (!pending) return `<p>${escape(expiredCopy ? "La copia temporal venció. Puedes adjuntar nuevamente el PDF." : detail)}</p>${upload}`;
    const {attemptId, expired} = item.review;
    const confirmation = expired ? button("Iniciar nueva consulta", "conversation-execute", active, item.id, attemptId)
      : button("Ya presioné Buscar", "conversation-confirm_review", active, item.id, attemptId);
    const {commune, block, lot, region} = diagnosis.parcel;
    return renderTgrHandoff({commune, role: `${block}-${lot}`, region}, confirmation,
                            "Pulsa Buscar en el portal oficial y descarga el certificado. Luego adjunta el PDF aquí.") + upload;
  }

  function hasBrowserTraversal(view) {
    return view.stages.some(stage => Object.hasOwn(browserStages, stage));
  }

  function canReplayBrowser(view) {
    return view.finished && (hasBrowserTraversal(view) || ["manual_required", "awaiting_search"].includes(view.phase));
  }

  function hasBrowserImages(view) {
    return Object.keys(view.frames).length > 0;
  }

  function publicBrowserViews() {
    return [
      {tool: "sii", run: assessmentNavigation, title: "SII · Consultar avalúo fiscal",
        portal: officialPortals.sii, outcome: assessment, result: renderAssessmentResult()},
      {tool: "tgr", run: contributionNavigation, title: institutionalTitles.tgr,
        portal: officialPortals.tgr, outcome: contribution, result: renderContributionResult()},
    ].filter(view => view.run).map(view => ({
      ...view, key: view.tool, frames: view.run.frames, stages: view.run.stages,
      phase: tgrPhase(view.outcome, view.outcome?.status ?? view.run.phase),
      finished: Boolean(view.outcome), running: view.run.running,
    })).concat(contribution && !tgrSearchPending(contribution) ? [{
      key: "cbr", tool: "cbr", title: publicRegistry?.label ?? "Conservador de Bienes Raíces",
      portal: publicRegistry, phase: publicRegistry === officialPortals.cbr ? "permission_required" : "planned",
      frames: {}, stages: [], result: publicRegistry === santiagoJurisdiction
        ? "<p>La jurisdicción de La Florida depende de la ubicación respecto de Diego Portales.</p>"
        : publicRegistry === officialPortals.cbrSantiago
          ? "<p>Continúa en el índice oficial del Conservador de Santiago para verificar la inscripción.</p>"
          : publicRegistry ? "<p>Índice registral pendiente. Requiere foja, número y año vinculados al expediente.</p>"
            : "<p>Verifica qué conservador corresponde a la comuna.</p>",
    }] : []);
  }

  function caseBrowserViews() {
    const tasks = conversationState?.steps ?? [];
    const active = tasks.find(item => item.status === "running");
    const journeys = conversationState?.browserJourneys;
    const latest = active?.phase !== "between_sources" && active ? active : tasks.findLast(item => item.result);
    const checks = conversationState?.diagnosis?.checks ?? [];
    return tasks.filter(item => item.attempt || item.result || item.status === "running").map(item => ({
      key: item.id, tool: item.tool, run: item.attempt ?? item.id,
      title: `${item.institution} · ${item.title}`,
      portal: item.institution === "Conservador de Bienes Raíces"
        ? null : santiagoPortal(item.result?.sourceUrl) ?? officialPortals[item.tool],
      phase: tgrPhase(item.result, item.phase ?? item.status), simulation: item.mode === "fixture",
      certificateReady: item.certificateReady,
      frames: journeys ? journeys[item.attempt] ?? {} : item === latest ? conversationState.browserFrames ??
        (item.phase && conversationState.preview ? {[item.phase]: conversationState.preview} : {}) : {},
      stages: item.events.filter(event => !event.at || event.at >= item.startedAt).map(event => event.stage),
      finished: Boolean(item.result), running: item === active && item.phase !== "between_sources",
      result: item.tool === "sii" ? renderCaseAssessment(item, Boolean(active))
        : caseSourceResult(item, checks.find(check => check.tool === item.tool)?.detail, Boolean(active)),
    }));
  }

  function updateBrowserPane() {
    const pane = app.querySelector("#agent-browser-entries");
    if (!pane) {
      stopLiveBrowser();
      clearAssessmentPdf();
      return;
    }
    const caseVisible = showingCaseConversation() && !showPublicBrowser;
    const views = caseVisible ? caseBrowserViews() : publicBrowserViews();
    loadAssessmentPdf(caseVisible ? views.find(view => view.tool === "sii" && view.certificateReady) : null);
    app.querySelector("#agent-browser-empty").hidden = views.length > 0;
    const report = app.querySelector("#property-status");
    const nextReport = renderPropertyStatus();
    if (report.innerHTML !== nextReport) report.innerHTML = nextReport;
    const active = caseVisible && conversationState?.steps.some(item => item.status === "running");
    app.querySelector("#assessment-form button").disabled = busy || active || views.some(view => view.running);
    const visibleRuns = new Set(views.map(view => view.run));
    for (const run of browserSelections.keys()) {
      if (!visibleRuns.has(run)) browserSelections.delete(run);
    }
    if (liveBrowser && !views.some(view => view.running && view.run === liveBrowser.run)) stopLiveBrowser();
    const entries = new Map(Array.from(pane.children, entry => [entry.dataset.browserEntry, entry]));
    views.forEach((view, index) => {
      const entry = entries.get(view.key) ?? Object.assign(document.createElement("section"), {className: "agent-browser-entry"});
      entry.dataset.browserEntry = view.key;
      entry.setAttribute("aria-label", view.title);
      if (pane.children[index] !== entry) pane.insertBefore(entry, pane.children[index] ?? null);
      entries.delete(view.key);
      updateBrowserEntry(entry, view);
      if (view.tool === "sii") updateAssessmentPdf(entry);
    });
    for (const entry of entries.values()) entry.remove();
    updatePublicPlan();
  }

  function clearAssessmentPdf() {
    if (assessmentPdf?.url) URL.revokeObjectURL(assessmentPdf.url);
    assessmentPdf = null;
  }

  function loadAssessmentPdf(view) {
    if (view && assessmentPdf?.run === view.run && assessmentPdf.credential === credential) return;
    clearAssessmentPdf();
    if (!view || !credential || !navigator.pdfViewerEnabled) return;
    const current = {run: view.run, credential};
    assessmentPdf = current;
    void readWorkspacePdf(view.key).then(pdf => {
      if (assessmentPdf === current) current.url = URL.createObjectURL(pdf);
    }).catch(() => {
      current.failed = true;
    }).finally(() => {
      if (assessmentPdf === current) updateAssessmentPdf(app.querySelector(`[data-browser-entry="${CSS.escape(view.key)}"]`));
    });
  }

  function updateAssessmentPdf(entry) {
    const preview = entry?.querySelector(".agent-certificate-preview");
    if (!preview) return;
    if (!navigator.pdfViewerEnabled) {
      preview.textContent = "Puedes abrir o descargar el PDF del SII con los botones de abajo.";
      return;
    }
    if (!assessmentPdf) return;
    const markup = assessmentPdf.url ? `<iframe title="Certificado de avalúo fiscal del SII" src="${escape(assessmentPdf.url)}"></iframe>`
      : `<p role="status">${assessmentPdf.failed ? "La vista previa no está disponible. Prueba abrir o descargar el PDF." : "Cargando el PDF del SII…"}</p>`;
    if (preview.dataset.markup !== markup) {
      preview.innerHTML = markup;
      preview.dataset.markup = markup;
    }
  }

  function updateBrowserEntry(entry, view) {
    const stages = Object.keys(browserStages).filter(stage => view.frames[stage]);
    const selection = browserSelections.get(view.run);
    const selected = stages.includes(selection) ? selection : stages.at(-1);
    const state = workspaceLabels[view.phase] ?? "Consulta en curso";
    const visited = [...new Set(view.stages.filter(stage => Object.hasOwn(browserStages, stage)))];
    const placeholder = view.phase === "manual_required" ? "La verificación del portal requiere intervención."
      : view.finished ? "Esta consulta no entregó una vista del portal." : "";
    const markup = `<div class="agent-browser-toolbar">
        <h4 class="agent-browser-source" tabindex="-1">${escape(view.title)}</h4>
        ${view.portal && !view.simulation ? `<a class="agent-browser-address" href="${escape(view.portal.url)}"
          aria-label="${escape(view.portal.label)}" target="_blank" rel="noopener noreferrer">${escape(view.portal.url)}</a>` : ""}
      </div>
      <div class="agent-browser-screen${view.running || selected ? " agent-browser-with-preview" : ""}">
        <p class="agent-browser-status" role="status">${escape(state)}${view.simulation ? " · Simulación · Portal de prueba" : ""}</p>
        ${visited.length ? `<ul class="agent-browser-stages" aria-label="Actividad del portal">
          ${visited.map(stage => `<li>${escape(workspaceLabels[stage])}</li>`).join("")}</ul>` : ""}
        <div class="agent-browser-media">
          ${view.running ? '<div class="agent-live-screen"></div>' : selected ? `<canvas class="agent-preview"
            width="${browserPreviewSize.width}" height="${browserPreviewSize.height}"
            aria-label="Vista sanitizada de ${escape(workspaceLabels[selected])}"></canvas>`
            : placeholder ? `<p class="agent-browser-placeholder">${placeholder}</p>` : ""}
        </div>
      </div>
      ${stages.length > 1 ? `<div class="agent-browser-history" role="group" aria-label="Pantallas recorridas">
        ${stages.map(stage => `<button type="button" data-action="browser-frame" data-operation="${stage}"
          aria-pressed="${stage === selected}">${browserStages[stage]}</button>`).join("")}</div>` : ""}
      ${canReplayBrowser(view) ? `<div class="agent-browser-history">
        <button type="button" data-action="browser-replay">${hasBrowserImages(view) ? "Reproducir recorrido" : "Reproducir estado"}</button>
        ${canRecordBrowser ? '<button type="button" data-action="browser-record">Guardar video</button>' : ""}
      </div>` : ""}
      ${view.result.trim() ? `<div class="agent-browser-result">${view.result}</div>` : ""}`;
    entry.browserView = view;
    const frame = view.frames[selected];
    if (entry.browserMarkup !== markup || entry.browserRun !== view.run || entry.browserFrame !== frame) {
      const previousFocus = entry.contains(document.activeElement) ? document.activeElement : null;
      entry.innerHTML = markup;
      entry.browserMarkup = markup;
      entry.browserRun = view.run;
      entry.browserFrame = frame;
      if (previousFocus?.dataset.action === "browser-frame") {
        entry.querySelector(`[data-operation="${previousFocus.dataset.operation}"]`)?.focus({preventScroll: true});
      }
      const canvas = entry.querySelector("canvas");
      if (canvas && frame) {
        void browserImage(frame).then(image => {
          canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
          image.close();
        }).catch(() => canvas.remove());
      }
    }
    if (view.running) updateLiveBrowser(entry, view, state, selected);
  }

  async function browserImage(encoded) {
    const bytes = Uint8Array.from(atob(encoded), character => character.charCodeAt(0));
    return createImageBitmap(new Blob([bytes], {type: "image/png"}));
  }

  function publicPlanSource(tool, title, result, navigation) {
    const status = workspaceLabels[tgrPhase(result, result?.status ?? navigation?.phase)] ?? "Consulta pendiente";
    const stages = navigation?.stages ?? [];
    return `<li><strong>${title}</strong><p>${escape(status)}</p>
      ${stages.length ? `<ul>${stages.map(stage => `<li>${escape(workspaceLabels[stage])}</li>`).join("")}</ul>` : ""}
      ${result && (stages.length || result.status === "manual_required")
        ? button(`Ver ${hasBrowserImages(navigation) ? "recorrido" : "estado"} de ${tool.toUpperCase()}`, "browser-entry", false, tool) : ""}</li>`;
  }

  function updatePublicPlan() {
    if (showingCaseConversation() && !showPublicBrowser) return;
    if (!assessmentNavigation) {
      app.querySelector("#conversation-plan").textContent = "Aquí verás el avance de SII, TGR y CBR.";
      return;
    }
    const sii = publicPlanSource("sii", "Avalúo fiscal · SII", assessment, assessmentNavigation);
    const tgr = publicPlanSource("tgr", institutionalTitles.tgr, contribution, contributionNavigation);
    const registry = publicRegistry
      ? `<strong>${publicRegistry.label}</strong>`
      : "<strong>Conservador de Bienes Raíces</strong>";
    const registryDetail = tgrSearchPending(contribution) ? "Pendiente de que confirmes la búsqueda en TGR." : santiagoPortal(publicRegistry?.url)
      ? `<a href="${publicRegistry.url}" target="_blank" rel="noopener noreferrer">Revisar en el portal oficial</a>`
      : publicRegistry ? "Requiere un predio vinculado al expediente."
      : "Verifica qué conservador corresponde a la comuna.";
    app.querySelector("#conversation-plan").innerHTML = `<ol class="timeline-list">${sii}${tgr}
      <li>${registry}<p>${registryDetail}</p></li></ol>`;
  }

  function stopLiveBrowser() {
    if (!liveBrowser) return;
    clearInterval(liveBrowser.timer);
    liveBrowser.stream?.getTracks().forEach(track => track.stop());
    liveBrowser.image?.close();
    liveBrowser = null;
  }

  function paintBrowserScene(canvas, title, label, image, elapsed = "") {
    const context = canvas.getContext("2d");
    context.setTransform(2, 0, 0, 2, 0, 0);
    context.imageSmoothingQuality = "high";
    context.fillStyle = "#eff4f9";
    context.fillRect(0, 0, 640, 410);
    context.fillStyle = "#12365a";
    context.fillRect(0, 0, 640, 54);
    context.fillStyle = "#fff";
    context.font = "600 18px system-ui";
    context.fillText(title, 20, 33, elapsed ? 470 : 600);
    if (elapsed) context.fillText(elapsed, 510, 33, 110);
    context.fillStyle = "#12365a";
    context.fillText(label, 20, 85, 600);
    if (image) {
      const scale = Math.min(600 / image.width, 290 / image.height);
      const width = image.width * scale;
      context.drawImage(image, (640 - width) / 2, 102, width, image.height * scale);
    }
  }

  function updateLiveBrowser(pane, view, state, selected) {
    const screen = pane.querySelector(".agent-live-screen");
    pane.querySelector(".agent-browser-status").textContent = state + (view.simulation ? " · Simulación · Portal de prueba" : "");
    if (!liveBrowser || liveBrowser.run !== view.run) {
      stopLiveBrowser();
      const canvas = Object.assign(document.createElement("canvas"), browserVideoSize, {className: "agent-preview"});
      const stream = typeof canvas.captureStream === "function" ? canvas.captureStream(12) : null;
      const player = stream ? Object.assign(document.createElement("video"), {
        className: "agent-preview", autoplay: true, muted: true, playsInline: true, srcObject: stream,
      }) : canvas;
      const feed = {run: view.run, player, canvas, stream, started: performance.now()};
      feed.draw = () => {
        const seconds = Math.floor((performance.now() - feed.started) / 1000);
        paintBrowserScene(canvas, feed.title, feed.state, feed.image, `En directo · ${seconds} s`);
      };
      feed.timer = setInterval(feed.draw, 250);
      liveBrowser = feed;
    }
    const feed = liveBrowser;
    feed.state = state;
    feed.title = view.simulation ? `${view.title} · Simulación` : view.title;
    if (!screen.contains(feed.player)) screen.append(feed.player);
    feed.player.setAttribute("aria-label", selected
      ? `Vista sanitizada de ${workspaceLabels[selected]}` : "Navegación de Playwright en directo");
    const encoded = view.frames[selected];
    if (feed.encoded !== encoded) {
      feed.encoded = encoded;
      void browserImage(encoded).then(image => {
        if (liveBrowser !== feed || feed.encoded !== encoded) {
          image.close();
          return;
        }
        feed.image?.close();
        feed.image = image;
        feed.draw();
      }).catch(() => {});
    }
    feed.draw();
  }

  async function playBrowserReplay(entry, recordVideo) {
    const view = entry?.browserView;
    if (!view || !canReplayBrowser(view)) return;
    const visited = Object.keys(browserStages).filter(stage => view.stages.includes(stage));
    const stages = visited.length ? ["starting", ...visited, view.phase] : [view.phase];
    const screen = entry.querySelector(".agent-browser-screen");
    if (screen.getAttribute("aria-busy") === "true") return;
    const media = screen.querySelector(".agent-browser-media");
    media.innerHTML = `<canvas class="agent-preview" width="${browserVideoSize.width}" height="${browserVideoSize.height}"
        aria-label="${hasBrowserImages(view) ? "Repetición del recorrido de Playwright" : "Repetición del estado de la consulta"}"></canvas>`;
    screen.setAttribute("aria-busy", "true");
    const status = screen.querySelector("[role=status]");
    const canvas = screen.querySelector("canvas");
    let image;
    let stream;
    let recorder;
    let video;
    try {
      if (recordVideo) {
        stream = canvas.captureStream(12);
        recorder = new MediaRecorder(stream, {videoBitsPerSecond: 2_500_000});
        const chunks = [];
        recorder.addEventListener("dataavailable", event => {
          if (event.data.size) chunks.push(event.data);
        });
        video = new Promise(resolve => recorder.addEventListener("stop", () => {
          resolve(new Blob(chunks, {type: chunks[0]?.type || recorder.mimeType}));
        }, {once: true}));
        recorder.start();
      }
      for (const stage of stages) {
        if (!canvas.isConnected) break;
        if (view.frames[stage]) {
          image?.close();
          image = await browserImage(view.frames[stage]).catch(() => null);
        }
        const label = workspaceLabels[stage] ?? "Consulta finalizada";
        status.textContent = label;
        paintBrowserScene(canvas, view.simulation ? `${view.title} · Simulación` : view.title, label, image);
        await new Promise(resolve => setTimeout(resolve, browserReplayHold));
      }
    } catch {
      status.textContent = "No se pudo generar el video. Puedes volver a reproducir el recorrido.";
      return;
    } finally {
      image?.close();
      if (recorder?.state === "recording") recorder.stop();
      stream?.getTracks().forEach(track => track.stop());
      screen.removeAttribute("aria-busy");
    }
    if (video && canvas.isConnected) {
      const clip = await video;
      const label = hasBrowserImages(view) ? "recorrido" : "estado";
      if (clip.size && canvas.isConnected) saveDownload(clip, `${label}-${view.tool}.${clip.type.includes("mp4") ? "mp4" : "webm"}`);
    }
  }

  function renderContributionResult() {
    if (!contribution) return "";
    if (tgrSearchPending(contribution)) {
      return renderTgrHandoff(assessmentQuery, button("Ya presioné Buscar", "public-confirm-tgr"));
    }
    if (contribution.reviewReason === "search_confirmed") {
      return `<p>Confirmaste que pulsaste Buscar. El certificado de contribuciones sigue por verificar.</p>`;
    }
    const contributionDetails = {
      ok: contribution?.certificateAvailable ? "TGR presentó el certificado. Ábrelo en la fuente oficial para verificar si hay deuda."
        : "TGR respondió. La disponibilidad del certificado está pendiente de confirmación.",
      manual_required: "TGR pidió una verificación interactiva. Continúa en el portal oficial.",
      not_found: "TGR no encontró el rol con los datos de esta consulta.",
      source_unavailable: "La consulta de TGR no estuvo disponible. Puedes continuar en la fuente oficial.",
      layout_changed: "El agente no pudo confirmar la respuesta de TGR.",
      busy: "El lector está ocupado. Puedes volver a consultar o abrir el portal oficial.",
    };
    return `<p>${escape(contributionDetails[contribution.status] ?? contributionDetails.source_unavailable)}</p>
      <p><a href="${officialPortals.tgr.url}" target="_blank" rel="noopener noreferrer">Continuar en TGR</a>
      ${contribution.observedAt ? ` · ${escape(eventDate.format(new Date(contribution.observedAt)))}` : ""}</p>`;
  }

  function renderPropertyStatus() {
    const diagnosis = showingCaseConversation() && !showPublicBrowser ? conversationState?.diagnosis : null;
    if (!diagnosis && !assessment) return "";
    if (diagnosis?.checks.some(check => check.status === "running")) return "";
    const sii = diagnosis ? diagnosis.checks.find(check => check.tool === "sii") : assessment;
    const tgr = diagnosis ? diagnosis.checks.find(check => check.tool === "tgr") : contribution;
    const taxation = sii?.status === "not_found"
      ? "Alerta predial. El SII no encontró el rol ingresado. Revisa el rol y la comuna."
      : tgr?.status === "ok" ? "Deuda de contribuciones por verificar en el certificado de TGR."
      : "Situación tributaria por confirmar con el certificado de TGR.";
    const property = diagnosis ? `${diagnosis.parcel.commune} · Rol ${diagnosis.parcel.block}-${diagnosis.parcel.lot}`
      : `${assessmentQuery.commune} · Rol ${assessmentQuery.role}`;
    return `<section class="assessment-result" aria-label="Estado de la propiedad">
      <h4>Estado de la propiedad</h4>
      <p>${escape(property)}</p>
      <dl class="property-status-details"><dt>Compra</dt><dd>Estudio de títulos pendiente.</dd>
        <dt>Venta</dt><dd>Vigencia de dominio y gravámenes por verificar.</dd>
        <dt>Situación tributaria</dt><dd>${taxation}</dd></dl>
    </section>`;
  }

  function conversationStepControls(item, active) {
    const discard = button("Descartar paso", "conversation-reject", false, item.id, item.review?.attemptId);
    if (item.status === "manual_required") {
      if (tgrSearchPending(item.result) || item.result?.reviewReason === "search_confirmed") return "";
      const handoff = santiagoPortal(item.result?.sourceUrl);
      if (handoff) return `<p><a href="${handoff.url}" target="_blank" rel="noopener noreferrer">${handoff.label}</a></p>`;
      const review = item.review;
      if (!review) return "";
      const portal = officialPortals[item.tool]?.url === review.sourceUrl
        ? `<a href="${escape(review.sourceUrl)}" target="_blank" rel="noopener noreferrer">Abrir portal oficial</a>` : "";
      const act = review.expired ? "conversation-execute" : "conversation-confirm_review";
      const label = review.expired ? "Iniciar nueva consulta" : "Confirmar revisión y volver a consultar";
      return `<p>${escape(review.requirement)}</p>
        <p>Responsable · ${escape(review.responsible)}</p>
        <p>${escape(review.nextStep)}</p>
        ${review.expired ? "<p>La confirmación anterior venció.</p>" : ""}
        <div class="rowflex wrap gap">${portal}
          ${button(label, act, active, item.id, review.attemptId)}${discard}</div>`;
    }
    if (item.status !== "planned" && !workspaceNext[item.status]) return "";
    const label = item.status === "planned" ? "Ejecutar lectura" : "Reintentar lectura";
    return `<div class="rowflex wrap gap">${button(label, "conversation-execute", active, item.id)}${discard}</div>`;
  }

  function updateConversationPanels() {
    const plan = app.querySelector("#conversation-plan");
    if (!plan || showPublicBrowser) return;
    if (!conversationState) {
      plan.textContent = "Aquí verás el avance de SII, TGR y CBR.";
      return;
    }
    const {steps: tasks, planVersion} = conversationState;
    const active = tasks.find(item => item.status === "running");
    const awaitingTgr = tasks.some(item => tgrSearchPending(item.result));
    const applicable = tasks.filter(item => item.status !== "not_applicable");
    const completed = applicable.filter(item => item.status === "ok").length;
    plan.innerHTML = tasks.length ? `
      <p>Plan ${escape(planVersion)} · ${completed} de ${applicable.length} completados</p>
      ${applicable.length ? `<progress class="agent-plan-progress" value="${completed}" max="${applicable.length}" aria-label="Lecturas completadas"></progress>` : ""}
      <ol class="timeline-list">${tasks.map(item => `<li><strong>${escape(item.title)}</strong>
         <p>${escape(workspaceLabels[tgrPhase(item.result, item.phase === "between_sources" ? item.phase : item.status)])}</p>
         ${item.events.length ? `<ul>${item.events.map(event => `<li>${escape(workspaceLabels[event.stage])}</li>`).join("")}</ul>` : ""}
         ${item.result && (conversationState.browserJourneys?.[item.attempt] || item.status === "manual_required")
           ? button(`Ver ${conversationState.browserJourneys?.[item.attempt] ? "recorrido" : "estado"} de ${item.tool.toUpperCase()}`,
             "browser-entry", false, item.id) : ""}
         ${awaitingTgr && item.tool === "cbr" ? "" : conversationStepControls(item, Boolean(active))}</li>`).join("")}</ol>`
      : "<p>Aquí verás el avance de SII, TGR y CBR.</p>";
  }

  async function loadConversation() {
    const session = credential;
    const result = await (await api(route + "/conversacion")).json();
    if (session === credential && showingCaseConversation() &&
        (!conversationState || result.revision >= conversationState.revision)) {
      const changed = result.revision !== conversationState?.revision || result.preview !== conversationState?.preview ||
        result.steps.some((item, index) => item.review?.expired !== conversationState?.steps[index]?.review?.expired ||
          item.certificateReady !== conversationState?.steps[index]?.certificateReady);
      conversationState = result;
      return changed;
    }
    return false;
  }

  function scheduleConversationPoll() {
    clearTimeout(conversationPoll);
    if (!showingCaseConversation() || !credential || !conversationState) return;
    const running = conversationState.steps.some(step => step.status === "running");
    const awaitingReview = conversationState.steps.some(step => step.review && !step.review.expired);
    if (!running && !awaitingReview) return;
    conversationPoll = setTimeout(async () => {
      try {
        if (await loadConversation()) {
          updateConversationPanels();
          updateBrowserPane();
        }
      } catch (error) {
        if (error.status === 401) {
          resetWorkspace();
          message = explain(error);
          render();
        } else {
          const interaction = app.querySelector(".agent-live-screen")?.closest(".agent-browser-screen")
            ?.querySelector(".agent-browser-status");
          if (interaction) interaction.textContent = "Reconectando con la consulta…";
        }
      }
      scheduleConversationPoll();
    }, running ? 450 : 10_000);
  }

  function renderStage(delivery) {
    const {document: original, approval, review, role} = dossier;
    const hasReceipt = dossier.receptionStatus === "received";
    switch (step) {
      case 0:
        return section("Inscripción de prueba", original
          ? `<p>Versión ${original.version} guardada en el expediente.</p><code>${escape(original.sha256)}</code>`
          : `<p>Asocia el documento sintético de Buin al expediente.</p>${button("Registrar inscripción", "inscripcion", role !== "gestor")}`) + renderInstitutional(dossier.institutional);
      case 1:
        return section("Antecedentes del expediente", deliveryDetails(delivery));
      case 2:
        return section("Solicitud de antecedente CBR", `<p>Canal simulado. Destino de prueba. La solicitud queda en revisión humana.</p>
          <div class="rowflex wrap gap">${button("Revisar propuesta del agente", "preview-proposal")}
          ${button("Solicitar aprobación", "propuesta", !original || role !== "gestor" || approval?.status === "approved" || draftProposal?.status === "paused")}
          ${button("Comprobar bloqueo del agente", "check-agent-block")}</div>
          ${renderProposal()}
          ${toolBlock?.status === "blocked" && toolBlock.reason === "tool_not_allowed" && toolBlock.nextStep === "request_human_approval"
            ? `<div class="callout warn" role="status"><div><p><strong>Herramienta bloqueada</strong></p>
               <p>La política del agente permite preparar propuestas. La decisión de aprobación corresponde al rol aprobador de la plataforma.</p>
               <p>Próximo paso · Revisa la propuesta y solicita aprobación.</p></div></div>` : ""}`) + institutionalSources();
      case 3:
        return renderApproval(approval, role);
      case 4:
        return renderReceptionManual();
      case 5:
        return renderAgentEvidence() + renderSiiEvidence() + renderTgrLookup();
      case 6:
        return section("Revisión profesional", review?.manifest_sha256
          ? `<p>${escape(review.observation)}</p><p>Huella del manifiesto <code>${escape(review.manifest_sha256)}</code></p>`
          : `<form id="review-form"><label class="field"><span>Hallazgo y revisión del antecedente sintético</span>
             <textarea name="observation" maxlength="240" required></textarea></label>
             <button class="btn primary" ${busy || !hasReceipt || role !== "profesional" ? "disabled" : ""}>Registrar revisión y manifiesto</button></form>`);
      case 7:
        return renderProof(review);
      default:
        return "";
    }
  }

  const announcedProviders = [];
  window.addEventListener("eip6963:announceProvider", event => {
    if (event.detail?.provider?.request) announcedProviders.push(event.detail);
  });
  window.dispatchEvent(new Event("eip6963:requestProvider"));

  function detectWallet() {
    const core = announcedProviders.find(item => item.info?.rdns === "app.core.extension");
    if (core?.provider?.request) return {provider: core.provider, core: true};
    if (window.avalanche?.request) return {provider: window.avalanche, core: true};
    const injected = announcedProviders.find(item => item.provider?.request);
    if (injected) return {provider: injected.provider, core: false};
    return {provider: null, core: false};
  }

  function listenWallet(provider) {
    if (!provider?.on || provider.__fojasiaBound) return;
    provider.__fojasiaBound = true;
    provider.on("accountsChanged", accounts => {
      wallet.account = accounts?.[0] || "";
      wallet.role = null;
      wallet.bound = false;
      if (scenario === "operaciones") void perform(loadOperations);
    });
    provider.on("chainChanged", chainId => {
      wallet.chainId = Number.parseInt(chainId, 16) || 0;
      if (scenario === "operaciones") render();
    });
  }

  async function connectWallet() {
    const detected = detectWallet();
    wallet.provider = detected.provider;
    wallet.core = detected.core;
    if (!wallet.provider) {
      opsMessage = "No se detectó Core Wallet. Instala la extensión y vuelve a conectar.";
      return;
    }
    listenWallet(wallet.provider);
    const accounts = await wallet.provider.request({method: "eth_requestAccounts"});
    wallet.account = accounts?.[0] || "";
    wallet.chainId = Number.parseInt(await wallet.provider.request({method: "eth_chainId"}), 16) || 0;
    if (!wallet.account) {
      opsMessage = "La wallet no expuso una cuenta.";
      return;
    }
    if (wallet.chainId !== 43113) {
      opsMessage = "Cambia Core Wallet a Avalanche Fuji, chain ID 43113.";
      wallet.role = null;
      return;
    }
    const identified = await (await api(opsRoute + "/wallet", {method: "POST", body: {account: wallet.account, chainId: 43113}})).json();
    wallet.role = identified.role;
    wallet.reason = identified.reason || "";
    wallet.bound = false;
    if (!identified.enabled) {
      opsMessage = "La wallet no tiene un rol institucional habilitado.";
      return;
    }
    const challenge = await (await api(opsRoute + "/wallet/challenge", {method: "POST", body: {
      account: wallet.account, chainId: 43113,
    }})).json();
    const signature = await wallet.provider.request({
      method: "personal_sign",
      params: ["0x" + Array.from(new TextEncoder().encode(challenge.message)).map(byte => byte.toString(16).padStart(2, "0")).join(""), wallet.account],
    });
    const bound = await (await api(opsRoute + "/wallet/bind", {method: "POST", body: {
      account: wallet.account, chainId: 43113, nonce: challenge.nonce, signature,
    }})).json();
    wallet.bound = Boolean(bound.bound);
    opsMessage = wallet.bound ? "Wallet vinculada al actor autenticado." : "No se pudo demostrar el control de la wallet.";
  }

  function disconnectWallet() {
    wallet.account = "";
    wallet.role = null;
    wallet.reason = "";
    wallet.bound = false;
    opsMessage = "Wallet desconectada de esta sesión.";
  }

  async function loadOperations() {
    if (!participantOps || !credential) return;
    opsCatalog = await (await api(opsRoute)).json();
    if (wallet.account && wallet.chainId === 43113) {
      const identified = await (await api(opsRoute + "/wallet", {method: "POST", body: {account: wallet.account, chainId: 43113}})).json();
      wallet.role = identified.role;
      wallet.reason = identified.reason || "";
    }
  }

  function renderOperations() {
    const detected = detectWallet();
    const chainOk = wallet.chainId === 43113;
    const operations = opsCatalog?.operations || [];
    const cards = operations.map(item => {
      const ready = item.status === "READY" && wallet.role === item.role && wallet.bound && chainOk && item.submitAllowed;
      const simulate = item.status === "READY" && wallet.role === item.role && wallet.bound && chainOk && item.custody === "participant";
      return `<article class="card ops-card"><h3>${escape(item.id)} · ${escape(item.purpose)}</h3>
        <dl class="proof-list">
          <dt>Método</dt><dd><code>${escape(item.method)}</code></dd>
          <dt>Rol requerido</dt><dd>${escape(item.role)}</dd>
          <dt>Contrato</dt><dd>${escape(item.contract)} · <code>${escape(item.contractAddress)}</code></dd>
          <dt>Red</dt><dd>Avalanche Fuji C-Chain (43113)</dd>
          <dt>Estado</dt><dd><span class="badge ${item.status === "CONFIRMED" ? "green" : item.status === "READY" ? "blue" : "orange"}">${escape(item.status)}</span></dd>
          <dt>Dependencias</dt><dd>${item.dependsOn.length ? escape(item.dependsOn.join(", ")) : "Ninguna"}</dd>
          <dt>Límite de gas</dt><dd>${escape(item.gasLimit)}</dd>
          <dt>Firmante esperado</dt><dd><code>${escape(item.expectedSigner)}</code></dd>
          ${item.txHash ? `<dt>Transacción</dt><dd><code>${escape(item.txHash)}</code></dd>` : ""}
        </dl>
        ${item.custody === "institutional" ? "<p>Custodia institucional. Esta interfaz solo muestra el estado público y el recibo.</p>" : ""}
        ${item.role === "reviewer" && item.id === "A7" ? "<p>Verifier permanece en solo lectura. Owner no participa.</p>" : ""}
        <div class="rowflex wrap gap">
          ${button("Simular", "ops-simulate", !simulate, item.id)}
          ${button("Solicitar firma", "ops-sign", !ready, item.id)}
        </div>
        ${item.status === "UNCERTAIN" && item.intentId ? `<div class="rowflex wrap gap"><input data-recover-hash="${escape(item.id)}" placeholder="Hash de transacción" autocomplete="off"><button class="secondary" data-action="ops-recover" data-operation="${escape(item.id)}" data-intent="${escape(item.intentId)}">Incorporar hash</button></div><p>La operación está incierta. No repetir el envío. Incorporar el hash solo con la credencial autorizada.</p>` : ""}
        ${item.status === "READY" && !item.submitAllowed ? "<p>El envío Fuji permanece bloqueado por el servidor.</p>" : ""}
      </article>`;
    }).join("");
    return `<section class="card">
      <p>Cada integrante firma solo con su wallet. La conexión no sustituye la credencial del servidor.</p>
      <p>Core Wallet · ${detected.core ? "detectada" : "no detectada"} · ${wallet.account ? `<code>${escape(wallet.account)}</code>` : "sin cuenta"} · chain ${escape(wallet.chainId || "—")}</p>
      <p>Rol on-chain · ${escape(wallet.role || "sin rol")} ${wallet.reason ? "· " + escape(wallet.reason) : ""} · ${wallet.bound ? "control demostrado" : "sin vinculación"}</p>
      <div class="rowflex wrap gap">${button("Conectar wallet", "ops-connect")}${button("Desconectar", "ops-disconnect", !wallet.account)}</div>
      ${opsMessage ? `<p class="callout warn" role="status">${escape(opsMessage)}</p>` : ""}
      ${opsCatalog ? `<p>Plan <code>${escape(opsCatalog.planHash)}</code> · escrituras Fuji ${opsCatalog.fujiWritesEnabled ? "habilitadas" : "bloqueadas"}</p>` : "<p>Cargando operaciones…</p>"}
      </section>
      <section class="ops-grid">${cards}</section>`;
  }

  function drawPublicDemoQr() {
    const moduleSize = 3;
    const quietZone = 4;
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = (publicDemoQr.length + 2 * quietZone) * moduleSize;
    canvas.setAttribute("aria-hidden", "true");
    const context = canvas.getContext("2d");
    if (!context) {
      canvas.hidden = true;
      return canvas;
    }
    context.fillStyle = "#fff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.fillStyle = "#000";
    publicDemoQr.forEach((row, y) => {
      for (let x = 0; x < row.length; x++) {
        if (row[x] === "1") {
          context.fillRect((x + quietZone) * moduleSize, (y + quietZone) * moduleSize, moduleSize, moduleSize);
        }
      }
    });
    return canvas;
  }

  function render() {
    const current = inDossier();
    const activeMenu = scenario === "consulta" ? "llaves" : productMenu.some(([id]) => id === scenario) ? scenario : "agente";
    const showScenarios = Object.hasOwn(scenarios, scenario) || scenario === "roadmap";
    const delivery = dossier && FojasiaDelivery.evaluate(FojasiaDelivery.fromDossier(dossier.document));
    const feedback = `${message ? `<p class="callout warn" role="status">${escape(message)}</p>` : ""}
      ${busy ? '<p role="status">Esperando respuesta del servidor…</p>' : ""}`;
    app.innerHTML = `
      <header><div class="max pad app-header">
        <a class="brand-link" href="#inicio" aria-label="Inicio de FojasIA">
          <h1><img class="brand-logo" src="logo.webp" alt="Data Bien Raíz Chile" width="480" height="162"></h1>
        </a>
        <nav class="product-menu" aria-label="Principal">${productMenu.map(([id, label]) =>
          `<a href="#${id}" ${activeMenu === id ? 'aria-current="page"' : ""}>${label}</a>`).join("")}</nav>
        <div class="rowflex wrap gap workspace-actions">
          ${scenario === "consulta" ? '<span class="badge green">Solo consulta</span>'
            : dossier ? `<span>${escape(roles[dossier.role])}</span><a class="btn secondary" href="#cn-00/expediente">Área de trabajo</a>${participantOps ? `<a class="btn secondary" href="#operaciones" ${scenario === "operaciones" ? 'aria-current="page"' : ""}>Operaciones institucionales</a>` : ""}${button("Cerrar sesión", "logout")}`
            : `${participantOps ? `<a class="btn secondary" href="#operaciones" ${scenario === "operaciones" ? 'aria-current="page"' : ""}>Operaciones institucionales</a>` : ""}<a class="btn secondary" href="#area-de-trabajo">Área de trabajo</a>`}
        </div>
        <div class="header-contact">
          <a class="whatsapp-link" href="${publicWhatsAppUrl}" target="_blank" rel="noopener noreferrer"
            aria-label="Contactar por WhatsApp" title="Contactar por WhatsApp">
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor"><path d="${whatsAppIconPath}"></path></svg>
          </a>
          <a class="demo-qr" href="${publicDemoUrl}" aria-label="Escanea para acceder a FojasIA"></a>
        </div>
      </div>${showScenarios ? `<div class="max pad rowflex wrap gap app-controls">
          <label class="field scenario-control"><span>Escenario</span><select id="scenario" class="ctl">${Object.entries(scenarios).map(([id, label]) =>
            `<option value="${id}" ${scenario === id ? "selected" : ""}>${label}</option>`).join("")}
            <option value="roadmap" ${scenario === "roadmap" ? "selected" : ""}>Roadmap</option></select></label>
          <a class="btn secondary" href="#roadmap" ${scenario === "roadmap" ? 'aria-current="page"' : ""}>Roadmap</a>
        </div>` : ""}${current ? `<nav class="stepnav" aria-label="Etapas del expediente"><ol class="stepper max">${steps.map(([id, label], i) =>
        `<li><a href="#${scenario}/${id}" data-step="${i}" class="${step === i ? "active" : ""}" ${step === i ? 'aria-current="step"' : ""}>${escape(label)}</a></li>`
      ).join("")}</ol></nav>` : ""}</header>
      <main class="app-main">
        ${scenario === "inicio" ? `${feedback}${renderLanding()}` : scenario === "agente" ? renderEntry(feedback) : current ? `
        <section class="case-banner rowflex between wrap"><div><strong>${escape(dossier?.reference || "Piloto CN-00")}</strong><p><span id="service-status" role="status">${escape(serviceStatus)}</span> · Datos sintéticos del piloto</p></div>
        ${delivery ? `<span class="badge ${delivery.draftAllowed ? "green" : "orange"}">${escape(delivery.label)}</span>` : ""}</section>
        <h2 class="page-title" id="screen-title" tabindex="-1">${steps[step][1]}</h2>
        ${feedback}${dossier ? `<div class="workspace-grid">
          <div class="workspace-content">${renderStage(delivery)}</div>
          <aside class="workspace-aside" aria-label="Contexto del expediente">${renderProgress()}${timeline()}</aside>
        </div>` : renderDossierEntry()}`
          : scenario === "conversacion" ? `${feedback}${renderConversation()}`
          : scenario === "mis-propiedades" ? `${feedback}${renderProperties()}`
          : scenario === "operaciones" ? `${feedback}<h2 class="page-title" id="screen-title" tabindex="-1">Operaciones institucionales</h2>${dossier ? renderOperations() : renderWorkspaceEntry()}`
          : scenario === "area-de-trabajo" ? `${feedback}${renderWorkspaceEntry()}`
          : showScenarios ? renderRoadmap() : renderPublicConsultation()}
      </main>`;
    app.querySelector(".demo-qr").prepend(publicDemoCanvas);
    if (showingCaseConversation()) updateConversationPanels();
    updateBrowserPane();
    scheduleConversationPoll();
  }

  function resetWorkspace() {
    clearAssessmentPdf();
    credential = "";
    sessionStorage.removeItem(workspaceSessionKey);
    dossier = null;
    evidence = null;
    verification = null;
    receiptEvidence = null;
    draftProposal = null;
    sourcePreview = null;
    tgrPreview = null;
    siiEvidence = null;
    diagnosisRequest = null;
    conversationState = null;
    showPublicBrowser = false;
    browserSelections.clear();
    clearTimeout(conversationPoll);
    toolBlock = null;
    proposalKey = null;
    query = "";
    properties = null;
    propertyRole = "";
  }

  function explain(error) {
    if (error.code === "workspace_certificate_unavailable") return "La copia temporal del certificado venció. Puedes obtener una nueva desde el plan.";
    if (error.code === "invalid_tgr_pdf") return "Adjunta un PDF legible del certificado de TGR.";
    if (error.code === "tgr_pdf_too_large") return "El certificado supera el límite de 512 KB.";
    if (error.code === "tgr_pdf_parcel_unverified") return "El PDF no permite verificar la comuna y el rol consultados.";
    if (error.code === "workspace_review_expired") return "La confirmación venció. Puedes iniciar una nueva consulta desde el plan.";
    if (error.code === "workspace_review_changed") return "El intento cambió. Revisa el estado actualizado en el plan.";
    if (error.code === "workspace_review_required") return "Confirma la revisión del intento actual antes de consultar de nuevo.";
    if (error.code === "workspace_review_forbidden") return "El vínculo autorizado para esta consulta ya no está disponible.";
    if (error.code === "public_guidance_unavailable") return "Las fuentes de orientación están temporalmente indisponibles. Vuelve a intentar la pregunta.";
  if (error.code === "assessment_role_format") return "Ingresa la manzana y el predio, ambos mayores que cero, separados por un guion.";
  if (error.code === "assessment_not_public") return "La versión publicada todavía limita la consulta a los predios habilitados. Puedes consultar el avalúo en el portal oficial del SII.";
    if (error.code === "assessment_unavailable") return "La consulta del SII está temporalmente indisponible.";
    if (error.code === "tgr_parcel_forbidden") return "Tu cuenta no tiene un predio habilitado para consultar TGR en este expediente.";
    if (error.code === "tgr_unavailable") return "La consulta de TGR está temporalmente indisponible.";
    if (error.code === "workspace_invite_invalid") return "El enlace de acceso venció o ya se usó. Solicita uno nuevo al equipo.";
    if (error.status === 401) return "La sesión del área de trabajo terminó. Abre un enlace de acceso vigente.";
    if ([403, 404].includes(error.status)) return "Tu cuenta no tiene acceso a esta operación.";
    if (["insufficient_evidence", "proposal_unavailable"].includes(error.code)) return "La propuesta está en pausa. Revisa las fuentes del expediente con el profesional.";
    if (error.status === 409) return "El estado del expediente cambió o falta completar el paso anterior.";
    if (error.status === 422) return "Revisa los datos ingresados.";
    return "El servicio no pudo completar la operación. Vuelve a intentarlo.";
  }

  async function perform(operation) {
    busy = true;
    message = "";
    render();
    try { await operation(); }
    catch (error) {
      if (error.status === 401 && error.code !== "workspace_invite_invalid") resetWorkspace();
      message = explain(error);
    }
    finally {
      busy = false;
      if (propertiesRequested && scenario === "mis-propiedades" && dossier) {
        propertiesRequested = false;
        void perform(loadProperties);
      } else {
        propertiesRequested = false;
        render();
      }
    }
  }

  async function download(path, filename) {
    const result = await api(path);
    saveDownload(await result.blob(), filename);
  }

  async function readWorkspacePdf(stepId) {
    const response = await api(`${route}/conversacion/pasos/${stepId}/certificado`);
    const pdf = await response.blob();
    if (pdf.type !== "application/pdf") throw new Error("Certificado PDF inválido");
    return pdf;
  }

  function saveDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    Object.assign(document.createElement("a"), {href: url, download: filename}).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function verifyDigest(sha256) {
    if (!/^[a-f0-9]{64}$/.test(sha256)) throw {status: 422};
    verification = await (await api(route + "/verify", {method: "POST", body: {sha256}})).json();
  }

  app.addEventListener("click", event => {
    const target = event.target.closest("button");
    if (!target) return;
    const action = target.dataset.action;
    if (action === "browser-entry") {
      const entry = app.querySelector(`[data-browser-entry="${CSS.escape(target.dataset.operation)}"]`);
      entry?.scrollIntoView({block: "start"});
      entry?.querySelector(".agent-browser-source")?.focus({preventScroll: true});
      return;
    }
    if (action === "browser-frame") {
      const entry = target.closest("[data-browser-entry]");
      if (entry?.browserView) {
        browserSelections.set(entry.browserView.run, target.dataset.operation);
        entry.browserMarkup = "";
        updateBrowserEntry(entry, entry.browserView);
      }
      return;
    }
    if (action === "browser-replay" || action === "browser-record") {
      void playBrowserReplay(target.closest("[data-browser-entry]"), action === "browser-record");
      return;
    }
    if (!action || busy) return;
    if (action === "public-confirm-tgr" && tgrSearchPending(contribution)) {
      contribution.reviewReason = "search_confirmed";
      updateBrowserPane();
      return;
    }
    if (action === "conversation-certificate" || action === "conversation-open-certificate") {
      const stepId = target.dataset.operation;
      const tool = conversationState?.steps.find(item => item.id === stepId)?.tool;
      const filename = tool === "sii" ? "certificado-avaluo-fiscal.pdf" : "certificado-contribuciones.pdf";
      const preview = action === "conversation-open-certificate" ? window.open("about:blank", "_blank") : null;
      if (preview) preview.opener = null;
      void perform(async () => {
        try {
          const pdf = await readWorkspacePdf(stepId);
          if (!preview) {
            saveDownload(pdf, filename);
          } else if (!preview.closed) {
            const url = URL.createObjectURL(pdf);
            preview.location.replace(url);
            setTimeout(() => URL.revokeObjectURL(url), 300_000);
          }
        } catch (error) {
          preview?.close();
          if (error.code === "workspace_certificate_unavailable") await loadConversation().catch(() => {});
          throw error;
        }
      });
      return;
    }
    if (["conversation-execute", "conversation-reject", "conversation-confirm_review"].includes(action)) {
      const {operation: stepId, attempt} = target.dataset;
      showPublicBrowser = false;
      void perform(async () => {
        try {
          conversationState = await (await api(`${route}/conversacion/pasos/${stepId}`, {
            method: "POST", body: {action: action.slice("conversation-".length), requestId: crypto.randomUUID(), attemptId: attempt},
          })).json();
        } catch (error) {
          if (attempt && error.status === 409) await loadConversation().catch(() => {});
          throw error;
        }
      });
      return;
    }
    if (action === "ops-connect") {
      void perform(connectWallet);
      return;
    }
    if (action === "ops-disconnect") {
      disconnectWallet();
      render();
      return;
    }
    if (action === "ops-recover") {
      void perform(async () => {
        if (!wallet.account || wallet.chainId !== 43113) throw {status: 409, code: "wrong_chain"};
        const field = app.querySelector(`[data-recover-hash="${target.dataset.operation}"]`);
        const txHash = (field?.value || "").trim();
        await api(opsRoute + "/intents/recover", {method: "POST", body: {
          intentId: target.dataset.intent, account: wallet.account, chainId: 43113, txHash,
        }});
        opsMessage = "Hash incorporado. Se conciliará sin retransmitir.";
        await loadOperations();
      });
      return;
    }
    if (action === "ops-simulate" || action === "ops-sign") {
      void perform(async () => {
        if (!wallet.account || wallet.chainId !== 43113) throw {status: 409, code: "wrong_chain"};
        if (!wallet.bound) throw {status: 403, code: "wallet_unbound"};
        if (action === "ops-simulate") {
          const simulated = await (await api(opsRoute + "/simulate", {method: "POST", body: {
            operationId: target.dataset.operation, account: wallet.account, chainId: 43113,
          }})).json();
          opsMessage = `Simulación de solo lectura lista para ${simulated.operationId}.`;
          await loadOperations();
          return;
        }
        const intent = await (await api(opsRoute + "/intents", {method: "POST", body: {
          operationId: target.dataset.operation, account: wallet.account, chainId: 43113,
        }})).json();
        const checked = await (await api(opsRoute + "/intents/revalidate", {method: "POST", body: {
          intentId: intent.intentId, account: wallet.account, chainId: 43113,
        }})).json();
        if (!checked.submitAllowed) {
          opsMessage = "El servidor bloqueó la firma y el envío en Fuji.";
          await loadOperations();
          return;
        }
        try {
          const txHash = await wallet.provider.request({
            method: "eth_sendTransaction",
            params: [checked.walletTx || {
              from: checked.account, to: checked.to, data: checked.data, value: "0x0",
              chainId: FUJI_CHAIN, nonce: "0x" + Number(checked.nonce).toString(16),
              gas: "0x" + Number(checked.gasLimit).toString(16),
              gasPrice: "0x" + BigInt(checked.gasPrice).toString(16),
            }],
          });
          await api(opsRoute + "/intents/report", {method: "POST", body: {
            intentId: checked.intentId, account: wallet.account, chainId: 43113, txHash,
          }});
        } catch (error) {
          if (error?.code === 4001) {
            await api(opsRoute + "/intents/reject", {method: "POST", body: {
              intentId: checked.intentId, account: wallet.account, chainId: 43113,
            }});
            opsMessage = "Firma rechazada en la wallet.";
          } else {
            await api(opsRoute + "/intents/uncertain", {method: "POST", body: {
              intentId: checked.intentId, account: wallet.account, chainId: 43113,
            }});
            opsMessage = "El envío quedó incierto. Conciliar antes de cualquier otra acción. No repetir la operación.";
          }
        }
        await loadOperations();
      });
      return;
    }
    if (action === "edit-case-role") {
      selectCaseRole("");
      return;
    }
    if (action === "public-fuji") {
      void loadPublicFuji();
      return;
    }
    if (action === "logout") {
      void api(route + "/sesion", {method: "DELETE"}).catch(() => {});
      resetWorkspace();
      message = "";
      render();
      return;
    }
    if (action === "clear-property-role") {
      setPropertyRole("");
      return;
    }
    void perform(async () => {
      if (action === "tracking") {
        const property = properties.find(item => item.id === target.dataset.property);
        if (!property) return;
        await api(`${propertyRoute}/${encodeURIComponent(property.id)}/seguimiento`, {
          method: "PUT", body: {active: !property.active},
        });
        await loadProperties();
        return;
      }
      if (action === "download") {
        const doc = dossier.document;
        return download(`/v1/expedientes/${dossier.id}/documents/${doc.document_id}/versions/${doc.version}/content`, "inscripcion-cn00.pdf");
      }
      if (action === "download-manifest") return download(route + "/manifiesto", "manifiesto-fj-0001.json");
      if (action === "preview-proposal") {
        draftProposal = await (await api(route + "/propuesta")).json();
        return;
      }
      if (action === "preview-source") {
        sourcePreview = null;
        sourcePreview = await (await api(route + "/fuentes/prueba", {method: "POST"})).json();
        return;
      }
      if (action === "consult-tgr") {
        tgrPreview = null;
        tgrPreview = await (await api(route + "/fuentes/tgr", {method: "POST", timeout: institutionalTimeout})).json();
        return;
      }
      if (action === "consult-sii-evidence") {
        siiEvidence = null;
        siiEvidence = await (await api(route + "/fuentes/sii", {method: "POST", timeout: institutionalTimeout})).json();
        return;
      }
      if (action === "check-agent-block") {
        toolBlock = null;
        toolBlock = await (await api(route + "/propuesta/bloqueo")).json();
        return;
      }
      if (action === "verify-original") {
        verification = null;
        await verifyDigest(dossier.review.manifest_sha256);
        render();
        return;
      }
      if (action === "verify-reception") {
        receiptEvidence = null;
        receiptEvidence = await (await api(route + "/recepcion/evidencia")).json();
        render();
        return;
      }
      if (action === "approve" || action === "reject") {
        const {approvalId, scopeSha256} = dossier.approval;
        await api(`/v1/expedientes/${dossier.id}/approvals/${approvalId}/decisions`, {
          method: "POST", key: crypto.randomUUID(), body: {decision: action, scopeSha256, synthetic: true},
        });
      } else if (action === "propuesta") {
        proposalKey ??= crypto.randomUUID();
        await api(route + "/propuesta", {method: "POST", key: proposalKey});
        proposalKey = null;
        location.hash = `${scenario}/aprobacion`;
      } else {
        await api(route + "/" + action, {method: "POST"});
      }
      await refresh();
    });
  });

  app.addEventListener("submit", event => {
    event.preventDefault();
    if (busy) return;
    const form = event.target;
    const fields = new FormData(form);
    if (form.id === "tgr-certificate-form") {
      const {step, attempt} = form.dataset;
      const document = fields.get("certificate");
      if (!document?.size) return;
      void perform(async () => {
        conversationState = await (await api(`${route}/conversacion/pasos/${step}/certificado?attempt_id=${attempt}`, {
          method: "POST", body: document,
        })).json();
      });
      return;
    }
    if (form.id === "assessment-form") {
      const parcel = {role: String(fields.get("role")).trim(), commune: String(fields.get("commune")).trim()};
      consultPropertyStatus(parcel, String(fields.get("region")));
      return;
    }
    if (form.id === "case-role-form") {
      selectCaseRole(String(fields.get("case-role")).trim());
      return;
    }
    if (form.id === "property-role-form") {
      setPropertyRole(String(fields.get("property-role")).trim());
      return;
    }
    void perform(async () => {
      switch (form.id) {
        case "evidence-form":
          query = String(fields.get("question")).trim();
          evidence = await (await api(`/v1/expedientes/${dossier.id}/evidence-query`, {method: "POST", body: {question: query}})).json();
          break;
        case "review-form":
          await api(route + "/revision", {method: "POST", body: {observation: String(fields.get("observation"))}});
          await refresh();
          break;
        case "verify-form": {
          const file = fields.get("candidate");
          let digest = String(fields.get("digest")).trim();
          verification = null;
          if (file?.size) {
            if (file.size > 1048576) throw {status: 422};
            const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", await file.arrayBuffer()));
            digest = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
          }
          await verifyDigest(digest);
          break;
        }
      }
    });
  });

  app.addEventListener("change", event => {
    const field = event.target;
    if (field.id === "scenario") location.hash = field.value;
    if (field.matches('#assessment-form select[name="region"]')) {
      publicParcel.region = field.value;
      publicParcel.commune = "";
      const commune = field.form.elements.namedItem("commune");
      commune.innerHTML = renderAssessmentCommunes(field.value);
      commune.disabled = !field.value;
    } else if (field.matches('#assessment-form select[name="commune"]')) {
      publicParcel.commune = field.value;
    }
  });

  app.addEventListener("input", event => {
    if (event.target.matches("#assessment-form input")) publicParcel[event.target.name] = event.target.value;
  });

  async function restoreWorkspace() {
    await refresh();
    if (scenario === "mis-propiedades") await loadProperties();
    if (scenario === "operaciones") await loadOperations();
    if (showingCaseConversation()) await loadConversation();
  }

  function openWorkspaceLink() {
    const [action, invite, destination, stage] = location.hash.slice(1).split("/");
    if (action !== "acceso") return false;
    const stageName = steps.some(([id]) => id === stage) ? stage : "expediente";
    const target = destination === "mis-propiedades" ? destination : `${destination === "cn-01" ? "cn-01" : "cn-00"}/${stageName}`;
    history.replaceState(null, "", "#" + target);
    selection();
    void perform(async () => {
      if (!/^[A-Za-z0-9_-]{43}$/.test(invite || "")) throw {code: "workspace_invite_invalid"};
      const response = await api(route + "/sesion", {method: "POST", body: {invite}, authenticated: false});
      const session = await response.json();
      if (credential) void api(route + "/sesion", {method: "DELETE"}).catch(() => {});
      resetWorkspace();
      credential = session.token;
      sessionStorage.setItem(workspaceSessionKey, credential);
      await restoreWorkspace();
    });
    return true;
  }

  window.addEventListener("hashchange", () => {
    if (openWorkspaceLink()) return;
    selection();
    if (!isPilotPrepared()) {
      if (siiEvidence?.pilotPrepared) siiEvidence = null;
      selectedPilotEvidenceId = "";
    }
    propertiesRequested = scenario === "mis-propiedades" && Boolean(dossier) && busy;
    if (scenario === "mis-propiedades" && dossier && !busy) void perform(loadProperties);
    else if (scenario === "operaciones" && dossier && !busy) void perform(loadOperations);
    else if (showingCaseConversation() && !busy) void perform(loadConversation);
    else render();
    if (scenario === "cero-reparo" && !publicFuji) void loadPublicFuji();
    document.querySelector("#screen-title").focus({preventScroll: true});
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted && scenario === "mis-propiedades" && dossier && !busy) void perform(loadProperties);
  });
  if (!openWorkspaceLink()) {
    selection();
    if (credential) void perform(restoreWorkspace);
    else render();
    if (scenario === "cero-reparo") void loadPublicFuji();
  }
  api(route + "/status")
    .then(async response => {
      const payload = await response.json();
      participantOps = payload.participantOps === true;
      serviceStatus = "API y agente conectados";
    })
    .catch(() => { serviceStatus = "Servicios temporalmente no disponibles"; })
    .finally(() => {
      selection();
      if (scenario === "operaciones" && dossier && !busy) void perform(loadOperations);
      else render();
      const status = document.querySelector("#service-status");
      if (status) status.textContent = serviceStatus;
    });
})();