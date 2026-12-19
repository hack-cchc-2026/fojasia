# FIA-025 · Integración y reconciliación de CN-00

La aplicación publicada usa FastAPI y PostgreSQL para el expediente, los
permisos y la auditoría. El agente propone o se abstiene. La plataforma
mantiene la aprobación humana y el gateway puede verificar el recibo de
origen de una versión. La evidencia publicada corresponde a FJ-0001 y
DocumentRegistry histórico de Fuji C-Chain (43113).

| Criterio | Evidencia reproducible |
| --- | --- |
| Acceso, propuesta y decisión por rol | El smoke del [runtime de CN-00] y las pruebas de workflow cubren acceso denegado, propuesta con cita, pausa y bloqueo de ejecución desde el agente. Las decisiones y la versión son visibles en el [historial de aprobación]. |
| Recepción y recibo de la misma versión | Las [pruebas de recepción] ejercitan aprobación faltante o rechazada, recepción pendiente y cambios de versión. El ensayo en Hetzner confirmó por lectura el recibo histórico de la inscripción versión 1. |
| Expiración, rechazo y control por expediente y versión | Los bloques 2 y 3 del [ensayo Anvil] ejercitan CaseRegistry y ApprovalRegistry mediante sus ABI, con casos sintéticos aislados. |
| Pérdida de respuesta al enviar | En el [ensayo del gateway] un proxy local demora la respuesta después de que Anvil acepta el envío. El primer proceso registra el resultado incierto. Tras reiniciar, el gateway retoma el contrato de origen, confirma el mismo `txHash` y conserva un solo envío. El ensayo también cubre el cambio de perfil activo durante la recuperación. |

```sh
PYTHONPATH=platform python3 -B -m unittest runtime.test_workflow_plan runtime.test_reception
cd blockchain
npm ci
npm test
```

## Consulta de postas en Anvil

Desde `blockchain`, ejecutar `npm run deploy:flow`. El ensayo abre
expedientes sintéticos, registra las postas y consulta CaseRegistry,
HandoffRegistry y ApprovalRegistry con los ABI compilados. La consulta
contrastada usa el mismo bloque para comprobar los vínculos entre contratos,
el expediente, la posta y la versión esperados. Distingue decisiones
pendientes, rechazadas, expiradas, inactivas por revocación y aprobadas.
La observación queda en `rehearsal[].observation` de
`.fojasia/flow/deployment-anvil.json`, junto con sus contratos y la huella
del bloque consultado.

El lector admite el descriptor local de Anvil y solo envía operaciones de
lectura. El ensayo prueba que una posta de otro expediente, una versión
distinta o un descriptor con registros cruzados producen un error de
alcance. Las transacciones de preparación del ensayo usan cuentas
efímeras locales. La consulta del expediente publicado en Hetzner
continúa en el gateway histórico de DocumentRegistry.

Para acreditar la integración ampliada, [FIA-025] requiere comprobar el
adaptador de CaseRegistry y el de ApprovalRegistry desde la API del
expediente, con correlación de evento, expediente, versión, destino y
recibo. El [despliegue institucional] entrega el descriptor por red y
contrato que se usa en [la adopción del backend y frontend].

[FIA-025]: https://github.com/hack-cchc-2026/fojasia/issues/25
[runtime de CN-00]: ../runtime/smoke.py
[historial de aprobación]: fia-041-hetzner.md
[pruebas de recepción]: fia-033-recepcion.md
[ensayo Anvil]: ../../blockchain/test/flow.test.mjs
[ensayo del gateway]: ../../blockchain/test/gateway.test.mjs
[despliegue institucional]: https://github.com/hack-cchc-2026/fojasia/issues/78
[la adopción del backend y frontend]: https://github.com/hack-cchc-2026/fojasia/issues/80
