# FIA-080-R4.2 · Recuperación de operación incierta

Este procedimiento es para el CTO. No retransmite, no reconstruye calldata y
no escribe en Fuji.

## Cuándo usarlo

Una operación queda `UNCERTAIN` cuando la firma pudo llegar a la wallet y el
`txHash` no llegó al servidor, cuando el recibo no es verificable o cuando
Core Wallet alteró parámetros fuera de lo autorizado. La reserva de comisión
se conserva. La expiración de la intención y un nonce aparentemente intacto
no liberan esa reserva.

## Procedimiento autenticado

1. Confirmar que Platform tiene `FOJASIA_PARTICIPANT_OPS=1` y que el envío
   Fuji sigue bloqueado.
2. Autenticar al actor ejecutor de la misma organización. Un lector no puede
   recuperar ni conciliar.
3. Pedir al titular el `txHash` observado en la wallet o en el explorador.
   No pedir clave privada, semilla ni keystore.
4. Llamar `POST /v1/cn-00/institutional/intents/recover` con `intentId`,
   `account`, `chainId` y `txHash`.
5. El servidor valida el formato completo del `txHash`, consulta la
   transacción y solo entonces persiste el hash. Contrasta intención
   original, remitente, nonce, destino, calldata, valor, chain ID, bloque,
   eventos y estado resultante. Tras la consulta RPC revalida que la
   intención no cambió.
6. Si el hash aún no aparece, o si pertenece a otra transacción, la
   operación permanece `UNCERTAIN`, el hash ajeno no se guarda y la
   reserva no se libera.
7. Si la transacción está minada, se conservan los costes reales aunque el
   presupuesto o los parámetros hayan sido violados. En ese caso no se
   presenta como inexistente ni como confirmada.

## Reinicio

El journal SQLite conserva estado, `txHash` si ya existía, reserva e
identidad de despliegue. Tras reiniciar Platform, repetir la recuperación
autenticada. No crear una intención nueva para la misma operación incierta.

El [procedimiento de instalación en Hetzner](fia-080-r4-2-hetzner.md)
registra las comprobaciones de persistencia y reversión de la versión R4.2.

## Conciliación institucional

El actor dueño puede conciliar su operación. Otro ejecutor de la misma
organización puede conciliar solo después de `SUBMITTED`, `PENDING`,
`UNCERTAIN`, `NOT_VERIFIABLE`, `CONFIRMED` o `REVERTED`. Nadie de otra
organización puede hacerlo.

## Prohibido

- Retransmitir o volver a construir automáticamente.
- Liberar la reserva solo porque expiró la intención.
- Liberar la reserva solo porque el nonce no cambió.
- Usar Owner, activar el perfil institucional o escribir en Fuji.
