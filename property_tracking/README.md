# FIA-052 · Seguimiento predial

`GET /v1/mis-propiedades` devuelve los predios autorizados de la cuenta, el
estado del seguimiento, la última observación válida y los avisos internos.
`PUT /v1/mis-propiedades/{id}/seguimiento` acepta `{"active": true}` o
`{"active": false}`. La activación repetida conserva la referencia y la
próxima revisión. La identidad y el permiso de lectura se toman del Bearer
de plataforma. El servidor aprovisiona la relación entre organización,
cuenta y rol predial antes de habilitar el seguimiento. [Issue FIA-052].

La migración `schema.sql` agrega dos tablas a PostgreSQL. `authorized` es la
autorización vigente de la cuenta para ese predio. El proceso que revoca
acceso actualiza ese campo y el trabajador vuelve a comprobarlo bajo bloqueo
antes de emitir un aviso. La referencia, el aviso y la próxima revisión se
guardan en una transacción. La versión del aviso es única por predio de la
cuenta. Una lectura fallida registra el intento y programa un reintento.

El servidor ejecuta `run_scheduler(store, source, stop)` durante la vida del
servicio, con independencia del navegador. `ValuationSource.read` recibe un
predio y la versión de referencia. Devuelve una observación de la misma
comuna y rol con valor CLP, período, versión, origen y hora de lectura, o
lanza `SourceUnavailable`. FIA-054 podrá consumir este contrato desde su
servicio independiente. El adaptador activo en la demo es local, para Buin,
manzana 123, predio 45, con $70.000.000 en julio y $75.000.000 en diciembre de
2026.

Desde la raíz de `fojasia`, ejecutar la prueba sobre PostgreSQL desechable en
la VM Lima existente. El script usa el checkout vecino de plataforma y admite
`PLATFORM_CHECKOUT` si está en otra ubicación.

```sh
sh property_tracking/run-lima.sh
```

La prueba ejecuta el planificador con el cliente cerrado, verifica la
referencia inicial y el aviso único, y prueba fallos, repetición, valores
iguales, denegación y concurrencia. La base efímera sale al finalizar.

[Issue FIA-052]: https://github.com/hack-cchc-2026/fojasia/issues/39

La API integrada de CN-00 sirve estos recursos bajo
`/v1/cn-00/mis-propiedades`. Cada cuenta tiene su propio predio sintético y
el proceso API ejecuta el planificador aunque el navegador esté cerrado.
La instalación administrativa aplica la migración al PostgreSQL existente
y registra el contrato de despliegue para las siguientes revisiones.
