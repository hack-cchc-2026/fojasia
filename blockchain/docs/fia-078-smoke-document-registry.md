# FIA-078 · Smoke test sintético de DocumentRegistry institucional

El registro sintético autorizado quedó confirmado en Fuji C-Chain 43113.
Esta nota publica solo evidencia sanitizada. No activa el perfil
institucional y no reancla evidencias históricas.

## Evidencia

| Campo | Valor |
| --- | --- |
| Commit de ejecución | `542c10d7be606f57d891d6ee855cba18ac8a6055` |
| Deployment ID | `df7306cd-020d-4e30-8161-09f74ec16ddb` |
| DocumentRegistry | `0x1235806bd3977D92Df0130518B16ED1478C19e80` |
| Registrar | `0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4` |
| TxHash | `0xf937f7dcdca9849d29f3f6618fc461b0f635ad12a0b7bbd1592ce1b3aaeb77ab` |
| Bloque | `62925735` |
| Block hash | `0xfb3f48c50c8e0bda4ba0b6e366f9d30aff57b24317d4cf1418c252d1d19e2fae` |
| Evidence ID | `ev-66955dd66a355cb8e9023104f267e7ea` |
| SHA-256 | `cb1eb478324659e5d071506abc64f97824f5a4f6db50600470e92d262e2c24bc` |
| ReferenceId | `0xfc08e712abc89dccdefb2971ce62866829a4507427a61e4dfa0cae8861865809` |

Archivos:

- [`smoke-register.json`](../deployments/fuji-c-chain/fojasia-institutional/smoke-register.json)
- [`smoke-verification.json`](../deployments/fuji-c-chain/fojasia-institutional/smoke-verification.json)

`verify` devolvió `match` con `receiptSuccessful`, `eventMatches` y
`readMatches`. `registrationCount` institucional = 1. El histórico
`0x80F5ec1E80f227438d490A22c522aC94c1Ed086c` conserva `registrationCount` = 4.
`activeProfile` permanece `fuji-c-chain`.

## Criterios de #78 cubiertos

- Fuente, commit, ABI/bytecode, HTTPS y 43113 verificados.
- Seis contratos con código, recibo canónico, roles, dependencias y finalizador.
- Descriptor público y ABI publicados.
- Histórico y journal de origen preservados; perfil activo sin cambio.
- Registro y lectura sintéticos del DocumentRegistry nuevo; rechazo
  `Unauthorized` simulado para un firmante indebido.

Los ensayos E2E quedan en #31. La adopción de Platform queda en #80.
