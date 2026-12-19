# FIA-041 · Aprobación, historial y evidencia en Hetzner

El 19/12/2026 Chromium abrió FJ-0001 en dos clientes independientes y
autenticados, uno con rol de gestor y otro aprobador. Cada cliente leyó los
mismos siete eventos. La bandeja muestra versión, origen, destino de prueba,
vigencia y alcance. El smoke de publicación verificó la pausa por aprobación
y que el rechazo conserva bloqueada la recepción.

En **Historial del expediente**, la decisión registrada por la API se muestra
como **Solicitud aprobada** o **Solicitud rechazada** según su estado. La línea
incluye rol, fecha, versión del documento, modo simulado y destino de prueba
cuando existe. El smoke comprueba que el evento de rechazo está vinculado a
la solicitud que lo originó y a su misma versión documental. La prueba de
Chromium cubre decisiones de versiones distintas a 320 px.

| Ensayo del manifiesto | Resultado observado |
| --- | --- |
| Original contra el recibo de origen | «Coincide». La vista muestra Fuji C-Chain 43113, DocumentRegistry, transacción y bloque. |
| Copia JSON alterada | «No coincide», contra el mismo anclaje. |
| RPC indisponible | El gateway devolvió `not_verifiable` al usar un endpoint local sin servicio en un proceso de prueba del contenedor. Chromium mostró «No verificable» al reproducir esa respuesta. |

La lectura directa del recibo vigente tardó 581 ms. La comprobación con el
RPC indisponible tardó 242 ms. En el mismo ensayo, dos roles consultaron el
mismo historial desde la API. El cambio de endpoint se limitó al proceso de
prueba, sin interrumpir el RPC de la aplicación ni registrar transacciones.
La evidencia demuestra integridad documental para el piloto sintético.

Implementación en el [PR #64], publicada en la revisión
`5e149800b2a6fd960c7450544a9563aca24a54b8` por el [CD de Hetzner].

## Cierre del piloto de aprobación

El 19/12/2026 Alejandro confirmó que Lorenzo revisó la bandeja, el historial
y la evidencia en la interfaz integrada y aceptó el cierre del piloto.
El [PR #74] documenta la lectura de dos clientes y el ensayo de caída de RPC.
El [PR #87] incorporó la decisión guardada, la versión documental y el destino
simulado al historial. Quedó instalado inicialmente en
`95a7ab5affe23d5f2e16bceda3ccf773e7a7a68b`, con la [validación del despliegue].

Al cerrar, el [sitio de Hetzner] mostraba el frontend
`061bc147580d0e2a03da50582765508a5a87c3cf` y la API y el agente
`cf4395cf3044021702f36c6c2214410405a730ab`. El endpoint de estado confirmó
esa revisión de la API. El RPC público confirmó el [recibo confirmado]
en el bloque canónico `62917446` de Fuji. Pasaron 13 pruebas de Chromium y
ocho de workflow y recepción, incluyendo el historial de rechazo y los
estados **Coincide**, **No coincide** y **No verificable**.

La adopción del despliegue institucional y las postas extendidas continúan
en [#80].

## FIA-020 · Verificación del manifiesto en su red de origen

El 19/12/2026 se verificó el manifiesto v1 de FJ-0001 en Hetzner, con la
revisión de API y agente `cf4395cf3044021702f36c6c2214410405a730ab`. El origen
es Avalanche Fuji C-Chain `43113`, DocumentRegistry histórico
`0x80F5ec1E80f227438d490A22c522aC94c1Ed086c` y el [recibo confirmado] del bloque
`62917446`.

| Comprobación | Resultado |
| --- | --- |
| Manifiesto descargado del expediente | **Coincide** con la huella confirmada de la versión 1. |
| Copia sintética con un campo de prueba agregado | **No coincide**, contra la misma transacción y el mismo recibo. |
| Copia en memoria del comprobante, sin recibo confirmado | **No verificable** (`REGISTRATION_PENDING`) en el gateway. |

La comprobación del recibo pendiente se aisló del expediente y del archivo de
evidencia publicado. Se consultó Fuji en modo de lectura. Chromium verifica
que la interfaz muestra los tres resultados y retira el enlace a la transacción
cuando falta confirmación. Las pruebas de recepción comprueban la asociación
entre aprobación, expediente y versión. El [cierre extendido en Anvil]
conserva las comprobaciones del caso y la versión antes de adoptar otro
despliegue.

La coincidencia acredita la integridad de los bytes anclados. La autenticidad
y la validez jurídica requieren su propia comprobación. Alejandro aceptó
cerrar el piloto de [FIA-020] con esta evidencia. El ensayo con la quinta Core
Wallet continúa en [FIA-045] y la adopción del descriptor institucional en
[#80].

[Issue FIA-041]: https://github.com/hack-cchc-2026/fojasia/issues/32
[PR #64]: https://github.com/hack-cchc-2026/fojasia/pull/64
[PR #74]: https://github.com/hack-cchc-2026/fojasia/pull/74
[PR #87]: https://github.com/hack-cchc-2026/fojasia/pull/87
[CD de Hetzner]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50446343143
[validación del despliegue]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50451116319
[sitio de Hetzner]: https://fojasia.layontronic.com/
[FIA-020]: https://github.com/hack-cchc-2026/fojasia/issues/23
[recibo confirmado]: https://testnet.snowtrace.io/tx/0x390eb5584461bc3668453a8b6a849778670fbba3a756747058a43f147db9dd0a
[cierre extendido en Anvil]: ../../blockchain/docs/flow-fj0001.md
[FIA-045]: https://github.com/hack-cchc-2026/fojasia/issues/31
[#80]: https://github.com/hack-cchc-2026/fojasia/issues/80
