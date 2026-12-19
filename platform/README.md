# Plataforma web FojasIA

`public/` es la adaptación de `FojasIA-Frontend-Standalone.html` para servir
el recorrido CN-00 por HTTPS. La API registra inscripción, solicitud, aprobación,
recepción y revisión profesional en PostgreSQL. El agente consulta evidencia
sintética con citas y abstención mediante LangChain y pgvector. La recepción
permite descargar el original protegido, un PDF reutilizado de `cchdc-platform` en
`ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f`. [HTML de origen] · [Issue FIA-039].

El piloto opera el expediente sintético FJ-0001 con credenciales independientes
de gestor, aprobador y profesional. La plataforma autentica, valida permisos y
registra cada decisión. La autorización solo permite avanzar la recepción de la
evidencia sintética. El formulario SERVIU aparece pendiente en el checklist.
[Integración FIA-040].

La verificación del manifiesto consulta la red de pruebas Fuji cuando existe un
recibo confirmado para su huella. El firmante opera desde su equipo de custodia.
Los datos, las solicitudes y la fuente documental corresponden al caso de prueba.

## Ensayar el servicio integrado

```sh
bundle=$(mktemp -d)
bash platform/runtime/package.sh "$(git rev-parse HEAD)" "$bundle"
```

`package.sh` incluye dos revisiones exactas de los repositorios privados
`cchdc-platform` y `cchdc-agent`, usando sus checkouts autorizados. El directorio
empaquetado es privado. Desde ese directorio en Linux, el operador configura
`FOJASIA_STATE` con una ruta persistente, `FOJASIA_REVISION` con el commit
empaquetado y `FOJASIA_EDGE_NETWORK` con la red Docker existente que usará la API.

```sh
bash platform/runtime/provision.sh "$FOJASIA_STATE"
docker compose -f platform/runtime/compose.yml build api
docker compose -f platform/runtime/compose.yml up -d --wait db
docker compose -f platform/runtime/compose.yml run --rm -T --no-deps \
  -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" api python -m runtime.bootstrap
docker compose -f platform/runtime/compose.yml up -d api
docker compose -f platform/runtime/compose.yml exec -T api python -m runtime.smoke
```

Ejecuta el smoke en un entorno de ensayo para probar rechazo y luego aprobación
desde un expediente limpio. El resultado incluye el original protegido, una
cita, una abstención y una revisión profesional. Para una instalación con
recibos de Fuji ya confirmados, añade `--fuji` para probar coincidencia y copia
alterada. Las credenciales por rol se generan localmente y se entregan por el
canal privado autorizado.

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

`/` y los activos se sirven desde el release versionado. La puesta en servicio
de la API incluye validar PostgreSQL, RAG y la configuración de Caddy antes de
activar la publicación automática del frontend integrado.

En Hetzner, extraer el paquete privado en
`/opt/fojasia/cn00/releases/<commit>` como administrador. Ejecutar
`bash platform/deploy/install-cn00.sh <commit>` y validar el API antes de
ejecutar `bash platform/deploy/activate-cn00-edge.sh`. Tras verificar la API por
HTTPS, instalar el publicador automático con `install-auto-publish.sh`. La base
se conserva en el volumen de Compose y los originales en el estado privado de
la VM. El publicador automático solo modifica los archivos de la interfaz.

Para un anclaje autorizado, `python -m runtime.anchors` dentro del contenedor
API exporta las dos solicitudes sintéticas asociadas al expediente revisado.
El custodio ejecuta `node src/cli.mjs register` con el DocumentRegistry y la
outbox local existentes. Conserva los recibos confirmados como
`<reference>.json` en el directorio privado `proofs` de la VM, legibles por el
grupo del servicio. El gateway contrasta recibo, evento y huella con Fuji en
cada verificación. El material privado de firma permanece en su equipo de
custodia.

El [launcher de la demo] conserva el guion autónomo en Lima y permite pasar a
Mis propiedades con el seguimiento programado de FIA-052.

[HTML de origen]: https://drive.google.com/file/d/1jgOqeUHaYyV6RA9blrXtcFxqViJTFOBc/view
[Issue FIA-039]: https://github.com/hack-cchc-2026/fojasia/issues/13
[Integración FIA-040]: https://github.com/hack-cchc-2026/fojasia/issues/18
[Frontend CI]: https://github.com/hack-cchc-2026/fojasia/actions/workflows/frontend-ci.yml
[launcher de la demo]: ../web/property-demo/README.md
