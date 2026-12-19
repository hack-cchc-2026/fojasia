# FIA-080-R4.3.1 · Gate final antes de la ejecución institucional

Esta fase preserva R4.3 y cierra H01, H02 y H03. No autoriza escrituras en
Fuji, no fusiona el PR, no despliega y no cierra #80, #31 ni #34.

`fuji_writes_enabled()` permanece en falso. La preparación de una reserva
no autoriza la firma.

## H01 · Validación transaccional común

`report_submission()`, `recover_submission()` e `ingest_registrar()` usan
`assert_observed_transaction()`. La comprobación exige hash hexadecimal
completo, el hash devuelto por RPC, chain ID, remitente, nonce, destino,
calldata y valor. Los campos ausentes no se sustituyen por valores por
defecto.

Una transacción invisible permanece `UNCERTAIN`, conserva la reserva y no
persiste un hash no validado. Tras cada consulta RPC se revalida de forma
atómica la identidad de la intención. Un resultado tardío no degrada
`CONFIRMED`.

## H02 · Ciclo de vida de la reserva

Cada operación del Registrar admite una sola reserva activa.
`prepare_registrar()` simula, contrasta nonce latest/pending, gas,
estimación y presupuesto, y persiste expiración y entorno. Una reserva
expirada, revertida, consumida o inconsistente no se reutiliza.

Si la firma ya fue solicitada y el resultado es incierto, la reserva se
conserva, también después de reiniciar SQLite. Una reserva no usada solo
se libera cuando está acreditado que no se pidió firma. Un recibo
revertido contabiliza el coste real y exige `retry=true` antes de un
nuevo intento.

## H03 · Gate obligatorio antes de firmar A5/A6

`POST /v1/cn-00/institutional/registrar/authorize` revalida la reserva y
emite una autorización de un solo uso. `POST .../execute` vuelve a
validar operación, intención, request, planHash, entorno, nonce,
destino, calldata, valor cero, gas, presupuesto, expiración y
dependencias. Consume la autorización de forma atómica y solo entonces
puede invocar al firmante de Anvil.

Sin reserva, con reserva vencida, nonce cambiado, presupuesto
insuficiente, simulación fallida, autorización reutilizada o Fuji sin
escrituras habilitadas, no hay firma ni transmisión.

El flujo Anvil usa este adaptador. El gateway histórico permanece
compatible.

## Pruebas

- Unitarias H01–H03: `platform/runtime/test_participant_ops_r431.py`
- Regresión G01–G03: `platform/runtime/test_participant_ops_r43.py`
- Anvil: `platform/runtime/test_participant_ops_anvil.py`
- FastAPI real: `platform/tests/test_fia080_r4_1_fastapi.py`
- Chromium: `platform/tests/browser_participant_ops.py`
- Lecturas Fuji: solo observación de los seis contratos

El planHash permanece
`3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527`.
