# FIA-080-R4 · Interfaz de firma de participantes

Esta fase construye la interfaz. No autoriza escrituras en Fuji, no fusiona
el PR y no cierra #80, #31 ni #34.

## Arquitectura

El módulo vive en Platform y permanece apagado salvo
`FOJASIA_PARTICIPANT_OPS=1`. Las rutas usan el prefijo ya publicado
`/v1/cn-00/institutional` para no alterar el Caddyfile congelado.

El servidor carga el plan canónico
`platform/runtime/e2e_execution_manifest.json` y los descriptores de
`blockchain/deployments/fuji-c-chain/fojasia-institutional/`. El navegador
no elige RPC, contratos, ABI, `caseId`, `handoffId` ni calldata.

La wallet se conecta por EIP-1193. Core se detecta por EIP-6963
(`app.core.extension`) o `window.avalanche`. La conexión no sustituye la
credencial FastAPI ni el permiso `case:read`.

## Controles de envío

`fuji_writes_enabled()` permanece en falso. El informe de una transacción
Fuji responde `fuji_write_blocked`. Las pruebas de escritura usan Anvil en
loopback y wallets sintéticas.

A5 y A6 siguen en custodia institucional. La interfaz solo muestra estado
público. Verifier es de solo lectura. Owner queda excluido.

## Operación futura

1. Cada integrante entra con su credencial de Platform.
2. Conecta únicamente su Core Wallet en Fuji 43113.
3. Revisa método, rol, destino, calldata derivado por el servidor, nonce y
   comisión.
4. Firma en su wallet solo cuando exista una autorización independiente.
5. Si el envío queda incierto, no repetir: conciliar por hash, remitente y
   nonce.

Esta revisión no habilita esa firma en Fuji.

## Pruebas

- Mocks de autorización e intención: `platform/runtime/test_participant_ops.py`
- Anvil: `platform/runtime/test_participant_ops_anvil.py`
- Chromium: `platform/tests/browser_participant_ops.py`
- Lecturas Fuji: solo observación, sin transacciones
