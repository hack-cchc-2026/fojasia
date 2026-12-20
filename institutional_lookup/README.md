# FIA-054 · Consultas institucionales de FojasIA

CN-00 puede solicitar una lectura puntual al mismo servicio privado para las tres instituciones.
Cada operación tiene un único flujo versionado en `flows.py`, independiente del escenario que lo invoca.
El servicio devuelve procedencia, fecha de consulta y estado. El backend llamante debe comprobar
el acceso del usuario al expediente y al predio antes de solicitar una consulta real.

| Portal / operación | Campos de entrada | Evidencia devuelta |
| --- | --- | --- |
| `sii/assessment` | `commune`, `block`, `lot` | Avalúo fiscal vigente en CLP y período fiscal si el canal lo informa. La ruta privada `/v1/lookups/sii/assessment/certificate-progress` puede entregar el PDF simple cuando el portal permite descargarlo. |
| `cbr-buin/property-index` | `foja`, `number`, `year` | Coincidencia exacta o ausencia explícita. Si aparece el control interactivo, devuelve `manual_required`. |
| `tgr/contribution-debt` | `region`, `commune`, `block`, `lot` | Disponibilidad del certificado o revisión asistida si el portal exige verificar el acceso. Este flujo no extrae el monto de deuda ni determina si existen contribuciones impagas. |

La respuesta conserva el modo `fixture` o `live` y la versión del flujo. `not_found` requiere
un mensaje explícito del portal. `layout_changed` deriva a revisión cuando la respuesta
queda sin confirmar. `source_unavailable` indica fallo del navegador o del canal.
`manual_required` indica que el operador debe completar la consulta en la fuente oficial.
El servicio no conserva los campos consultados, nombres, archivos ni sesiones.
SERVIU sigue pendiente. El envío, la firma y el pago están fuera de estas operaciones de lectura.

El flujo TGR v4 conserva el aviso de verificación que el portal entrega con
HTTP 202 antes del formulario. En ese caso finaliza con `manual_required`
y deja `certificate_available` sin valor. El resultado se deriva al operador
por el [canal oficial de TGR]. El certificado queda pendiente hasta obtener
una respuesta confirmada para el predio autorizado.

Cuando el resultado muestra el visor y la opción oficial de enviar una
copia, el lector devuelve `certificate_email_offered`. El backend distingue
esa opción de una copia temporal en PDF. El envío se realiza en TGR por
el operador. El fixture de TGR usa el predio ficticio 9001-42 para el PDF,
9001-44 para el visor con correo y 9001-43 para el rol ausente.

[canal oficial de TGR]: https://portal-ayuda.tgr.cl/ayuda/obtener-certificados-y-comprobantes/certificados-de-contribuciones

## Arranque y prueba reproducible

Desde la raíz del repo, iniciar el servicio con un usuario sin privilegios. Usar HTTPS o una
red privada para conectar el backend. Inyectar el token de servicio mediante el entorno privado.
La variable `FOJASIA_LOOKUP_LIVE` viene vacía por defecto.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r institutional_lookup/requirements.txt httpx==0.28.1
playwright install --with-deps chromium
FIA054_BROWSER_TESTS=1 python3 -m unittest institutional_lookup.test_lookup -v

export FOJASIA_LOOKUP_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn institutional_lookup.api:create_app --factory --host 127.0.0.1 --port 8080 --no-access-log
```

Con el mismo token inyectado para el cliente, este ejemplo usa exclusivamente el portal ficticio.

```sh
curl -sS --fail-with-body http://127.0.0.1:8080/v1/lookups/sii/assessment \
  -H "Authorization: Bearer ${FOJASIA_LOOKUP_TOKEN}" -H 'Content-Type: application/json' \
  -d '{"mode":"fixture","fields":{"commune":"El Bosque","block":9001,"lot":42}}'
```

El resultado esperado incluye `mode=fixture`, `status=ok` y `amount_clp=12345678`.
Cambiar el predio a `43` devuelve `not_found` con la misma versión del flujo.
En `certificate-progress`, el fixture 9001-42 entrega un PDF sintético.
El 9001-44 devuelve el avalúo cuando la descarga no se genera y el 9001-45
devuelve el avalúo cuando el archivo carece de un formato PDF válido.

### Instalación privada para pruebas en Lima o Hetzner

La configuración `compose.fixture.yml` ejecuta el servicio con los tres
portales ficticios en una red interna y sin puertos publicados. La prueba
se hace desde el contenedor. La configuración no está en el Caddy público
ni comparte red o secretos con CN-00. Un montaje de solo lectura inyecta
el token y Chromium se ejecuta con un usuario sin privilegios.

Desde el checkout o paquete de la revisión autorizada, preparar un directorio
exclusivo para el servicio. El ejemplo de Hetzner usa el usuario administrador
de la VM y una revisión completa del repositorio.

```sh
export FOJASIA_LOOKUP_REVISION="$(git rev-parse HEAD)"
export FOJASIA_LOOKUP_STATE=/var/lib/fojasia/institutional-lookup
install -d -m 0700 "$FOJASIA_LOOKUP_STATE"
if [ ! -e "$FOJASIA_LOOKUP_STATE/token" ]; then
  (umask 077; set -o noclobber; openssl rand -hex 32 > "$FOJASIA_LOOKUP_STATE/token")
  chown 10001:10001 "$FOJASIA_LOOKUP_STATE/token"
