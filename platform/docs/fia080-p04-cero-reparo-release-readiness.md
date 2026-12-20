# FOJASIA_FIA080_P04_CERO_REPARO_RELEASE_READINESS

Freeze [#34](https://github.com/hack-cchc-2026/fojasia/issues/34) vigente · **sin publicar** hasta excepción explícita.

## Producción (pendiente confirmación humana)

| Campo | Valor |
| --- | --- |
| Referencia git | **`origin/main` @ `54ae816`** — merge PR #253 (*agent-sii-pdf-tgr-handoff*) |
| Verificación Lorenzo | **Pendiente firma** — evidencia técnica alinea prod con `54ae816` |
| SHA `app.js` prod = `54ae816` | `5a3a47b71f0f7702015c93284fa3f97321ac9e41c40c71b96d74d23311db915d` (curl 2026-12-20) |

## Rama release (solo visual)

| Campo | Valor |
| --- | --- |
| Rama | **`release/fia080-cero-reparo-ux`** |
| Baseline | `54ae816` |
| Dependencia UX (solo `platform/public` + tests) | `03a6ab3` vía commit `a6cbf6e` — FIA207/FIA080 P02+R2 **sin** FIA213 persistencia, FIA219 QR ni binding |
| RC P03 Cero Reparo | **`910e424`** (= contenido funcional de `f66356b`) |

### Diff verificado vs `54ae816`

```
platform/docs/fia080-p03-cero-reparo-web3-invisible-ux.md
platform/docs/screenshots/fia080-p03/.gitkeep
platform/public/app.js
platform/public/styles.css
platform/tests/browser_navigation.py
platform/tests/test_fia207_blockchain_evidence_ux.py
```

**`platform/runtime` / `agent` / deploy / BD:** sin cambios (`BACKEND_CHANGES=NONE`).

**QR / gateway / binding / persistencia experimental:** excluidos del diff (`QR_FEATURE_EXCLUDED=YES`).

## Preview local aislado (18086)

No modifica runtimes **18080**, **18081**, **18084**.

1. Sincronizar estáticos RC:  
   `rsync -a platform/public/ .fia080-rc-state/frontend/current/`
2. Edge Caddy dedicado (comparte solo red `fojasia_demo_ux_edge` → API demo existente; lectura Fuji vía RPC testnet, **sin escrituras**):  
   config en `/tmp/fojasia-fia080-rc-edge/` (puerto **18086**).
3. URL revisión: **`http://127.0.0.1:18086/#cero-reparo`**

Regenerar edge:

```bash
cd /tmp/fojasia-fia080-rc-edge && docker compose -f compose.json up -d --force-recreate
```

## Estados Fuji (solo lectura)

| Estado UX | Origen | Evidencia RC |
| --- | --- | --- |
| **Disponible** | `fuji-publico` → `observed` + infra OK | Preview 18086 + capturas |
| **Pendiente** | `busy` / `fujiLoading` | Lógica `publicInfrastructureUx()` (P02/P03); validación mock en `tests.browser_navigation` |
| **Desconocido / no verificable** | `not_verifiable` / error fetch | Misma función; sin mutar producción |
| **Caído** | timeout RPC (demo) | No forzado en prod; usar mock en pruebas Playwright |

## Checklist UI (#cero-reparo)

| Ítem | Resultado |
| --- | --- |
| Navegación pública (menú, sin login) | PASS (snapshot browser 18086) |
| Dominio, avalúo, contribuciones protagonistas | PASS |
| Área de trabajo (enlace header) | PASS |
| QR público (header) | PASS |
| WhatsApp | PASS |
| Detalles técnicos colapsados (`<details>`) | PASS |
| Sin «Red Fuji · vista pública» dominante | PASS |
| Overflow horizontal móvil 390px | PASS (`scrollWidth === 390`) |

Capturas:

- `platform/docs/screenshots/fia080-p04/cero-reparo-desktop-fuji-disponible.png`
- `platform/docs/screenshots/fia080-p04/cero-reparo-mobile-fuji-disponible.png`

## Pruebas

```bash
cd platform
python3 -m unittest tests.test_fia207_blockchain_evidence_ux -v
python3 -m unittest discover -s tests -p 'test_*.py' -q   # RC @ 910e424
```

| Suite | Resultado |
| --- | --- |
| Smoke UX strings | **PASS** (`test_fia207_blockchain_evidence_ux`) |
| Regresión `tests/test_*.py` | **PASS** — 165 OK, 15 skipped (~136 s) |
| Playwright `browser_navigation` | **NO_RUN** (Playwright no instalado en host); validación manual browser 18086 |

## Publicación y rollback (procedimiento)

**Precondiciones:** excepción freeze #34 · commit producción confirmado por Lorenzo = baseline de la rama.

**Publicación (cuando autorizado):**

1. Merge o despliegue **solo** artefactos `platform/public/*` (+ capturas/doc opcional) desde `release/fia080-cero-reparo-ux` @ `910e424`.
2. No desplegar API/contratos/compose distintos al baseline prod.
3. Tras deploy: smoke `/#cero-reparo`, `GET /v1/cn-00/fuji-publico` (lectura), menú público.

**Rollback:**

1. Restaurar estáticos del commit producción confirmado (`54ae816` o el hash acordado).
2. Invalidar caché CDN/edge si aplica (`Cache-Control: no-cache` en estáticos).
3. Verificar ausencia de tarjeta P03 y reaparición del layout previo en Cero Reparo.

## Reporte

```
FOJASIA_FIA080_P04_CERO_REPARO_RELEASE_READINESS

PRODUCTION_COMMIT_CONFIRMED=54ae816 (SHA app.js prod OK; firma Lorenzo pendiente)
RELEASE_BRANCH=release/fia080-cero-reparo-ux
RELEASE_CANDIDATE_COMMIT=910e424
VISUAL_ONLY_DIFF_VERIFIED=YES (6 paths vs 54ae816; 0 runtime)
QR_FEATURE_EXCLUDED=YES
BACKEND_CHANGES=NONE
BROWSER_VALIDATION_RESULT=PASS_MANUAL_18086 (Playwright NO_RUN)
DESKTOP_SCREENSHOT=platform/docs/screenshots/fia080-p04/cero-reparo-desktop-fuji-disponible.png
MOBILE_SCREENSHOT=platform/docs/screenshots/fia080-p04/cero-reparo-mobile-fuji-disponible.png
SMOKE_RESULT=PASS
REGRESSION_RESULT=PASS (165 OK, 15 skipped)
ROLLBACK_READY=YES (procedimiento arriba; baseline 54ae816)
LOCAL_REVIEW_URL=http://127.0.0.1:18086/#cero-reparo
HUMAN_VALIDATION_READY=YES (Lorenzo: confirmar prod + walkthrough G2/G3 en 18086)
FREEZE_EXCEPTION_APPROVED=NO
PRODUCTION_CHANGES=NONE
BLOCKERS=Confirmación Lorenzo del commit en prod; excepción freeze #34; Playwright opcional en CI/host
RECOMMENDED_NEXT_STEP=Solicitar excepción freeze → validación humana Lorenzo en 18086 → promover solo estáticos tras OK
```