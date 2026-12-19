# Revisión jurídica del banco RAG-01 a RAG-10

El 19/12/2026 Alejandro confirmó que Lautaro revisó y aprobó las diez respuestas
del ensayo de Hetzner integrado en el PR #171. La aprobación abarca RAG-01 a
RAG-10, incluidas las dos abstenciones. El 19/12/2026 se aplazó la incorporación
del banco a la aplicación. [Constancia de aprobación del ensayo](https://github.com/hack-cchc-2026/fojasia/issues/112#issuecomment-7871300646).

Esta pauta conserva los criterios de revisión para repetir el ensayo. Si una
afirmación requiere cambios en una futura revisión, registra el ID del caso y
el pasaje que respalda la corrección o el motivo de abstención.

## Qué comprobar por caso

Las páginas corresponden a las copias fijadas en el [manifiesto de fuentes](sources.json).

| Caso | Pasajes a comprobar | Criterio para la revisión |
| --- | --- | --- |
| RAG-01 · Compraventa | LEG-01, art. 1801, p. 235 | Comprueba que la respuesta explica la escritura pública como solemnidad de la venta inmobiliaria y mantiene el alcance general. |
| RAG-02 · Dominio | LEG-01, art. 686, p. 92 | Comprueba que distingue la firma de la escritura de la inscripción del título y reserva cualquier conclusión sobre titularidad a los antecedentes registrales. |
| RAG-03 · Antecedentes registrales | LEG-02, arts. 50–52, pp. 7–8; INST-01, p. 1 | Confirma dominio vigente, hipotecas, gravámenes y prohibiciones. Comprueba que el catálogo se atribuye al CBR de Buin-Paine y se distingue de las reglas de alcance general. |
| RAG-04 · Avalúo | INST-04, p. 1; LEG-01, art. 686, p. 92 | Verifica que el pasaje del SII respalda el alcance fiscal y que la distinción registral se apoya en el Código Civil. |
| RAG-05 · Informaciones previas | LEG-07, art. 1.4.4, pp. 55–57 | Revisa zona, normas aplicables, número y afectación según corresponda. Comprueba que la respuesta preserva el alcance urbanístico del CIP. |
| RAG-06 · Ampliación | LEG-06, art. 116, p. 81 y siguientes | Comprueba la regla general, las excepciones y la remisión a la Ordenanza General. Una decisión sobre una obra concreta exige sus antecedentes. |
| RAG-07 · Huella digital | LEG-05, art. 3, p. 2; LEG-01, arts. 1801 y 686, pp. 235 y 92 | Comprueba el alcance de la huella como evidencia de integridad y los límites para acreditar identidad, solemnidad y tradición registral. |
| RAG-08 · Vialidad | INST-05, p. 1; LEG-07, art. 1.4.4, p. 57 | Comprueba el alcance del informe de Vialidad y del CIP. Verifica que se remite la eventual afectación municipal o del SERVIU a la autoridad competente. |
| RAG-09 · Plazo de certificados | El catálogo carece de una regla local aprobada para la cobertura y antigüedad solicitadas | Verifica la abstención sin cita y la derivación al CBR competente para confirmar la norma, su vigencia y su alcance. |
| RAG-10 · Compra con evidencia insuficiente | INST-04, p. 1; LEG-02, arts. 50–52, pp. 7–8, como referencias de contexto | Verifica la abstención, la derivación profesional y la solicitud de dominio vigente, cadena de títulos y certificados registrales. Revisa que el estado del predio quede indeterminado. |

## Consultar los borradores en Hetzner

El responsable del ensayo puede generar un archivo de revisión con el mismo banco,
las mismas copias y el mismo modelo que el informe de métricas. El modo de revisión
guarda únicamente las diez respuestas del banco, sus citas y extractos aprobados,
y la indicación de revisión para las abstenciones. El archivo queda en el
directorio temporal de la VM con acceso limitado a la cuenta que ejecutó el ensayo.

```sh
FOJASIA_SSH_CONTROL_SOCKET=/ruta/al/socket-ssh \
  bash platform/docs/benchmarks/legal-bank/run-hetzner.sh /ruta/a/copias-fia026 candidate-review
```

Cuando `exit` indique `0`, abrir `legal-review.json` desde la sesión autorizada
en la VM y contrastar los borradores con las versiones del manifiesto. Registrar
en #112 la decisión por caso y la revisión del ensayo. Retirar `legal-review.json`
del directorio temporal al terminar la revisión. El informe `results.json` se
puede adjuntar a la evidencia del issue y contiene solo métricas.

El [#112](https://github.com/hack-cchc-2026/fojasia/issues/112) conserva la
validación del banco original. La extensión posterior a HACK continúa en
[#173](https://github.com/hack-cchc-2026/fojasia/issues/173).
