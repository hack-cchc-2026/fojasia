# FIA-018 · Gateway histórico y conciliación en Fuji

El hito del 15/12 se ensayó en Fuji C-Chain 43113 el 03/12/2026. El
[PR de origen #6] está fusionado como `324630cbf20dd1693bfa4116d7e0e363060a42b2`.
El gateway y el contrato se incorporaron a FojasIA en el [PR #42].

| Comprobación | Resultado |
| --- | --- |
| Registro sintético con el DocumentRegistry 1.0.0 de origen | [Recibo y evento][registro] confirmados. Un proceso independiente leyó la misma huella. |
| Diferencia de copia | La [copia alterada][alterada] devolvió `mismatch`. |
| Una respuesta HTTP perdida después de la aceptación | El gateway conservó estado `uncertain`; el siguiente proceso concilió a `confirmed` con la misma red, contrato y `txHash`. El [registro de la ejecución][conciliacion] conserva una sola llamada de envío y el mismo contador después del reintento. |
| Verificación después de cambiar el perfil activo | La lectura del [recibo conciliado][timeout] volvió al Fuji de origen. El perfil activo alternativo era un fixture inaccesible del ensayo. |

El 19/12/2026 el gateway de FojasIA consultó ambos recibos del hito y
devolvió `match` en la red 43113. La segunda lectura usó los [perfiles del
ensayo histórico][perfiles]. En la VM de Hetzner el mismo gateway verificó
los recibos de la inscripción y el manifiesto de FJ-0001 en DocumentRegistry
`0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`. Esta validación fue de lectura.

El hito documentado corresponde a DocumentRegistry y Fuji. Los contratos
adicionales y los ensayos con Core Wallet tienen gates propios.

[Issue FIA-018]: https://github.com/hack-cchc-2026/fojasia/issues/12
[PR de origen #6]: https://github.com/Grupo-CChdC/cchdc-blockchain/pull/6
[PR #42]: https://github.com/hack-cchc-2026/fojasia/pull/42
[registro]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/evidence/fuji-run-2026-12-03/registration.json
[alterada]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/evidence/fuji-run-2026-12-03/mismatch-verification.json
[conciliacion]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/evidence/fuji-run-2026-12-03/timeout-reconciliation.json
[timeout]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/evidence/fuji-run-2026-12-03/timeout-registration.json
[perfiles]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/evidence/fuji-run-2026-12-03/changed-profiles.json
