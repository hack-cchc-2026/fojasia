# FIA-017 · Despliegue histórico de DocumentRegistry en Fuji

| Campo | Evidencia |
| --- | --- |
| Red | Avalanche Fuji C-Chain, 43113 |
| Contrato y ABI | DocumentRegistry 1.0.0, [artefacto de FojasIA] idéntico al del PR de origen |
| Dirección | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c` |
| Transacción de despliegue | `0x8ed32eea136d98c8f9c8c3e0479518e58cf4319c04eaac3be50ac6d89ac6524c` |
| Recibo | Exitoso, bloque 61999592, [descriptor y recibo de origen] |
| Revisión de origen | [PR blockchain #6] fusionado como `324630cbf20dd1693bfa4116d7e0e363060a42b2` |

El 19/12/2026 se leyó el recibo desde el RPC público de Fuji y se confirmó
el estado exitoso, la dirección, el número y la huella del bloque. El comando
de comprobación del gateway validó contrato y red. Un proceso independiente
verificó el [registro sintético] como `match` y la API de Hetzner verificó el
documento y el manifiesto de prueba de FJ-0001 en ese contrato.

El código y las pruebas se incorporaron a FojasIA mediante el [PR #42].
La [validación de origen] conserva las pruebas de compilación, EVM y el
ensayo de registro y consulta. La revalidación del 19/12 fue de lectura.
Este contrato es la instancia histórica del piloto. Cualquier ampliación
institucional tiene su propia autorización y descriptor.

[Issue FIA-017]: https://github.com/hack-cchc-2026/fojasia/issues/9
[artefacto de FojasIA]: ../artifacts/DocumentRegistry.json
[descriptor y recibo de origen]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/evidence/fuji-run-2026-12-03/deployment.json
[PR blockchain #6]: https://github.com/Grupo-CChdC/cchdc-blockchain/pull/6
[registro sintético]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/evidence/fuji-run-2026-12-03/registration.json
[validación de origen]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/validation-2026-12-03.md
[PR #42]: https://github.com/hack-cchc-2026/fojasia/pull/42
