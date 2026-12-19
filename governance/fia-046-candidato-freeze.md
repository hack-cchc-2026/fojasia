# FIA-046 · Candidato y pauta del freeze

**Corte previsto** · Sábado 19 de diciembre de 2026 a las 22:00 de Chile.
**Responsables** · Alejandro y Lorenzo. Esta pauta permite preparar y
registrar el corte cuando el equipo confirme la revisión del ensayo.

## Candidato de partida

Baseline técnico aceptado (19/12/2026): revisión
`7df03ebf789ad3de9056e779e637bf1d5326ba2e` tras fusionar el
[PR #159](https://github.com/hack-cchc-2026/fojasia/pull/159) (FIA-080-R4.3.1).
CI [50502254615](https://github.com/hack-cchc-2026/fojasia/actions/runs/50502254615)
y CD [50502357337](https://github.com/hack-cchc-2026/fojasia/actions/runs/50502357337)
confirmaron la publicación en Hetzner. Matriz definitiva:
[fia-034-freeze-candidate.md](../blockchain/docs/fia-034-freeze-candidate.md).
Guion demo: [fia-046-demo-script-5min.md](fia-046-demo-script-5min.md).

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

Ver [fia-046-recovery-plan.md](fia-046-recovery-plan.md). Si Fuji no
responde, mostrar **No verificable** y seguir con checklist y fuentes
rotuladas. Si el sitio no está disponible, usar el [launcher sintético local]
y rotular el entorno.

[Issue FIA-046]: https://github.com/hack-cchc-2026/fojasia/issues/34
[PR #89]: https://github.com/hack-cchc-2026/fojasia/pull/89
[CD aprobado]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50451116319
[guion de CN-00]: fia-042-guion-cn00.md
[Descriptor y ABI]: ../blockchain/docs/fia-017-recibo-fuji.md
[Anvil local]: ../blockchain/docs/flow-fj0001.md
[FIA-045]: https://github.com/hack-cchc-2026/fojasia/issues/31
[recorrido de Mis propiedades]: ../web/property-demo/README.md
[launcher sintético local]: ../web/property-demo/README.md#fia-053--demo-de-mis-propiedades
