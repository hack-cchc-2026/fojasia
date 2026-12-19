(() => {
  "use strict";

  const I = {
    sparkles:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 17l1.4-1.4M17.7 6.3l1.4-1.4" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round"/></svg>',
    doc:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" stroke="currentColor" stroke-width="1.5" fill="none"/><path d="M14 2v6h6" stroke="currentColor" stroke-width="1.5" fill="none"/></svg>',
    bank:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="currentColor" stroke-width="1.5" fill="none"/></svg>',
    shield:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M12 22c6.6 0 12-5.6 12-12.5C24 5.6 18.6 0 12 0S0 5.6 0 9.5c0 6.9 5.4 12.5 12 12.5z" stroke="currentColor" stroke-width="1.5" fill="none"/><path d="M8 11l3 3 5-7" stroke="currentColor" stroke-width="1.5" fill="none"/></svg>',
    file:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" stroke="currentColor" stroke-width="1.5" fill="none"/><path d="M14 2v6h6" stroke="currentColor" stroke-width="1.5" fill="none"/></svg>',
    alert:'<svg viewBox="0 0 24 24" width="20" height="20"><circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="1.5" fill="none"/><path d="M12 8v4M12 16h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>',
    user:'<svg viewBox="0 0 24 24" width="20" height="20"><circle cx="12" cy="8" r="4" stroke="currentColor" stroke-width="1.5" fill="none"/><path d="M4 20c0-4 4-6 8-6s8 2 8 6" stroke="currentColor" stroke-width="1.5" fill="none"/></svg>',
    chain:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M8 4a4 4 0 0 1 0 8M16 20a4 4 0 0 1 0-8" stroke="currentColor" stroke-width="1.5" fill="none"/><circle cx="12" cy="8" r="4" stroke="currentColor" stroke-width="1.5" fill="none"/></svg>',
    check:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M20 6L9 17l-5-5" stroke="currentColor" stroke-width="2.5" fill="none" stroke-linecap="round"/></svg>',
    refresh:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M23 4v6h-6M1 20v-6h6M3.5 9a9 9 0 0 1 14.8-3.4L23 10M20.5 15a9 9 0 0 1-14.8 3.4L1 14" stroke="currentColor" stroke-width="1.5" fill="none"/></svg>',
    info:'<svg viewBox="0 0 24 24" width="20" height="20"><circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="1.5" fill="none"/><path d="M12 8v4M12 16h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>',
    x:'<svg viewBox="0 0 24 24" width="20" height="20"><path d="M18 6L6 18M6 6l12 12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>'
  };

  const STEPS = [
    {id:'create_expediente',label:'1. Crear expediente',icon:'sparkles'},
    {id:'checklist',label:'2. Checklist',icon:'doc'},
    {id:'prepare_requests',label:'3. Solicitud CBR',icon:'bank'},
    {id:'human_approval',label:'4. Aprobación HITL',icon:'shield'},
    {id:'track_receive',label:'5. Recepción',icon:'file'},
    {id:'detect_inconsistencies',label:'6. Inconsistencia',icon:'alert'},
    {id:'professional_review',label:'7. Revisión pro',icon:'user'},
    {id:'verify_integrity',label:'8. Verificar Fuji',icon:'chain'}
  ];
  const ROLE_LABELS={gestor:'Gestor documental',aprobador:'Aprobador',profesional:'Profesional revisor',auditor:'Auditor'};
  const CHECKLIST=[
    {id:'gravamenes',nombre:'Hipotecas y gravámenes',fuente:'CBR',descripcion:'Cargas y restricciones registradas',estado:'pendiente'},
    {id:'cip',nombre:'Informaciones previas (CIP)',fuente:'DOM',descripcion:'Antecedente urbanístico condicionado',estado:'fuera'},
    {id:'escritura',nombre:'Copia de escritura',fuente:'Notaría',descripcion:'Requiere identificar el acto y la notaría',estado:'fuera'}
  ];

  const money=n=>new Intl.NumberFormat('es-CL',{style:'currency',currency:'CLP',maximumFractionDigits:0}).format(n)+' CLP';
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt=id=>id?id.slice(0,8)+'…'+id.slice(-4):'—';
  const verificationLabel=result=>({match:'Coincide',mismatch:'No coincide',not_verifiable:'No verificable'})[result]||'No verificable';
  const uuid=()=>crypto.randomUUID();
  const now=()=>new Date().toISOString();

  async function fingerprint(content){
    const bytes = new TextEncoder().encode(content);
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
  }

  function fresh(){
    const t=now();
    return {
      ref:null,checklistOk:false,version:0,fee:8000,approval:null,
      received:false,detected:false,corrected:false,cerrado:false,rev:1,manifest:null,verifyResult:null,verifyTarget:'match',
      events:['Expediente FJ-0001 abierto con datos parciales. Antecedente SII de muestra asociado.'],
      log:[{what:'Expediente FJ-0001 abierto con datos parciales. Antecedente SII de muestra asociado.',who:'gestor',at:t}]
    };
  }
  let state;
  try{const s=sessionStorage.getItem('fojasia-platform-v1');state=s?{...fresh(),...JSON.parse(s)}:fresh()}catch{state=fresh()}
  let viewStep=0,role='gestor',toasts=[],showRoadmap=false,timerId=null,timeLeft=0;
  let processing=false;

  const save=()=>{try{sessionStorage.setItem('fojasia-platform-v1',JSON.stringify(state))}catch{}};
  const audit=(what,who)=>s=>({...s,events:[...s.events,what],log:[...s.log,{what,who,at:now()}]});

  function dispatch(type,payload){
    switch(type){
      case 'SET_REF':{
        state=audit(`Inscripción confirmada: fojas ${payload[0]}, número ${payload[1]}, año ${payload[2]}`,'gestor')({...state,ref:payload});break;
      }
      case 'CHECKLIST_OK':
        state=audit('Checklist v1 confirmado: tres aplicables y dos condicionales.','gestor')({...state,checklistOk:true});break;
      case 'PREPARE':
        state=audit(`SOL-01 v${payload.version} preparada por ${money(payload.fee)}. Requiere aprobación humana.`,'gestor')({...state,version:payload.version,fee:payload.fee,approval:null});break;
      case 'REQUEST_APPROVAL':
        state=audit(`Solicitud de aprobación creada: ${payload.approval.id.slice(0,8)}… v${payload.approval.workflowVersion}`,'gestor')({...state,approval:payload.approval});break;
      case 'DECIDE_APPROVAL':{
        const a=state.approval;if(!a)return;
        const st=payload.decision==='approve'?'approved':payload.decision==='reject'?'rejected':'changes_requested';
        const na={...a,status:st,decision:payload.decision,reason:payload.reason,decidedBy:payload.decidedBy,decidedAt:now()};
        state=audit(`SOL-01 v${state.version} · ${payload.decision} · ${payload.reason}`,payload.decidedBy)({...state,approval:na});
        if(st==='approved')viewStep=4;break;
      }
      case 'EXPIRE_APPROVAL':
        if(state.approval&&state.approval.status==='pending')state=audit('Aprobación expirada por vigencia vencida.','sistema')({...state,approval:{...state.approval,status:'expired'}});break;
      case 'RECEIVE':
        state=audit(`SIM-001 · DOC-01 v1 asociado a SOL-01 v${state.version}. Anclaje pendiente.`,'gestor')({...state,received:true});break;
      case 'DETECT':
        state=audit('Inconsistencia detectada: rol 123-45 vs 123-46. Derivado al profesional.','gestor')({...state,detected:true});break;
      case 'CORRECT':
        state=audit(`DOC-02 v1 recibido y DOC-03 v2 asociado. REV-${String(state.rev).padStart(2,'0')} preparada. Fundamento: ${payload.reason}`,'profesional')({...state,corrected:true});break;
      case 'CLOSE':
        state=audit(`REV-${String(state.rev).padStart(2,'0')} aprobada. Manifiesto fijado; anclaje pendiente.`,'profesional')({...state,cerrado:true,manifest:payload.manifest});break;
      case 'VERIFY':
        state=audit(`Comparación local: ${verificationLabel(payload.result)}.`,'gestor')({...state,verifyResult:payload.result});break;
      case 'RESET':state=fresh();viewStep=0;break;
    }
    save();render();
  }

  function toast(msg,kind='info'){
    const id=uuid();toasts.push({id,msg,kind});render();
    setTimeout(()=>{toasts=toasts.filter(t=>t.id!==id);render()},5000);
  }

  // ---------- view helpers ----------
  const card=(title,body)=>`<div class="card fade">${title?`<h3><span class="ic">${I.shield}</span>${title}</h3>`:''}${body}</div>`;
  const row=(label,value,badgeText,badgeVariant='neutral')=>`<div class="datarow"><div class="label"><span class="ic">${I.doc}</span><span>${esc(label)}</span></div><div class="grow" style="display:flex;align-items:center;gap:.75rem;justify-content:flex-end"><span class="value">${esc(value)}</span>${badgeText?`<span class="badge ${badgeVariant}">${esc(badgeText)}</span>`:''}</div></div>`;
  const callout=(kind,title,msg)=>`<div class="callout ${kind}"><span class="ic">${I[kind==='ok'?'check':kind==='info'?'info':'alert']}</span><div><div class="title">${title}</div><div class="msg">${msg}</div></div></div>`;
  const field=(label,id,placeholder,type='text',extra='')=>`<label class="field"><span>${label}</span><input id="${id}" type="${type}" placeholder="${esc(placeholder)}" ${extra}></label>`;

  function stepNav(){
    const done=[!!state.ref,state.checklistOk,!!state.version,state.approval?.status==='approved',state.received,state.detected,state.cerrado,!!state.verifyResult];
    return `<nav class="stepnav" aria-label="Pasos del proceso"><ol class="stepper">${STEPS.map((s,i)=>`<li><button data-go="${i}" class="${viewStep===i?'active':''} ${done[i]?'done':''}" aria-current="${viewStep===i?'step':''}" aria-label="${s.label}${done[i]?' (completado)':''}${viewStep===i?', actual':''}">${done[i]?I.check:I[s.icon]}<span class="step-label">${s.label}</span></button></li>`).join('')}</ol></nav>`;
  }

  function deliveryView(delivery){
    const labels={pending:'Pendiente',blocked:'Bloqueado',review:'Revisión humana',expired:'Vencido',valid:'Vigente'};
    return `<section class="delivery-checklist" aria-label="Elegibilidad de entrega">
      ${delivery.items.map(item=>`<div class="delivery-item">
        ${row(item.label,`${item.source} · ${item.version}`,labels[item.state],item.state==='valid'?'green':'orange')}
        <p>Responsable · ${esc(item.owner)}</p>
        ${item.started?'<p>Formulario iniciado</p>':''}
        ${item.missing.length?`<p>Falta · ${esc(item.missing.join(', '))}</p>`:''}
        <p>Próximo paso · ${esc(item.nextStep)}</p>
      </div>`).join('')}
      ${delivery.findings.length?`<ul>${delivery.findings.map(finding=>`<li>${esc(finding)}</li>`).join('')}</ul>`:''}
      <p>Objetivo futuro · envío de la entrega tras la aprobación por el rol responsable.</p>
    </section>`;
  }

  function stepContent(delivery){
    const a=state.approval;
    switch(viewStep){
      case 0: return card('Paso 1: Crear expediente',
        row('Propiedad','Buin · Rol ficticio 123-45 · Referencia registral DEMO 2026','')+
        row('Solicitante','Gestor de estudio jurídico (rol demo)','Ficticio')+
        row('Objetivo','CN-00: estudio preliminar de títulos; CN-01 contexto compraventa','P0','green')+
        (state.ref?row('Inscripción confirmada',`Fojas ${state.ref[0]} · Número ${state.ref[1]} · Año ${state.ref[2]}`,'Confirmado','green'):
          callout('info','Completar la inscripción','El antecedente fiscal ya está disponible. Confirme fojas 12848, número 821, año 2021.')+
          `<div class="grid3" style="margin:1rem 0">${field('Fojas','fojas','12848')}${field('Número','numero','821')}${field('Año','year','2021','number','min="1900" max="2100"')}</div>`+
          `<div class="btn-group"><button class="btn secondary" data-act="example">Usar datos de ejemplo</button><button class="btn primary" data-act="confirm-ref">Confirmar inscripción</button></div>`));
      case 1: return card('Paso 2: Checklist explicado',
        `<p style="color:var(--muted);font-size:.875rem;margin-bottom:1rem">Plantilla piloto v1 · Antecedentes aplicables y elegibilidad de entrega.</p>`+
        deliveryView(delivery)+
        CHECKLIST.map(c=>row(c.nombre,`${c.fuente} - ${c.descripcion}`,c.estado==='pendiente'?'Por solicitar':'Fuera del cierre',c.estado==='pendiente'?'orange':'neutral')).join('')+
        `<div class="btn-group" style="margin-top:1rem"><button class="btn primary" data-act="checklist" ${state.checklistOk||!state.ref?'disabled':''}>${state.checklistOk?'Checklist confirmado':'Confirmar checklist del piloto'}</button></div>`);
      case 2: return card('Paso 3: Preparar solicitud al CBR',
        row('Canal','Adaptador simulado, sin acceso al portal real','Simulado','orange')+
        row('Alcance','Una copia de prueba · sin pago ni credenciales','Limitado')+
        (state.version?row('SOL-01',`v${state.version} · Dominio vigente · CBR Santiago · Portal manual asistido`,'Preparada','green'):'')+
        `<div class="btn-group" style="margin-top:1rem"><button class="btn primary" data-act="prepare" ${!state.checklistOk||role!=='gestor'||['pending','approved'].includes(a?.status)?'disabled':''}>Preparar y solicitar aprobación</button></div>`);
      case 3: return approvalView(a);
      case 4: return card('Paso 5: Recepción verificada',
        row('Copia inscripción DEMO.pdf','Fuente simulada · versión 1',state.received?'Disponible':a?.status==='approved'?'Asignada':'Bloqueada',state.received?'green':a?.status==='approved'?'orange':'neutral')+
        row('Hipotecas y gravámenes','Sin respuesta de prueba (demo)','Pendiente','orange')+
        row('Registro recepción','Origen, responsable y modo','Ejemplo')+
        (state.received?`<div class="btn-group" style="margin-top:1rem"><a class="btn secondary" href="copia-sintetica.pdf" download="DOC-01-sintetico.pdf">Descargar DOC-01</a><button class="btn primary" data-act="go-next">Continuar a observaciones</button></div>`:
          a?.status==='approved'?`<div class="btn-group" style="margin-top:1rem"><button class="btn primary" data-act="receive">Registrar recepción simulada</button></div>`:
          callout('info','Requiere autorización','La gestión asistida de dominio requiere aprobación previa.')));
      case 5: return card('Paso 6: Inconsistencia detectada',
        callout('err','Alerta explicable detectada','El rol de la copia ficticia aparece como 123-46; el expediente indica 123-45.')+
        row('Expediente (declarado)','Rol 123-45','Declarado','green')+
        row('Documento (recibido)','Rol 123-46','Discrepancia','red')+
        (!state.received?callout('info','Requiere recepción','Registra primero la recepción simulada en el paso 5.'):
          `<div class="btn-group" style="margin-top:1rem"><button class="btn primary" data-act="detect" ${state.detected?'disabled':''}>${state.detected?'Hallazgo registrado':'Registrar hallazgo y derivar'}</button>${state.detected?'<button class="btn secondary" data-act="go-next">Continuar a revisión</button>':''}</div>`));
      case 6: return card('Paso 7: Revisión profesional',
        row('Carpeta de revisión',`REV-${String(state.rev).padStart(2,'0')} · DOC-03 · DOC-01 · DOC-02 · DOC-03-v2`,state.cerrado?'Manifiesto fijado':state.corrected?'Lista para decisión':'Observada',state.cerrado||state.corrected?'green':'orange')+
        (!state.detected?callout('info','Requiere hallazgo','Registra el hallazgo en el paso 6 antes de la revisión profesional.'):
          state.cerrado?callout('ok','Manifiesto de prueba fijado','La huella está disponible para la comparación local.')+
            `<pre>${esc(state.manifest.digest)}</pre><button class="btn primary" data-act="go-next">Continuar a verificación</button>`:
          role!=='profesional'?callout('info','Revisión profesional','Selecciona el rol simulado «Profesional revisor» para resolver el hallazgo.'):
          callout('info','Resolver con evidencia de prueba','Se incorporarán DOC-02 y DOC-03 v2. El PDF fiscal v1 seguirá disponible.')+
          `<div class="grid2" style="margin:1rem 0">${field('Fundamento de la subsanación','reason2','R-ROL reevaluada: 123-45 coincide')}</div>`+
          `<div class="btn-group"><button class="btn primary" data-act="close">Aprobar y fijar manifiesto</button></div>`));
      case 7: return card('Paso 8: Verificación de integridad (Fuji 43113)',
        callout('info','Avalanche Fuji C-Chain · 43113','DocumentRegistry proyectado. Este mock trabaja sin RPC; los anclajes figuran pendientes.')+
        `<div class="grid3" style="margin:1rem 0">
          <label class="opt"><input type="radio" name="verify" value="match" ${state.verifyTarget==='match'?'checked':''}>${I.check}<div style="font-weight:600">Original</div><div style="font-size:.75rem;color:var(--muted)">Hash coincide</div></label>
          <label class="opt"><input type="radio" name="verify" value="mismatch" ${state.verifyTarget==='mismatch'?'checked':''}>${I.alert}<div style="font-weight:600">Alterado</div><div style="font-size:.75rem;color:var(--muted)">Hash no coincide</div></label>
          <label class="opt"><input type="radio" name="verify" value="not_verifiable" ${state.verifyTarget==='not_verifiable'?'checked':''}>${I.shield}<div style="font-weight:600">Sin evidencia</div><div style="font-size:.75rem;color:var(--muted)">Sin registro previo</div></label>
        </div>`+
        `<div class="btn-group"><button class="btn primary" data-act="verify">Verificar integridad</button></div>`+
        (state.verifyResult?`<div class="callout ${state.verifyResult==='match'?'ok':state.verifyResult==='mismatch'?'err':'warn'}" style="margin-top:1rem"><span class="ic">${I.check}</span><div><div class="msg">${verificationLabel(state.verifyResult)} · comparación local, sin recibo Fuji.</div></div></div>`:''));
      default:return '';
    }
  }

  function approvalView(a){
    if(!a) return card('Paso 4: Aprobación humana (HITL)',
      callout('info','Pausa obligatoria — UC-04','Autorizar únicamente la solicitud simulada para el expediente FJ-0001.')+
      row('Solicitante','Gestor de prueba · revisión de alcance','Pendiente','orange')+
      row('Destino','Adaptador CBR Buin simulado','Sin envío real')+
      row('Vigencia','5 min (demo) · Máx 15 min (real)','Temporal','blue')+
      callout('warn','Regla de oro','El <strong>aprobador debe ser distinto del solicitante</strong>. Si rechazas, no pasa nada.'));
    if(a.status==='approved') return card('Paso 4: Aprobación humana (HITL)',
      callout('ok','Aprobación concedida','La solicitud ha sido autorizada para proceder. No autoriza actuaciones reales.')+
      `<div class="grid2" style="margin:1rem 0"><div class="tile"><p>Decidido por</p><p>${esc(a.decidedBy||'aprobador')}</p></div><div class="tile"><p>Fecha decisión</p><p>${new Date(a.decidedAt).toLocaleString('es-CL')}</p></div><div class="tile"><p>Motivo</p><p>${esc(a.reason||'—')}</p></div></div>`+
      `<div class="btn-group"><button class="btn primary" data-act="go-next">Continuar a recepción</button><button class="btn secondary" data-act="reset">Reiniciar demo</button></div>`);
    if(a.status!=='pending') return card('Paso 4: Aprobación humana (HITL)',
      callout(a.status==='rejected'||a.status==='expired'?'err':'warn',a.status==='expired'?'Aprobación expirada':a.status==='rejected'?'Solicitud rechazada':'Se solicitan cambios',`Motivo: ${esc(a.reason||'—')}. El gestor puede preparar una nueva versión.`)+
      `<div class="grid3" style="margin:1rem 0"><div class="tile"><p>Solicitud</p><p>${fmt(a.id)}</p></div><div class="tile"><p>Versión workflow</p><p>v${a.workflowVersion}</p></div><div class="tile"><p>Solicitado por</p><p>${esc(a.requestedBy)}</p></div></div>`+
      `<div class="btn-group"><button class="btn primary" data-go="2">Volver a preparar solicitud</button></div>`);

    const isApprover=role==='aprobador',isRequester=role==='gestor';
    return card('Paso 4: Aprobación humana (HITL)',
      `<div class="rowflex between wrap" style="gap:1rem;padding:1rem;border-radius:var(--r-lg);background:var(--warning-lighter);border:1px solid var(--warning)">
        <div class="rowflex gap"><span style="color:var(--warning)">${I.refresh}</span><div><div style="font-weight:600;color:var(--warning)">Aprobación pendiente</div><div style="font-size:.875rem">Se requiere decisión del aprobador (rol distinto del solicitante)</div></div></div>
        <div class="rowflex gap"><span class="timer tabular" id="timer">${formatTime(timeLeft)}</span><span style="font-size:.75rem;color:var(--warning)">Expira en</span></div>
      </div>`+
      `<div class="rowflex wrap" style="gap:.5rem;margin:1rem 0"><span class="badge blue">Sintético (P0)</span><span class="badge neutral">externalExecutionAllowed: false</span><span class="badge neutral">Idempotency: ${fmt(a.idempotencyKey)}</span></div>`+
      `<div class="grid3" style="margin-bottom:1rem">
        <div class="tile"><p>Solicitud ID</p><p title="${esc(a.id)}">${esc(fmt(a.id))}</p></div>
        <div class="tile"><p>Versión del flujo</p><p>v${esc(a.workflowVersion)}</p></div>
        <div class="tile"><p>Alcance SHA-256</p><p title="${esc(a.scopeSha256)}">${esc(a.scopeSha256)}</p></div>
        <div class="tile"><p>Destino</p><p>synthetic:offline-demo</p></div>
        <div class="tile"><p>Acción</p><p>simulate_document_request</p></div>
        <div class="tile"><p>Monto (test)</p><p>0 TEST</p></div>
      </div>`+
      `<div class="hitl" style="margin-bottom:1rem"><div class="rowflex gap" style="margin-bottom:.5rem"><span style="color:var(--info)">${I.shield}</span><b style="color:var(--info)">Regla HITL — Aprobador ≠ Solicitante</b></div>
        <div class="rowflex wrap" style="gap:.75rem;font-size:.875rem">
          <span class="pill" style="background:${isRequester?'var(--info-lighter)':'var(--surface-2)'};color:${isRequester?'var(--info)':'var(--muted)'}">${I.user} Solicitante: <b>gestor</b> ${isRequester?'<span class="badge blue">Tú</span>':''}</span>
          <span class="pill" style="background:${isApprover?'var(--success-lighter)':'var(--surface-2)'};color:${isApprover?'var(--success)':'var(--muted)'}">${I.shield} Aprobador: <b>aprobador</b> ${isApprover?'<span class="badge green">Tú</span>':''}</span>
        </div><div style="font-size:.75rem;margin-top:.5rem">Solo el <strong>aprobador</strong> puede decidir. El solicitante no puede auto-aprobar.</div></div>`+
      callout('info','Contexto de la solicitud (UC-03)',`SOL-01 v${state.version} · Dominio vigente · CBR Buin simulado<br>Arancel: ${money(state.fee)} · Canal: manual asistido / mock rotulado P0<br>La aprobación autoriza solo la simulación; no ejecutará trámite real.`)+
      (isApprover?
        `<div style="margin-top:1rem"><div class="grid2">${field('Motivo de la decisión','reason','Alcance validado, arancel confirmado')}</div>
        <div class="btn-group" style="margin-top:1rem"><button class="btn primary" data-act="decide" data-decision="approve">${I.check} Aprobar</button><button class="btn secondary" data-act="decide" data-decision="reject">${I.alert} Rechazar</button><button class="btn secondary" data-act="decide" data-decision="change">${I.refresh} Solicitar cambios</button></div>
        <p style="font-size:.75rem;color:var(--muted);margin-top:.5rem">La decisión es inmutable. Un replay devuelve el recibo original sin renovar vigencia.</p></div>`:
        callout('info','Cambia al rol «Aprobador» para decidir',`Selecciona «Aprobador» en el selector del header. Rol actual: <strong>${ROLE_LABELS[role]}</strong>`)));
  }

  function formatTime(sec){return `${String(Math.floor(sec/60)).padStart(2,'0')}:${String(sec%60).padStart(2,'0')}`}

  function startTimer(){
    if(timerId){clearInterval(timerId);timerId=null}
    if(state.approval?.status!=='pending'){timeLeft=0;return}
    const calc=()=>Math.max(0,Math.floor((new Date(state.approval.expiresAt).getTime()-Date.now())/1000));
    timeLeft=calc();
    if(timeLeft===0){dispatch('EXPIRE_APPROVAL');return}
    const timer=document.getElementById('timer');
    if(timer)timer.textContent=formatTime(timeLeft);
    timerId=setInterval(()=>{
      timeLeft=calc();
      const el=document.getElementById('timer');if(el)el.textContent=formatTime(timeLeft);
      if(timeLeft===0){clearInterval(timerId);timerId=null;dispatch('EXPIRE_APPROVAL')}
    },1000);
  }

  function render(){
    const s=STEPS[viewStep];
    const delivery=FojasiaDelivery.evaluate(FojasiaDelivery.deliveryChecklist(state));
    const log=state.log.map((l,i)=>`<div class="logitem"><time>${esc(String(l.at).slice(11,19))}</time><span class="who">${esc(l.who)}</span>${esc(state.events[i]||l.what)}</div>`).join('');
    document.getElementById('app').innerHTML=`
      <header><div class="max pad rowflex between wrap gap" style="padding-top:.75rem;padding-bottom:.75rem">
        <div class="rowflex gap grow"><div class="brandbox">${I.sparkles}</div><div class="grow"><h1>FojasIA — MVP Piloto</h1><div class="sub">Estudio preliminar de títulos · CN-00 · Hack CChC 2026</div></div></div>
        <div class="rowflex gap"><select class="ctl" id="role" aria-label="Cambiar rol">${Object.entries(ROLE_LABELS).map(([v,l])=>`<option value="${v}" ${role===v?'selected':''}>${l}</option>`).join('')}</select><button class="btn secondary" data-act="roadmap">Roadmap</button></div>
      </div>${stepNav()}</header>
      <main><div class="callout warn" style="margin-bottom:1rem"><span class="ic">${I.info}</span><div><div class="title">Simulación · Datos ficticios</div><div class="msg">Los cambios se guardan en esta pestaña. La demo no ejecuta solicitudes ni escribe en Fuji.</div></div></div>
      <div class="rowflex between wrap gap" style="margin-bottom:1.5rem"><div><h2 class="page-title">${s.label}</h2><div class="page-sub">UC-${String(viewStep+1).padStart(2,'0')} · ${s.id}</div></div>
        <span class="badge ${delivery.draftAllowed?'green':'orange'}" id="delivery-status">${delivery.label}</span></div>
      ${stepContent(delivery)}
      <details class="log"><summary>Historial de eventos (${state.events.length})</summary><div class="loglist">${log}</div></details></main>
      ${showRoadmap?`<div class="backdrop" data-act="close-modal"><div class="modal" data-stop><header><h3>Roadmap FojasIA</h3><button class="x" data-act="close-modal" aria-label="Cerrar">${I.x}</button></header><div class="body">
        <div class="callout ok"><span class="ic">${I.check}</span><div><div class="title">P0 (Presente)</div><div class="msg">Mock completo 8 UC, Fuji 43113 sin RPC, sessionStorage, roles, SHA-256 local.</div></div></div>
        <div class="callout info"><span class="ic">${I.info}</span><div><div class="title">Integración pendiente en esta página</div><div class="msg">API de expediente, agente y anclaje verificable en Fuji.</div></div></div>
        <div class="callout warn"><span class="ic">${I.alert}</span><div><div class="title">Roadmap</div><div class="msg">Compraventa, SERVIU, desarrollo privado, energía/infra. Mapa predial, L1 propia, NFT, convenios.</div></div></div>
      </div><div class="foot"><button class="btn primary" data-act="close-modal">Cerrar</button></div></div></div>`:''}
      <div class="toasts" role="status">${toasts.map(t=>`<div class="toast ${t.kind==='success'?'ok':t.kind==='error'?'err':''}"><span>${esc(t.msg)}</span><button data-toast="${t.id}" aria-label="Cerrar notificación">×</button></div>`).join('')}</div>`;
    startTimer();
  }

  // ---------- events ----------
  document.addEventListener('click',async e=>{
    if(processing)return;
    const go=e.target.closest('[data-go]');if(go){viewStep=+go.dataset.go;render();return}
    const tt=e.target.closest('[data-toast]');if(tt){toasts=toasts.filter(t=>t.id!==tt.dataset.toast);render();return}
    const btn=e.target.closest('[data-act]');if(!btn||btn.disabled)return;
    const act=btn.dataset.act;
    try{switch(act){
      case 'roadmap':showRoadmap=true;render();break;
      case 'close-modal':if(e.target.closest('[data-stop]')&&!e.target.closest('[data-act="close-modal"]'))return;showRoadmap=false;render();break;
      case 'example':
        document.getElementById('fojas').value='12848';document.getElementById('numero').value='821';document.getElementById('year').value='2021';break;
      case 'confirm-ref':{
        const ref=[document.getElementById('fojas').value||'12848',document.getElementById('numero').value||'821',document.getElementById('year').value||'2021'];
        if(!ref.every(value=>/^\d{1,8}$/.test(value))||Number(ref[2])<1900||Number(ref[2])>2100){toast('Revisa los datos numéricos de inscripción.','error');break}
        dispatch('SET_REF',ref);viewStep=1;render();break;
      }
      case 'checklist':dispatch('CHECKLIST_OK');viewStep=2;render();break;
      case 'prepare':{
        if(role!=='gestor'||!state.checklistOk||['pending','approved'].includes(state.approval?.status))break;
        processing=true;
        btn.disabled=true;
        const version=state.version+1,idempotencyKey=uuid(),expiresAt=new Date(Date.now()+5*60*1000).toISOString();
        const scope=`FJ-0001|v${version}|simulate_document_request|synthetic:offline-demo|0|TEST|${expiresAt}`;
        const scopeSha256=await fingerprint(scope);
        dispatch('PREPARE',{version,fee:state.fee});
        dispatch('REQUEST_APPROVAL',{approval:{id:uuid(),status:'pending',requestedBy:'gestor',requestedAt:now(),scopeSha256,workflowVersion:version,expiresAt,idempotencyKey,externalExecutionAllowed:false,synthetic:true,reason:''}});
        viewStep=3;render();break;
      }
      case 'decide':{
        const dec=btn.dataset.decision;
        if(role!=='aprobador'||state.approval?.status!=='pending'||!['approve','reject','change'].includes(dec))break;
        if(Date.parse(state.approval.expiresAt)<=Date.now()){dispatch('EXPIRE_APPROVAL');break}
        const reason=document.getElementById('reason')?.value.trim().slice(0,240)||({approve:'Aprobado por el aprobador',reject:'Rechazado por el aprobador',change:'Se requieren ajustes'}[dec]);
        dispatch('DECIDE_APPROVAL',{decision:dec,reason,decidedBy:'aprobador'});toast(`Decisión registrada: ${dec}`,dec==='approve'?'success':'info');break;
      }
      case 'receive':if(state.approval?.status==='approved'&&!state.received)dispatch('RECEIVE');break;
      case 'detect':if(state.received&&!state.detected)dispatch('DETECT');break;
      case 'close':{
        if(role!=='profesional'||!state.detected||state.cerrado)break;
        processing=true;
        btn.disabled=true;
        const reason=document.getElementById('reason2')?.value.trim().slice(0,240)||'Rol de prueba contrastado con el antecedente corregido.';
        const content=JSON.stringify({expediente:'FJ-0001',revision:`REV-${String(state.rev).padStart(2,'0')}`,fecha:now(),reason,simulated:true},null,2);
        const digest=await fingerprint(content);
        dispatch('CORRECT',{reason});
        dispatch('CLOSE',{manifest:{content,digest}});break;
      }
      case 'verify':{
        processing=true;
        btn.disabled=true;
        const target=state.verifyTarget;
        let result='not_verifiable';
        if(state.manifest&&['match','mismatch'].includes(target)){
          const candidate=target==='match'?state.manifest.content:state.manifest.content+'\n[fixture alterado]';
          result=(await fingerprint(candidate))===state.manifest.digest?'match':'mismatch';
        }
        dispatch('VERIFY',{result});break;
      }
      case 'go-next':viewStep=Math.min(viewStep+1,7);render();break;
      case 'reset':dispatch('RESET');break;
    }}catch{toast('No se pudo completar la operación local de la demo.','error')}
    finally{processing=false}
  });
  document.addEventListener('change',e=>{
    if(processing)return;
    if(e.target.id==='role'&&Object.hasOwn(ROLE_LABELS,e.target.value)){role=e.target.value;render();return}
    if(e.target.name==='verify'){state.verifyTarget=e.target.value;save();return}
  });
  render();
})();
