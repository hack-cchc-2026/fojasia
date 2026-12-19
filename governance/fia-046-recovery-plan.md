# FIA-046 · Plan alternativo (demo y publicación)

## Si Fuji RPC no responde o la lectura institucional falla

1. Mostrar estado **No verificable** en la verificación del manifiesto del expediente.
2. Explicar red objetivo: Avalanche Fuji C-Chain (43113) y que no se afirma confirmación sin bloque canónico.
3. En **Cero Reparo**, si la consulta falla, usar la última lectura exitosa del descriptor publicado (`deployment.json`) solo como referencia documental, **sin** afirmar lectura en vivo.
4. Continuar con checklist, agente y SERVIU pendiente (capacidades sintéticas).

## Si falla Internet o el sitio HTTPS

1. Verificar estado en GitHub Actions ([CD Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/workflows/deploy-hetzner.yml)).
2. Usar el [launcher sintético local](../web/property-demo/README.md) rotulado **entorno local**.
3. Conservar PDFs y manifiestos de [FIA-042](fia-042-guion-cn00.md) para la comparación documental offline.

## Si falla una fuente institucional (SII, TGR, CBR)

1. Mostrar el rótulo ya publicado: lectura asistida, intervención humana o revisión asistida (TGR).
2. No improvisar scraping ni credenciales en vivo.
3. El agente puede **abstenerse** cuando no hay respaldo en expediente (comportamiento esperado).

## Si falla la publicación tras un merge

1. No modificar infraestructura administrativa manualmente fuera del procedimiento acordado.
2. Rollback: `platform/deploy/release_stack.py` → `recover()` usando `promotion.json` (ver [fia-080-r4-2-hetzner.md](../platform/docs/fia-080-r4-2-hetzner.md)).
3. Restaurar frontend y API a la revisión anterior; revalidar `/v1/cn-00/status` y pie de página.
4. Conservar volúmenes PostgreSQL y originales.

## Límites que no se relajan en contingencia

- No ejecutar escrituras Fuji.
- No activar `FOJASIA_PARTICIPANT_OPS` en producción.
- No presentar Anvil o simulación como transacciones Fuji reales.
- No afirmar validación completa de `chainId` por transacción hasta cerrar la
  limitación del adaptador `tx` documentada en la matriz de freeze.