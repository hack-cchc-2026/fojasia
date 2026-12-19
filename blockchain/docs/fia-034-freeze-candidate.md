# FIA-046 · Matriz candidata de freeze

Candidata para #34. No cierra #80, #31 ni #34 y no autoriza el merge de
PR #126 ni escrituras Fuji.

| Elemento | Estado |
| --- | --- |
| Commit estable de main | `d3297250f9e96a5dbdc49b5562aed7e2e8c4697e` |
| PR #123 | fusionado sobre `072eef66a51f746608e5aeecb5722b7d7b89dd63` |
| PR #126 candidato | `hack/issue-80-platform-institutional-r2`, pendiente de CI con base `main` |
| `activeProfile` | `fuji-c-chain` |
| ParticipantRegistry | `0x4EA3664EeE022d279b20F8EF100e192E6f881471` |
| HandoffRegistry | `0x2d75dD7614c210b9F57086A36B682215d8fe8CF3` |
| DocumentRegistry institucional | `0x1235806bd3977D92Df0130518B16ED1478C19e80` |
| CaseRegistry | `0x5209348F7840cbde9d4FEACF12E71159E6D72128` |
| ApprovalRegistry | `0xCBCE6aAD88522700057eF45C8824DB262fc36E76` |
| ManifestRegistry | `0xFd11F4ecc612800f119fBF82b8860217addfb18B` |
| DocumentRegistry histórico | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`, count 4, preservado |
| Smoke institucional | `0xf937f7dcdca9849d29f3f6618fc461b0f635ad12a0b7bbd1592ce1b3aaeb77ab`, count 1, match |
| Escenario Anvil de rechazo | observado: abierto, entregado, acusado, rechazado |
| Escenario Anvil de aprobación | observado: aprobado, documento, manifiesto y caso cerrado |
| E2E Fuji | preparado, no ejecutado; identificadores todavía sin registrar |
| Sitio publicado | no se publica desde esta autorización |

## Plan alternativo

Si #126 no entra al freeze, el piloto sigue con la demo histórica y el
smoke institucional ya confirmado:

- verificación histórica contra `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`;
- smoke institucional `ev-66955dd66a355cb8e9023104f267e7ea` como evidencia de
  infraestructura, separado del expediente CN-00;
- FJ-0001 permanece sin vinculación institucional inventada.

## Pendientes de #31

Recorrido P0, formulario SERVIU, alerta proactiva, deduplicación y las once
escrituras Fuji. El formulario SERVIU de la demo sigue en estado pendiente.
