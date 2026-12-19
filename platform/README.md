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

El selector de escenarios y las ocho etapas son visibles desde el acceso.
CN-00 y CN-01 comparten FJ-0001, también al cambiar de escenario tras entrar.
CN-02, CN-03 y CN-04 abren su hoja de ruta. Cada etapa admite un enlace directo
y solicita la credencial antes de mostrar el detalle del expediente.
En Fuentes y solicitud figuran las observaciones asistidas de FIA-054 para
SII, CBR de Buin y TGR. La solicitud de CN-00 sigue el canal simulado y su
aprobación por rol.

La bandeja muestra el alcance de aprobación y el historial del expediente.
La verificación consulta Fuji cuando existe un recibo para el manifiesto
original. Puedes descargar ese manifiesto y comparar una copia por archivo o
huella. La respuesta muestra el estado, la red, el contrato y la transacción.
El firmante opera desde su equipo de custodia.
Los datos, las solicitudes y la fuente documental corresponden al caso de prueba.

## FIA-039 · Aceptación del frontend base

El 19/12/2026 Alejandro confirmó la revisión y aceptó para FIA-039 el frontend
publicado en HTML y JavaScript con su selector de escenarios accesible. El
[PR #49] entregó el recorrido autónomo con datos ficticios. El [PR #60] validó la
navegación pública y la continuidad de FJ-0001 en la aplicación integrada.

Las pruebas de Chromium verifican que CN-00 y CN-01 conservan FJ-0001 y su
versión documental, que CN-02 a CN-04 ofrecen retorno a CN-00 sin llamadas a la
API del expediente, y que el checklist muestra el folio SERVIU faltante y la
entrega pendiente. También cubren la carga, el error recuperable, el expediente
sin inscripción y la navegación por teclado a 320 px.

```sh
node --test platform/tests/delivery.test.cjs
python3 -B platform/tests/browser_navigation.py -v
```

El 19/12, HTTPS en [Hetzner] sirvió `app.js`, `delivery.js` y `styles.css` con
los mismos bytes que la revisión probada. El pie de la página identificaba el
frontend `5de45e7be59b02c7a6fa79364c3086ae2fe34e7f`, y el estado de la API y el
agente confirmó `cf4395cf3044021702f36c6c2214410405a730ab`.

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

## Agente CN-00 con LangGraph y Playwright

LangGraph conduce la propuesta de CN-00. Si la inscripción está disponible,
recupera una cita mediante el RAG del mismo expediente y aplica la política
de propuesta. La API conserva en PostgreSQL la aprobación o rechazo por rol
y la vincula a la versión documental. `/v1/cn-00/status` identifica el motor
de orquestación en el campo `orchestration`.

La acción **Consultar fuente de prueba con el agente** está disponible con
`platform/runtime/compose.browser.yml`. Usa el servicio Playwright de
FIA-054 en modo fixture, en una instancia con token y red propios. El agente
consulta el portal ficticio del SII con parámetros fijados en el servidor.
La interfaz rotula el resultado como **Simulación** y muestra su procedencia,
fecha y avalúo de prueba. Si el servicio falla, muestra el próximo paso.

Para ensayar la acción, inicia `institutional_lookup/compose.fixture.yml`
con el proyecto `fojasia-agent-browser`, según la
[guía del servicio Playwright](../institutional_lookup/README.md).
Usa un directorio de estado exclusivo para esta instancia y asígnalo a
`FOJASIA_BROWSER_STATE` al arrancar CN-00. Añade
`-f platform/runtime/compose.browser.yml` al comando de Compose de CN-00.
La red se crea con el perfil fixture y la conexión permanece en esa red
interna. El servicio privado de lecturas oficiales conserva su proyecto
y credenciales propios.

La suite `runtime.test_case_agent` ejecuta el grafo y el servicio Playwright
por HTTP en loopback. [Issue de integración](https://github.com/hack-cchc-2026/fojasia/issues/127).

### Evidencia oficial de TGR para el RAG

El operador vincula al expediente autorizado el recibo sanitizado que entrega
FIA-054. El registro guarda hora, versión del flujo y estado. Una respuesta
confirmada permite citar la disponibilidad del certificado. El PDF, los datos
del predio y la información de deuda quedan en el canal privado del operador.

En la VM, después de instalar la revisión de CN-00 con el bootstrap habitual,
usar las rutas y el entorno de los dos proyectos privados ya instalados.
`TGR_PILOT_INPUT` es el archivo privado autorizado para el expediente identificado
por `CN00_ORGANIZATION_ID` y `CN00_CASE_ID`. El operador comprueba esa relación
antes de la consulta. `LOOKUP_COMPOSE_DIR` y `CN00_COMPOSE_FILE` identifican
los archivos Compose de sus respectivos proyectos.

```bash
set -o pipefail
docker compose -p fojasia-institutional \
  -f "$LOOKUP_COMPOSE_DIR/compose.fixture.yml" -f "$LOOKUP_COMPOSE_DIR/compose.live.yml" \
  exec -T lookup python -m institutional_lookup.read tgr/contribution-debt < "$TGR_PILOT_INPUT" |
docker compose -p fojasia-cn00 -f "$CN00_COMPOSE_FILE" run --rm -T --no-deps \
  -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" \
  api python -m runtime.tgr_evidence "$CN00_ORGANIZATION_ID" "$CN00_CASE_ID"
```

En **CN-00 → Evidencia**, preguntar «¿Está disponible el certificado de
contribuciones de TGR?». Si la respuesta oficial confirmó la disponibilidad,
el agente cita a TGR con fecha de consulta y versión. Si la última lectura
queda sin confirmar, se abstiene. Reimportar el mismo recibo conserva una
sola observación. [Validación real de FIA-054](https://github.com/hack-cchc-2026/fojasia/issues/93).

## Publicar en la VM existente

Cada push a `main` ejecuta [FojasIA CI]. Tras validar el commit, el temporizador
de Hetzner recoge sus archivos. Los cambios a la API, al agente o al gateway
reconstruyen la imagen compartida de CN-00 y ejecutan un smoke con PostgreSQL
efímero. Los cambios exclusivos de frontend actualizan el sitio sin reiniciar
la API. Antes de instalar se comprueba que la revisión siga en la punta de
`main`. [FojasIA CD] espera a que HTTPS confirme la revisión del frontend y la
de la API y el agente. El pie enlaza ambas revisiones y el PR asociado a la
publicación del frontend.

Si falla la promoción, el temporizador restaura la imagen y el frontend
anteriores. Para volver a probar un intento fallido, relanzar el CI del commit
en GitHub. El temporizador consulta GitHub cada dos minutos cuando está libre.

Para activar o actualizar el temporizador con autorización, ejecutar en
`fojasia-mvp-app-01`, como administrador, desde el árbol del commit integrado.

```sh
bash platform/deploy/install-auto-publish.sh
systemctl list-timers fojasia-frontend-deploy.timer
journalctl -u fojasia-frontend-deploy.service -n 30 --no-pager
readlink /var/lib/fojasia/frontend/current
```

El CD reutiliza las dependencias privadas fijadas que ya se encuentran en la VM.
Los cambios a Caddy, Compose, Dockerfile, aprovisionamiento y esquema requieren
instalación administrativa. Después de instalarlos, volver a ejecutar
`install-auto-publish.sh` para actualizar la base privada del CD. El despliegue
automático usa la base persistente y los anclajes existentes. El entorno de
prueba tiene sus propias credenciales y su propio volumen, que se elimina al
terminar. Para pausar nuevos despliegues, usar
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
activar la publicación automática de CN-00.

En Hetzner, extraer el paquete privado en
`/opt/fojasia/cn00/releases/<commit>` como administrador. Ejecutar
`bash platform/deploy/install-cn00.sh <commit>` y validar el API antes de
ejecutar `bash platform/deploy/activate-cn00-edge.sh`. Tras verificar la API por
HTTPS, instalar el publicador automático con `install-auto-publish.sh`. La base
se conserva en el volumen de Compose y los originales en el estado privado de
la VM. El publicador actualiza la interfaz y la imagen de aplicación usando
el mismo volumen persistente.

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
[PR #49]: https://github.com/hack-cchc-2026/fojasia/pull/49
[PR #60]: https://github.com/hack-cchc-2026/fojasia/pull/60
[Hetzner]: https://fojasia.layontronic.com/
[FojasIA CI]: https://github.com/hack-cchc-2026/fojasia/actions/workflows/frontend-ci.yml
[FojasIA CD]: https://github.com/hack-cchc-2026/fojasia/actions/workflows/deploy-hetzner.yml
[launcher de la demo]: ../web/property-demo/README.md
