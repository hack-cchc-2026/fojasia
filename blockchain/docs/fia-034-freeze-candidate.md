# FIA-046 · Matriz definitiva de evidencia (freeze técnico)

Candidato de freeze para [#34](https://github.com/hack-cchc-2026/fojasia/issues/34).
No cierra #80, #31, #34 ni #33. **No constituye certificación jurídica** ni
sustituye la revisión del equipo sobre corpus, convenios o métricas.

Baseline estable aceptado por FidelIA: **FIA-080-R4.3.1** integrado con
escrituras Fuji deshabilitadas y `participantOps=false` en producción.

## Revisiones y publicación

| Elemento | Valor | Evidencia verificable |
| --- | --- | --- |
| Revisión de código aceptada | `7df03ebf789ad3de9056e779e637bf1d5326ba2e` | [commit](https://github.com/hack-cchc-2026/fojasia/commit/7df03ebf789ad3de9056e779e637bf1d5326ba2e) |
| Integración R4.3.1 | PR [#159](https://github.com/hack-cchc-2026/fojasia/pull/159) fusionado | Merge commit anterior |
| Revisión publicada (frontend, API, agente) | `7df03ebf789ad3de9056e779e637bf1d5326ba2e` | [producción](https://fojasia.layontronic.com/) · pie de página y `/v1/cn-00/status` |
| CI post-merge | SUCCESS | [run 50502254615](https://github.com/hack-cchc-2026/fojasia/actions/runs/50502254615) |
| CD Hetzner post-merge | SUCCESS | [run 50502357337](https://github.com/hack-cchc-2026/fojasia/actions/runs/50502357337) |
| Contrato administrativo CD | Sin cambios en R4.3.1 | `.github/workflows/deploy-hetzner.yml` intacto |
| Rollback operativo | `platform/deploy/release_stack.py` (`recover` / `promotion.json`) | [procedimiento Hetzner](../../platform/docs/fia-080-r4-2-hetzner.md) |

## Perfil, plan y puertas de escritura

| Control | Estado |
| --- | --- |
| `activeProfile` | `fuji-c-chain` (sin activar perfil institucional de ejecución) |
| `planHash` E2E (manifest canónico) | `3b887b74990630017a7e784952202b5c0b77681b70df1d161b9736f657aa1527` |
| `participantOps` en producción | **false** |
| `fuji_writes_enabled()` | **false** (hardcoded) |
| Escrituras Fuji en esta integración | **ninguna** |

## Contratos desplegados en Fuji (lectura)

Deployment ID `df7306cd-020d-4e30-8161-09f74ec16ddb`. Descriptor:
`blockchain/deployments/fuji-c-chain/fojasia-institutional/deployment.json`.

| Contrato | Dirección | Versión | ABI |
| --- | --- | --- | --- |
| ParticipantRegistry | `0x4EA3664EeE022d279b20F8EF100e192E6f881471` | fj-0001 | `abi/ParticipantRegistry.json` |
| HandoffRegistry | `0x2d75dD7614c210b9F57086A36B682215d8fe8CF3` | fj-0001 | `abi/HandoffRegistry.json` |
| CaseRegistry | `0x5209348F7840cbde9d4FEACF12E71159E6D72128` | fj-0001 | `abi/CaseRegistry.json` |
| ApprovalRegistry | `0xCBCE6aAD88522700057eF45C8824DB262fc36E76` | fj-0001 | `abi/ApprovalRegistry.json` |
| ManifestRegistry | `0xFd11F4ecc612800f119fBF82b8860217addfb18B` | fj-0001 | `abi/ManifestRegistry.json` |
| DocumentRegistry institucional | `0x1235806bd3977D92Df0130518B16ED1478C19e80` | 1.0.0 | `abi/DocumentRegistry.json` |
| DocumentRegistry histórico (preservado) | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c` | 1.0.0 | descriptor histórico en deployment |

Lectura agregada: `node blockchain/src/observe-institutional.mjs` →
`integrity=matched`, seis contratos, `binding=unbound` (FJ-0001 sin anclaje
institucional inventado).

## Smoke institucional real (Fuji)

| Campo | Valor |
| --- | --- |
| Referencia | `ev-66955dd66a355cb8e9023104f267e7ea` |
| Propósito | Infraestructura (no expediente CN-00) |
| txHash | `0xf937f7dcdca9849d29f3f6618fc461b0f635ad12a0b7bbd1592ce1b3aaeb77ab` |
| Verificación on-chain | **match** (UI Cero Reparo · Snowtrace de prueba) |

## Evidencia histórica (Fuji)

| Elemento | Estado |
| --- | --- |
| Registro histórico | `0x80F5ec1E80f227438d490A22c522aC94c1Ed086c`, count **4**, preservado |
| Verificación de manifiesto del piloto | Coincide / No coincide / No verificable según bytes y RPC |
| Separación histórico vs institucional | La evidencia del expediente no se valida contra el registry histórico como si fuera el institucional |

Pruebas: `runtime.test_deployments`, `runtime.test_institutional_read`.

## E2E Anvil (sintético, no Fuji)

| Escenario | Estado |
| --- | --- |
| Rechazo R1–R4 | Observado en Anvil con wallets sintéticas |
| Aprobación A1–A7 | Observado en Anvil; A5/A6 vía prepare → authorize → execute → ingest |
| R4.3.1 H01–H03 | Validación transaccional común, ciclo de reserva y gate pre-firma |
| G01–G03 | Recuperación, exclusión del Registrar y reserva previa |

Pruebas: `runtime.test_participant_ops_anvil.py`,
`runtime.test_participant_ops_r431.py`.

## Core Wallet real (Verifier)

| Ámbito | Estado |
| --- | --- |
| Rol Verifier | Lectura; sin escritura desde navegador |
| Custodia institucional | Registrar sin intent de firma en UI |
| E2E con cinco Core Wallet | Pendiente de [#31](https://github.com/hack-cchc-2026/fojasia/issues/31) |

## Pendiente explícito (no simular como real)

| Tema | Estado |
| --- | --- |
| E2E Fuji (R1–R4 / A1–A7 on-chain) | **Pendiente** autorización CTO |
| Firmante institucional Fuji | **No habilitado** |
| Escrituras Fuji en producción | **Bloqueadas** |
| Vinculación estricta reserva ↔ parámetros efectivos del firmante Fuji | Limitación conocida hasta habilitar firmante y recorrido Fuji |
| `chainId` efectivo y comando `tx` del adaptador | El RPC se contrasta con **43113** (`checkChain`); la respuesta `tx` devuelve hoy `chainId: 43113` como **constante** en `participant-ops.mjs`, no el valor observado de la transacción. La validación efectiva de identidad de tx contra Fuji queda **pendiente** antes de habilitar escrituras. |
| Conciliaciones tardías entre intentos distintos | R4.3.1 reduce el riesgo en tests unitarios/Anvil; el **aislamiento completo** ante RPC tardío entre intentos **diferentes** permanece **pendiente de endurecimiento** antes de habilitar el firmante real. |

## Demo P0 (CN-00 / FJ-0001)

| Capacidad | Naturaleza |
| --- | --- |
| Expediente FJ-0001, checklist, SERVIU pendiente | **Sintético** en piloto; entrega bloqueada (`canSend=false`) |
| Fuentes institucionales rotuladas | Mezcla: lecturas asistidas / simulación / pendiente (SERVIU) |
| Verificación blockchain del manifiesto del piloto | **Real** cuando RPC Fuji responde; contingency **No verificable** |
| Seis contratos en Cero Reparo | **Lectura real** Fuji |
| Seguimiento proactivo Mis propiedades | **Simulación** con deduplicación en servidor (PostgreSQL) |
| Área de trabajo autenticada | Enlace de un solo uso emitido en VM (sin secretos en repo) |

Validación publicada (19/12/2026): assets `app.js`/`delivery.js` SHA-256
coinciden con `7df03eb`; Chromium CI en el mismo commit; Cero Reparo en
HTTPS muestra los seis contratos y smoke **Coincide**.

## Documentación asociada

- Guion ~5 min: [fia-046-demo-script-5min.md](../../governance/fia-046-demo-script-5min.md)
- Plan alternativo: [fia-046-recovery-plan.md](../../governance/fia-046-recovery-plan.md)
- Matriz de capacidades: [fia-046-capabilities-matrix.md](../../governance/fia-046-capabilities-matrix.md)
- Matriz contratos/ABI: [fia-046-contracts-abi-matrix.md](../../governance/fia-046-contracts-abi-matrix.md)
- Aceptación y pendientes por issue: [fia-046-acceptance-matrix.md](../../governance/fia-046-acceptance-matrix.md)
- Gate R4.3.1: [fia-080-r4-3-1-final-gate.md](../../platform/docs/fia-080-r4-3-1-final-gate.md)