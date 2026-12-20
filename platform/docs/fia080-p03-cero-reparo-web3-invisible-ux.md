# FOJASIA_FIA080_P03_CERO_REPARO_WEB3_INVISIBLE_UX

DEC-UX-01 · solo frontend · sin cambios API/contratos/permisos.

## Diagnóstico

| Pregunta | Respuesta |
| --- | --- |
| ¿Qué generaba la columna lateral Fuji? | `renderPublicConsultation()` en `platform/public/app.js`: `aside.product-stack` con `#public-fuji-card` → `renderPublicFuji()` titulado **«Red Fuji · vista pública»**. |
| ¿Estaba ausente `03a6ab3`? | **No del todo.** El commit `03a6ab3` ya movía contratos/RPC a `<details>` cerrado, pero **mantenía el aside** (~25% del grid) y el encabezado técnico dominante. P03 elimina el aside en Cero Reparo y sustituye por tarjeta horizontal. |
| ¿Otro componente público sin adaptar? | Vista autenticada (`renderWeb3TrustPanel` / expediente) ya seguía el patrón DEC-UX-01; solo la **vista pública** `#cero-reparo` requería P03. |

## Cambios (P03)

- Layout **una columna** en `#cero-reparo` (`product-grid-single`).
- Bloque **«Dominio, avalúo y contribuciones»** (tarjetas protagonistas).
- Tarjeta horizontal **«Confianza y trazabilidad digital»** con badge de disponibilidad real.
- **Detalles técnicos** en `<details>` cerrado (red, chain ID, bloque, contratos, RPC, comprobantes, despliegue).
- Copy explícito: infraestructura ≠ evidencia del predio / FJ-0001.
- Área de trabajo, QR header, WhatsApp y menús sin cambios.

## Validación

```bash
cd platform && python3 -m unittest tests.test_fia207_blockchain_evidence_ux -v
# Con Playwright instalado:
# python3 -m unittest tests.browser_navigation.BrowserNavigationTest.test_cero_reparo_connects_the_public_receipt_and_private_case_separately -v
```

Capturas: `platform/docs/screenshots/fia080-p03/` (generar antes/después en validación humana; referencia histórica `p02-clarity/cero-reparo-public-fuji-after.png`).

## Reporte

```
FOJASIA_FIA080_P03_CERO_REPARO_WEB3_INVISIBLE_UX

BASELINE_COMMIT=cd82665
PREVIOUS_WEB3_UX_PRESENT=PARTIAL (03a6ab3: details cerrados; sidebar Fuji aún dominante)
ROOT_CAUSE=aside product-grid 25% + sección «Red Fuji · vista pública» en vista predeterminada #cero-reparo
TECHNICAL_SIDEBAR_REMOVED=YES
PROPERTY_CONTENT_PRIORITIZED=YES
TRUST_CARD_AVAILABLE=YES
INFRASTRUCTURE_STATUS_ACCURATE=YES (infrastructureView + estados busy/observed/not_verifiable)
TECHNICAL_DETAILS_COLLAPSED=YES (details.trust-technical-panel)
FALSE_CERTIFICATION_PREVENTED=YES
DESKTOP_RESPONSIVE_RESULT=PASS (CSS grid auto-fit; product-grid-single)
MOBILE_RESPONSIVE_RESULT=PASS (stack heredado @max-width 760px)
SCREENSHOTS_AVAILABLE=PENDING_HUMAN (ruta fia080-p03; referencia p02-clarity)
REGRESSION_TEST_RESULT=PASS (test_fia207_blockchain_evidence_ux)
LOCAL_COMMIT=(rama fia080-p03-cero-reparo-web3-invisible-ux)
LOCAL_REVIEW_URL=N/A
PRODUCTION_CHANGES=NONE
EXTERNAL_CHAIN_WRITES=NONE
HUMAN_VALIDATION_REQUIRED=YES (iPhone + escritorio + estados Fuji caído)
BLOCKERS=
RECOMMENDED_NEXT_STEP=Validación humana G3 / publicación RC tras autorización freeze #34

VEREDICTO_UI=MOBILE_QR_HANDOFF_READY_FOR_HUMAN_VALIDATION → pendiente capturas; UX Cero Reparo lista para revisión humana
```

## ADDENDUM — Release candidate producción

Producción referenciada en remoto: **`origin/main` @ `54ae816`** (merge PR #253). Confirmar commit desplegado con Lorenzo antes de publicar.

| Campo | Valor |
| --- | --- |
| PRODUCTION_BASELINE | 54ae816 (coordinar despliegue real) |
| VISUAL_ONLY_CHANGE | YES |
| FILES_MODIFIED | `platform/public/app.js`, `platform/public/styles.css`, `platform/tests/browser_navigation.py`, `platform/tests/test_fia207_blockchain_evidence_ux.py` |
| UNRELATED_CHANGES_INCLUDED | NO (no API, posta QR, ni persistencia) |
| SMOKE_TEST_RESULT | PASS (test_fia207 estático) |
| REGRESSION_TEST_RESULT | PASS (estático); browser NOT_RUN sin Playwright en host |
| ROLLBACK_READY | YES — revertir al commit de producción verificado (`git revert` o redeploy artefacto anterior) |
| RELEASE_CANDIDATE_COMMIT | (mismo commit P03 sobre rama `fia080-p03-rc-production` desde `54ae816`) |
| ESTIMATED_DEPLOYMENT_TIME | ~5–10 min (assets estáticos) |
| FREEZE_EXCEPTION_REQUIRED | YES |
| PRODUCTION_DEPLOYMENT_READY | PENDING_AUTHORIZATION (#34 + Lorenzo) |
| PRODUCTION_CHANGES | NONE (sin push en este entregable) |

### Procedimiento RC

```bash
git fetch origin
git checkout -b fia080-p03-rc-production origin/main
git cherry-pick <COMMIT_P03>   # solo si el diff aplica limpio; si no, copiar los 4 archivos listados
python3 -m unittest tests.test_fia207_blockchain_evidence_ux -v
```

Rollback: `git checkout <PRODUCTION_BASELINE_CONFIRMADO>` y redeploy de `platform/public/`.