fi

docker compose -p fojasia-institutional -f institutional_lookup/compose.fixture.yml up -d --build --wait
docker compose -p fojasia-institutional -f institutional_lookup/compose.fixture.yml exec -T lookup \
  python -m institutional_lookup.smoke
```

El smoke comprueba respuestas simuladas de SII, CBR y TGR, coincidencia y
ausencia, intervención manual en el fixture de CBR, rechazo sin token y
denegación del modo real. Registra el resultado y el commit en la bitácora.
Si usas un paquete sin Git, asigna a `FOJASIA_LOOKUP_REVISION` el commit
completo que se usó al prepararlo.
Para detener el servicio, usar `docker compose -p fojasia-institutional -f
institutional_lookup/compose.fixture.yml down`, con las mismas variables de
revisión y estado. El token permanece en el directorio privado.

### Operaciones reales del piloto

La configuración adicional `compose.live.yml` habilita las lecturas de SII,
TGR y del índice de propiedad del CBR de Buin, con salida HTTPS acotada y
sin puertos publicados. Ante un control interactivo, la lectura pasa al
canal asistido. El modo real requiere el sandbox de Chromium. Preparar el
[perfil oficial seccomp de Playwright 1.62.0]. El siguiente comando comprueba
su SHA-256 y permite `chroot` para el sandbox de Chromium en su propio
espacio de nombres. El kernel comprueba la capacidad del proceso y el
contenedor conserva `cap_drop: [ALL]` y `no-new-privileges`.

```sh
export FOJASIA_LOOKUP_SECCOMP="$FOJASIA_LOOKUP_STATE/seccomp_profile.json"
python3 -m institutional_lookup.prepare_seccomp "$PERFIL_OFICIAL_PLAYWRIGHT" > "$FOJASIA_LOOKUP_SECCOMP"
docker compose -p fojasia-institutional -f institutional_lookup/compose.fixture.yml \
  -f institutional_lookup/compose.live.yml up -d --build --wait
docker compose -p fojasia-institutional -f institutional_lookup/compose.fixture.yml \
  -f institutional_lookup/compose.live.yml exec -T lookup python -m institutional_lookup.smoke
```

Con el perfil real, el smoke repite los casos ficticios usando el sandbox.
Las comprobaciones de la puerta de acceso real usan una solicitud inválida
y una operación deshabilitada antes de abrir Chromium. Para una consulta
real, un operador autorizado entrega los campos en un JSON privado por
entrada estándar, fuera de Git y de los argumentos de consola:

```sh
docker compose -p fojasia-institutional -f institutional_lookup/compose.fixture.yml \
  -f institutional_lookup/compose.live.yml exec -T lookup \
  python -m institutional_lookup.read sii/assessment < "$ARCHIVO_PRIVADO_AUTORIZADO"
