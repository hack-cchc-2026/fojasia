# Despliegue institucional en Fuji — issue 77

Preparación del perfil `fuji-fojasia-institutional` para seis contratos en Avalanche Fuji C-Chain 43113. El ensayo Anvil de `deploy-flow.mjs` se conserva. El perfil activo `fuji-c-chain` y el DocumentRegistry histórico no se modifican.

El despliegue institucional quedó confirmado. Los descriptores públicos y el contrato de integración están en [fia-078-despliegue-institucional.md](fia-078-despliegue-institucional.md) y [fia-078-integracion-platform.md](fia-078-integracion-platform.md). El perfil institucional sigue inactivo. Los registros nuevos y los ensayos E2E requieren una autorización distinta.

## Separación de funciones

| Rol | Dirección pública | Custodia |
| --- | --- | --- |
| Owner / deployer administrativo | `0xb629DC2F437108C7950fD811b11ad2269F902A2B` | `FOJASIA_OWNER_KEYSTORE`, JSON Web3 V3, contraseña interactiva por TTY |
| Registrar técnico nuevo | `0xEDe7049B8cfd995E96BF43dd0c1DF61a24D19eB4` | `FOJASIA_KEYSTORE` y `FOJASIA_PASSWORD_FILE` |
| Registrar histórico | `0x862b325d19d2747D4A5DFE1457BBa8F76F644541` | No se reutiliza ni se sobrescribe |

El registrar queda fijo en el constructor de DocumentRegistry. El perfil institucional despliega una instancia nueva de DocumentRegistry 1.0.0. La instancia histórica `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c` permanece como origen de las evidencias ya confirmadas.

Las cinco wallets de participación son distintas entre sí y distintas de Owner y Registrar. Solo figuran direcciones públicas en `config/fuji-institutional.json`.

| Rol | Dirección pública | Organización opaca |
| --- | --- | --- |
| Requester | `0x14099E209BA3De3bCf7D22E87F87314513ae0a86` | solicitante |
| Source | `0xFa282107229Dcb94Acb913cC1d4e0442734F4c23` | fuente |
| Receiver | `0x7bef022Aa82B252f863d3072266def58D54D29bF` | receptora |
| Reviewer | `0x918263ab70a889540DD8d0B7c841d5f7b56d42C5` | receptora |
| Verifier | `0xD84228dAC7635B57c9543955014eb61976EABcF5` | receptora |

## Quince transacciones iniciales

1. Desplegar ParticipantRegistry con Owner.
2. Alta de la organización opaca solicitante.
3. Alta de la organización opaca fuente.
4. Alta de la organización opaca receptora.
5. Rol Requester.
6. Rol Source.
7. Rol Receiver.
8. Rol Reviewer.
9. Rol Verifier.
10. Desplegar HandoffRegistry.
11. Desplegar DocumentRegistry 1.0.0 con el Registrar nuevo.
12. Desplegar CaseRegistry.
13. Desplegar ApprovalRegistry.
14. Desplegar ManifestRegistry.
15. Fijar ManifestRegistry como finalizador de CaseRegistry, una sola vez y después de validar dependencias.

Cada operación persiste intención, nonce y hash antes del envío. En un despliegue nuevo se validan Owner y Registrar antes de la primera firma. `deploy` no retransmite operaciones ya firmadas. `resume` solo concilia: no desbloquea wallets, no firma y no redespliega. El reenvío de la misma transacción firmada es un modo aparte y exige `--authorize-rebroadcast`.

El journal institucional adquiere un lock exclusivo antes de abrir SQLite. Solo el proceso propietario puede liberarlo. Un lock abandonado no se borra solo: si el PID registrado ya no existe, un operador puede recuperarlo de forma explícita. El journal queda ligado a deployment ID, plan, artefactos, chain ID, red, perfil RPC y entorno Anvil o Fuji. Un journal de Anvil no puede reutilizarse en Fuji.

Las operaciones Fuji exigen árbol Git limpio, commit autorizado y autorización vigente antes de cada firma o retransmisión. El archivo de autorización permanece fuera de Git y bajo control exclusivo del CTO.

## Comandos de preparación

Desde `blockchain/`, con Node 24:

```sh
nvm use
npm ci
npm run build
npm run build:flow
npm test
npm run test:flow
npm run test:fuji
node scripts/deploy-fuji.mjs preflight
```

El preflight exige RPC HTTPS, chain ID 43113, distingue Anvil de Fuji y no desbloquea keystores.

## Comandos reservados a la autorización del CTO

No ejecutar hasta autorización explícita del CTO, custodia local y fondeo de las cuentas que firman:

```sh
export FOJASIA_OWNER_KEYSTORE=/ruta/privada/owner.keystore.json
export FOJASIA_KEYSTORE=/ruta/privada/registrar.keystore.json
export FOJASIA_PASSWORD_FILE=/ruta/privada/registrar.password
export FOJASIA_CTO_AUTHORIZATION_FILE=/ruta/privada/cto-authorization.json
node scripts/deploy-fuji.mjs deploy
node scripts/deploy-fuji.mjs resume
node scripts/deploy-fuji.mjs rebroadcast --authorize-rebroadcast
```

La contraseña del Owner se pide por TTY. No pasar secretos por argumentos, Git, frontend ni logs.

La autorización del CTO es un archivo local, no una constante de entorno. Debe vincular el commit exacto, el hash del plan canónico, el hash de artefactos, chain ID 43113, el RPC y el perfil institucional, Owner y Registrar, las 15 operaciones, el presupuesto por firmante y agregado, y una expiración. Cualquier discrepancia rechaza el despliegue antes de firmar. Este repositorio no genera ni simula esa autorización.
