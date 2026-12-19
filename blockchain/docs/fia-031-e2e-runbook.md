# FIA-031 · Procedimiento operativo E2E Fuji

Este documento prepara la ejecución. No es una autorización del CTO.
No firma, no transmite y no usa el Owner
`0xb629DC2F437108C7950fD811b11ad2269F902A2B`.

Los identificadores, digest, ABI, roles y descriptores salen de
`blockchain/docs/fia-031-e2e-institucional.md`. No se modifican en este
procedimiento.

Preflight de solo lectura en Fuji: alcance `single-block`, integridad
`matched`, `activeProfile=fuji-c-chain`. Matriz de freeze y distinción
Anvil/Fuji: [fia-034-freeze-candidate.md](fia-034-freeze-candidate.md).

## Preflight

| Control | Resultado |
| --- | --- |
| Chain ID | 43113 |
| Owner | `0xb629DC2F437108C7950fD811b11ad2269F902A2B` |
| Registrar | `0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4` |
| Roles requester, source, receiver, reviewer, verifier | habilitados |
| Organizaciones requester, source, recipient | registradas |
| DocumentRegistry institucional | `registrationCount=1` |
| DocumentRegistry histórico | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`, count histórico 4 |
| Smoke | `0xf937f7dcdca9849d29f3f6618fc461b0f635ad12a0b7bbd1592ce1b3aaeb77ab` · match |
| Caso y handoff de rechazo | no registrados |
| Caso y handoff de aprobación | no registrados |
| Gas price observado | 160 wei |

Saldos de prueba observados:

| Firmante | Saldo AVAX | Escrituras | Comisión estimada |
| --- | --- | --- | --- |
| Requester | 0.500000000000000000 | R1, A1 | 49399040 wei |
| Source | 0.500000000000000000 | R2, A2 | 74331520 wei |
| Receiver | 0.999999999996283000 | R3, A3 | 21559040 wei |
| Reviewer | 0.899999999996640000 | R4, A4, A7 | 73503200 wei |
| Verifier | 0.972399999681561400 | ninguna | 0 |
| Registrar | 0.124999999946551710 | A5, A6 | 24177280 wei |

El agregado estimado de las once escrituras es `242970080` wei,
aproximadamente `0.000000000243` AVAX. El máximo propuesto para la
autorización posterior es **0.11 AVAX** de prueba, con tope de 0.01 AVAX
por transacción. Antes de cada firma se vuelve a leer `eth_gasPrice` y
`eth_estimateGas` en solo lectura. Si la comisión estimada supera 0.01 AVAX
en una operación, o 0.11 AVAX en el conjunto, se detiene.

## Guía por integrante

Cada persona usa solo su custodia. No se intercambian claves privadas.

1. Requester firma R1 y, después de conciliar R1–R4, firma A1.
2. Source firma R2 y después A2.
3. Receiver firma R3 y después A3.
4. Reviewer firma R4 con `approved=false`. Después de A1–A3 firma A4 con
   `approved=true` y `expiresAt = block.timestamp + 86400`. Firma A7 solo
   después de A5 y A6 confirmadas.
5. Verifier no firma. Lee `getCase`, `getHandoff`, `decisions`,
   `isApproved`, `getHash` y `manifests` en el mismo bloque de observación.
6. Registrar prepara A5 y A6 con
   `POST /v1/cn-00/institutional/registrar/prepare` antes de firmar.
   Esa preparación reserva presupuesto y no autoriza escrituras Fuji.
   Después firma con el gateway y un journal aislado nuevo. No reutiliza
   el journal del despliegue ni el del smoke. A6 usa el digest
   `SHA-256(manifestBytes)` leído de Fuji, no el digest de Anvil. El
   ingest posterior exige la reserva, el nonce reservado y la identidad
   del Registrar.

## Conciliación y registro

Para cada transacción:

1. Registrar localmente firmante, método, nonce y hash previsto.
2. Si el envío queda incierto, consultar `eth_getTransactionReceipt` por ese
   hash antes de cualquier reintento.
3. No reutilizar nonce, no rebroadcast automático y no volver a firmar el
   mismo intento.
4. Conservar un registro sanitizado: `txHash`, número de bloque, hash de
   bloque, índice del evento y estado del recibo. Sin claves, sin raw
   transaction y sin URL con credenciales.

No se marca ninguna vinculación de expediente como confirmada hasta que
exista esa evidencia.

## Matriz de evidencia R4.3

| Capa | Estado |
| --- | --- |
| Pruebas locales G01–G03, SQLite y FastAPI | ejecutadas en esta preparación |
| Anvil R1–R4 y A1–A7 con wallets sintéticas | ejecutadas; gateway real de Anvil |
| Lecturas Fuji de los seis contratos | ejecutadas; solo observación |
| Escrituras Fuji | no ejecutadas |
| `planHash` | `3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527` |
| `activeProfile` | `fuji-c-chain` |
| `fuji_writes_enabled()` | falso |

## Pendiente

Autorización del CTO, firma individual y registro de resultados en #31.
La preparación R4.3 no sustituye esa autorización.
