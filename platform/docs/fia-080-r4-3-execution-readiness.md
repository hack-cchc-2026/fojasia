# FIA-080-R4.3 · Preparación de ejecución E2E

Esta fase cierra G01, G02 y G03 sobre R4.2. No autoriza escrituras en Fuji,
no fusiona el PR, no despliega y no cierra #80, #31 ni #34.

La autorización de preparación del Registrar no es autorización para
escribir en Fuji. `fuji_writes_enabled()` permanece en falso.

## G01 · Recuperación segura

`recover_submission()` exige un `txHash` `0x` más 64 hexadecimales.
Consulta la transacción antes de persistir el hash como válido. Contrasta
chain ID, remitente, nonce, destino, calldata y valor cero. Tras la
consulta RPC revalida en SQLite que la intención no cambió.

Un hash ajeno, mal formado o todavía invisible no se guarda y no bloquea
la operación original. Si la transacción aún no aparece, el estado sigue
`UNCERTAIN` y la reserva se conserva. No hay retransmisión automática.

## G02 · Exclusión concurrente del Registrar

A5 y A6 admiten una sola intención activa. La reserva queda ligada a
operación, request ID, `idempotencyKey`, deployment ID y planHash.
`ingest_registrar()` rechaza hashes incompatibles, sustituciones y un
`CONFIRMED` distinto. Antes de conciliar valida la identidad del
Registrar y el nonce reservado. A7 permanece bloqueada hasta que A5 y A6
queden confirmadas de forma legítima.

## G03 · Reserva antes de la escritura

`POST /v1/cn-00/institutional/registrar/prepare` reserva presupuesto de
forma atómica antes de que el gateway pueda firmar. El tope es 0.01 AVAX
por transacción y 0.11 AVAX en el plan. Una escritura no admite reserva
cero. Si el agregado no alcanza, la preparación se rechaza. La comisión
efectiva se concilia una sola vez por `txHash`. Los estados inciertos
conservan la reserva.

El ingest posterior exige esa reserva. El navegador no puede declarar A5
ni A6.

## Pruebas

- Unitarias G01–G03: `platform/runtime/test_participant_ops_r43.py`
- Anvil: `platform/runtime/test_participant_ops_anvil.py`
- FastAPI real: `platform/tests/test_fia080_r4_1_fastapi.py`
- Chromium: `platform/tests/browser_participant_ops.py`
- Lecturas Fuji: solo observación de los seis contratos

El planHash permanece
`3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527`.

R4.3.1 cierra H01, H02 y H03 en
`platform/docs/fia-080-r4-3-1-final-gate.md`.
