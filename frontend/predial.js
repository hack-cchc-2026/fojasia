"use strict";

const endpoint = "/v1/property-follow-ups";
const $ = (id) => document.getElementById(id);
const pesos = new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP" });
const fecha = new Intl.DateTimeFormat("es-CL", {
  dateStyle: "short", timeStyle: "short", timeZone: "America/Santiago",
});

const fromLink = new URLSearchParams(location.hash.slice(1)).get("demo_token");
if (fromLink) {
  sessionStorage.setItem("fojasia-demo-token", fromLink);
  history.replaceState(null, "", location.pathname);
}
const token = sessionStorage.getItem("fojasia-demo-token");
let property = null;
let displayedAlerts = "";
let saving = false;

async function request(path, options = {}) {
  const headers = new Headers(options.headers);
  headers.set("Authorization", "Bearer " + token);
  const response = await fetch(path, { ...options, headers, cache: "no-store" });
  if (!response.ok) {
    throw new Error(response.status === 401 ? "Abre el enlace de demo que imprimió el servidor." :
      "No se pudo conectar con el servicio de seguimiento.");
  }
  return response.status === 204 ? null : response.json();
}

function render(data) {
  [property] = data.properties;
  $("inbox").hidden = false;
  $("property").hidden = !property;
  if (property) {
    $("property-name").textContent = property.commune_name;
    $("property-role").textContent = "Rol " + property.block + "-" + property.parcel;
    $("tracking").textContent = property.active ? "Activo" : "Pausado";
    $("toggle").textContent = property.active ? "Pausar seguimiento" : "Activar seguimiento";
    $("assessment").textContent = property.last_observation ?
      pesos.format(property.last_observation.assessment_clp) : "Pendiente de primera lectura";
    $("review-note").textContent = property.last_error
      ? "La última revisión falló. El servidor volverá a intentarlo."
      : (property.last_observation ? "Última revisión: " +
        fecha.format(new Date(property.last_observation.consulted_at)) : "");
  }
  const ids = data.alerts.map((alert) => alert.id).join(",");
  if (ids === displayedAlerts) return;
  displayedAlerts = ids;
  $("empty").hidden = data.alerts.length > 0;
  const items = data.alerts.map((alert) => {
    const item = $("alert-template").content.cloneNode(true);
    const fields = {
      property: alert.commune_name + " · Rol " + alert.block + "-" + alert.parcel,
      before: pesos.format(alert.previous_clp),
      "before-period": alert.previous_period,
      after: pesos.format(alert.current_clp),
      "after-period": alert.current_period,
      next: alert.next_step,
      source: "Fuente simulada · " + fecha.format(new Date(alert.consulted_at)),
    };
    for (const [field, value] of Object.entries(fields)) {
      item.querySelector('[data-field="' + field + '"]').textContent = value;
    }
    return item;
  });
  $("alerts").replaceChildren(...items);
}

async function refresh() {
  if (!saving) {
    try {
      const data = await request(endpoint);
      if (!saving) {
        render(data);
        $("connection").textContent = "";
      }
    } catch (error) {
      $("connection").textContent = error.message;
    }
  }
  setTimeout(refresh, 1000);
}

$("toggle").addEventListener("click", async () => {
  saving = true;
  $("toggle").disabled = true;
  try {
    const key = [property.commune, property.block, property.parcel].map(encodeURIComponent).join("/");
    await request(endpoint + "/" + key, {
      method: "PUT", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ active: !property.active }),
    });
    render(await request(endpoint));
    $("connection").textContent = "";
  } catch (error) {
    $("connection").textContent = error.message;
  } finally {
    saving = false;
    $("toggle").disabled = false;
  }
});

if (token) {
  refresh();
} else {
  $("connection").textContent = "Abre el enlace de demo que imprimió el servidor.";
}
