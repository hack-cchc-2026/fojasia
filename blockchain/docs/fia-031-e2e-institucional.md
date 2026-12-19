# FIA-031 · Preparación de los dos E2E institucionales

Estos escenarios no se ejecutan en esta iteración. Usan el despliegue
institucional ya confirmado y referencias sintéticas distintas. El perfil
activo permanece `fuji-c-chain`. Cada escritura Fuji requerirá autorización
propia.

Fuente de direcciones y roles: descriptor canónico
`deployments/fuji-c-chain/fojasia-institutional/deployment.json`.

## Escenario de rechazo

Correlación prevista: `e2e-rejection-fj-0001-v1`

| Orden | Firmante | Operación | Evidencia esperada |
| --- | --- | --- | --- |
| 1 | Requester | `CaseRegistry.open` | `CaseOpened` |
| 2 | Source | `HandoffRegistry.deliver` | `Delivered` |
| 3 | Receiver | `HandoffRegistry.acknowledge` | `Acknowledged` |
| 4 | Reviewer | `ApprovalRegistry.decide(..., false, expiresAt)` | `Decided` con `approved=false` |
| 5 | Verifier | lecturas `getCase`, `getHandoff`, `decisions`, `isApproved` | caso abierto, decisión rechazada, `closedVersion=0` |

Sin registro en DocumentRegistry. Un `finalize` posterior debe revertir
`InvalidManifest`. Una segunda `decide` debe revertir `InvalidDecision`.

Presupuesto de escrituras: requester 1, source 1, receiver 1, reviewer 1.

## Escenario de aprobación con manifiesto final

Correlación prevista: `e2e-approval-fj-0001-v1`

| Orden | Firmante | Operación | Evidencia esperada |
| --- | --- | --- | --- |
| 1 | Requester | `CaseRegistry.open` | `CaseOpened` |
| 2 | Source | `HandoffRegistry.deliver` | `Delivered` con digest del documento sintético |
| 3 | Receiver | `HandoffRegistry.acknowledge` | `Acknowledged` |
| 4 | Reviewer | `ApprovalRegistry.decide(..., true, expiresAt)` | `Decided` vigente |
| 5 | Registrar | `DocumentRegistry.register` del documento | `DocumentRegistered` |
| 6 | Verifier / worker | `ManifestRegistry.manifestBytes` | preimagen v1 y SHA-256 |
| 7 | Registrar | `DocumentRegistry.register` del manifiesto | `DocumentRegistered` |
| 8 | Reviewer | `ManifestRegistry.finalize` | `ManifestClosed` y `CaseClosed` |
| 9 | Verifier | lecturas de cierre, `getHash` y `manifests` | caso cerrado, dos hashes coincidentes |

Presupuesto de escrituras: requester 1, source 1, receiver 1, reviewer 2,
registrar 2.

## Controles comunes

- Referencias `ev-<32 hex>` distintas por escenario y por tipo
  (`document_version`, `manifest`).
- No reutilizar `ev-66955dd66a355cb8e9023104f267e7ea` ni evidencias de
  FJ-0001.
- Verificar original `match`, copia alterada `mismatch` y recibo ausente
  `not_verifiable`.
- DocumentRegistry histórico permanece en `registrationCount=4`.
- Tope por transacción: 0.01 AVAX.

## Verificación contra los contratos

Las hipótesis de cuatro escrituras de rechazo y siete de aprobación coinciden
con las funciones públicas de los contratos. El rechazo usa `open`, `deliver`,
`acknowledge` y `decide(false)`. La aprobación añade `decide(true)`, dos
`DocumentRegistry.register` y `ManifestRegistry.finalize`. El manifiesto EVM
sale de `manifestBytes` y SHA-256, no del JSON local.

Los ensayos Anvil existentes de `test/flow.test.mjs` cubren rechazo,
`InvalidManifest`, aprobación vigente, misma versión y cierre. No se ejecutaron
en Fuji. #31 sigue abierto: faltan el recorrido P0, SERVIU, la alerta proactiva
y la deduplicación.

## Plan Fuji pendiente de autorización

Identificadores previstos, distintos del smoke y de FJ-0001 histórico:

| Campo | Rechazo | Aprobación |
| --- | --- | --- |
| `correlationId` | `e2e-rejection-fj-0001-v1` | `e2e-approval-fj-0001-v1` |
| `caseId` | `keccak256("e2e-rejection-fj-0001-v1/case")` | `keccak256("e2e-approval-fj-0001-v1/case")` |
| `handoffId` | `keccak256("e2e-rejection-fj-0001-v1/handoff")` | `keccak256("e2e-approval-fj-0001-v1/handoff")` |
| Documento | no se registra | referencia `ev-` nueva, digest SHA-256 del sintético |
| Manifiesto | no aplica | `manifestBytes` + SHA-256, referencia `ev-` distinta |

| Orden | Contrato | Método | Firmante | Resultado esperado |
| --- | --- | --- | --- | --- |
| R1 | CaseRegistry `0x5209348F7840cbde9d4FEACF12E71159E6D72128` | `open` | Requester | `CaseOpened`, `closedVersion=0` |
| R2 | HandoffRegistry `0x2d75dD7614c210b9F57086A36B682215d8fe8CF3` | `deliver` | Source | `Delivered` |
| R3 | HandoffRegistry | `acknowledge` | Receiver | `Acknowledged` |
| R4 | ApprovalRegistry `0xCBCE6aAD88522700057eF45C8824DB262fc36E76` | `decide(false)` | Reviewer | `Decided` rechazado; `finalize` revierte |
| A1–A4 | los mismos | `open`, `deliver`, `acknowledge`, `decide(true)` | Requester, Source, Receiver, Reviewer | aprobación vigente |
| A5 | DocumentRegistry `0x1235806bd3977D92Df0130518B16ED1478C19e80` | `register` | Registrar | hash del documento |
| A6 | DocumentRegistry | `register` | Registrar | hash del manifiesto EVM |
| A7 | ManifestRegistry `0xFd11F4ecc612800f119fBF82b8860217addfb18B` | `finalize` | Reviewer | `ManifestClosed` y `CaseClosed` |

Tope: 0.01 AVAX por transacción. Gas estimado en Anvil antes de autorizar Fuji.
Reconciliación: una transacción incierta se consulta por recibo antes de
reintentar. No se reutiliza nonce ni se reancla `ev-66955dd66a355cb8e9023104f267e7ea`.
El DocumentRegistry histórico permanece en `registrationCount=4`.

## Pendiente de autorización

Ejecución en Fuji, Core Wallet y registro de resultados en #31.
