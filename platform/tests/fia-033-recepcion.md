# FIA-033 · Recibo y versión del documento recibido

En CN-00, entra con una credencial autorizada a **Recepción**. La vista
muestra la versión y fecha de la recepción registrada. **Comprobar recibo del
documento en Fuji** consulta el anclaje de esa versión, con su huella, red,
contrato, transacción y bloque si el gateway confirma el recibo de origen.
Cuando la confirmación no está disponible, la vista indica **No verificable**.

La consulta comprueba en el backend la aprobación, versión de flujo,
documento, huella y recepción vinculada antes de leer el recibo. Una aprobación
ausente o rechazada, una recepción pendiente o un cambio de versión impiden
atribuir el recibo a la versión vigente. El navegador no decide qué documento
se comprueba ni solicita un nuevo anclaje.

La etapa de verificación conserva por separado el recibo del manifiesto. Esta
entrega es la evidencia de recepción del recorrido base. El cierre extendido
con ManifestRegistry sigue el [ensayo Anvil] y depende de la adopción
institucional de contratos. El estado de entrega sigue sujeto al checklist.

Las pruebas de recepción comprueban coincidencia y cambios de alcance. El
smoke integra permisos y vincula la recepción con la misma versión en
PostgreSQL. Chromium comprueba el recibo y la contingencia RPC a 320 px.

## Cierre del recorrido base

El 19/12/2026 Alejandro aceptó cerrar FIA-033 con la recepción versionada del
piloto. El [PR #86] implementó la vista y la consulta del recibo de origen.
La [verificación autenticada de FJ-0001] en Hetzner correlacionó solicitud,
aprobación, inscripción v1, recepción y descarga del documento con la misma
huella, sobre la revisión `cf4395cf3044021702f36c6c2214410405a730ab`. El
estado público de la API y el agente confirmó que esa revisión seguía activa.

La lectura pública de Fuji confirmó el [recibo de la inscripción v1] en el
bloque canónico `62917443`, chain ID `43113`, DocumentRegistry histórico
`0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`. La prueba de Chromium a 320 px
comprueba que la vista retira el enlace y el resultado anterior cuando falta
aprobación o confirmación. El backend conserva pruebas para el rechazo y
las referencias de otra versión.

El cierre extendido con ManifestRegistry se sigue en [#80] y conserva su
propia autorización. Las comprobaciones de FIA-033 reutilizan evidencia
sintética confirmada mediante lecturas.

[Issue FIA-033]: https://github.com/hack-cchc-2026/fojasia/issues/28
[ensayo Anvil]: ../../blockchain/docs/flow-fj0001.md
[PR #86]: https://github.com/hack-cchc-2026/fojasia/pull/86
[verificación autenticada de FJ-0001]: fia-025-integracion-y-reconciliacion.md#cierre-del-piloto-base
[recibo de la inscripción v1]: https://testnet.snowtrace.io/tx/0x3ba7b89f1aec3f13cb935633dcb530762a11e2ea1cb4eaab727abf74c044151e
[#80]: https://github.com/hack-cchc-2026/fojasia/issues/80
