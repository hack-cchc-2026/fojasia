# FIA-031 · Preparación de los dos E2E institucionales

Estos escenarios no se ejecutan en esta iteración. Usan el despliegue
institucional ya confirmado y referencias sintéticas distintas. El perfil
activo permanece `fuji-c-chain`. Cada escritura Fuji requerirá autorización
propia. Esta preparación no reutiliza la autorización de despliegue ni la
del smoke `ev-66955dd66a355cb8e9023104f267e7ea`.

Fuente de direcciones y roles: descriptor canónico
`deployments/fuji-c-chain/fojasia-institutional/deployment.json`.

El E2E blockchain de once escrituras queda separado de los criterios
funcionales todavía abiertos en #31: recorrido P0, SERVIU, alerta proactiva
y deduplicación.

## Participación de wallets

Cada integrante firma únicamente con la custodia de su propia wallet.
No se recopilan claves privadas, keystores ni contraseñas de los cinco
participantes ni del registrar.

| Rol | Wallet | Custodia |
| --- | --- | --- |
| Requester | `0x14099E209BA3De3bCf7D22E87F87314513ae0a86` | integrante Requester |
| Source | `0xFa282107229Dcb94Acb913cC1d4e0442734F4c23` | integrante Source |
| Receiver | `0x7bef022Aa82B252f863d3072266def58D54D29bF` | integrante Receiver |
| Reviewer | `0x918263ab70a889540DD8d0B7c841d5f7b56d42C5` | integrante Reviewer |
| Verifier | `0xD84228dAC7635B57c9543955014eb61976EABcF5` | solo lecturas |
| Registrar | `0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4` | custodia del registrar institucional |

Verifier no envía transacciones. El owner `0xb629DC2F437108C7950fD811b11ad2269F902A2B`
no participa en estas once escrituras.

## Identificadores exactos

| Campo | Rechazo | Aprobación |
| --- | --- | --- |
| `correlationId` | `e2e-rejection-fj-0001-v1` | `e2e-approval-fj-0001-v1` |
| `caseId` | `0xd23db4b7f929ebb6a5ab2e484c76ba6821a78c57dffa0d4d967c1dbd9cd1d71b` | `0xe9b350e320a3ce5d62a9171873b0b51049f4eb1cd7e83bb68c2f15c6e22eea89` |
| `handoffId` | `0x3e35e6553fc3dcfd0b2692a01cd4e58cf5b31c0f267d70ad2c1650f62787775f` | `0xb175e3e33d342d8204a09867838923355267a477566daff56ff069f4a4d4f42f` |
| Documento | `ev-311d6dbabf7f97a346c6d2ee0a2fa896` | `ev-c383b305afe0d37d10d3f9b7abdc6300` |
| `referenceId` documental | `0xbda88dc87a3a2193cb6f27e8469fddd437614c191f8e72fee168e2b24c78bbc8` | `0x2bd9fe93b0c5c7c70856dfe3731c44a33b6d45043938fd0a41ec8e89cba9f569` |
| SHA-256 documental | `28eb11067cdffae5b983d5067f204eec7d33fa3cd2e706a314b8729604ef0803` | `24a1d0334c65e2b11f1c2cbd25f73844bf62fa0f1fe1a60ddb04454b050d252f` |
| Manifiesto | no aplica | `ev-c1b28912e337fb889e04c684b6fc966a` |
| `referenceId` manifiesto | no aplica | `0xceefe1f21b2f59e8bab7efbe62982bd460995bd23a7dfed58d67a7a9be50b018` |

Documento de aprobación, sintético:

`FIA-080-R3 / documento sintetico E2E institucional / no reutilizar smoke`

Documento de rechazo, sintético y no registrado:

`FIA-080-R3 / documento sintetico E2E rechazo / no registrar`

`caseId = keccak256("<correlationId>/case")`.
`handoffId = keccak256("<correlationId>/handoff")`.
`referenceId = keccak256("fojasia:1:<kind>:<reference>")`.

Ninguno de estos valores coincide con FJ-0001 histórico ni con el smoke.

## Parámetros ABI

Organizaciones:

- requester `0xe5ef6052e6d155b5ec501fcee8698bd79c3410976f57b1161c79fc0e7c1b7d25`
- source `0x0ccafaebac970729b4c95701e3bf155f667eea5525f0bfd1b9a75b527b2513b5`
- recipient `0x13724e82008cd4aef08fbb12602c0e0ed2ebbaec43d9bbee38250fc67c418ce4`

Versión de ambos escenarios: `1`.

`expiresAt` se calcula en el momento autorizado como
`block.timestamp + 86400`. No se congela un timestamp de esta preparación.

