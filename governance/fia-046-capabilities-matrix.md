# FIA-046 · Matriz de capacidades (demo vs real)

| Capacidad | Estado demo | Evidencia | Limitación |
| --- | --- | --- | --- |
| Portada, navegación, identidad gubernamental 320px | **Real** publicada | CI Chromium · [cn00-identidad-visual.md](../platform/tests/cn00-identidad-visual.md) | — |
| CN-00 / FJ-0001 expediente | **Sintético** | PostgreSQL piloto | No caso real |
| Autenticación enlace un solo uso | **Real** mecanismo | `workspace_access` | Enlace fuera del repo |
| Agente LangGraph + citas/abstención | **Real** motor, datos sintéticos | `/v1/cn-00/status` orchestration=langgraph | — |
| Consulta avalúo público SII | **Real** canal público / fixture | FIA-054 según despliegue | No es inscripción real |
| Fuentes TGR/CBR/SERVIU en UI | **Asistido / pendiente / manual** | [institutional_lookup/README.md](../institutional_lookup/README.md) | SERVIU pendiente |
| Checklist y entrega | **Sintético** | `delivery.js` · `canSend=false` | SERVIU incompleto |
| Aprobación / rechazo por rol | **Real** flujo API | Pruebas aprobaciones/recepción | Datos ficticios |
| Verificación manifiesto Fuji (piloto) | **Real** si RPC ok | UI Verificar | No jurídico |
| Cero Reparo · 6 contratos | **Lectura Fuji real** | observe-institutional / UI | Sin binding FJ-0001 |
| Smoke institucional | **Real** on-chain | tx smoke-verification | Infraestructura, no expediente |
| Histórico DocumentRegistry | **Real** lectura | count 4 preservado | Separado de institucional |
| Mis propiedades · alerta | **Simulación** | property_tracking | Avalúos ficticios |
| Deduplicación de avisos | **Real** lógica demo | test_tracking | Un aviso por predio/valor |
| Participant ops / firma R4 | **Desactivado** prod | `participantOps=false` | Habilitar solo en ensayo |
| E2E Anvil R4.3.1 | **Simulado** local | test_participant_ops_anvil | No Fuji |
| E2E Fuji escrituras | **Pendiente** | planHash fijado | CTO + firmante |
| Validación `tx` / `chainId` en adaptador | **Parcial** | `checkChain(43113)` + tests R4.3.1 | `chainId` en respuesta `tx` aún constante; pendiente antes de Fuji |
| Aislamiento conciliaciones tardías (intentos distintos) | **Parcial** | H01 tests | Endurecimiento pendiente con firmante Fuji real |