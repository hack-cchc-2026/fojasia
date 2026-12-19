# FIA-037 · Bloqueo de una herramienta del agente

Abre CN-00 con una credencial del piloto y entra a **Fuentes y solicitud**.
Selecciona **Comprobar bloqueo del agente**. El backend verifica el acceso
al expediente y prueba la herramienta de simulación con la misma lista de
permisos FIA-035 que genera la propuesta. El intento devuelve
**Herramienta bloqueada**. La vista indica que la decisión corresponde al
aprobador y orienta a revisar la propuesta y solicitar aprobación.

El ensayo usa una sola operación de lectura autenticada. El backend no
modifica documentos, aprobaciones ni historial. El smoke compara el expediente
antes y después, y comprueba que no se autoriza ejecución externa.
Chromium verifica el motivo, el próximo paso y que la vista solo hace un GET.
La prueba comprueba que el mensaje completo cabe en una pantalla de 320 px.

[Issue FIA-037]: https://github.com/hack-cchc-2026/fojasia/issues/29
