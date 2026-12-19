# FIA-046 · Guion técnico de demostración (~5 minutos)

Reproducible sobre [https://fojasia.layontronic.com/](https://fojasia.layontronic.com/)
con baseline `7df03ebf789ad3de9056e779e637bf1d5326ba2e`. Rotular siempre
**simulación**, **sintético**, **lectura Fuji** o **pendiente**.

**Preparación (sin exponer secretos):** el operador emite en la VM un enlace
de un solo uso (`runtime.workspace_access gestor|aprobador|profesional`) y lo
entrega por el canal privado del equipo. Vence en 15 minutos.

| Tiempo | Paso | Qué mostrar | Naturaleza |
| --- | --- | --- | --- |
| 0:00–0:30 | 1. Acceso | Portada, pie con commit `7df03eb`, PR #159 | **Real** (HTTPS/CD) |
| 0:30–1:00 | 2. CN-00 / FJ-0001 | Abrir enlace personal → escenario CN-00 | **Sintético** (piloto) |
| 1:00–1:15 | 3. Identificación | Referencia FJ-0001, rol, versión documental | **Sintético** |
| 1:15–2:00 | 4. Fuentes | SII/TGR/CBR rotulados; TGR revisión asistida si aplica | **Asistido / simulado / pendiente** |
| 2:00–2:30 | 5. Validación documental | Checklist: CBR condicionado a inscripción ficticia | **Sintético** |
| 2:30–3:10 | 6. Verificación blockchain | Manifiesto del expediente: Coincide / No coincide / No verificable | **Real** si RPC Fuji responde |
| 3:10–3:50 | 7. Seis contratos | **Cero Reparo** → bloque Fuji, direcciones, recibo infraestructura | **Lectura Fuji real** |
| 3:50–4:10 | 8. Histórico vs institucional | Smoke `ev-66955…` = infraestructura; histórico count 4 preservado; FJ-0001 unbound | **Distinción explícita** |
| 4:10–4:30 | 9. SERVIU | Folio faltante, **Entrega pendiente**, envío no habilitado | **Sintético pendiente** |
| 4:30–5:00 | 10. Seguimiento | Mis propiedades: activar Buin 123-45, cerrar pestaña, reabrir → un aviso **Simulación** deduplicado | **Simulación** servidor |

## Mensajes obligatorios al público

- La comprobación de integridad documental **no es certificación jurídica**.
- Las transacciones **Anvil** y las wallets **sintéticas** no son evidencia Fuji real.
- **No hay escrituras Fuji** ni `participantOps` en producción en este corte.
- Los once pasos E2E Fuji del plan están **preparados** (R4.3.1) pero **no autorizados**.

## Contingencia rápida

Si falla un paso, seguir [fia-046-recovery-plan.md](fia-046-recovery-plan.md).

Guion ampliado de ensayo: [fia-042-guion-cn00.md](fia-042-guion-cn00.md).