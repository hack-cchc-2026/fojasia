# FIA-031 · Propuesta y decisión en CN-00

En **Fuentes y solicitud**, **Revisar propuesta del agente** obtiene una
propuesta de la API con cita, versión documental, responsable, destino
sintético y próximo paso. La recuperación usa la autorización del expediente
y el lector acotado de LangChain. Un expediente sin inscripción o con evidencia
insuficiente queda en pausa.

Se usa el flujo determinista de FIA-030 y el validador de citas FIA-035 del
[repositorio de agente]. Este fallback reutiliza las dependencias fijadas
del piloto. LangGraph requeriría validar su incorporación al entorno y su
gate de ejecución. La propuesta queda separada de la aprobación. El backend
revalida el documento antes de abrir una solicitud y conserva el registro de
la decisión, la versión y el evento en PostgreSQL. La API enlaza la decisión
vigente con el mismo documento en la consulta de propuesta.

`python -m unittest runtime.test_workflow_plan -v` comprueba la propuesta con
cita, la falta de inscripción, la abstención y la capacidad vencida. El smoke
integrado comprueba autenticación, replay, rechazo, aprobación y consulta
posterior del mismo evento desde la API.

[Issue FIA-031]: https://github.com/hack-cchc-2026/fojasia/issues/20
[repositorio de agente]: https://github.com/Grupo-CChdC/cchdc-agent/tree/b77a3c30ac708c755e00252d4deaeed20c8724be/fojasia_agent
