# FOJASIA_FIA080_P05_CONTRACT_EXPLORER_LINKS

Rama: **`release/fia080-cero-reparo-ux`** · gate G4 (6/7 → cierre P05) · solo `platform/public` + tests.

## Cambio

En `#cero-reparo`, dentro del `<details>` **Detalles técnicos de infraestructura** (cerrado por defecto), sección **Información técnica avanzada**:

- Seis enlaces `https://testnet.snowtrace.io/address/<addr>` (`target="_blank"`, `rel="noopener noreferrer"`).
- Etiqueta funcional en español + nombre técnico (`ParticipantRegistry`, etc.).
- Direcciones tomadas de `GET /v1/cn-00/fuji-publico` → `contracts` (descriptor Fuji institucional).
- Sin enlace si falta dirección o `chainId !== 43113` (excluye Anvil/LAB).
- Aviso: explorador ≠ código verificado ≠ evidencia del expediente.

Orden: ParticipantRegistry, CaseRegistry, HandoffRegistry, DocumentRegistry, ApprovalRegistry, ManifestRegistry.

## Validación

| Prueba | Resultado |
| --- | --- |
| API 18086 / prod `fuji-publico` | 6 contratos, coinciden con matriz FIA-046 |
| Smoke `test_fia207_blockchain_evidence_ux` | PASS |
| Regresión `tests/test_*.py` | PASS (165 OK, 15 skipped) |
| Preview | `http://127.0.0.1:18086/#cero-reparo` (estáticos sincronizados) |
| Playwright `browser_navigation` | Actualizado (6 enlaces); ejecutar si Playwright disponible |

## Reporte

```
FOJASIA_FIA080_P05_CONTRACT_EXPLORER_LINKS

CONTRACTS_AVAILABLE=YES (6 vía fuji-publico chainId 43113)
CONTRACT_EXPLORER_LINKS=YES (Snowtrace /address/, nueva pestaña)
VALID_LINKS_COUNT=6
FUJI_NETWORK_VERIFIED=YES (43113 + matriz institucional)
ANVIL_LINKS_EXCLUDED=YES (solo chainId 43113 y 0x40 hex)
TECHNICAL_PANEL_COLLAPSED=YES (details sin atributo open)
REGRESSION_TEST_RESULT=PASS
LOCAL_COMMIT=9b81dcb
LOCAL_REVIEW_URL=http://127.0.0.1:18086/#cero-reparo
PRODUCTION_CHANGES=NONE
HUMAN_VALIDATION_REQUIRED=YES (G4 CTO: recorrido 6 enlaces en 18086)
BLOCKERS=NONE
```

## Addendum — consolidación de antecedentes

- Una sola sección **Dominio, avalúo y contribuciones** con tres `<details>` (mismo texto y fuentes que antes).
- **Confianza y trazabilidad digital** va después de antecedentes; eliminada **Detalle de cada antecedente** duplicada.
- Retirados copy de diseño («Ejemplo de diseño», «Protagonistas…», badge «Ejemplo sintético» en tarjeta confianza).
- Capturas: `fia080-p05/cero-reparo-desktop-antes-consolidacion.png` · `…-despues-consolidacion.png`