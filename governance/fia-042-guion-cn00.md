# FIA-042 · Guion y datos de prueba de CN-00

El recorrido principal es **CN-00, expediente FJ-0001**, con contexto CN-01
de compraventa. CN-02 a CN-04 quedan como escenarios futuros. El guion sigue
el [guion operativo en Drive] y dura aproximadamente cinco minutos como pauta
de ensayo, ajustable al formato oficial. Alejandro confirmó el 19/12/2026 que
él y Lorenzo revisaron el guion y aceptaron el reparto de las postas de la tabla.

## Preparación

| Material | Resultado esperado |
| --- | --- |
| [PDF original][original] y [PDF alterado][alterado] de FIA-042 | La superficie ficticia cambia de 100,0 a 120,0 m² en la primera página. La versión alterada tiene una huella distinta. |
| [Manifiesto de los fixtures][fixture-manifest] | Contiene tamaños, huellas y discrepancia esperada de ambos PDF. |
| [CN-00 publicado][sitio] | El expediente de piloto conserva su propia inscripción, aprobación y manifiesto. La UI descarga el original custodiado. |
| Manifiesto descargado desde la etapa Verificar en Fuji | El original coincide con el recibo del piloto. Una copia de ese JSON con una modificación verificable difiere. Sin confirmación comprobable se muestra No verificable. |

Los PDF de FIA-042 sirven para explicar la discrepancia del fixture. La
verificación pública de Fuji usa los bytes del manifiesto del expediente
publicado y su recibo de origen. Los documentos son ficticios y la
comprobación acredita la integridad de la copia asociada al recibo.

## Recorrido de ensayo

| Tiempo | Responsable | Etapa y resultado esperado |
| --- | --- | --- |
| 0:00–0:30 | Lorenzo / gestor | UC-01 · Abrir CN-00 en FJ-0001. Identificar el expediente sintético y el contexto de compraventa. |
| 0:30–1:20 | Lorenzo / gestor | UC-02 · Mostrar el checklist, el campo faltante de SERVIU, responsable y próximo paso. La entrega sigue pendiente. |
| 1:20–2:05 | Alejandro / gestor | UC-03 · En Fuentes y solicitud, abrir la propuesta con cita y modo simulado. Revisar la procedencia y los límites de las lecturas asistidas. |
| 2:05–2:40 | Lorenzo / aprobador | UC-04 · Mostrar el alcance y la decisión registrada. En un entorno aislado, el rechazo deja la recepción bloqueada. |
| 2:40–3:00 | Lorenzo / gestor | UC-05 · Mostrar la recepción de prueba y descargar la inscripción desde el expediente. |
| 3:00–3:40 | Lautaro / profesional | UC-06 · Comparar la superficie de los dos PDF del fixture y revisar la cita de `certificado` y la abstención de `astronomía` en el piloto. |
| 3:40–4:10 | Lautaro / profesional | UC-07 · Mostrar la revisión y el manifiesto de la misma versión. |
| 4:10–4:40 | Pablo / verificador | UC-08 · Probar el manifiesto original, la copia con cambios y la alternativa No verificable ante falta de confirmación. |
| 4:40–5:00 | Alejandro / Lorenzo | Abrir Mis propiedades. Mostrar el aviso simulado, sus dos períodos y el siguiente paso tras reabrir la pestaña. |

Si el RPC falla durante el ensayo, usar la vista **No verificable** y
continuar con el checklist. El ambiente local con datos sintéticos permite
probar el aviso y la contingencia del recorrido [Mis propiedades].

## Cinco preguntas para la presentación

El [guion PRE] desarrolla las cinco preguntas sobre el agente. Para presentar
el piloto publicado, usar estas respuestas:

1. **¿Quién responde por el agente?** El gestor conduce el expediente y el
   profesional decide qué evidencia basta para su revisión.
2. **¿En qué momento interviene?** En Fuentes y solicitud, el gestor pide una
   propuesta para el caso y la versión vigentes. El sistema revisa los avalúos
   sintéticos de Mis propiedades por separado, según su programación.
3. **¿Qué autonomía tiene?** Recupera citas de prueba, señala faltantes y se
   abstiene cuando no encuentra respaldo. La plataforma controla permisos y
   el aprobador decide el alcance antes de la recepción.
4. **¿Cómo se corrige una propuesta?** El aprobador puede rechazarla y la
   recepción queda bloqueada. El gestor puede preparar una nueva propuesta
   para revisión y consultar la decisión anterior en el historial.
5. **¿Qué hace falta para operar en una empresa?** Confirmar responsables,
   canales institucionales autorizados, protección de datos y un corpus
   jurídico revisado. El [banco jurídico] conserva su evaluación pendiente.

## Evidencia del 19/12/2026

- Se cotejaron los dos PDF de ensayo con sus huellas y tamaños. Difieren en
  un byte y reproducen el cambio de 100,0 a 120,0 m² declarado en el manifiesto.
- Pasaron 12 pruebas de Chromium y seis del checklist. Los casos cubren el
  regreso al piloto, el folio SERVIU faltante, el historial de rechazo, el
  original y la copia alterada, la contingencia No verificable y el aviso
  simulado al reabrir Mis propiedades.
- HTTPS respondió con frontend `097fb5edb2ec34d2e8f40de04e38faef7170dd12` y
  API y agente `cf4395cf3044021702f36c6c2214410405a730ab`. La evidencia
  autenticada del rechazo, recepción y recibo de origen se conserva en las
  [pruebas de aprobaciones] y las [pruebas de recepción]. Se usa el recibo
  existente de Fuji C-Chain (43113).

Los dos ensayos de equipo con Core Wallet se registran en [FIA-045]. La
presentación de entrega se sigue en [FIA-047].

[Issue FIA-042]: https://github.com/hack-cchc-2026/fojasia/issues/16
[Guion operativo en Drive]: https://docs.google.com/document/d/1cIsp6tdvJ1_Uhx5T8CT5BtPVBjmVI5V_pT3dMdehht4/edit
[sitio]: https://fojasia.layontronic.com/
[Mis propiedades]: ../web/property-demo/README.md
[original]: https://github.com/Grupo-CChdC/cchdc-governance/blob/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/demo/fia-042/original.pdf
[alterado]: https://github.com/Grupo-CChdC/cchdc-governance/blob/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/demo/fia-042/alterado.pdf
[fixture-manifest]: https://github.com/Grupo-CChdC/cchdc-governance/blob/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/demo/fia-042/manifest.json
[guion PRE]: https://github.com/Grupo-CChdC/cchdc-governance/blob/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/delivery/fia-042-demo-script-2026-12-14.md#cinco-preguntas-agénticas
[banco jurídico]: https://github.com/hack-cchc-2026/fojasia/issues/112
[pruebas de aprobaciones]: ../platform/tests/fia-041-hetzner.md
[pruebas de recepción]: ../platform/tests/fia-033-recepcion.md
[FIA-045]: https://github.com/hack-cchc-2026/fojasia/issues/31
[FIA-047]: https://github.com/hack-cchc-2026/fojasia/issues/33
