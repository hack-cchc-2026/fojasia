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

En la VM Linux, desde un archivo extraído del commit integrado, ejecutar como
administrador `bash platform/deploy/publish.sh <commit-de-main>`. El comando
comprueba la configuración vigente de Caddy, valida la candidata con la misma
imagen fijada, instala los archivos estáticos y reconcilia el servicio
`edge` existente. Verifica los archivos por HTTPS y restaura la publicación
previa si falla la comprobación. Requiere autorización de publicación y SSH
administrativo. El proyecto, el puerto HTTPS y los volúmenes de TLS se reutilizan.

`/` y los activos de la demo se sirven desde el release versionado.
`/infra-healthz` conserva su comprobación y `/v1/*` conserva el 503 hasta que
exista un backend integrado y autorizado para el sitio.

El [launcher de la demo] abre esta misma interfaz en Lima y permite pasar a
Mis propiedades con el seguimiento programado de FIA-052.

[HTML de origen]: https://drive.google.com/file/d/1jgOqeUHaYyV6RA9blrXtcFxqViJTFOBc/view
[Issue FIA-039]: https://github.com/hack-cchc-2026/fojasia/issues/13
[Integración FIA-040]: https://github.com/hack-cchc-2026/fojasia/issues/18
[FIA-055]: https://github.com/hack-cchc-2026/fojasia/issues/47
[FIA-056]: https://github.com/hack-cchc-2026/fojasia/issues/48
[launcher de la demo]: ../web/property-demo/README.md
