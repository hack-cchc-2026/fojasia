# FIA-078 · Descriptores del despliegue institucional en Fuji

El despliegue institucional de seis contratos quedó confirmado en Avalanche
Fuji C-Chain 43113. Esta nota publica solo evidencia sanitizada. No activa el
perfil institucional, no autoriza registros nuevos y no sustituye el
DocumentRegistry histórico.

## Origen

| Campo | Valor |
| --- | --- |
| Issue | [#78](https://github.com/hack-cchc-2026/fojasia/issues/78) |
| Commit de despliegue | `97e8fd86718799828e286bd1378873d749e323a7` |
| Deployment ID | `df7306cd-020d-4e30-8161-09f74ec16ddb` |
| Perfil de destino | `fuji-fojasia-institutional` |
| Perfil activo | `fuji-c-chain` |
| planHash | `76f1f46c34603c0a7c82e63ff9dc9a7d5ad4642d618dfd5420b519bf95109d33` |
| artifactHash | `3105836bd4159aa351f3d710c6745b7ecd21fad0c9ac30207fffc8374c9f2414` |

Descriptores publicados:

- [`deployment.json`](../deployments/fuji-c-chain/fojasia-institutional/deployment.json)
- [`document-registry.json`](../deployments/fuji-c-chain/fojasia-institutional/document-registry.json)
- [`verification.json`](../deployments/fuji-c-chain/fojasia-institutional/verification.json)
- ABI en [`abi/`](../deployments/fuji-c-chain/fojasia-institutional/abi/)

## Contratos

| Contrato | Dirección | codeHash |
| --- | --- | --- |
| ParticipantRegistry | `0x4EA3664EeE022d279b20F8EF100e192E6f881471` | `0x2f56ca7937c828e0079a9a0aa2cc47805945da83edba16b486ad10de9b53fe0c` |
| HandoffRegistry | `0x2d75dD7614c210b9F57086A36B682215d8fe8CF3` | `0x941a2035a0174a39a7a3aeec1484f489f0c0d5aa9c088be453daaf4396a4c8a7` |
| DocumentRegistry | `0x1235806bd3977D92Df0130518B16ED1478C19e80` | `0xd969213d73ed89e45bfd6fdb156920af4b1607480f81416065c62815ba2e1afb` |
| CaseRegistry | `0x5209348F7840cbde9d4FEACF12E71159E6D72128` | `0x71f24315a1cbb80bc3678921d8cd12805cd5941a788d065892917c0eee030db8` |
| ApprovalRegistry | `0xCBCE6aAD88522700057eF45C8824DB262fc36E76` | `0xaa359fe9fec210f1192acc3fc0f18fec6b100715c1ba31b0cf25d157cea32630` |
| ManifestRegistry | `0xFd11F4ecc612800f119fBF82b8860217addfb18B` | `0x47ef1a7b34e9e4c6571999db8ce47f691e1f5efd7f3121e7fd2624f7d35c2bb5` |

Owner / admin: `0xb629DC2F437108C7950fD811b11ad2269F902A2B`  
Registrar nuevo: `0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4`  
`CaseRegistry.finalizer` = ManifestRegistry.

El DocumentRegistry histórico `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`
conserva su registrar `0x862b325d19d2747D4A5DFE1457BBa8F76F644541` y el mismo
codeHash de versión 1.0.0. Sigue siendo el origen de las evidencias ya
confirmadas y de la plataforma publicada.

## Verificación de solo lectura

Sobre el RPC HTTPS público de Fuji se comprobaron:

- chain ID 43113
- 15 recibos con `status = 0x1`, bloque canónico, remitente, nonce y `txHash`
- código desplegado de los seis contratos y los seis codeHash publicados
- admin, registrar, tres organizaciones opacas y cinco roles
- dependencias entre contratos
- finalizador único igual a ManifestRegistry

La verificación no firmó, no retransmitió y no abrió el journal privado.

## Recuperación tras discrepancia temporal de recibo canónico

Durante la confirmación, un recibo dejó de coincidir de forma temporal con el
bloque canónico (`RECEIPT_NOT_CANONICAL`). El procedimiento no redesplegó, no
desbloqueó wallets y no retransmitió. `resume` concilió en modo de solo
lectura: `signed=false`, `broadcast=false`, `unlocked=false`, 15 operaciones
confirmadas. El `deploy.json` sanitizado y el `resume.json` posterior coinciden
en `txHash` y `blockHash`. La lectura posterior confirma que los 15 recibos
son canónicos.

## Smoke test sintético

El registro `ev-66955dd66a355cb8e9023104f267e7ea` quedó confirmado. Ver
[fia-078-smoke-document-registry.md](fia-078-smoke-document-registry.md).

## Pendiente

- Activación del perfil `fuji-fojasia-institutional`
- Adopción de Platform en #80, en modo lectura y sin cambiar el perfil activo
- Ensayos E2E de #31, con autorización separada

Relacionado: [#77](https://github.com/hack-cchc-2026/fojasia/issues/77),
[#21](https://github.com/hack-cchc-2026/fojasia/issues/21),
[#22](https://github.com/hack-cchc-2026/fojasia/issues/22),
[#25](https://github.com/hack-cchc-2026/fojasia/issues/25),
[#28](https://github.com/hack-cchc-2026/fojasia/issues/28).
