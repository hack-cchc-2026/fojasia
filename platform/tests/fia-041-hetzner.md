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

[Issue FIA-041]: https://github.com/hack-cchc-2026/fojasia/issues/32
[PR #64]: https://github.com/hack-cchc-2026/fojasia/pull/64
[CD de Hetzner]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50446343143
