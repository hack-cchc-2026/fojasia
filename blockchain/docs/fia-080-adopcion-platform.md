# FIA-080 · Incremento mínimo de adopción institucional

Este plan no cambia `platform/`, no activa `fuji-fojasia-institutional` y no
conecta el navegador al RPC. El sitio publicado sigue verificando evidencias
históricas contra el DocumentRegistry de origen.

## Inventario de main

| Superficie | Estado actual |
| --- | --- |
| Destino histórico | `platform/runtime/server.py` fija `FUJI_CONTRACT` al DocumentRegistry histórico. |
| Catálogo | `blockchain/config/profiles.json` mantiene `activeProfile=fuji-c-chain`. El perfil institucional existe y no está activo. |
| Descriptores | `blockchain/deployments/fuji-c-chain/fojasia-institutional/` publica deployment, ABI, DocumentRegistry y smoke. |
| Pruebas persistidas | `FOJASIA_PROOFS/<reference>.json`. `verify_anchor` exige que el destino coincida con el contrato histórico. |
| Gateway | `verify` resuelve el RPC por `destination.rpcProfileId`. `register` exige que ese perfil coincida con `activeProfile`. |
| API | `GET /v1/cn-00/recepcion/evidencia` y `POST /v1/cn-00/verify` autentican al actor y verifican en servidor. |
| Frontend | `platform/public/app.js` muestra red, contrato, tx y bloque devueltos por la API. No firma ni consulta RPC. |
| Auth | Tokens por rol en servidor (`token-gestor`, `token-aprobador`, `token-profesional`). Policy gate en FastAPI. |
| Adaptadores | Gateway DocumentRegistry; `observe-handoff.mjs` solo admite descriptores Anvil. `runtime.anchors` exporta solicitudes sintéticas de FJ-0001. |
| UI | Identidad visual CN-00 ya integrada: azul `#0B4582`, contraste y foco visible. Recorridos de rechazo, recepción y verificación. |

## Incremento mínimo propuesto

1. Añadir un catálogo de servidor, no editable por el cliente, con dos
   destinos: histórico e institucional. Cada evidencia se verifica contra
   su `destination.contractAddress` y `deploymentId` de origen.
2. Sustituir la igualdad rígida a `FUJI_CONTRACT` por pertenencia a ese
   catálogo. Las pruebas históricas siguen exigiendo el contrato histórico.
3. Consumir ABI y direcciones solo desde el descriptor canónico. No copiar
   direcciones a `app.js` ni a otros archivos de Platform.
4. Mantener las mismas rutas API. El frontend sigue mostrando el
   `contractAddress` que ya devuelve la verificación.
5. Lecturas institucionales de CaseRegistry, HandoffRegistry y
   ApprovalRegistry en servidor, reutilizando el patrón de
   `observe-handoff.mjs` con el descriptor Fuji. Sin RPC en el navegador.
6. Escrituras nuevas fuera de este incremento: requieren journal aislado,
   Registrar institucional y autorización propia. No reutilizar el journal
   histórico ni reanclar FJ-0001.

## Criterios de #80 y #32 que este incremento respeta

- Conservar `fuji-c-chain` y la lectura por origen.
- No sustituir el perfil activo al verificar.
- Journal histórico intacto.
- Autenticación y policy gate en servidor.
- Distinguir match, mismatch y not_verifiable.
- Integridad no implica autenticidad jurídica.
- UI de #32 solo presenta el resultado autenticado de la API.

La activación del perfil y los dos E2E de #31 quedan fuera de este
incremento.
