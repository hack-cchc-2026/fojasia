# FOJASIA_FIA080_P06_R1_RELEASE_SCOPE_CORRECTION

Hallazgo FidelIA / GitHub PR [#255](https://github.com/hack-cchc-2026/fojasia/pull/255): diff **tres puntos** (merge-base `54ae816`) mostraba 18 archivos con runtime TGR, aunque el **árbol final** ya coincidía con `main` en backend.

## Causa

Rama `release/fia080-cero-reparo-ux` partió de `54ae816` y acumuló commits intermedios (incl. intentos de merge) que tocaron `platform/runtime/*` y `README.md`. GitHub lista cambios desde el merge-base, no solo el delta del tree vs `HEAD` de `main`.

## Corrección

Reconstrucción **lineal sobre `origin/main` @ `cb89c49`**: un commit con únicamente los 13 artefactos UX (mismo contenido que `1072393` en estáticos/tests/docs).

- TGR del equipo: **preservado** (tomado de `main` en `app.js` y runtime intacto).
- Backend no autorizado en el PR: **eliminado del historial** (no del producto).

## Reporte

Ver commit tras corrección y `gh pr diff 255 --name-only` (debe listar **13** rutas).