# FIA-054 · Consultas institucionales de FojasIA

CN-00 puede solicitar una lectura puntual al mismo servicio privado para las tres instituciones.
Cada operación tiene un único flujo versionado en `flows.py`, independiente del escenario que lo invoca.
El servicio devuelve procedencia, fecha de consulta y estado. El backend llamante debe comprobar
el acceso del usuario al expediente y al predio antes de solicitar una consulta real.

| Portal / operación | Campos de entrada | Evidencia devuelta |
| --- | --- | --- |
| `sii/assessment` | `commune`, `block`, `lot` | Avalúo fiscal vigente en CLP y período fiscal si el canal lo informa. El listado simple consultado deja `period` en `null`. |
| `cbr-buin/property-index` | `foja`, `number`, `year` | Coincidencia exacta o ausencia explícita. Si aparece el control interactivo, devuelve `manual_required`. |
| `tgr/contribution-debt` | `region`, `commune`, `block`, `lot` | Disponibilidad del certificado. Este flujo no extrae el monto de deuda ni determina si existen contribuciones impagas. |

La respuesta conserva el modo `fixture` o `live` y la versión del flujo. `not_found` requiere
un mensaje explícito del portal. `layout_changed` deriva a revisión cuando la respuesta
queda sin confirmar. `source_unavailable` indica fallo del navegador o del canal.
`manual_required` indica que el operador debe completar la consulta en la fuente oficial.
El servicio no conserva los campos consultados, nombres, archivos ni sesiones.
SERVIU sigue pendiente. El envío, la firma y el pago están fuera de estas operaciones de lectura.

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

Para el piloto privado, configurar `FOJASIA_LOOKUP_LIVE="sii/assessment cbr-buin/property-index tgr/contribution-debt"`
con las operaciones habilitadas y enviar `mode=live` con los campos autorizados del expediente.
El modo real exige el sandbox de Chromium. Para contenedores, construir con
`docker build -f institutional_lookup/Dockerfile -t fojasia-institutional .` y usar un perfil
[seccomp con espacios de nombres de usuario](https://playwright.dev/python/docs/docker)
compatible con el sandbox. Mantener el puerto en la red interna.

## Comprobación institucional del 19 de diciembre de 2026

Caso piloto del recorrido de Lorenzo, consultado en las páginas oficiales mediante un navegador
asistido. La comprobación valida los canales y los resultados observados. La ejecución real de extremo a
extremo desde este servicio se debe comprobar en el entorno privado con el sandbox habilitado.

| Portal oficial | Resultado observado |
| --- | --- |
| [SII](https://www2.sii.cl/vicana/Menu/ConsultarAntecedentesSC) | Una coincidencia para la comuna y rol consultados, con avalúo vigente. La tabla no mostró un período fiscal explícito. |
| [CBR de Buin](https://www.cbrbuin.cl/solicitudes/indices/indices_propiedad.php) | Formulario accesible. reCAPTCHA requiere intervención humana antes de verificar la coincidencia registral. |
| [TGR](https://tgr.gob.cl/tramites-tgr/certificado-de-deuda-de-contribuciones/) | El formulario respondió con un PDF de certificado. Se comprobó la disponibilidad del documento. |

En la demo de **Mis propiedades**, usar el [adaptador simulado de FIA-052](../property_tracking/README.md)
y la [escena de FIA-053](../web/property-demo/README.md). Su programación y deduplicación
siguen operando sobre la misma fuente sintética.
