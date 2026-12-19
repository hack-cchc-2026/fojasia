# FIA-080 · Incremento R1 de adopción institucional

Este incremento habilita la verificación multidestino en servidor. No activa
`fuji-fojasia-institutional`, no conecta el navegador al RPC y no publica
Platform en producción.

## Catálogo

`platform/runtime/deployments.py` carga los descriptores canónicos:

- `blockchain/config/profiles.json`
- `blockchain/deployments/fuji-c-chain/fojasia-institutional/deployment.json`
- `blockchain/deployments/fuji-c-chain/fojasia-institutional/document-registry.json`
- `blockchain/artifacts/DocumentRegistry.json`

Destinos autorizados:

| Origen | Contrato | Perfil | deploymentId |
| --- | --- | --- | --- |
| Histórico | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c` | `fuji-c-chain` | el persistido en la prueba; no se inventa |
| Institucional | `0x1235806bd3977D92Df0130518B16ED1478C19e80` | `fuji-fojasia-institutional` | `df7306cd-020d-4e30-8161-09f74ec16ddb` |

El servidor resuelve el origen por `contractAddress` y valida `chainId`,
`contractVersion`, `abiVersion`, `codeHash` y `rpcProfileId`. El cliente no
envía URL RPC ni dirección de contrato. `activeProfile` permanece
`fuji-c-chain`.

## API

Se conservan `GET /v1/cn-00/recepcion/evidencia` y `POST /v1/cn-00/verify`.
Los estados contractuales siguen siendo `match`, `mismatch` y
`not_verifiable`. El campo `reason` distingue pendiente, no registrada,
origen inválido y error de infraestructura.

## Pendiente

Lecturas de ParticipantRegistry, HandoffRegistry, CaseRegistry,
ApprovalRegistry y ManifestRegistry; escrituras nuevas; E2E #31; activación
del perfil institucional.
