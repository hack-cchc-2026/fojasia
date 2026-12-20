# FOJASIA_FIA080_P06_CONTROLLED_PRODUCTION_RELEASE

Coordinación: issue [#34](https://github.com/hack-cchc-2026/fojasia/issues/34) · G4 R2 **5/5 PASS** · Lorenzo OK pruebas (Pablo informó).

## Fase 1 — Preflight

| Comprobación | Resultado |
| --- | --- |
| `origin/main` | **`cb89c49`** (PR #254 TGR adjunto) |
| Producción `/app.js` SHA | Alineado con `cb89c49` antes del deploy visual |
| `GET /v1/cn-00/status` | `participantOps: false`, `revision: cb89c49…` |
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

Ver [`fia080-p04-cero-reparo-release-readiness.md`](fia080-p04-cero-reparo-release-readiness.md) — restaurar estáticos `cb89c49` (o revisión acordada).

## Reporte

Ver bloque final en PR / actualizar tras CI, merge y smoke.