El digest del manifiesto **no** se toma del JSON local ni de Anvil.
Verifier llama `ManifestRegistry.manifestBytes(handoffId, referenceId)`
contra Fuji y calcula `SHA-256` de esa preimagen. `manifestBytes` incluye
`chainId`, la dirección de ManifestRegistry y la de DocumentRegistry
institucional, por lo que el digest Anvil no es reutilizable.

## Escenario de rechazo · 4 escrituras

| Orden | Firmante | Contrato | Método | Gas Anvil | Límite |
| --- | --- | --- | --- | --- | --- |
| R1 | Requester | CaseRegistry `0x5209348F7840cbde9d4FEACF12E71159E6D72128` | `open(caseId, requester, source, recipient)` | 128644 | 154372 |
| R2 | Source | HandoffRegistry `0x2d75dD7614c210b9F57086A36B682215d8fe8CF3` | `deliver(handoffId, caseId, 1, source, recipient, referenceId, digest)` | 193572 | 232286 |
| R3 | Receiver | HandoffRegistry | `acknowledge(handoffId)` | 56144 | 67372 |
| R4 | Reviewer | ApprovalRegistry `0xCBCE6aAD88522700057eF45C8824DB262fc36E76` | `decide(handoffId, false, expiresAt)` | 89741 | 107689 |

Evidencia posterior esperada: caso abierto, handoff acusado, decisión
rechazada, `closedVersion=0`, manifiesto inexistente. Sin registro en
DocumentRegistry. Un `finalize` posterior debe revertir `InvalidManifest`.
Una segunda `decide` debe revertir `InvalidDecision`.

## Escenario de aprobación · 7 escrituras

| Orden | Firmante | Contrato | Método | Gas Anvil | Límite |
| --- | --- | --- | --- | --- | --- |
| A1 | Requester | CaseRegistry | `open(...)` | 128644 | 154372 |
| A2 | Source | HandoffRegistry | `deliver(...)` | 193572 | 232286 |
| A3 | Receiver | HandoffRegistry | `acknowledge(handoffId)` | 56144 | 67372 |
| A4 | Reviewer | ApprovalRegistry | `decide(handoffId, true, expiresAt)` | 89753 | 107703 |
| A5 | Registrar | DocumentRegistry `0x1235806bd3977D92Df0130518B16ED1478C19e80` | `register(referenceId, 1, digest)` | 71518 | 85821 |
| A6 | Registrar | DocumentRegistry | `register(manifestReferenceId, 1, manifestDigest)` | 54406 | 65287 |
| A7 | Reviewer | ManifestRegistry `0xFd11F4ecc612800f119fBF82b8860217addfb18B` | `finalize(caseId, 1, handoffId, manifestReferenceId)` | 203336 | 244003 |

A6 solo ocurre después de leer `manifestBytes` en Fuji. A7 solo ocurre
después de confirmar A5 y A6.

Evidencia posterior esperada: caso cerrado, handoff acusado, aprobación
vigente, dos hashes coincidentes y manifiesto confirmado.

## Secuencia, reconciliación y límites

1. Preflight de solo lectura: chain 43113, codeHash, owner, registrar,
   roles, dependencias y `registrationCount` institucional `1` / histórico `4`.
2. Ejecutar R1→R4. Verifier lee `getCase`, `getHandoff`, `decisions`, `isApproved`.
3. Ejecutar A1→A5. Verifier lee el hash documental.
4. Verifier calcula `manifestBytes` y el SHA-256.
5. Ejecutar A6→A7. Verifier lee cierre, `getHash` y `manifests`.
6. Confirmar que el smoke y el registro histórico no cambiaron.

Cada transacción se reconcilia por hash: si el envío queda incierto, se
consulta el recibo antes de cualquier reintento. No se reutiliza nonce, no
se rebroadcast automático y no se firma de nuevo el mismo intento.

Tope: 0.01 AVAX por transacción. Los límites de gas son la estimación Anvil
más un 20 %. Antes de Fuji se repetirá `eth_estimateGas` en solo lectura
sobre el estado real.

## Controles comunes

- Verificar original `match`, copia alterada `mismatch` y recibo ausente
  `not_verifiable`.
- DocumentRegistry histórico permanece en `registrationCount=4`.
- El smoke institucional permanece en
  `0xf937f7dcdca9849d29f3f6618fc461b0f635ad12a0b7bbd1592ce1b3aaeb77ab`.
- `activeProfile` permanece `fuji-c-chain`.

## Pendiente de autorización

Ejecución en Fuji, firma por custodia individual y registro de resultados
en #31. Esta iteración no envía transacciones.
