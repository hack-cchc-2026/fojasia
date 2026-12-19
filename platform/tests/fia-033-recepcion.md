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

[Issue FIA-033]: https://github.com/hack-cchc-2026/fojasia/issues/28
[ensayo Anvil]: ../../blockchain/docs/flow-fj0001.md
