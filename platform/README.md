# Plataforma web FojasIA

`public/` es la adaptación de `FojasIA-Frontend-Standalone.html` para servir
el recorrido CN-00 por HTTPS. La interfaz usa datos ficticios y guarda el
progreso en la pestaña. Cubre inscripción, checklist, solicitud, aprobación,
recepción, observación, revisión profesional y verificación local. La recepción
descarga un PDF sintético reutilizado de `cchdc-platform` en la revisión
`ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f`. [HTML de origen] · [Issue FIA-039].

El checklist de CN-00 muestra el formulario SERVIU simulado, sus datos
faltantes y el rol responsable. La elegibilidad permanece en **Entrega
pendiente** mientras ese antecedente u otro requisito siga bloqueado. La huella
del manifiesto se verifica por separado. [FIA-055] · [FIA-056].

La comparación del manifiesto usa SHA-256 del navegador. La demo distingue
coincidencia, alteración y ausencia de evidencia. El selector de roles es
parte de la simulación. El frontend aún no está conectado a la API, al agente
ni a la cadena y no solicita claves o documentos reales. [Integración FIA-040].

## Probar el frontend

```sh
python3.12 -m http.server 18084 --bind 127.0.0.1 --directory platform/public
```

Abre [127.0.0.1:18084](http://127.0.0.1:18084/). Completa la inscripción con
datos de ejemplo, confirma el checklist y prepara la solicitud. Cambia al rol
simulado de aprobador y autoriza la recepción. Registra el hallazgo, cambia a
profesional revisor y fija el manifiesto. En verificación, prueba original,
alterado y sin evidencia.

## Publicar en la VM existente

Cada push a `main` ejecuta [Frontend CI]. Después de pasar las pruebas, la VM
recoge los archivos de `platform/public/` desde el commit validado. El temporizador
consulta GitHub aproximadamente cada dos minutos. Si `main` avanzó mientras se
validaba una revisión, espera la de la nueva punta. La VM verifica por HTTPS que
Caddy sirva la versión candidata y vuelve a la anterior si falla la comprobación.
El pie de la página enlaza el commit publicado y su PR de merge cuando GitHub
lo asocia con ese commit. Un push directo se identifica por su commit.

Para activar o actualizar el temporizador con autorización, ejecutar en
`fojasia-mvp-app-01`, como administrador, desde el árbol del commit integrado.

```sh
bash platform/deploy/install-auto-publish.sh
systemctl list-timers fojasia-frontend-deploy.timer
journalctl -u fojasia-frontend-deploy.service -n 30 --no-pager
readlink /var/lib/fojasia/frontend/current
```

El publicador descarga únicamente los cinco activos que sirve Caddy. El
publicador, sus unidades systemd y la configuración de Caddy requieren revisión
e instalación administrativa. La VM usa la API pública de GitHub y no necesita
una clave de despliegue en Actions. Para pausar nuevos despliegues, usar
`systemctl disable --now fojasia-frontend-deploy.timer`. Comprobar con
`systemctl status fojasia-frontend-deploy.service` si hay una ejecución en curso.

Para mantenimiento manual de la configuración de Caddy, con el temporizador
pausado, usar `bash platform/deploy/publish.sh <commit-de-main>` desde un archivo
extraído del commit integrado. El comando valida la candidata, reconcilia `edge`
y restaura la publicación anterior si falla la comprobación. El publicador
automático y el manual comparten bloqueo. Al reactivar el temporizador, la
publicación validada vuelve a incluir el pie con el PR y el commit.

`/` y los activos de la demo se sirven desde el release versionado.
`/infra-healthz` conserva su comprobación y `/v1/*` conserva el 503 hasta que
exista un backend integrado y autorizado para el sitio.

El [launcher de la demo] abre esta misma interfaz en Lima y permite pasar a
Mis propiedades con el seguimiento programado de FIA-052.

[HTML de origen]: https://drive.google.com/file/d/1jgOqeUHaYyV6RA9blrXtcFxqViJTFOBc/view
[Issue FIA-039]: https://github.com/hack-cchc-2026/fojasia/issues/13
[Integración FIA-040]: https://github.com/hack-cchc-2026/fojasia/issues/18
[Frontend CI]: https://github.com/hack-cchc-2026/fojasia/actions/workflows/frontend-ci.yml
[FIA-055]: https://github.com/hack-cchc-2026/fojasia/issues/47
[FIA-056]: https://github.com/hack-cchc-2026/fojasia/issues/48
[launcher de la demo]: ../web/property-demo/README.md
