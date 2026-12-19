# Contrato de integración Platform · despliegue institucional Fuji

Este contrato describe cómo Platform puede leer el despliegue institucional.
No modifica el frontend, no activa `fuji-fojasia-institutional` y no autoriza
escrituras. El sitio publicado sigue usando el DocumentRegistry histórico
`0x80F5ec1E80f227438d490A22c522aC94c1Ed086c` y el perfil `fuji-c-chain`.

Fuente de verdad: [`deployment.json`](../deployments/fuji-c-chain/fojasia-institutional/deployment.json).
Las lecturas usan RPC HTTPS, chain ID 43113 y `eth_call`. Una lectura no
requiere wallet.

## Interfaces y direcciones

| Interfaz | Dirección | Dependencia |
| --- | --- | --- |
| ParticipantRegistry | `0x4EA3664EeE022d279b20F8EF100e192E6f881471` | `admin` = Owner |
| HandoffRegistry | `0x2d75dD7614c210b9F57086A36B682215d8fe8CF3` | `participants` |
| DocumentRegistry 1.0.0 | `0x1235806bd3977D92Df0130518B16ED1478C19e80` | `registrar` nuevo |
| CaseRegistry | `0x5209348F7840cbde9d4FEACF12E71159E6D72128` | `participants`, `finalizer` |
| ApprovalRegistry | `0xCBCE6aAD88522700057eF45C8824DB262fc36E76` | `cases`, `handoffs` |
| ManifestRegistry | `0xFd11F4ecc612800f119fBF82b8860217addfb18B` | `documents`, `approvals` |

El descriptor de gateway para el DocumentRegistry nuevo está en
[`document-registry.json`](../deployments/fuji-c-chain/fojasia-institutional/document-registry.json).
`activated` permanece `false`. El gateway histórico no debe apuntar a esta
instancia hasta el gate de adopción.

## Lecturas públicas

| Contrato | Método | Uso en Platform |
| --- | --- | --- |
| ParticipantRegistry | `admin()` | Confirmar Owner |
| ParticipantRegistry | `organizations(bytes32)` | Organización opaca dada de alta |
| ParticipantRegistry | `hasRole(bytes32,address,uint8)` | Rol vigente |
| HandoffRegistry | `getHandoff(bytes32)` | Entrega, acuse, versión y hashes |
| DocumentRegistry | `VERSION()`, `registrar()`, `registrationCount()`, `getHash(bytes32,uint256)` | Anclaje sintético |
| CaseRegistry | `participants()`, `finalizer()`, `getCase(bytes32)` | Apertura y cierre |
| ApprovalRegistry | `cases()`, `handoffs()`, `decisions(bytes32)`, `isApproved(bytes32)` | Decisión y vigencia |
| ManifestRegistry | `documents()`, `approvals()`, `manifests(bytes32)`, `manifestBytes(bytes32,bytes32)` | Cierre y preimagen v1 |

`observe-handoff.mjs` permanece acotado a descriptores Anvil. La integración
institucional debe leer este descriptor Fuji y rechazar un `environment`
distinto de `fuji-c-chain`.

## Operaciones por rol

Estas operaciones quedan documentadas para una autorización posterior. Esta
iteración no las ejecuta.

| Rol | Wallet | Operación |
| --- | --- | --- |
| Owner | `0xb629DC2F437108C7950fD811b11ad2269F902A2B` | `addOrganization`, `setRole`, `setFinalizer` |
| Registrar | `0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4` | `DocumentRegistry.register` |
| Requester | `0x14099E209BA3De3bCf7D22E87F87314513ae0a86` | `CaseRegistry.open` |
| Source | `0xFa282107229Dcb94Acb913cC1d4e0442734F4c23` | `HandoffRegistry.deliver` |
| Receiver | `0x7bef022Aa82B252f863d3072266def58D54D29bF` | `HandoffRegistry.acknowledge` |
| Reviewer | `0x918263ab70a889540DD8d0B7c841d5f7b56d42C5` | `ApprovalRegistry.decide`, `ManifestRegistry.finalize` |
| Verifier | `0xD84228dAC7635B57c9543955014eb61976EABcF5` | Solo lecturas públicas |

Organizaciones opacas:

- solicitante `0xe5ef6052e6d155b5ec501fcee8698bd79c3410976f57b1161c79fc0e7c1b7d25`
- fuente `0x0ccafaebac970729b4c95701e3bf155f667eea5525f0bfd1b9a75b527b2513b5`
- receptora `0x13724e82008cd4aef08fbb12602c0e0ed2ebbaec43d9bbee38250fc67c418ce4`

Roles: Requester=0, Source=1, Receiver=2, Reviewer=3, Verifier=4.

## Errores

| Contrato | Errores |
| --- | --- |
| ParticipantRegistry | `Unauthorized`, `InvalidParticipant` |
| HandoffRegistry | `Unauthorized`, `InvalidHandoff`, `HandoffConflict` |
| DocumentRegistry | `Unauthorized`, `InvalidEvidence`, `HashConflict` |
| CaseRegistry | `Unauthorized`, `InvalidCase`, `InvalidFinalizer` |
| ApprovalRegistry | `Unauthorized`, `InvalidDecision`, `RegistryMismatch` |
| ManifestRegistry | `Unauthorized`, `InvalidManifest`, `EvidenceNotRegistered` |

Platform debe tratar un revert como rechazo de la operación, no como
ausencia de evidencia. Una lectura de hash cero significa “aún no
registrado”.

## Eventos

| Contrato | Eventos |
| --- | --- |
| ParticipantRegistry | `OrganizationAdded`, `RoleChanged` |
| HandoffRegistry | `Delivered`, `Acknowledged` |
| DocumentRegistry | `DocumentRegistered` |
| CaseRegistry | `FinalizerSet`, `CaseOpened`, `CaseClosed` |
| ApprovalRegistry | `Decided` |
| ManifestRegistry | `ManifestClosed` |

La verificación independiente sigue exigiendo recibo canónico, evento del
contrato de origen y coincidencia de `codeHash`. Integridad no implica
autenticidad jurídica. Referencias públicas: formato `ev-<32 hex>` y
`referenceId` de `src/common.mjs`. No publicar datos personales on-chain.

## Condiciones de adopción

1. Conservar `activeProfile=fuji-c-chain` hasta el gate de activación.
2. Seguir verificando evidencias históricas contra el DocumentRegistry de origen.
3. No registrar documentos nuevos ni correr E2E con la autorización de las 15
   operaciones iniciales.
4. Entregar ABI y descriptores a backend/frontend solo para integración
   controlada de lectura. El incremento mínimo de adopción está en
   [fia-080-adopcion-platform.md](fia-080-adopcion-platform.md).
