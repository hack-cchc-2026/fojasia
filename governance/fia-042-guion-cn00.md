# FIA-042 · Guion y datos de prueba de CN-00

El recorrido principal es **CN-00, expediente FJ-0001**, con contexto CN-01
de compraventa. CN-02 a CN-04 quedan como escenarios futuros. El guion dura
aproximadamente cinco minutos como pauta de ensayo y sigue el [guion operativo en Drive]. La duración oficial y
las personas que harán cada posta quedan por confirmar con el equipo.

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

| Tiempo | Responsable propuesto | Etapa y resultado esperado |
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
Para el cierre de preparación quedan la revisión conjunta con Lorenzo y
la confirmación de las postas asignadas.

[Issue FIA-042]: https://github.com/hack-cchc-2026/fojasia/issues/16
[Guion operativo en Drive]: https://docs.google.com/document/d/1cIsp6tdvJ1_Uhx5T8CT5BtPVBjmVI5V_pT3dMdehht4/edit
[sitio]: https://fojasia.layontronic.com/
[Mis propiedades]: ../web/property-demo/README.md
[original]: https://github.com/Grupo-CChdC/cchdc-governance/blob/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/demo/fia-042/original.pdf
[alterado]: https://github.com/Grupo-CChdC/cchdc-governance/blob/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/demo/fia-042/alterado.pdf
[fixture-manifest]: https://github.com/Grupo-CChdC/cchdc-governance/blob/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/demo/fia-042/manifest.json
