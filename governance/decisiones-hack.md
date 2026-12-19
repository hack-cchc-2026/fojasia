# Decisiones de la hackatón

Registro de FIA-009, a cargo de Alejandro (@developerx77). Para cada decisión,
registrar fecha de Chile, motivo, responsable, consecuencia y referencia al PR o
issue que acredite el cambio. Las fechas y estados de cada FIA se mantienen en
la [carta Gantt]. [Issue de FIA-009].

## 18 de diciembre de 2026 · Repositorio de integración

**Responsable** · Alejandro (@developerx77).

**Motivo** · Darle al equipo un repositorio común para continuar el trabajo de
FojasIA durante el evento y revisar la entrega integrada.

**Decisión** · Implementar y revisar los cambios del evento en
`hack-cchc-2026/fojasia`. Vincular cada PR con el issue FIA correspondiente en
Grupo-CChdC.

**Consecuencia** · Los PR del evento se revisan en `fojasia` y su evidencia se
registra junto al FIA de origen. Los componentes preexistentes se identifican por
revisión y por su procedencia en el inventario PRE. Registrar los cambios de HACK
contra ese baseline. [Inventario PRE] · [Baseline y pauta de evidencia].

**Referencias** · [Repositorio FojasIA] · [Issue de FIA-009].

## 19 de diciembre de 2026 · Decisiones de integración registradas

| Decisión | Responsable | Motivo | Consecuencia y evidencia |
| --- | --- | --- | --- |
| Publicar CN-00 mediante el CD de `main` en la VM de Hetzner existente. | Alejandro | Entregar el mismo expediente integrado con versiones trazables. | Se publica el frontend por HTTPS y se actualiza la imagen de API y agente cuando cambia su contenido. El pie de página muestra ambos commits. [PR #58] · [FIA-014] |
| Mostrar el flujo CN-00 antes de autenticar y pedir credencial por rol para leer u operar el expediente. | Alejandro, entrega de integración | Recuperar el menú y el recorrido de ocho etapas del prototipo. | CN-01 comparte FJ-0001. CN-02 a CN-04 muestran su alcance futuro. El checklist mantiene visible el bloqueo de entrega. [PR #60] · [PR #62] |
| Ejecutar el seguimiento predial sintético en el servidor. | Alejandro | Mostrar una alerta persistente sin que el usuario mantenga abierto el navegador. | PostgreSQL conserva la última lectura válida y el aviso único. Mis propiedades recupera el aviso y el siguiente paso al reabrirse. [PR #61] · [PR #63] |
| Usar el flujo determinista de FIA-030 y el validador FIA-035 para las propuestas. | Alejandro | Integrar evidencia y aprobaciones con las dependencias fijadas del piloto. | El agente prepara una propuesta con cita y se pausa si falta respaldo. La plataforma conserva aprobación y rechazo, y la interfaz muestra el bloqueo de ejecución. [PR #79] · [PR #82] · [PR #83] |
| Conservar los recibos de DocumentRegistry en su contrato de origen en Fuji. | Alejandro, integración del piloto | Mantener verificables las evidencias de la misma versión. | El original y la copia se verifican en el backend. La ampliación institucional conserva gates propios para [custodia], [despliegue] y [adopción]. [ADR-0002] · [PR #64] |
| Mostrar comprobaciones institucionales con su fecha y modo. | Alejandro, integración del piloto | Los equipos necesitan distinguir lo observado en portales oficiales del avalúo ficticio de la demo. | La vista diferencia lecturas asistidas y controles interactivos. El servicio privado de FIA-054 conserva su propia instalación y validación. [PR #57] · [PR #67] |

## 19 de diciembre de 2026 · Custodia y consultas institucionales

| Decisión | Responsable | Motivo | Consecuencia y evidencia |
| --- | --- | --- | --- |
| Separar el Owner institucional del Registrar técnico en dos cuentas de prueba de Fuji. | Pablo | Separar custodia administrativa y operación. DocumentRegistry histórico 1.0.0 tiene un Registrar configurado de forma inmutable. | El orden acordado es preflight y custodia, autorización y despliegue, y adopción por descriptor de origen. Los recibos históricos siguen verificándose en su contrato. La decisión se aplica a Fuji testnet. [Acuerdo de Pablo] · [custodia] · [despliegue] · [adopción] |
| Habilitar las lecturas de SII y TGR en un servicio privado de la VM existente. | Alejandro | Obtener evidencia desde los portales oficiales para las operaciones de lectura autorizadas del piloto. | El servicio está instalado con redes propias, sin puertos publicados y con Chromium bajo sandbox. El smoke usa portales ficticios. La consulta oficial queda pendiente del predio autorizado. CBR sigue en modo asistido y Mis propiedades conserva el aviso sintético. [FIA-054] · [Recibo de Hetzner] |

La aprobación del corpus, el ensayo con Core Wallet, la declaración de
activos y el acta de freeze se registrarán cuando se produzcan sus evidencias.

[carta Gantt]: https://docs.google.com/spreadsheets/d/1yRg7FhkXPGmKn1W-p0Odrccn43YfgBfhIli-7AyJy60/edit
[Issue de FIA-009]: https://github.com/Grupo-CChdC/cchdc-governance/issues/10
[Inventario PRE]: https://github.com/Grupo-CChdC/cchdc-governance/blob/385708f11a01d7a4f06a6bae13b7e3b0fa2575fb/docs/delivery/fia-004-public-inventory-2026-12-14.md
[Baseline y pauta de evidencia]: https://github.com/Grupo-CChdC/cchdc-governance/blob/667000e95c8707e102b3273ca892df3757be53e7/docs/delivery/fia-043-baseline-2026-12-14.md
[Repositorio FojasIA]: https://github.com/hack-cchc-2026/fojasia
[PR #58]: https://github.com/hack-cchc-2026/fojasia/pull/58
[PR #60]: https://github.com/hack-cchc-2026/fojasia/pull/60
[PR #61]: https://github.com/hack-cchc-2026/fojasia/pull/61
[PR #62]: https://github.com/hack-cchc-2026/fojasia/pull/62
[PR #63]: https://github.com/hack-cchc-2026/fojasia/pull/63
[PR #64]: https://github.com/hack-cchc-2026/fojasia/pull/64
[PR #67]: https://github.com/hack-cchc-2026/fojasia/pull/67
[PR #57]: https://github.com/hack-cchc-2026/fojasia/pull/57
[PR #79]: https://github.com/hack-cchc-2026/fojasia/pull/79
[PR #82]: https://github.com/hack-cchc-2026/fojasia/pull/82
[PR #83]: https://github.com/hack-cchc-2026/fojasia/pull/83
[FIA-014]: https://github.com/hack-cchc-2026/fojasia/issues/24
[ADR-0002]: https://github.com/Grupo-CChdC/cchdc-governance/blob/0efce09592d818d7762e05569eaa71fd0e274bc3/docs/adr/0002-fuji-y-alcance-l1.md
[custodia]: https://github.com/hack-cchc-2026/fojasia/issues/77
[despliegue]: https://github.com/hack-cchc-2026/fojasia/issues/78
[adopción]: https://github.com/hack-cchc-2026/fojasia/issues/80
[Acuerdo de Pablo]: https://github.com/hack-cchc-2026/fojasia/issues/21#issuecomment-7861586010
[FIA-054]: https://github.com/hack-cchc-2026/fojasia/issues/93
[Recibo de Hetzner]: ../institutional_lookup/hetzner-2026-12-19.md
