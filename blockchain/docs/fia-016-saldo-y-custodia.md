# FIA-016 · Saldo y custodia del firmante histórico

El 19 de diciembre de 2026 a las 04:13 de Chile se comprobó el firmante de
prueba de DocumentRegistry con el RPC público de Avalanche Fuji. La lectura
del saldo, el registrador y la versión se hizo sobre el mismo bloque.

| Dato | Valor comprobado |
| --- | --- |
| Red | Avalanche Fuji C-Chain, 43113 |
| Bloque | `62923531` |
| Huella del bloque | `0xf4c362c2702e29398f5d638212afc25e51d12a44b899130c14e390afd1e73e49` |
| DocumentRegistry | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`, versión `1.0.0` |
| Registrador autorizado por el contrato | `0x862b325d19d2747D4A5DFE1457BBa8F76F644541` |
| Saldo de prueba | `99999999921364160` wei de AVAX (`0,099999999921364160` AVAX) |

Se verificó el código desplegado contra el artefacto versionado. La
[configuración de Fuji] y el [descriptor histórico] permiten repetir la
lectura con el [gateway de FojasIA]. El saldo corresponde al bloque de
referencia. Volver a consultarlo antes de una operación autorizada.

## Custodia y criterio pendiente

Alejandro conserva la custodia operativa. El [registro de custodia] describe
el keystore Web3 V3 cifrado y la contraseña separada, ambos fuera de Git.
El [procedimiento de recuperación] y su plan canónico están preparados.
El custodio autorizó hacer la prueba con una carpeta privada local.

## Prueba con el firmante histórico

El 19 de diciembre de 2026 a las 04:21 de Chile se generó un paquete cifrado
del keystore Web3 V3 y su contraseña con el [procedimiento de recuperación].
Un segundo proceso local abrió el paquete con la contraseña de
recuperación y derivó en memoria la dirección pública del registrador histórico
de Fuji. La dirección coincidió con la del contrato en la tabla anterior.

- El manifiesto fue autenticado y se rechazó una contraseña incorrecta.
- El contenido recuperado coincidió con el original. La prueba se ejecutó
  en memoria, sin conexiones remotas ni transacciones.

La prueba acredita la restauración local del firmante real.

## Respaldo externo

El 19 de diciembre de 2026 se guardó el paquete cifrado en Google Drive, en
una carpeta con acceso exclusivo del custodio. Se comprobó que el archivo
estaba disponible para descarga y que el tamaño y la suma de verificación
informados por Drive coincidían con los del paquete verificado localmente.
La contraseña de recuperación se mantuvo fuera de Drive.

[FIA-016] sigue en progreso. Falta descargar y restaurar el firmante desde
un equipo de confianza que pueda obtener la contraseña de recuperación por
separado si el Mac original se pierde.

La separación de Owner y Registrar para el despliegue institucional sigue
en el [preflight de Fuji]. El saldo anterior corresponde al registrador
histórico de FJ-0001.

[FIA-016]: https://github.com/hack-cchc-2026/fojasia/issues/8
[configuración de Fuji]: https://build.avax.network/docs/primary-network
[descriptor histórico]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/324630cbf20dd1693bfa4116d7e0e363060a42b2/docs/evidence/fuji-run-2026-12-03/deployment.json
[gateway de FojasIA]: fia-018-gateway-fuji.md
[registro de custodia]: https://github.com/Grupo-CChdC/cchdc-blockchain/blob/def4f3153bc27284fd308990673add8bbb01c2c3/docs/fia-016-custody.md
[procedimiento de recuperación]: https://github.com/Grupo-CChdC/cchdc-infra-iac/blob/bb61fba7343e5254c7d9f744eaa92d5906d8d508/docs/fia-016-signer-recovery.md
[preflight de Fuji]: https://github.com/hack-cchc-2026/fojasia/issues/77
