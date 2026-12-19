# FIA-024 · Adaptador manual y simulado

FojasIA incorpora el [componente preparado en plataforma] y sus pruebas.
El catálogo fija institución, jurisdicción, tipo documental, canal, versión,
vigencia y procedencia. El canal manual devuelve una tarea pendiente de
gestión humana. El canal simulado devuelve éxito, fallo o conciliación
pendiente con rótulo de simulación, folio de prueba, responsable y próximo
paso. El adaptador no tiene clientes de red ni realiza efectos externos.

La preparación comprueba el alcance vigente con el `Principal` de plataforma.
Para producir un resultado simulado se exige una decisión inyectada por el
servidor, vigente, para el alcance exacto y de un actor distinto del
solicitante. El ensayo usa identidades y decisiones sintéticas. El registro
en memoria deduplica por expediente y clave durante el ensayo. Las
aprobaciones de CN-00 continúan persistidas por la API de plataforma.

En el contenedor de CN-00, `python -m unittest runtime.test_institutional -v`
ejecuta las 13 pruebas aisladas. Incluyen error, conciliación, repetición y
concurrencia, cambio de versión, permisos y caducidad. El CD ejecuta estas
pruebas antes del ensayo HTTP sobre PostgreSQL efímero.

[Issue FIA-024]: https://github.com/hack-cchc-2026/fojasia/issues/11
[componente preparado en plataforma]: https://github.com/Grupo-CChdC/cchdc-platform/blob/7acbec2/fojasia_api/institutional.py
