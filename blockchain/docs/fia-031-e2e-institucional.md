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

## Pendiente de autorización

Ejecución en Fuji, Core Wallet y registro de resultados en #31.
