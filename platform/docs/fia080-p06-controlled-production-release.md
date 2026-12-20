# FOJASIA_FIA080_P06_CONTROLLED_PRODUCTION_RELEASE

Coordinación: issue [#34](https://github.com/hack-cchc-2026/fojasia/issues/34) · G4 R2 **5/5 PASS** · Lorenzo OK pruebas (Pablo informó).

## Fase 1 — Preflight

| Comprobación | Resultado |
| --- | --- |
| `origin/main` | **`c038e1f`** (PR #256 PDF simple del SII) |
| Producción `/app.js` SHA | Alineado con `c038e1f` |
| `GET /v1/cn-00/status` | `participantOps: false`, `revision: c038e1f…` |
| Diff release vs `main` | 12 rutas (public, styles, tests, docs, capturas) — **0** runtime/blockchain/deploy |
| QR/binding/gateway experimental | **Excluido** |
| Reconciliación baseline | Merge `origin/main` → `release/fia080-cero-reparo-ux` + regresión **165 OK** |

## Fase 2 — PR

Rama publicada: `release/fia080-cero-reparo-ux` → `main`.

## Fase 3 — Gate

- CI: ver PR (no merge automático).
- **FREEZE_EXCEPTION_APPROVED:** pendiente confirmación explícita Alejandro/Lorenzo (OK pruebas ≠ excepción freeze).
- Sin merge hasta excepción; CD Hetzner existente post-merge.

## Fase 4 — Smoke producción (post-deploy)

Pendiente tras merge + CD. Checklist: HTTPS, `#cero-reparo`, 3 antecedentes, confianza, 6 enlaces Fuji, navegación, área de trabajo, QR, WhatsApp, sin errores FE, `participantOps=false`, sin escrituras Fuji.

## Fase 5 — Rollback

Ver [`fia080-p04-cero-reparo-release-readiness.md`](fia080-p04-cero-reparo-release-readiness.md) — restaurar estáticos `c038e1f` (producción efectiva).

## Reporte

Ver bloque final en PR / actualizar tras CI, merge y smoke.