# FIA-045 · Pauta de los dos ensayos con Core Wallet

Antes del [freeze], el equipo ejecuta dos recorridos de CN-00 con casos
sintéticos equivalentes y referencias independientes. Registrar la revisión
de frontend, API y agente que usa cada ensayo. El [guion CN-00] describe las
ocho capacidades P0, los documentos de prueba y la presentación de cinco minutos.

## Preparación del entorno

- Asignar cinco Core Wallet distintas a las funciones solicitante, fuente,
  receptora, revisora y verificadora. Confirmar que cada participante puede
  comprobar la red y el destino antes de autorizar una operación.
- Preparar expedientes y correlaciones independientes en el entorno de
  pruebas. Usar ejecuciones aisladas para rechazo y aprobación. El caso
  compartido FJ-0001 de Hetzner se usa para observar el recorrido publicado.
- Ejecutar `npm run test:flow` según la [guía de Anvil] y conservar su
  revisión y resultado. Registrar los contratos, las direcciones y los
  casos de denegación o repetición en la evidencia de ese entorno.
- Para Fuji C-Chain (43113), comprobar la [dirección y ABI] de
  DocumentRegistry 1.0.0. Verificar recibos existentes con el contrato de
  origen. Las escrituras y los contratos adicionales se ensayan cuando el
  equipo confirma la autorización y el descriptor de la instancia.

## Comprobaciones por ensayo

| Paso | Evidencia esperada |
| --- | --- |
| CN-00 y fuentes | Abrir CN-00 antes de Mis propiedades. SERVIU queda pendiente y el envío se bloquea cuando falta evidencia. Registrar cita, procedencia y abstención del agente. |
| Rechazo y controles | En una ejecución aislada, la revisión rechaza la entrega. Probar una operación de rol indebido, una repetición y una falla controlada, y registrar el estado tras cada intento. |
| Aprobación y recepción | En una ejecución aislada, la fuente entrega y la receptora acusa recibo. La revisora aprueba la versión y verifica la consistencia del manifiesto. |
| Verificación | La quinta wallet verifica el original, el alterado y el pendiente. Para una escritura autorizada, anotar chain ID, contrato, `txHash` y resultado del recibo. Para cada contrato adicional habilitado, registrar ABI, versión y resultado positivo y negativo. |
| Mis propiedades | Habilitar una vez, cerrar la pestaña y volver a entrar tras la revisión del servidor. Registrar monto y períodos simulados, próximo paso y un solo aviso tras repetir la revisión. |

## Registro de resultados

Completar una fila por comprobación y enlazar su evidencia en [FIA-045] y
[FIA-056]. Mantener las identidades y la relación entre personas y wallets
en el canal privado del equipo. Vincular los comprobantes por correlación
sintética y mantener las credenciales fuera de los adjuntos.

| Ensayo y hora de Chile | Responsable y rol | Git y entorno | Caso, versión y correlación | Esperado | Observado y estado | Evidencia |
| --- | --- | --- | --- | --- | --- | --- |
| 1 |  |  |  |  | Pendiente de ejecución |  |
| 2 |  |  |  |  | Pendiente de ejecución |  |

[FIA-045]: https://github.com/hack-cchc-2026/fojasia/issues/31
[FIA-056]: https://github.com/hack-cchc-2026/fojasia/issues/48
[freeze]: https://github.com/hack-cchc-2026/fojasia/issues/34
[guion CN-00]: fia-042-guion-cn00.md
[guía de Anvil]: ../blockchain/docs/flow-fj0001.md
[dirección y ABI]: ../blockchain/docs/fia-017-recibo-fuji.md
