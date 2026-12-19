const caseScene = document.querySelector('#case-scene');
const propertiesScene = document.querySelector('#properties-scene');
const caseLink = document.querySelector('#case-link');
const propertiesLink = document.querySelector('#properties-link');
const properties = document.querySelector('#properties');
const status = document.querySelector('#properties-status');
const bearer = document.querySelector('meta[name="fojasia-demo-bearer"]').content;
const propertyTemplate = document.querySelector('#property-template');
const alertTemplate = document.querySelector('#alert-template');
const money = new Intl.NumberFormat('es-CL', {style: 'currency', currency: 'CLP'});
const month = new Intl.DateTimeFormat('es-CL', {month: 'long', year: 'numeric', timeZone: 'UTC'});
let loadController;

function period(value) {
  return month.format(new Date(`${value}T00:00:00Z`));
}

function text(root, selector, value) {
  root.querySelector(selector).textContent = value;
}

async function api(url, {body, signal} = {}) {
  const headers = {Authorization: `Bearer ${bearer}`};
  const options = {headers, signal, cache: 'no-store'};
  if (body) {
    headers['Content-Type'] = 'application/json';
    options.method = 'PUT';
    options.body = JSON.stringify(body);
  }
  const response = await fetch(url, options);
  if (!response.ok) throw new Error('property_request_failed');
  return response.json();
}

function renderAlert(notice) {
  const node = alertTemplate.content.cloneNode(true);
  text(node, '.previous', `${money.format(notice.previous.amount_clp)} CLP`);
  text(node, '.previous-period', period(notice.previous.period));
  text(node, '.current', `${money.format(notice.current.amount_clp)} CLP`);
  text(node, '.current-period', period(notice.current.period));
  text(node, '.source', `Origen · ${notice.current.source}`);
  text(node, '.next-step', `Próximo paso · ${notice.next_step}`);
  return node;
}

function renderProperty(property) {
  const node = propertyTemplate.content.cloneNode(true);
  text(node, 'h2', property.commune);
  text(node, '.role', `Rol ${property.block}-${property.lot} · Manzana ${property.block}, predio ${property.lot}`);
  text(node, '.tracking-state', property.active ? 'Seguimiento activo' : 'Seguimiento inactivo');
  node.querySelector('.tracking-state').classList.toggle('active', property.active);
  if (property.latest) {
    text(node, '.latest', `Último avalúo simulado · ${money.format(property.latest.amount_clp)} CLP · ${period(property.latest.period)}`);
  }
  if (property.last_review_status === 'failed') {
    text(node, '.review', 'La revisión de servidor se reintentará. Se conserva el último avalúo válido.');
  }
  node.querySelector('.empty-alerts').hidden = property.alerts.length > 0;
  const list = node.querySelector('.alert-list');
  for (const notice of property.alerts) list.append(renderAlert(notice));

  const button = node.querySelector('.activate');
  button.hidden = property.active;
  button.addEventListener('click', async () => {
    button.disabled = true;
    try {
      await api(`/v1/mis-propiedades/${encodeURIComponent(property.id)}/seguimiento`, {body: {active: true}});
      if (!propertiesScene.hidden) await loadProperties();
    } catch {
      status.textContent = 'No se pudo activar el seguimiento. Vuelve a intentarlo.';
      button.disabled = false;
    }
  });
  return node;
}

async function loadProperties() {
  loadController?.abort();
  const controller = new AbortController();
  loadController = controller;
  status.textContent = 'Cargando propiedades…';
  try {
    const data = await api('/v1/mis-propiedades', {signal: controller.signal});
    if (controller.signal.aborted) return;
    properties.replaceChildren(...data.properties.map(renderProperty));
    status.textContent = data.properties.length ? '' : 'No hay predios autorizados para esta cuenta.';
  } catch {
    if (!controller.signal.aborted) {
      properties.replaceChildren();
      status.textContent = 'No se pudieron cargar las propiedades. Vuelve a abrir esta sección.';
    }
  }
}

function renderScene() {
  const showProperties = location.pathname === '/mis-propiedades';
  caseScene.hidden = showProperties;
  propertiesScene.hidden = !showProperties;
  caseLink.removeAttribute('aria-current');
  propertiesLink.removeAttribute('aria-current');
  (showProperties ? propertiesLink : caseLink).setAttribute('aria-current', 'page');
  if (showProperties) loadProperties();
  else loadController?.abort();
}

for (const link of [caseLink, propertiesLink]) {
  link.addEventListener('click', event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (link.pathname !== location.pathname) history.pushState(null, '', link.pathname);
    renderScene();
  });
}
window.addEventListener('popstate', renderScene);
window.addEventListener('pageshow', event => {
  if (event.persisted) renderScene();
});
renderScene();
