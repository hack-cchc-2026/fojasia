# Plataforma web FojasIA

## Baseline demo y freeze (FIA-046)

- **Commit aceptado:** `7df03ebf789ad3de9056e779e637bf1d5326ba2e` (PR #159 / R4.3.1).
- **Producción:** [fojasia.layontronic.com](https://fojasia.layontronic.com/) — mismo SHA en frontend, API y agente.
- **participantOps:** desactivado en producción; **escrituras Fuji:** bloqueadas.
- **Evidencia:** [Matriz freeze](../blockchain/docs/fia-034-freeze-candidate.md) · [Guion 5 min](../governance/fia-046-demo-script-5min.md) · [Contingencia](../governance/fia-046-recovery-plan.md) · [Aceptación por issue](../governance/fia-046-acceptance-matrix.md).
- La verificación on-chain mostrada en demo **no sustituye** revisión jurídica del corpus.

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

La navegación pública sigue las referencias de `Data Bien Raiz - disenos`, en
`02-diseno-de-producto/vistas`. **Agente** consulta el avalúo fiscal por rol
predial (manzana y predio separados por un guion) y comuna.
La portada reproduce automáticamente y en bucle el video de `03-landing-hero`.
El video arranca sin sonido y conserva los controles de reproducción.
**Propiedades** muestra el predio de ejemplo. **Cero Reparo** presenta sus
documentos y **Llaves** enlaza la vista móvil de solo consulta. Estas vistas
pueden recorrerse sin iniciar sesión. La ficha pública usa el ejemplo de Buin,
rol `123-45`. La emisión de llaves privadas está pendiente.

El [PR #233](https://github.com/hack-cchc-2026/fojasia/pull/233) incorporó el
bucle de la portada en `1b4dc248558f01e599319677a55c12845e9c0354`.
[Chromium](https://github.com/hack-cchc-2026/fojasia/actions/runs/50553704632)
comprobó el arranque automático y el reinicio al final del video. La validación
por HTTPS se registra en [#81](https://github.com/hack-cchc-2026/fojasia/issues/81).

El [QR de la demo](https://github.com/hack-cchc-2026/fojasia/issues/176) está
arriba a la derecha en el encabezado común, junto al acceso al área de
trabajo. El ícono de **WhatsApp** junto al QR abre el chat del contacto público.
El patrón estático generado con Core Image codifica
`https://fojasia.layontronic.com/` y lleva un margen blanco de cuatro módulos.
El QR enlaza al mismo destino y tiene un nombre accesible para lectores de pantalla.
Para comprobar una captura de
escritorio o móvil con el lector de macOS, ejecutar
`swift platform/tests/decode_public_qr.swift captura.png`.

El 19/12/2026, el [PR #204](https://github.com/hack-cchc-2026/fojasia/pull/204)
se fusionó y el [CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50538267026)
publicó el frontend `0b3e5f819d0d270a7d5cdb229d18440fac50c830`. Chromium
comprobó el QR en las vistas públicas, su permanencia al desplazar la portada
en escritorio y el encabezado a 390 px. Apple Vision decodificó al destino
exacto las capturas de escritorio y móvil obtenidas por HTTPS. El enlace
abrió la portada con HTTP 200 y el expediente sin sesión devolvió HTTP 401.

El [PR #236](https://github.com/hack-cchc-2026/fojasia/pull/236) incorporó
el contacto público de WhatsApp a la derecha del encabezado en
`914ae737e67b8d70696309ed3f1a84ffc33dd7ec`.
[Chromium](https://github.com/hack-cchc-2026/fojasia/actions/runs/50554612435)
comprobó el destino, la posición junto al QR y el foco por teclado. La evidencia
de publicación por HTTPS se registra en [#176](https://github.com/hack-cchc-2026/fojasia/issues/176).

El [PR #238](https://github.com/hack-cchc-2026/fojasia/pull/238) retiró la leyenda
visible bajo el QR en `4d42f8b21694893abd68ae47ecde2299d81c1fe0`.
[Chromium](https://github.com/hack-cchc-2026/fojasia/actions/runs/50555295986)
verificó el encabezado, el destino del QR y el nombre accesible. La comprobación
de Hetzner se registra en [#176](https://github.com/hack-cchc-2026/fojasia/issues/176).
La API respondió en `0b9fa4af45b636b6628b40125b08aa3e498c62f3`.
Pasaron 34 pruebas de navegación, incluida la activación del enlace por
teclado en el [CI del PR](https://github.com/hack-cchc-2026/fojasia/actions/runs/50537970408).

El [PR #240](https://github.com/hack-cchc-2026/fojasia/pull/240) actualizó el
contacto de WhatsApp en `477f65ae875608999f9aa74cd59834f8c510c05b`.
La verificación del enlace publicado se registra en [#176](https://github.com/hack-cchc-2026/fojasia/issues/176).

El [PR #242](https://github.com/hack-cchc-2026/fojasia/pull/242) publicó el
logo oficial de Data Bien Raíz Chile en el encabezado común. Hetzner sirve
`logo.webp` como `image/webp` en la [revisión `4e8bf4beb43b353b0f3d490d93d4bb83d55ab34d`](https://github.com/hack-cchc-2026/fojasia/commit/4e8bf4beb43b353b0f3d490d93d4bb83d55ab34d).
Caddy pasó la validación en Lima y el host. Chromium verificó el archivo
original y su disposición junto a WhatsApp y el QR a 320, 390 y 1440 px.
La API conservó su contenedor durante la actualización.
[Validación en #81](https://github.com/hack-cchc-2026/fojasia/issues/81#issuecomment-7877181834) ·
[CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50557324235).

El [PR #244](https://github.com/hack-cchc-2026/fojasia/pull/244) publicó el
favicon de techo azul y rojo en la revisión `f5aae94fe80d33d57139fd394f1142dfc92f77fa`.
La portada declara el PNG de 64 × 64 px y Hetzner sirve los bytes originales
con el tipo `image/png`. [Validación en #81](https://github.com/hack-cchc-2026/fojasia/issues/81#issuecomment-7877337882) ·
[CD](https://github.com/hack-cchc-2026/fojasia/actions/runs/50558362592).

**Área de trabajo** se abre con un enlace personal de un solo uso. Allí se puede operar FJ-0001,
consultar los avisos de los predios autorizados y abrir el detalle de las ocho
etapas mediante enlaces directos. CN-00 y CN-01 comparten FJ-0001 al cambiar de
escenario. CN-02, CN-03 y CN-04 abren su hoja de ruta.

El operador emite un enlace en la consola privada de la VM con
`sudo docker exec fojasia-cn00-api-1 python -m runtime.workspace_access gestor`.
También puede emitirlo para `aprobador` o `profesional`. El enlace vence a los
15 minutos y se comparte por el canal privado del equipo. Al abrirlo se consume
una sola vez y se inicia una sesión de hasta ocho horas en esa pestaña. Un
reinicio de la API invalida los enlaces y sesiones vigentes.

### Consultar el avalúo en el SII

Desde **Agente**, ingresa el rol y la comuna y pulsa **Consultar con el agente**.
La consulta pública se ejecuta directamente, sin iniciar sesión.
LangGraph envía la lectura de avalúo al navegador privado de FIA-054 en Hetzner.
El resultado señala la fuente y distingue un avalúo confirmado, ausencia y
una fuente que requiere revisión. La consulta no registra un expediente nuevo.

La consulta pública acepta la comuna y un rol con manzana y predio separados
por guion. Se consulta el avalúo fiscal simple en el SII y se muestra su monto,
fuente y fecha de observación cuando la fuente confirma el resultado. La API
conserva el resultado oficial por dos minutos para evitar consultas repetidas.
La autorización de la consulta privada se administra en el directorio `config` de CN-00.
`sii-assessment-access.json` contiene una lista de entradas con `actor_id`,
`commune`, `block` y `lot`. El API exige acceso a FJ-0001 y una coincidencia
única del actor con el rol y comuna. `sii-assessment-token` contiene el token
del servicio FIA-054, legible solo por el usuario del contenedor. Al instalar
un runtime con la configuración presente, Compose conecta la API a la red
interna del lector con `compose.lookup.yml`. El lector conserva sus puertos
sin publicación. Los datos autorizados y el token se preparan en la VM.
En Fuentes y solicitud figuran las observaciones asistidas de FIA-054 para
SII, CBR de Buin y TGR. La solicitud de CN-00 sigue el canal simulado y su
aprobación por rol.

La bandeja muestra el alcance de aprobación y el historial del expediente.
La verificación consulta Fuji cuando existe un recibo para el manifiesto
original. Puedes descargar ese manifiesto y comparar una copia por archivo o
huella. La respuesta muestra el estado, la red, el contrato y la transacción.
**Cero Reparo** consulta la prueba pública de infraestructura institucional en
Fuji, con el bloque observado, los contratos y el enlace al recibo verificado.
El avalúo público visto en **Agente** se puede llevar a esa vista con su origen.
Con el enlace personal se muestran por separado la trazabilidad y el manifiesto
del expediente. La pantalla de Agente usa la misma API de evidencia del expediente.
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

El [PR #211](https://github.com/hack-cchc-2026/fojasia/pull/211) quitó la
tarjeta «Propiedad de ejemplo» de Agente y conservó «Ver un gemelo digital».
La revisión `8a1a8f187bb6fbf09aba0c475d6acccfa418035e` pasó 35 pruebas de Chromium,
que incluyen la vista de Agente en escritorio y móvil.
[CI de main](https://github.com/hack-cchc-2026/fojasia/actions/runs/50541685021) ·
[Evidencia de publicación y prueba HTTPS](https://github.com/hack-cchc-2026/fojasia/issues/210).

El diagnóstico de Agente deriva al índice del [CBR de Santiago] para las
comunas de su jurisdicción. En La Florida, ofrece primero el enlace de
[jurisdicción] para verificar el límite de Diego Portales. Buin y Paine
siguen con su conservador. En Santiago, la inscripción queda pendiente
de revisión en el portal oficial.

El [PR #246](https://github.com/hack-cchc-2026/fojasia/pull/246) quedó
publicado en Hetzner con frontend y API en `b81dee63e6b8df46011d37368529ee0d10c7d055`.
Chromium comprobó los enlaces para Providencia, Paine y La Florida con
respuestas ficticias. Lima verificó el diagnóstico autorizado y su paso
asistido. [Validación en #93](https://github.com/hack-cchc-2026/fojasia/issues/93#issuecomment-7877416818) ·
[CD](https://github.com/hack-cchc-2026/fojasia/actions/runs/50558910910).

[CBR de Santiago]: https://www.conservador.cl/consultas-en-linea/indices/indice-del-registro-de-propiedad
[jurisdicción]: https://www.conservador.cl/informacion/acerca/jurisdiccion

En **Consultar status**, el historial muestra el avalúo del SII y, cuando se
obtiene el PDF de un expediente autorizado, lo abre dentro de la misma tarjeta.
La tarjeta ofrece apertura en otra pestaña y descarga. Cinco segundos después
del resultado del SII, aparece TGR debajo y reutiliza los antecedentes para
preparar el formulario si el portal lo permite.

TGR queda en **Esperando que presiones Buscar**. Abre el enlace oficial en
otra pestaña, ingresa los antecedentes que aparecen en la tarjeta y pulsa
**Buscar** allí. Al volver a FojasIA, **Ya presioné Buscar** registra tu
confirmación y permite continuar con el CBR. El certificado de TGR y la
situación tributaria quedan por verificar hasta contar con evidencia oficial.

El [PR #248](https://github.com/hack-cchc-2026/fojasia/pull/248) quedó
publicado en Hetzner en `b09d0aa0d6deed8c900da0c6beed149bee77c9b4`.
Lima verificó el caso ficticio de certificado disponible con respuesta
pública limitada al estado. Chromium confirmó en producción que el
formulario reutiliza los tres campos y muestra «Revisión asistida» cuando
TGR pide una verificación interactiva.
[Validación en #93](https://github.com/hack-cchc-2026/fojasia/issues/93#issuecomment-7877572756) ·
[CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50559955260).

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

## FIA-080-R4 · Interfaz de firma

El módulo de operaciones institucionales permanece apagado salvo
`FOJASIA_PARTICIPANT_OPS=1`. El envío Fuji sigue bloqueado en el servidor.
La lectura institucional no autoriza ejecución. La wallet debe demostrar
control con un desafío firmado. La documentación de arquitectura,
operación y pruebas está en
[fia-080-r4-participant-signing.md](docs/fia-080-r4-participant-signing.md).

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

### Conversación y actividad del agente

Abre **Agente** para ver **Conversación**, **Interacción del agente** y
**Plan y actividad**. En escritorio, el navegador del agente ocupa la
columna más ancha. En móvil los paneles se apilan. En la conversación
pública puedes escribir «Consulta el avalúo del rol 123-45 en Buin» o usar
el formulario de rol y comuna. El campo de mensaje sigue disponible para
escribir durante la consulta y conserva el borrador al terminar. También
puedes preguntar por el resultado y su fuente.

Al preguntar «¿Puedo comprar esta propiedad?», la conversación usa el rol
y la comuna de la consulta pública de la pestaña. El endpoint
`POST /v1/cn-00/orientacion-publica` recupera guías del SII, el Conservador
y la TGR con pgvector y LangChain. La respuesta organiza los pasos de
revisión y enlaza cada fuente. El índice de guías públicas se carga con la
versión instalada y está separado del corpus del expediente y del banco
jurídico FIA-028. La aptitud de compra se evalúa a partir de los documentos
del inmueble en el estudio de títulos. Las consultas del expediente
requieren la sesión autorizada del área de trabajo.

El navegador central reproduce una señal de video durante la consulta,
con las vistas sanitizadas y estados que emite el lector Playwright.
El resultado y los enlaces oficiales quedan debajo. Una consulta en
caché muestra el resultado sin abrir una nueva navegación.

Tras una consulta nueva, **Reproducir recorrido** resume las etapas
observadas en el panel central. **Guardar video** exporta ese resumen desde
el navegador. Se incluyen las vistas reconstruidas, cuando existen, y
los estados de las demás etapas. Las vistas del lector tienen 920 × 444
píxeles. El video en vivo y el exportado tienen 640 × 340 píxeles. La
repetición muestra cada etapa durante 1,6 segundos. Los botones **Portal**
y **Formulario** permiten revisar las
vistas disponibles a tu ritmo. El video excluye los valores de los
formularios, el monto del avalúo y la conversación del expediente.

El **Navegador del agente** agrega cada fuente debajo de la anterior.
Cada entrada conserva sus pantallas, el resultado y el acceso al PDF
cuando el expediente dispone del documento. **Plan y actividad** permite
ir a la entrada de cada fuente. El agente deja cinco segundos entre las
consultas del expediente y conserva las pantallas de cada intento durante
cinco minutos. Si el portal pide revisión antes de mostrar una pantalla,
la reproducción muestra el estado de la consulta.

Para grabar un ensayo con datos sintéticos mediante Playwright y comparar la
captura nativa con el video descargado desde el panel, ejecuta desde la raíz
con Chromium y FFmpeg instalados por Playwright:

```bash
python -m playwright install chromium ffmpeg
FOJASIA_PLAYWRIGHT_VIDEO=/tmp/fojasia-recorrido.webm \
  python -B platform/tests/browser_navigation.py \
  NavigationTest.test_public_assessment_shows_each_screen_before_the_result
```

Playwright guarda `fojasia-recorrido.webm` al detener la grabación.
La descarga del panel queda en `fojasia-recorrido-descargado.webm`.

Con una sesión autorizada de CN-00, abre **Agente** para continuar el expediente.
Escribe «Consulta el certificado de TGR», «Consulta el índice de propiedad
del CBR de Buin» u «Obtén los tres trámites». Una solicitud de lectura inicia
los pasos en el orden del plan con los antecedentes autorizados del expediente.
La vista pública ejecuta el avalúo del SII y muestra el acceso al expediente
cuando el mensaje pide un certificado de TGR o el índice del CBR.
**Interacción del agente** muestra el portal, el formulario y la espera de
respuesta conforme el lector alcanza cada etapa. Al ejecutar «Consulta el
avalúo fiscal», el mismo panel pasa al portal del SII. El lado derecho conserva
el plan y el resultado de cada consulta. Las preguntas informativas
consultan la evidencia autorizada del expediente y dejan el plan tal como está.
Los enlaces directos al SII, TGR y CBR de Buin están en **Portales oficiales**,
debajo del avance en **Interacción del agente**. Se abren en otra pestaña.

En el diagnóstico asistido de un expediente con el predio autorizado para
TGR, descarga el certificado desde el portal oficial y usa **Adjuntar
certificado de TGR** en el paso debajo del SII. La API comprueba la comuna y
el rol en el PDF y muestra **Abrir PDF de TGR** y **Descargar certificado TGR**.
Se conserva una copia temporal de hasta 512 KiB durante cinco minutos, con
acceso limitado a esa cuenta y expediente. El historial registra que la
cuenta adjuntó el documento. Luego se inicia el paso del CBR si está
pendiente y se aplican sus propios permisos de consulta. **Ya presioné
Buscar** permite seguir cuando el portal no entrega el certificado.

La vista de Playwright reconstruye el encabezado o los controles permitidos
que se reconocen en cada página. Enmascara los campos antes de generar la
imagen en un contexto aislado. Usa **Portal** y **Formulario** para volver a
ver las pantallas recientes. Las imágenes del expediente son temporales y
su historial en PostgreSQL solo conserva los estados. Cuando cambia la
página, falta una región segura
o se requiere intervención, se muestra el paso en texto. La consulta real
requiere el vínculo de la fuente consultada configurado para el expediente y
la cuenta. El lector habilita la vista previa a través del catálogo de
operaciones y cada portal aporta sus regiones permitidas.

Para el ensayo aislado usa `platform/runtime/compose.browser.yml` y el
proyecto `institutional_lookup/compose.fixture.yml` descrito arriba. En ese
proyecto desechable, después del bootstrap, ejecutar:

```bash
docker compose -p "$TEST_PROJECT" -f "$TEST_COMPOSE_FILE" \
  -f platform/runtime/compose.browser.yml run --rm -T --no-deps \
  -e FOJASIA_AGENT_WORKSPACE_TEST=isolated api python -m unittest runtime.test_agent_workspace_postgres
```

El lector rotula los portales ficticios como simulación. La validación de la
secuencia oficial por portal se registra en [#157](https://github.com/hack-cchc-2026/fojasia/issues/157)
y requiere los permisos de [FIA-054 #93](https://github.com/hack-cchc-2026/fojasia/issues/93).

El 19/12/2026 se instaló la revisión `1e78cf18282111aaf89410cf257fd8ff57962e19`
en la API, el frontend y el lector privado de Hetzner. Chromium verificó en
HTTPS las tres columnas de una sesión autorizada. El lector emitió los pasos
del portal ficticio de TGR con dos vistas sanitizadas y el resultado simulado.
La prueba de un recorrido oficial requiere el vínculo pendiente de #178.
[Evidencia de la instalación](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7872028798).

La revisión `cb0170f6b58f3d24a4bfb948293dd9518ad39113` incorporó la vista del
SII a la misma columna. Las pruebas en Chromium y Lima comprobaron el cambio de
TGR a SII dentro de la conversación. En Hetzner, el lector verificó etapas,
vistas distintas y resultados simulados de ambas fuentes. [Validación del lector y de HTTPS](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7872376946).

El [PR #186](https://github.com/hack-cchc-2026/fojasia/pull/186) publicó las
tres columnas en la entrada pública **Agente** de Hetzner con la revisión
`a8b7dc90938ef05e2149ee26a2353dad7c96765c`. Chromium verificó por HTTPS el
orden en escritorio y móvil, los tres enlaces oficiales y la conversación
con sesión autorizada. La API y el agente respondieron en la revisión
`cb0170f6b58f3d24a4bfb948293dd9518ad39113`.
[Ensayo en Hetzner](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7872620170) ·
[Publicación automática](https://github.com/hack-cchc-2026/fojasia/actions/runs/50524606536).

El [PR #188](https://github.com/hack-cchc-2026/fojasia/pull/188) amplió el
navegador central y habilitó el progreso de la consulta pública al SII.
Hetzner publicó el frontend, la API y el agente en la revisión
`f36dcf1c5dcc7bdce3cc3eb4a5178eebbc0bc527`. Chromium verificó por HTTPS la
distribución en escritorio y móvil. El ensayo en Lima comprobó los pasos y
las vistas de SII y TGR con el lector de prueba y PostgreSQL.
[Evidencia de los recorridos](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7872859556) ·
[CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50525898462).

El [PR #190](https://github.com/hack-cchc-2026/fojasia/pull/190) publicó la
repetición y descarga del video en Hetzner con el frontend
`cf3517e8d5d6931a4ac5d9a24154a60e711ea65c`. Chromium verificó por HTTPS
una consulta oficial al SII, la repetición en el panel y la descarga WebM.
El ensayo sintético verificó la reproducción del video nativo de Playwright
y del archivo descargado.
[Evidencia de la prueba](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7873049167) ·
[CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50527624255).

El [PR #192](https://github.com/hack-cchc-2026/fojasia/pull/192) publicó
el video en directo y el cuadro de conversación pública en la revisión
`7aba48bffe893785953a089e18a9272b6f29ddfa`. Chromium verificó por HTTPS
la reproducción antes del avalúo, el inicio por mensaje, la conservación
del borrador y la respuesta con el enlace oficial del SII.
[Ensayo en producción](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7873226410) ·
[CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50529080400).

El [PR #194](https://github.com/hack-cchc-2026/fojasia/pull/194) publicó el
RAG público de orientación predial en el frontend, API y agente de Hetzner
con la revisión `c31bc05f7011f43226ba389728ba8fffdd5e7b64`. Una prueba
por HTTPS verificó el seguimiento de compra después de un avalúo del SII,
los cuatro pasos con sus fuentes, el aislamiento del expediente y la
abstención frente a una consulta ajena a las guías.
[Ensayo de producción](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7873407062) ·
[CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50530263237).

El [PR #196](https://github.com/hack-cchc-2026/fojasia/pull/196) publicó las
lecturas de SII, TGR y CBR solicitadas por conversación. Hetzner instaló
el frontend, la API, el agente y el lector privado en la revisión
`517419b15d6168777c2d84043fd1b41950a51723`. El ensayo público confirmó
un avalúo oficial y el reconocimiento de TGR y CBR como trámites pendientes
del expediente autorizado. El ensayo del lector en Hetzner usó los tres
portales ficticios y un certificado PDF de prueba. La comprobación oficial
de TGR y CBR requiere los vínculos privados de #178.
[Evidencia de las pruebas](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7873737560) ·
[CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50532586248).

#### Validación final del piloto HACK · #157

El 19/12/2026, Chromium verificó en [Agente](https://fojasia.layontronic.com/#agente)
los tres paneles en escritorio, el apilado en móvil, el chat editable y la
respuesta de orientación con cuatro citas. Una sesión autorizada conservó
el plan al recargar. Sin sesión, la conversación privada y la descarga del
certificado devolvieron HTTP 401. La sesión de ensayo se revocó al salir.

Hetzner sirvió la portada en `58d8dc297948cd03a919206a765cbde4dd03f98e`,
la API y el agente en `0b9fa4af45b636b6628b40125b08aa3e498c62f3` y el lector
en `517419b15d6168777c2d84043fd1b41950a51723`. El recorrido público del SII
con video durante la consulta quedó acreditado en el
[ensayo del PR #192](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7873226410).
Pasaron 33 pruebas de Chromium y cuatro integraciones de agente con
PostgreSQL y portales ficticios en Lima. Las integraciones comprobaron
cambio de plan, conservación de resultados, cuenta autorizada y PDF temporal.

El equipo aceptó cerrar el piloto del [#157](https://github.com/hack-cchc-2026/fojasia/issues/157).
La prueba oficial de TGR en la conversación autorizada y el diagnóstico
proactivo SII–CBR–DOM continúan en [#178](https://github.com/hack-cchc-2026/fojasia/issues/178#issuecomment-7874198323).
La confirmación del certificado y del resultado registral corresponde a
[#93](https://github.com/hack-cchc-2026/fojasia/issues/93). El traspaso
interactivo al operador continúa en [#201](https://github.com/hack-cchc-2026/fojasia/issues/201).

### Avalúo del SII e índice de propiedad del CBR de Buin

La consulta pública del avalúo sirve para la búsqueda en **Agente**. Para
incorporar un avalúo al expediente, el operador valida el vínculo entre el
predio, la organización, el expediente y la cuenta. Guarda una entrada única
para ese ámbito en `sii-case-access.json`, dentro del directorio privado
`config` del runtime. La entrada tiene `organization_id`, `case_id`, `actor_id`,
`commune`, `block` y `lot`. La API usa el token del lector privado y los
parámetros guardados. El botón **Consultar avalúo del expediente** envía
`POST /v1/cn-00/fuentes/sii` sin datos del predio.

El expediente conserva el monto confirmado, el período si la fuente lo da,
la fecha, el estado y la versión de la lectura. **Evidencia** recupera la
observación más reciente al preguntar «¿Cuál es el avalúo fiscal?». Una lectura
fallida conserva el historial y produce abstención. El resultado corresponde
al avalúo fiscal y a la fecha de consulta.

Para el índice del CBR de Buin, el operador verifica la inscripción del
inmueble y guarda la entrada privada correspondiente en `cbr-case-access.json`.
Incluye `organization_id`, `case_id`, `actor_id`, `foja`, `number` y `year`.
La lectura devuelve una coincidencia registral o la etapa que requiere
revisión humana. El operador puede vincular un resultado asistido con la
versión documental que comprobó.
El recibo privado contiene `institution: cbr_buin`, `operation: property-index`,
`mode: assisted`, `source_url` del [índice del CBR de Buin], `observed_at` con zona
horaria y `status` (`ok`, `not_found`, `manual_required` o `source_unavailable`).
El operador usa `ok` cuando observó una coincidencia en el índice. Los datos
registrales y documentos se custodian en el canal privado autorizado.

```bash
docker compose -p fojasia-cn00 -f "$CN00_COMPOSE_FILE" run --rm -T --no-deps \
  -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" api \
  python -m runtime.case_source_evidence "$CN00_ORGANIZATION_ID" "$CN00_CASE_ID" \
  "$CN00_DOCUMENT_ID" "$CN00_DOCUMENT_VERSION_ID" < "$CBR_CASE_RECEIPT"
```

En **Evidencia**, preguntar «¿Qué comprobó el índice del CBR de Buin?». El
agente cita el resultado asistido vinculado a la versión comprobada. Preguntas
sobre gravámenes o titularidad requieren evidencia adicional. Los controles
de RLS aplican a ambas fuentes y los resultados fallidos quedan en revisión.

Para reproducir la prueba con PostgreSQL desechable, arranca CN-00 con un
proyecto Compose y directorio de estado exclusivos, y ejecuta el bootstrap
habitual. El ensayo usa respuestas sintéticas y comprueba el alta, la
deduplicación, la abstención y el aislamiento. En ese proyecto desechable:

```bash
docker compose -p "$TEST_PROJECT" -f "$TEST_COMPOSE_FILE" run --rm -T --no-deps \
  -e FOJASIA_CASE_SOURCE_TEST=isolated \
  -v "$TEST_STATE/postgres:/run/fojasia-postgres:ro" api \
  python -m unittest runtime.test_case_source_postgres
```

[índice del CBR de Buin]: https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php

#### Validación en Hetzner · 19/12/2026

La revisión `7fcf6e933f5fa192823bc2892f54e93b6dcc2f54` quedó instalada con
RLS forzada y el CD verificó la publicación HTTPS. En la API instalada se
comprobó el acceso al expediente, el rechazo de la cuenta sin vínculo para
SII, la cita del corpus existente y la abstención
ante una pregunta de deuda TGR. El ensayo previo con PostgreSQL desechable
verificó con respuestas sintéticas la persistencia del SII, la comprobación
asistida del CBR y el aislamiento por expediente. [Evidencia en #127](https://github.com/hack-cchc-2026/fojasia/issues/127#issuecomment-7871619079) · [CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50518189694).

La validación oficial por expediente requiere el vínculo privado autorizado y
continúa en [#178](https://github.com/hack-cchc-2026/fojasia/issues/178), junto
con la evolución del asesor de CN-01. Las comprobaciones por portal quedan en
[#93](https://github.com/hack-cchc-2026/fojasia/issues/93).

### Antecedentes iniciales del predio

En **Agente → Consultar status**, ingresa el rol, elige la región y selecciona
una de sus comunas. Las opciones se basan en los [Códigos Únicos Territoriales de SUBDERE](https://www.subdere.gov.cl/documentacion/c%C3%B3digos-%C3%BAnicos-territoriales-actualizados-al-06-de-septiembre-2018).
Al cambiar la región, vuelve a elegir la comuna. Pulsa **Consultar con el agente**.
Un expediente vinculado inicia las lecturas de
SII, TGR y del índice de propiedad del CBR Buin–Paine. El panel central
muestra el avance y el resumen. La consulta pública muestra el avalúo del
SII y mantiene las otras fuentes pendientes del vínculo autorizado.

El resultado indica qué revisar para compra, venta y contribuciones. Cuando
el SII informa que el rol no coincide, el panel señala una alerta de
identificación predial. La deuda se verifica en el certificado de TGR. El
índice registral usa foja, número y año. El estudio de títulos requiere
comprobar dominio vigente y gravámenes con los documentos correspondientes.
[Índice de Propiedad](https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php).

El [PR #225](https://github.com/hack-cchc-2026/fojasia/pull/225) integró el
resumen institucional en `e170244149da92c2dd291420cd466f93edac5194`.
[CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50547029218).
El [PR #226](https://github.com/hack-cchc-2026/fojasia/pull/226) incorporó el
formulario guiado en `d20dc569d132a4738075b4abce581ed0d6e0580f`. El
[PR #228](https://github.com/hack-cchc-2026/fojasia/pull/228) sincronizó el
ensayo de Chromium con la carga del área de trabajo. La revisión de publicación
del formulario y la API es `ab00583dae7d28f60e8525a327340ef0b2c42692`.
Pasaron 33 pruebas de Chromium y seis integraciones con PostgreSQL y Playwright
en Lima. La evidencia de publicación y del ensayo por HTTPS se registra en
[#178](https://github.com/hack-cchc-2026/fojasia/issues/178).

El [PR #231](https://github.com/hack-cchc-2026/fojasia/pull/231) incorporó los
selectores de región y comuna en `cb5184dc9ad00ad7aa6cee771587313287c7a91f`.
[Chromium](https://github.com/hack-cchc-2026/fojasia/actions/runs/50553020820)
comprobó el catálogo completo, el filtrado, la persistencia de la selección y
el envío de la comuna con tildes. La evidencia de publicación en escritorio y
móvil se registra en [#178](https://github.com/hack-cchc-2026/fojasia/issues/178).

### Revisión asistida de portales · #201

Cuando una lectura del expediente devuelve **Revisión asistida**, el plan
muestra el portal, la tarea del operador y el próximo paso. La verificación
se completa directamente en el canal oficial.

| Fuente | Canal para el operador |
| --- | --- |
| SII | [Consulta pública de avalúo](https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC) y [guía de certificados](https://www.sii.cl/servicios_online/docs/guia_certificado_de_avaluo_fiscal.pdf). |
| TGR | [Certificado de deuda de contribuciones](https://tgr.gob.cl/tramites-tgr/certificado-de-deuda-de-contribuciones/) y [ayuda oficial](https://portal-ayuda.tgr.cl/ayuda/obtener-certificados-y-comprobantes/certificados-de-contribuciones). |
| CBR de Buin | [Índice de propiedad](https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php), con foja, número y año del registro correspondiente. |

En **Agente → Plan y actividad**, abre el portal oficial. Al volver,
selecciona **Confirmar revisión y volver a consultar**. La misma cuenta
puede confirmar ese intento durante 15 minutos. FojasIA comprueba el vínculo
autorizado, registra la decisión e inicia una nueva lectura. Playwright
mantiene separada su sesión de la del operador. Si el portal vuelve a pedir
verificación, el nuevo intento queda en revisión asistida. La confirmación
registra la acción del operador y el resultado oficial depende de la lectura.

En el diagnóstico guiado, la tarjeta de TGR usa **Ya presioné Buscar** para
registrar el paso manual. El botón permite continuar con el CBR y mantiene
pendiente la evidencia de TGR. La confirmación se vincula al intento visible
del expediente y la pausa se conserva al recargar.

Al recargar se conserva la pausa. Si venció, el plan ofrece **Iniciar nueva
consulta**. **Descartar paso** registra el cierre de ese intento. Las
pruebas con portales ficticios ejercitan la pausa, el aislamiento entre
cuentas, la pérdida del vínculo, la repetición, la expiración y el descarte.
Las lecturas oficiales pendientes se siguen en [#93](https://github.com/hack-cchc-2026/fojasia/issues/93)
y [#178](https://github.com/hack-cchc-2026/fojasia/issues/178).

El 19/12/2026, el [CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50540511694)
publicó el [PR #208](https://github.com/hack-cchc-2026/fojasia/pull/208) con la
revisión `c500e06b7e8c647809c75e31b01be50f9f8b8ca9` en frontend, API y agente.
HTTPS sirvió el JavaScript de la revisión y la API confirmó PostgreSQL y
LangGraph. Dentro de la VM se comprobó el acceso autorizado, HTTP 401 sin
sesión y el vencimiento de un intento ficticio para las tres fuentes.
Pasaron 35 pruebas de Chromium y cinco integraciones con Playwright y
PostgreSQL en Lima, además del smoke de CN-00.
[Evidencia de #201](https://github.com/hack-cchc-2026/fojasia/issues/201#issuecomment-7874857174).

### Certificado de avalúo fiscal simple del SII

En **Agente**, la cuenta con acceso al expediente y al predio puede pedir
el avalúo fiscal. LangGraph activa la modalidad privada de Playwright. El
lector selecciona el certificado simple, comprueba la coincidencia de
comuna y rol y sigue el control de descarga del SII. Si recibe el PDF,
el panel central ofrece **Descargar certificado de avalúo SII**.

La copia queda cinco minutos en memoria. La API vuelve a comprobar el
vínculo entre la cuenta, el expediente y el predio antes de servirla. Si
la descarga sigue pendiente, el panel conserva el monto confirmado y
ofrece **Volver a buscar certificado SII** y **Obtener el PDF en el SII**.
En la consulta pública, el lector usa **Ver certificado / antecedentes**
para recibir el PDF simple del predio consultado. El historial ofrece
**Abrir PDF del SII** y **Descargar PDF del SII** antes de seguir con TGR.
El PDF público viaja solo en el flujo de esa consulta y queda en memoria de
la pestaña hasta la siguiente consulta. Si el SII entrega solo el avalúo,
el historial conserva el monto y el enlace a la fuente oficial.
[Guía del SII](https://www.sii.cl/servicios_online/docs/guia_buscar_por_rol_o_direccion.pdf#page=2).

El [PR #224](https://github.com/hack-cchc-2026/fojasia/pull/224) incorporó
la descarga autorizada en `bd9d74bd75e68e7f7d0c9eba5f6b58869e35a0e6`.
El [PR #229](https://github.com/hack-cchc-2026/fojasia/pull/229) publicó
ambos cambios en `0b8347db170817ed0bae6f38188edf99fd44bcd4`. El lector privado
de Hetzner confirmó con datos sintéticos la entrega de PDF de SII y TGR y
las vistas de 920 × 444 píxeles en los tres portales. [CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50550926292).

### Evidencia oficial de TGR para el RAG

Cuando la cuenta y el expediente tienen un predio habilitado, **Agente** y
**CN-00 → Evidencia** muestran **Consultar certificado TGR**. La acción usa
el predio guardado en el servidor. Devuelve el estado de la consulta y su
fecha, y muestra la revisión asistida cuando la fuente la requiere.

La autorización se guarda en `tgr-case-access.json` dentro del directorio
privado `config` de CN-00. Cada entrada de la lista contiene `organization_id`,
`case_id`, `actor_id`, `region`, `commune`, `block` y `lot`. Se requiere una
única entrada para la combinación de organización, expediente y cuenta.
Antes de habilitarla, el operador valida esa relación y prepara el archivo
privado con los permisos del usuario de servicio. El cliente invoca
`POST /v1/cn-00/fuentes/tgr` sin enviar los campos del predio.

Cuando el formulario entrega el PDF, el paso de la conversación ofrece
**Descargar certificado TGR** a la cuenta autorizada. La copia queda cinco
minutos en memoria. La descarga comprueba de nuevo el vínculo y se sirve
como adjunto privado. Si el portal exige verificación, el plan muestra
**Revisión asistida** y enlaza la fuente oficial.

LangGraph decide el siguiente paso según lo observado por el lector. Si
TGR muestra el certificado y ofrece una copia por correo, el panel central
muestra **Abrir TGR para solicitar la copia** cuando el lector carece del PDF.
El operador controla el destinatario y el envío en TGR. La vista y el
historial muestran el estado de la lectura y el próximo paso. Las capturas
del recorrido usan vistas sanitizadas.

Para reproducir los casos de PDF, visor con opción de correo, rol ausente
y verificación requerida, ejecuta el lector con portales ficticios:

```sh
FIA054_BROWSER_TESTS=1 python -B -m unittest -v institutional_lookup.test_lookup
PYTHONPATH=platform python -B -m unittest -v runtime.test_case_agent
```

El operador puede vincular al expediente el recibo sanitizado de FIA-054.
El registro guarda hora, versión del flujo y estado. Una respuesta
confirmada permite citar la disponibilidad del certificado.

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
queda sin confirmar o se pregunta por la existencia o el monto de una deuda,
se abstiene. Reimportar el mismo recibo conserva una
sola observación. [Validación real de FIA-054](https://github.com/hack-cchc-2026/fojasia/issues/93).

## Publicar en la VM existente

Cada push a `main` ejecuta [FojasIA CI]. El temporizador de Hetzner busca una
revisión aprobada cada dos minutos. [FojasIA CD] verifica las revisiones servidas
en HTTPS. El instalador reconstruye la imagen compartida
de API y agente si cambia el runtime y ejecuta un smoke con PostgreSQL efímero.
Los cambios de frontend se publican sin reiniciar la API. La instalación valida
la revisión por HTTPS, conserva el enlace al PR en el pie y restaura el release
anterior si falla la promoción.

En la VM, desde una copia del commit integrado, preparar la base del publicador
si cambia el instalador o se instala una nueva base administrativa. La opción
`--enable-cd` instala y activa el temporizador. El modo `--revision` permite
publicar por SSH un commit aprobado de `main`.

```sh
sudo bash platform/deploy/install-auto-publish.sh --enable-cd
readlink /var/lib/fojasia/frontend/current
```

El instalador conserva la API, el agente y los datos existentes. Si la API ya
usa la red privada del lector, el publicador conserva esa conexión al promoverla.
Si se modifica Caddy, primero usar `activate-cn00-edge.sh` desde el commit
integrado. Para aprovisionar una API nueva o aplicar cambios administrativos
de Compose o esquema, usar el paquete privado en
`/opt/fojasia/cn00/releases/<commit>` y `install-cn00.sh <commit>`.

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
