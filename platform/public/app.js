(() => {
  "use strict";

  const app = document.querySelector("#app");
  const route = "/v1/cn-00";
  const steps = [
    "Expediente", "Checklist", "Solicitud CBR", "Aprobación",
    "Recepción", "Evidencia", "Revisión profesional", "Verificar en Fuji",
  ];
  const roles = {gestor: "Gestor documental", aprobador: "Aprobador", profesional: "Profesional revisor"};
  const decisions = {approved: "Aprobada", rejected: "Rechazada", pending: "Pendiente"};
  const outcomes = {match: "Coincide", mismatch: "No coincide", not_verifiable: "No verificable"};
  const escape = value => String(value ?? "").replace(/[&<>"']/g, char => (
    {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[char]
  ));

  let credential = "";
  let serviceStatus = "Comprobando conexión…";
  let dossier = null;
  let step = 0;
  let busy = false;
  let message = "";
  let evidence = null;
  let verification = null;
  let proposalKey = null;
  let query = "";

  async function api(path, {method = "GET", body, key} = {}) {
    const headers = {Accept: "application/json"};
    if (credential) headers.Authorization = "Bearer " + credential;
    if (key) headers["Idempotency-Key"] = key;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const response = await fetch(path, {
      method, headers, body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store", credentials: "omit", redirect: "error",
      signal: AbortSignal.timeout(25000),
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
  }

  function button(text, action, disabled = false) {
    return `<button type="button" class="btn primary" data-action="${action}" ${busy || disabled ? "disabled" : ""}>${text}</button>`;
  }

  function section(title, body) {
    return `<section class="card"><h3>${title}</h3>${body}</section>`;
  }

  function renderStage() {
    const {document: original, approval, review, role} = dossier;
    const hasReceipt = Boolean(review?.received_at);
    switch (step) {
      case 0:
        return section("Inscripción de prueba", original
          ? `<p>Versión ${original.version} guardada en el expediente.</p><code>${escape(original.sha256)}</code>`
          : `<p>Asocia el documento sintético de Buin al expediente.</p>${button("Registrar inscripción", "inscripcion", role !== "gestor")}`);
      case 1:
        return section("Antecedentes del expediente", `<ul>${dossier.checklist.map(item => (
          `<li><strong>${escape(item.label)}</strong> · ${escape(item.status)} · ${escape(item.owner)}</li>`
        )).join("")}</ul><p>Entrega pendiente de completar los requisitos.</p>`);
      case 2:
        return section("Solicitud de antecedente CBR", `<p>Destino de prueba. La solicitud queda en revisión humana.</p>
          ${button("Solicitar aprobación", "propuesta", !original || role !== "gestor" || approval?.status === "approved")}`);
      case 3:
        return section("Decisión de aprobación", approval
          ? `<p><strong>${escape(decisions[approval.status])}</strong> · Vence ${escape(new Date(approval.expiresAt).toLocaleString("es-CL"))}</p>
             <p>Evento <code>${escape(approval.eventId)}</code></p>
             ${approval.status === "pending" ? `<div class="rowflex gap">${button("Aprobar", "approve", role !== "aprobador")}${button("Rechazar", "reject", role !== "aprobador")}</div>` : ""}`
          : "<p>La solicitud todavía no se ha ingresado.</p>");
      case 4:
        return section("Recepción manual", hasReceipt
          ? `<p>Recepción registrada el ${escape(new Date(review.received_at).toLocaleString("es-CL"))}.</p>${button("Descargar original custodiado", "download")}`
          : `<p>La recepción del documento de prueba requiere una aprobación registrada.</p>${button("Registrar recepción", "recepcion", approval?.status !== "approved" || role !== "gestor")}`);
      case 5:
        return section("Consultar evidencia con el agente", `
          <form id="evidence-form">
            <label class="field"><span>Pregunta sobre el expediente</span><input name="question" maxlength="256" required value="${escape(query)}" placeholder="certificado"></label>
            <button class="btn primary" ${busy ? "disabled" : ""}>Consultar evidencia</button>
          </form>
          ${evidence ? `<p><strong>${evidence.status === "abstained" ? "Abstención" : "Revisión humana requerida"}</strong> · ${escape(evidence.answer)}</p>
          <p>Recuperación extractiva · Corpus sintético</p>
          <ul>${evidence.citations.map(citation => `<li><q>${escape(citation.quote)}</q> · ${escape(citation.source)} · pág. ${escape(citation.page)} · <code>${escape(citation.version.slice(0, 12))}</code></li>`).join("")}</ul>` : ""}`);
      case 6:
        return section("Revisión profesional", review?.manifest_sha256
          ? `<p>${escape(review.observation)}</p><p>Huella del manifiesto <code>${escape(review.manifest_sha256)}</code></p>`
          : `<form id="review-form"><label class="field"><span>Hallazgo y revisión del antecedente sintético</span>
             <textarea name="observation" maxlength="240" required></textarea></label>
             <button class="btn primary" ${busy || !hasReceipt || role !== "profesional" ? "disabled" : ""}>Registrar revisión y manifiesto</button></form>`);
      case 7:
        return section("Evidencia en Avalanche Fuji", `<p>Compara la huella del manifiesto con el anclaje confirmado por el servidor.</p>
          <form id="verify-form"><label class="field"><span>SHA-256 a verificar</span>
            <input name="digest" pattern="[0-9a-f]{64}" required value="${escape(review?.manifest_sha256)}"></label>
            <button class="btn primary" ${busy || !review?.manifest_sha256 ? "disabled" : ""}>Verificar</button>
          </form>
          ${verification ? `<p><strong>${escape(outcomes[verification.status])}</strong></p>
            <p>${verification.txHash ? `Fuji · Transacción <code>${escape(verification.txHash)}</code>` : "Sin confirmación verificable del anclaje"}</p>` : ""}`);
      default:
        return "";
    }
  }

  function render() {
    app.innerHTML = `
      <header><div class="max pad rowflex between wrap gap" style="padding-block: .85rem">
        <div><h1>FojasIA</h1><div class="sub">Estudio preliminar de títulos · CN-00</div></div>
        ${dossier ? `<div class="rowflex gap"><span>${escape(roles[dossier.role])}</span>${button("Cambiar credencial", "logout")}</div>` : ""}
      </div>${dossier ? `<nav class="stepnav" aria-label="Etapas del expediente"><ol class="stepper">${steps.map((label, i) =>
        `<li><button type="button" data-step="${i}" class="${step === i ? "active" : ""}" aria-current="${step === i ? "step" : "false"}" ${busy ? "disabled" : ""}>${escape(label)}</button></li>`
      ).join("")}</ol></nav>` : ""}</header>
      <main>
        <div class="callout info"><div><strong>${escape(dossier?.reference || "Expediente FJ-0001")}</strong><p>${escape(serviceStatus)} · Datos sintéticos del piloto</p></div></div>
        ${message ? `<p class="callout warn" role="status">${escape(message)}</p>` : ""}
        ${busy ? '<p role="status">Esperando respuesta del servidor…</p>' : ""}
        ${dossier ? renderStage() : section("Acceso al expediente", `
          <form id="login-form">
            <label class="field"><span>Credencial de tu rol</span><input name="credential" type="password" autocomplete="off" required></label>
            <button class="btn primary" ${busy ? "disabled" : ""}>Abrir expediente</button>
          </form>`)}
      </main>`;
  }

  function explain(error) {
    if (error.status === 401) return "La credencial no es válida.";
    if ([403, 404].includes(error.status)) return "Tu rol no tiene acceso a esta operación.";
    if (error.status === 409) return "El estado del expediente cambió o falta completar el paso anterior.";
    if (error.status === 422) return "Revisa los datos ingresados.";
    return "El servicio no pudo completar la operación. Vuelve a intentarlo.";
  }

  async function perform(operation) {
    busy = true;
    message = "";
    render();
    try { await operation(); }
    catch (error) { message = explain(error); }
    finally {
      busy = false;
      render();
    }
  }

  app.addEventListener("click", event => {
    const target = event.target.closest("button");
    if (!target || busy) return;
    if (target.dataset.step !== undefined) {
      step = Number(target.dataset.step);
      render();
    }
    const action = target.dataset.action;
    if (!action) return;
    if (action === "logout") {
      credential = "";
      dossier = null;
      evidence = null;
      verification = null;
      proposalKey = null;
      query = "";
      message = "";
      render();
      return;
    }
    void perform(async () => {
      if (action === "download") {
        const doc = dossier.document;
        const result = await api(`/v1/expedientes/${dossier.id}/documents/${doc.document_id}/versions/${doc.version}/content`);
        const url = URL.createObjectURL(await result.blob());
        const link = Object.assign(document.createElement("a"), {href: url, download: "inscripcion-cn00.pdf"});
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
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
        step = 3;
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
    void perform(async () => {
      switch (form.id) {
        case "login-form":
          credential = String(fields.get("credential")).trim();
          try { await refresh(); } catch (error) { credential = ""; throw error; }
          break;
        case "evidence-form":
          query = String(fields.get("question")).trim();
          evidence = await (await api(`/v1/expedientes/${dossier.id}/evidence-query`, {method: "POST", body: {question: query}})).json();
          break;
        case "review-form":
          await api(route + "/revision", {method: "POST", body: {observation: String(fields.get("observation"))}});
          await refresh();
          break;
        case "verify-form":
          verification = await (await api(route + "/verify", {method: "POST", body: {sha256: String(fields.get("digest"))}})).json();
          break;
      }
    });
  });

  render();
  api(route + "/status")
    .then(() => { serviceStatus = "API y agente conectados"; })
    .catch(() => { serviceStatus = "Servicios temporalmente no disponibles"; })
    .finally(() => { if (!busy && !app.contains(document.activeElement)) render(); });
})();
