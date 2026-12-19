# FIA-046 · Candidato y pauta del freeze

**Corte previsto** · Sábado 19 de diciembre de 2026 a las 22:00 de Chile.
**Responsables** · Alejandro y Lorenzo. Esta pauta permite preparar y
registrar el corte cuando el equipo confirme la revisión del ensayo.

## Candidato de partida

El [PR #89] dejó frontend, API y agente en la revisión
`95a7ab5affe23d5f2e16bceda3ccf773e7a7a68b`. El [CD aprobado] y los registros
de Hetzner confirmaron esa publicación. Chromium verificó la recepción y el
recibo Fuji del documento, y dos roles leyeron el mismo historial. El
[guion de CN-00] describe el recorrido y su contingencia. Si el equipo
elige una revisión posterior, registrar y ensayar el nuevo SHA en el corte.

| Evidencia | Entorno y límite |
| --- | --- |
| Expediente FJ-0001, API, agente y frontend autenticado | Hetzner. El checklist conserva SERVIU y Entrega pendiente. |
| DocumentRegistry histórico 1.0.0, Fuji C-Chain 43113 | [Descriptor y ABI] de origen. Los recibos ya confirmados se leen en su contrato de origen. |
| Postas, roles y dos cierres del ensayo EVM | [Anvil local], con direcciones de prueba. Los recibos de ese ensayo pertenecen a su instancia local. |
| Mis propiedades | Aviso simulado que se recupera al entrar. El seguimiento se ejecuta en el servidor. |

## Pauta para registrar a las 22:00

- [ ] Fijar el commit y el PR del frontend, las revisiones de API y agente,
  los enlaces de Actions y la comprobación por HTTPS. Anotar la hora de
  Chile y a las personas que confirman el corte.
- [ ] Adjuntar la evidencia de ambos recorridos de [FIA-045]. Registrar por
  separado las pruebas con Core Wallet, Anvil y las lecturas de Fuji.
- [ ] Dejar a mano el [guion de CN-00], el [recorrido de Mis propiedades] y
  los archivos sintéticos. Confirmar los roles de presentación y el manejo
  de credenciales mediante el canal privado del equipo.
- [ ] Registrar las dependencias pendientes en el corte. Incluir corpus
  aprobado, revisión conjunta, fuentes institucionales acreditadas y la
  ampliación de contratos solo con sus propias autorizaciones y evidencia.

## Contingencia del ensayo

Si Fuji no responde, mostrar **No verificable**, explicar la red de origen
y seguir con el expediente y el checklist. Si el sitio no está disponible,
usar el [launcher sintético local] y rotular su entorno. El material de
respaldo conserva el recorrido, la alerta programada y los documentos de
prueba. Verificar el portal público y el pie de página antes de retomar el
ensayo integrado.

[Issue FIA-046]: https://github.com/hack-cchc-2026/fojasia/issues/34
[PR #89]: https://github.com/hack-cchc-2026/fojasia/pull/89
[CD aprobado]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50451116319
[guion de CN-00]: fia-042-guion-cn00.md
[Descriptor y ABI]: ../blockchain/docs/fia-017-recibo-fuji.md
[Anvil local]: ../blockchain/docs/flow-fj0001.md
[FIA-045]: https://github.com/hack-cchc-2026/fojasia/issues/31
[recorrido de Mis propiedades]: ../web/property-demo/README.md
[launcher sintético local]: ../web/property-demo/README.md#fia-053--demo-de-mis-propiedades
