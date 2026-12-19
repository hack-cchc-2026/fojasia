# FIA-046 · Contratos, versiones y ABI

Fuente canónica:
`blockchain/deployments/fuji-c-chain/fojasia-institutional/deployment.json`

| Contrato | Dirección Fuji | contractVersion | abiVersion | ABI publicado |
| --- | --- | --- | --- | --- |
| ParticipantRegistry | `0x4EA3664EeE022d279b20F8EF100e192E6f881471` | fj-0001 | 1.0.0 | [ParticipantRegistry.json](../blockchain/deployments/fuji-c-chain/fojasia-institutional/abi/ParticipantRegistry.json) |
| HandoffRegistry | `0x2d75dD7614c210b9F57086A36B682215d8fe8CF3` | fj-0001 | 1.0.0 | [HandoffRegistry.json](../blockchain/deployments/fuji-c-chain/fojasia-institutional/abi/HandoffRegistry.json) |
| CaseRegistry | `0x5209348F7840cbde9d4FEACF12E71159E6D72128` | fj-0001 | 1.0.0 | [CaseRegistry.json](../blockchain/deployments/fuji-c-chain/fojasia-institutional/abi/CaseRegistry.json) |
| ApprovalRegistry | `0xCBCE6aAD88522700057eF45C8824DB262fc36E76` | fj-0001 | 1.0.0 | [ApprovalRegistry.json](../blockchain/deployments/fuji-c-chain/fojasia-institutional/abi/ApprovalRegistry.json) |
| ManifestRegistry | `0xFd11F4ecc612800f119fBF82b8860217addfb18B` | fj-0001 | 1.0.0 | [ManifestRegistry.json](../blockchain/deployments/fuji-c-chain/fojasia-institutional/abi/ManifestRegistry.json) |
| DocumentRegistry (institucional) | `0x1235806bd3977D92Df0130518B16ED1478C19e80` | 1.0.0 | 1.0.0 | [DocumentRegistry.json](../blockchain/deployments/fuji-c-chain/fojasia-institutional/abi/DocumentRegistry.json) |

## Histórico preservado

| Elemento | Valor |
| --- | --- |
| DocumentRegistry histórico | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c` |
| Registros on-chain observados | 4 |
| Uso en demo | Verificación de recibos del piloto contra origen histórico |

## Smoke de infraestructura

| Campo | Valor |
| --- | --- |
| evidence.reference | `ev-66955dd66a355cb8e9023104f267e7ea` |
| txHash | `0xf937f7dcdca9849d29f3f6618fc461b0f635ad12a0b7bbd1592ce1b3aaeb77ab` |
| Descriptor | [smoke-verification.json](../blockchain/deployments/fuji-c-chain/fojasia-institutional/smoke-verification.json) |

## Entornos de evidencia (público)

| Entorno | URL / comando | Qué acredita |
| --- | --- | --- |
| Producción CN-00 | https://fojasia.layontronic.com/ | Demo integrada P0 |
| API status | https://fojasia.layontronic.com/v1/cn-00/status | Revisión runtime, `participantOps` |
| Lectura institucional CLI | `node blockchain/src/observe-institutional.mjs` | Seis contratos, integridad |
| GitHub commit baseline | https://github.com/hack-cchc-2026/fojasia/commit/7df03ebf789ad3de9056e779e637bf1d5326ba2e | Código aceptado |
| CI | https://github.com/hack-cchc-2026/fojasia/actions/runs/50502254615 | Regresión UI |
| CD | https://github.com/hack-cchc-2026/fojasia/actions/runs/50502357337 | Publicación Hetzner |