```

Para TGR se usa `tgr/contribution-debt` y sus campos de región, comuna y rol.
La salida habitual contiene modo, estado, versión, fecha y procedencia.
En SII, si se abre el formulario de descarga, el lector completa la
institución y el motivo del permiso privado `sii-case-access.json`. Para
la verificación solicitada, agregar al permiso del expediente:

```json
"certificate_use": {
  "institution": "REGISTRO CIVIL E IDENTIFICACION",
  "reason": "Verificacion"
}
```

La consulta de avalúo usa solo comuna y rol. Los campos de uso se envían
al SII al descargar desde un expediente autorizado.

Para la consulta pública, la API solicita `view_only` en el lector.
Playwright selecciona el predio exacto y captura el PDF devuelto por el
control oficial **Ver certificado / antecedentes**. El monto se devuelve
aunque la vista no entregue un PDF válido.

La ruta privada `/v1/lookups/tgr/contribution-debt/certificate-progress`
puede devolver el PDF del formulario como parte del evento final. La API
del expediente comprueba el vínculo antes de permitir la descarga temporal.
El lector devuelve `manual_required` si TGR pide verificar el acceso o
deniega la solicitud. El campo `review_reason` distingue esos casos sin
guardar el texto del portal.
Con `prepare_only: true` en los campos de TGR, el lector prepara el formulario
y termina con `manual_required` y `review_reason: awaiting_search` antes de
**Buscar**. La persona continúa en el portal oficial desde su navegador.
Para el índice del CBR se usa `cbr-buin/property-index` con foja, número y
año.

## Comprobación institucional del 19 de diciembre de 2026

Caso piloto del recorrido de Lorenzo, consultado en las páginas oficiales mediante un navegador
asistido. La comprobación valida los canales y los resultados observados. La ejecución real de extremo a
extremo desde este servicio se debe comprobar en el entorno privado con el sandbox habilitado.

| Portal oficial | Resultado observado |
| --- | --- |
| [SII](https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC) | Una coincidencia para la comuna y rol consultados, con avalúo vigente. La tabla no mostró un período fiscal explícito. |
| [CBR de Buin](https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php) | Formulario accesible. reCAPTCHA requiere intervención humana antes de verificar la coincidencia registral. |
| [TGR](https://tgr.gob.cl/tramites-tgr/certificado-de-deuda-de-contribuciones/) | El formulario respondió con un PDF de certificado. Se comprobó la disponibilidad del documento. |

### Canales adicionales del checklist

| Institución | Operación y canal oficial | Estado del piloto |
| --- | --- | --- |
| SERVIU | El portal del [Certificado de No Expropiación] inicia una solicitud y pide rol, datos de contacto y destinatario del certificado. | Pendiente. El formulario del checklist es sintético y el piloto requiere datos y aprobación para avanzar. |
| DOM de Buin | La [Dirección de Obras Municipales] publica la vía presencial para certificados. El [catálogo territorial de MINVU] publica contexto comunal. | Pendiente de evidencia del predio. La lectura de contexto para el diagnóstico sigue en FIA-054. |
| MOP | La [Dirección de Vialidad] recibe solicitudes del informe de no expropiación con antecedentes del predio. | Canal asistido. El piloto carece de una respuesta confirmada de Vialidad. |
| Registro Civil | El [certificado de matrimonio] se obtiene por los canales que informa el Registro Civil cuando corresponde acreditar el estado civil. | Canal asistido. La revisión depende de que el antecedente aplique y de que el caso esté autorizado. |

La identificación del canal acredita qué operación existe. Para cada
resultado del piloto, conservar el modo, la fecha y la procedencia en la
evidencia sanitizada. Si falta una respuesta oficial, conservar el estado
pendiente o la derivación al operador.

### FIA-049 · Evaluación aislada de los canales

| Portal | Lectura observada | Alcance para el piloto |
| --- | --- | --- |
| SII | El buscador público mostró un avalúo vigente. | La evidencia corresponde a navegación asistida. Una consulta desde el servicio requiere autorizar el predio, el expediente y la operación. |
| CBR de Buin | Se abrió el formulario de índices. El control interactivo impidió confirmar un resultado registral. | Canal manual asistido. La confirmación de coincidencia corresponde al operador en el portal oficial. |
| TGR | El canal de certificado devolvió un PDF. | Solo quedó acreditada la disponibilidad del certificado. La determinación de deuda requiere revisión del documento por el operador. |

El [PR #57] incorporó las tres pruebas de contrato contra portales ficticios.
FIA-049 acredita la evaluación aislada y el canal asistido. La habilitación
del servicio privado y una ejecución con datos y permisos verificados desde
el backend del piloto corresponden a FIA-054.

[Issue FIA-049]: https://github.com/hack-cchc-2026/fojasia/issues/36
[Certificado de No Expropiación]: https://cne.minvu.cl/Public/IngresarSolicitud.aspx
[Dirección de Obras Municipales]: https://www.buin.cl/direccion-obras-municipales-buin/
[catálogo territorial de MINVU]: https://instrumentosdeplanificacion.minvu.cl/13
[Dirección de Vialidad]: https://vialidad.mop.gob.cl/informe-de-no-expropiacion/
[certificado de matrimonio]: https://www.chileatiende.gob.cl/fichas/4682/1/pdf#page=1
[PR #57]: https://github.com/hack-cchc-2026/fojasia/pull/57
[perfil oficial seccomp de Playwright 1.62.0]: https://github.com/microsoft/playwright/blob/v1.62.0/utils/docker/seccomp_profile.json

En la demo de **Mis propiedades**, usar el [adaptador simulado de FIA-052](../property_tracking/README.md)
y la [escena de FIA-053](../web/property-demo/README.md). Su programación y deduplicación
siguen operando sobre la misma fuente sintética.

Los flujos de SII, TGR y CBR Buin esperan un segundo antes de cada acción
visible del formulario. Las consultas esperan hasta 14 segundos por una
acción de navegador y hasta 24 segundos por el resultado. Cada sesión del
lector dispone de hasta 65 segundos. El lector conserva un solo turno
simultáneo y el flujo verifica el resultado antes de avanzar a la siguiente
fuente. Los controles interactivos de los portales se derivan a revisión
asistida.

El [PR #245](https://github.com/hack-cchc-2026/fojasia/pull/245) publicó estos
límites en la API, el frontend y el lector en `4c892d8bb5cc04aaaca9a758d056d981563262dd`.
Hetzner verificó las vistas de SII, TGR y CBR y la entrega privada del PDF
con portales ficticios. El lector quedó saludable y en su red privada.
[Validación en #157](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7877376847) ·
[CD](https://github.com/hack-cchc-2026/fojasia/actions/runs/50558598649).
