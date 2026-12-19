# FIA-014 · Evidencia del despliegue automático en Hetzner

El 19/12/2026 a las 02:03:58 de Chile, el temporizador de
`fojasia-mvp-app-01` publicó frontend, API y agente en la revisión
`5e149800b2a6fd960c7450544a9563aca24a54b8` tras completar el [CI de main].
La [verificación de CD] confirmó el pie de página público con el PR #67 y
la misma revisión en `/v1/cn-00/status`. El contenedor activo era
`fojasia-cn00:5e149800b2a6fd960c7450544a9563aca24a54b8`.

El ensayo previo a la promoción arrancó PostgreSQL en un volumen temporal.
Verificó autenticación por rol, persistencia, pausa, rechazo sin efecto,
aprobación, inscripciones, custodia del original, citas, abstención, revisión
y manifiesto. En producción, Chromium mostró la cita de `certificado` en
376 ms y la abstención de `astronomía` en 351 ms, medidos desde el clic hasta
el resultado visible. Son dos observaciones por HTTPS desde un solo cliente.
Una muestra del host registró 66,05 MiB de memoria en API/agente y 35,05 MiB
en PostgreSQL, frente al límite de 640 MiB por contenedor. La fuente predial
del piloto es sintética y los recibos existentes se verifican en Fuji.

El [PR #58] integró el flujo y el [PR #59] corrigió el directorio de
configuración de Docker del publicador. El instalador administrativo del
seguimiento requirió ajustar los permisos del archivo de versión, corregidos
en el [PR #65]. El despliegue automático de esta revisión terminó sin
intervención en el host. Si llega otra revisión compatible a `main` mientras
se prueba una candidata, el publicador vuelve a comprobar la punta de la
rama y toma la revisión vigente con CI aprobado en el siguiente ciclo.
Cuando el backend y el agente coinciden con la imagen activa, se conserva
esa imagen y se publica la revisión de frontend por separado.

Para repetir la comprobación, comparar el PR y los dos commits en el
[sitio público] con la revisión de la [API] y la ejecución de Actions.
En el host, `systemctl is-enabled fojasia-frontend-deploy.timer` y
`systemctl is-active fojasia-frontend-deploy.timer` deben devolver
`enabled` y `active`. La unidad `fojasia-frontend-deploy.service` registra
los commits de frontend y API/agente y la ejecución de CI empleada.

[Issue FIA-014]: https://github.com/hack-cchc-2026/fojasia/issues/24
[CI de main]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50446274639
[verificación de CD]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50446343143
[PR #58]: https://github.com/hack-cchc-2026/fojasia/pull/58
[PR #59]: https://github.com/hack-cchc-2026/fojasia/pull/59
[PR #65]: https://github.com/hack-cchc-2026/fojasia/pull/65
[sitio público]: https://fojasia.layontronic.com/
[API]: https://fojasia.layontronic.com/v1/cn-00/status
