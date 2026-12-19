# FIA-044 · Control de avance del sábado

Preparación para el cierre del 19 de diciembre de 2026 en Chile. El
[inventario de partida] conserva las revisiones PRE y el prototipo autónomo.
El equipo confirma la hora de presentación y la revisión del [freeze] al
cerrar el control.

| Entrega | Avance desde la línea base | Evidencia y pendiente |
| --- | --- | --- |
| CN-00 y publicación | El HTML autónomo dio paso al expediente FJ-0001 con ocho etapas, API, PostgreSQL y agente en Hetzner. El CD registra PR y revisiones publicadas. | [Stack y publicación]. El guion permanece pendiente de revisión conjunta. |
| Checklist y aprobación | SERVIU está pendiente, la entrega se bloquea si falta evidencia y la interfaz muestra el rechazo y su versión en el historial. La propuesta del agente puede citar o pedir revisión. | [Rechazo y control por rol] · [Citas y abstención]. Queda la aprobación del corpus y el ensayo del equipo. |
| Mis propiedades | El seguimiento del servidor usa dos avalúos sintéticos programados. Al reabrir se muestra el aviso único, con período y próximo paso. | [Recorrido FIA-053] · [Prueba FIA-052]. La escena del sábado se registra con hora y revisión en FIA-045. |
| Fuentes institucionales | Las lecturas asistidas están rotuladas con procedencia. El canal privado para SII y TGR se entrega y acredita en FIA-054. CBR conserva intervención manual y SERVIU queda pendiente. | [Servicio y predio autorizado]. Vincular los resultados sanitizados cuando el equipo los confirme. |

## Contratos y entorno de evidencia

| Componente | Evidencia disponible | Pendiente |
| --- | --- | --- |
| DocumentRegistry 1.0.0, Fuji C-Chain 43113 | Lectura de recibos históricos en el contrato de origen, para la inscripción y su versión. El guion muestra original, alterado y contingencia No verificable. [Verificación Fuji] | Presentar el resultado reproducido por el equipo con la revisión de corte. |
| ParticipantRegistry y HandoffRegistry, Anvil | Cinco cuentas de rol de prueba, entrega y acuse, con controles por organización. [Ensayo EVM] | Despliegue de Fuji y wallets del equipo, según sus autorizaciones. |
| CaseRegistry y ApprovalRegistry, Anvil | Apertura, aprobación, rechazo, versión y vigencia sobre postas sintéticas. [Ensayo EVM] | Reconciliar recibos y comprobar las postas con los roles del ensayo de equipo. |
| ManifestRegistry, Anvil | Dos cierres verificados con casos y referencias independientes. [Ensayo EVM] | El cierre extendido del piloto depende del descriptor y del despliegue de Fuji autorizado. |

## Acta del control

- [ ] Hora de presentación en Chile, responsables y revisión del freeze.
- [ ] Resultado de las ocho etapas de [CN-00] y del aviso de Mis propiedades.
- [ ] Comprobantes de los dos [ensayos con Core Wallet], con red y entorno.
- [ ] Incidencias, tareas abiertas, responsable y siguiente paso por tarea.

[FIA-044]: https://github.com/hack-cchc-2026/fojasia/issues/30
[inventario de partida]: baseline-hack-2026-12-18.md
[freeze]: fia-046-candidato-freeze.md
[Stack y publicación]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50451116319
[Rechazo y control por rol]: ../platform/tests/fia-041-hetzner.md
[Citas y abstención]: https://github.com/hack-cchc-2026/fojasia/pull/72
[Recorrido FIA-053]: ../web/property-demo/README.md
[Prueba FIA-052]: ../property_tracking/README.md
[Servicio y predio autorizado]: https://github.com/hack-cchc-2026/fojasia/issues/93
[Verificación Fuji]: ../platform/tests/fia-033-recepcion.md
[Ensayo EVM]: ../blockchain/docs/flow-fj0001.md
[CN-00]: fia-042-guion-cn00.md
[ensayos con Core Wallet]: fia-045-ensayos-core-wallet.md
