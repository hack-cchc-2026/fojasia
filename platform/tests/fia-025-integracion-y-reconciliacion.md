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

## Cierre del piloto base

El 19/12/2026 Alejandro aceptó el cierre de [FIA-025] con el recorrido base de
Hetzner y las pruebas aisladas en Anvil. La lectura de CaseRegistry y
ApprovalRegistry desde la API con el descriptor de Fuji institucional continúa
en [la adopción del backend y frontend]. El [despliegue institucional] es
independiente del DocumentRegistry histórico utilizado por CN-00.

La revalidación de FJ-0001 en Hetzner usó la revisión instalada
`cf4395cf3044021702f36c6c2214410405a730ab`. Se comprobó lo siguiente:

- La API rechazó el acceso sin credencial. Los roles gestor y profesional
  consultaron el mismo expediente y el agente mantuvo bloqueada la ejecución.
- La solicitud y la aprobación del historial conservaron la relación causal,
  el destino simulado y la versión 1 de la inscripción. La recepción corresponde
  a esa aprobación y la descarga coincide con la huella de la versión vigente.
- El gateway confirmó esa inscripción en el [recibo de origen] del bloque
  `62917443`, en Fuji C-Chain (43113) y el contrato histórico
  `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`.

Pasaron las ocho pruebas de workflow y recepción. En Lima, con Anvil y sin red,
pasaron las 17 pruebas de contratos y del gateway. El recorrido aislado terminó
con un rechazo sin cierre y dos aprobaciones que cerraron la versión correcta.
El ensayo cubrió caducidad, denegación por rol y versión ajena. La reconciliación
de un envío incierto conservó el destino y confirmó el mismo `txHash` sin un
segundo envío en el [ensayo del gateway]. La comprobación en Hetzner fue de
lectura sobre una autorización, recepción y recibo existentes.

[FIA-025]: https://github.com/hack-cchc-2026/fojasia/issues/25
[runtime de CN-00]: ../runtime/smoke.py
[historial de aprobación]: fia-041-hetzner.md
[pruebas de recepción]: fia-033-recepcion.md
[ensayo Anvil]: ../../blockchain/test/flow.test.mjs
[ensayo del gateway]: ../../blockchain/test/gateway.test.mjs
[recibo de origen]: https://testnet.snowtrace.io/tx/0x3ba7b89f1aec3f13cb935633dcb530762a11e2ea1cb4eaab727abf74c044151e
[despliegue institucional]: https://github.com/hack-cchc-2026/fojasia/issues/78
[la adopción del backend y frontend]: https://github.com/hack-cchc-2026/fojasia/issues/80
