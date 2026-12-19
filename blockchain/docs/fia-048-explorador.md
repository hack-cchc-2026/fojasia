# FIA-048 · Evaluación de un explorador dedicado

En CN-00 se consultan la red Fuji 43113, el contrato DocumentRegistry, la
transacción y el bloque desde el expediente. El backend verifica el recibo
y su evento contra la huella del manifiesto. La interfaz enlaza la
transacción en [SnowTrace Fuji]. El [explorador de Avalanche Fuji] ofrece
otra forma pública de buscar por transacción, dirección o bloque.

| Opción | Valor para el piloto | Mantenimiento |
| --- | --- | --- |
| Enlace a la transacción pública | Permite inspeccionar el recibo durante la demo. La verificación de FojasIA funciona desde la vista del expediente. | Mantener la red y el enlace del recibo de origen. |
| Explorador dedicado al expediente | Permitiría filtrar postas y versiones y consultar la evidencia desde una sola vista autenticada. | Requeriría indexar eventos, conservar la relación con cada versión, controlar acceso y distinguir datos pendientes de confirmaciones. |

La decisión para el recorrido de la hackatón es mantener el enlace público
y diferir la vista dedicada. El [ensayo de aprobación y evidencia en
Hetzner] confirmó que se puede resolver la comprobación P0 en el expediente.
Revisar la vista dedicada si el piloto requiere búsquedas entre expedientes
o auditoría de múltiples contratos. La integridad de una copia se verifica
contra su recibo de origen. La certificación jurídica corresponde a otros
controles y actores.

[Issue FIA-048]: https://github.com/hack-cchc-2026/fojasia/issues/35
[SnowTrace Fuji]: https://testnet.snowtrace.io/
[explorador de Avalanche Fuji]: https://build.avax.network/explorer/fuji/c-chain
[ensayo de aprobación y evidencia en Hetzner]: https://github.com/hack-cchc-2026/fojasia/issues/32#issuecomment-7861282960
