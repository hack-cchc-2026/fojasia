# FIA-080-R4.2 · Interfaz de firma de participantes

Esta fase cierra los hallazgos residuales B01–B05 sobre R4.1. No autoriza
escrituras en Fuji, no fusiona el PR y no cierra #80, #31 ni #34.

## Arquitectura

El módulo vive en Platform y permanece apagado salvo
`FOJASIA_PARTICIPANT_OPS=1`. Las rutas usan el prefijo ya publicado
`/v1/cn-00/institutional` para no alterar el Caddyfile congelado.

El servidor carga el plan canónico
`platform/runtime/e2e_execution_manifest.json` y los descriptores de
`blockchain/deployments/fuji-c-chain/fojasia-institutional/`. El navegador
no elige RPC, contratos, ABI, `caseId`, `handoffId` ni calldata.

## Autorización y wallet

`case:read` permite observar el catálogo, identificar una wallet y simular.
Crear, revalidar, rechazar, informar o conciliar una intención exige un
permiso de ejecución institucional derivado de `approval:request`,
`approval:decide` o `document:upload`. El rol profesional queda en lectura.

La dirección recibida por HTTP no prueba control. El actor debe firmar un
desafío con dominio `fojasia.institutional.ops`, nonce único, expiración y
protección contra replay. Esa firma es distinta de la firma de transacción.
La relación persona-wallet no se publica. Verifier permanece en lectura.

Cada intención queda ligada a actor, organización, ámbito `FJ-0001-E2E`,
wallet, rol y operación. Un segundo actor no puede modificarla aunque
conozca el UUID.

## Journal persistente

`OperationStore` en memoria se sustituye por SQLite transaccional en
`FOJASIA_OPS_JOURNAL`. Se prefiere un archivo propio porque el esquema
PostgreSQL de CN-00 pertenece al paquete fijado de Platform y los journals
de despliegue, smoke y gateway histórico no deben reutilizarse.

El journal persiste schema version, deployment ID, planHash, chain ID,
entorno, identidad verificable del despliegue, operación, intención, actor,
wallet, nonce, calldata, gas, comisión, recibo, bloque, transiciones y
conciliación. Anvil y Fuji quedan separados aunque ambos usen chain ID
43113. Un journal incompatible se rechaza. No se modifican journals
históricos. No almacena claves, semillas ni material de firma.

La reserva se recalcula en la revalidación dentro de una transacción
SQLite. `spent + reserved` no puede superar 0.11 AVAX. Las comisiones de
transacciones confirmadas y revertidas se contabilizan una sola vez por
`txHash`. A5 y A6 entran en el presupuesto consolidado.

## Validación y conciliación

Antes de pedir firma se revalidan actor, wallet, rol, planHash, chain,
codeHash, nonce latest/pending, destino, calldata congelado, valor cero,
dependencias, expiración, simulación exacta, estimación de gas y límites
de comisión. R4 y A4 congelan `expiresAt` a partir del bloque observado.
Una simulación fallida no se omite.

La wallet recibe nonce, gas y `gasPrice`. Si Core permite editar esos
campos en su interfaz, Platform no puede impedirlo; el envío Fuji sigue
bloqueado. El backend tampoco puede impedir una transacción que el
titular envíe fuera de Platform.

La conciliación exige chain, hash de transacción y recibo, correspondencia
de bloques, remitente, nonce, destino, calldata, valor cero, gas autorizado
frente al gas efectivo, parámetros de comisión según el tipo EVM, comisión
efectiva, presupuesto de la intención, bloque canónico, eventos con
argumentos completos y estado en ese bloque. Tras las lecturas de estado se
vuelve a comprobar el hash del bloque. Los parámetros dinámicos se leen en
el bloque del recibo. A5/A6 comprueban referenceId, versión, digest,
`DocumentRegistered` y `getHash`. A7 comprueba `ManifestClosed` y
`CaseClosed`. No hay retransmisión automática.

Si Core Wallet modifica parámetros fuera de lo autorizado, se registra la
evidencia, se conservan los costes reales y se bloquea la continuación.

La recuperación de un `txHash` perdido está en
`platform/docs/fia-080-r4-2-recovery.md`.

## Registrar

A5 y A6 se preparan por `POST /v1/cn-00/institutional/registrar/prepare`
y se incorporan por `POST /v1/cn-00/institutional/registrar/receipt`,
ambos con el encabezado privado `X-FojasIA-Registrar-Ingest`. La
preparación reserva presupuesto y no autoriza escrituras en Fuji. El
ingest exige esa reserva, una sola intención activa y el nonce del
Registrar. El navegador no puede declarar esas operaciones confirmadas.
La evidencia se contrasta con el plan, los request IDs e idempotency
keys existentes, el descriptor y la cadena. A6 obtiene el digest desde
`manifestBytes`. El detalle de G01–G03 está en
`platform/docs/fia-080-r4-3-execution-readiness.md`.

## Controles de envío

`fuji_writes_enabled()` permanece en falso. Las pruebas de escritura usan
Anvil en loopback y wallets sintéticas.

## Pruebas

- Unitarias y mocks: `platform/runtime/test_participant_ops.py`
- G01–G03: `platform/runtime/test_participant_ops_r43.py`
- Anvil: `platform/runtime/test_participant_ops_anvil.py`
- FastAPI real: `platform/tests/test_fia080_r4_1_fastapi.py` con
  `FOJASIA_FASTAPI_URL` y `FOJASIA_CONFIG`
- Recuperación CTO: `platform/docs/fia-080-r4-2-recovery.md`
- Chromium: `platform/tests/browser_participant_ops.py`
- Lecturas Fuji: solo observación
- Core Wallet real: `NOT_RUN` si la extensión no está disponible

CI no ejecuta Anvil, FastAPI institucional ni Chromium de esta interfaz
porque el workflow no tiene esas dependencias y no hay autorización para
modificarlo. Esas pruebas se ejecutan en local.
