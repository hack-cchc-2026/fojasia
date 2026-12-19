# FIA-043 · Revisiones de partida para la integración

Consulta técnica del viernes 18 de diciembre de 2026, durante la hackatón.
El [baseline PRE] del 14/12 y la [plantilla de evidencias] conservan su corte
original. El [check-in técnico del 18/12] registra los deltas previos a la
integración. Alejandro confirmó la finalización de [FIA-043] el 19/12/2026.

## Revisiones consultadas

Los seis `main` locales coincidían con sus respectivos `origin/main` después de
`git fetch --prune origin` y `git merge --ff-only origin/main`.

| Repositorio | Commit de `main` | Árbol Git |
|---|---|---|
| [FojasIA] | `26a0f84d9b6ddc3265a61811c645393422c57db7` | `31d1d3d10e267f5966ea2a44d8835c98d6717b07` |
| [Gobernanza] | `0efce09592d818d7762e05569eaa71fd0e274bc3` | `d23d6e72c7c89003903b4baf65db552d68e6f453` |
| [Plataforma] | `ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f` | `1675ed7774b96f2be2593670f18da9227ce1b649` |
| [Agente] | `b77a3c30ac708c755e00252d4deaeed20c8724be` | `49f2a4f9d6370a60c403632b4e32614abad8a954` |
| [Blockchain] | `f22bd7c30583c3ce72cb3c9ebfdb8df2508add12` | `138e205695c34b99dccfef3ba0605da159e17453` |
| [Infraestructura] | `8d5a79651c35e00bf99a86e9c6bf461287dcb496` | `756ce17276a60bf713bd49f3a445ef5ab44ab29d` |

Gobernanza incorporó el guion y fixtures sintéticos FIA-042 y las alineaciones
del 4 y del 10 de diciembre. Plataforma incorporó ajustes documentales y de
dependencias después de FIA-023. La evidencia de instalación FIA-023 corresponde
a la plataforma `3c05bd8` y al agente `f1164c1`, con 136 pruebas registradas en el
recibo del 14 de diciembre. La revisión instalada de la integración HACK se
registrará con el smoke de FIA-014. [Recibo de Hetzner] · [FIA-014].

## Candidatos y activos PRE al 18/12

| Activo | Revisión o huella consultada | Evidencia |
|---|---|---|
| RAG con citas | `9fc406692d9c566d26dd0db0b01fc54baa62dc40` | PR abierto. El banco jurídico y la aceptación de FIA-028 siguen pendientes. [PR de RAG] |
| Adaptadores manual y mock | `7acbec2a23f0f42967c64b064e8d0acedfd3911e` | PR abierto para el componente aislado FIA-024. [PR de adaptadores] |
| Prototipo HTML autónomo | SHA-256 `9ff68cbd2ecd2990a55d6ed11345a1c41b937802c9443acfbf1f0dc760436fe9` | Huella de la copia local del prototipo simulado incluido en el inventario. [Inventario PRE] |

Para los cambios del evento, registrar el FIA, la revisión de base, el PR, la
ejecución y el resultado en la [bitácora viva]. El recorrido P0 sigue el
expediente ficticio CN-00/FJ-0001, sus ocho UC y el registro de evidencia
sintética en DocumentRegistry en Fuji C-Chain (43113). [ADR-0002].

## Cierre del registro

| Evidencia | Referencia |
| --- | --- |
| Inventario y formato de trabajo PRE | [Corte del 14/12], [baseline PRE] y [plantilla de evidencias] de 17 campos. |
| Revisiones consultadas al check-in del 18/12 | [Check-in técnico del 18/12], con los seis repositorios y los candidatos PRE registrados arriba. |
| Declaración de componentes | [Registro de FIA-004], cerrado por confirmación de Alejandro y vinculado al inventario técnico. El registro público carece de un acuse verificable de la organización. |
| Integración posterior al corte | [Entrega HACK de CN-00 en Hetzner] y [registro de decisiones HACK]. El resultado del piloto sintético con LangChain y el fallback extractivo se documenta en [FIA-028]. |

Se verificaron los seis commits y árboles Git, las dos revisiones candidatas,
los 17 campos de la plantilla y la huella del prototipo. La [bitácora viva]
recoge el detalle de cada cambio posterior al corte.

[FIA-043]: https://github.com/hack-cchc-2026/fojasia/issues/17
[Baseline PRE]: https://github.com/Grupo-CChdC/cchdc-governance/blob/667000e95c8707e102b3273ca892df3757be53e7/docs/delivery/fia-043-baseline-2026-12-14.md
[plantilla de evidencias]: https://github.com/Grupo-CChdC/cchdc-governance/blob/667000e95c8707e102b3273ca892df3757be53e7/docs/delivery/fia-043-evidence-log-template.csv
[check-in técnico del 18/12]: https://github.com/hack-cchc-2026/fojasia/pull/2
[Corte del 14/12]: https://github.com/Grupo-CChdC/cchdc-governance/pull/30
[Registro de FIA-004]: https://github.com/hack-cchc-2026/fojasia/issues/10#issuecomment-7862447956
[Entrega HACK de CN-00 en Hetzner]: https://github.com/hack-cchc-2026/fojasia/issues/24
[registro de decisiones HACK]: decisiones-hack.md
[FIA-028]: ../agent/README.md#fia-028--diez-consultas-del-piloto-sintético
[FojasIA]: https://github.com/hack-cchc-2026/fojasia/tree/26a0f84d9b6ddc3265a61811c645393422c57db7
[Gobernanza]: https://github.com/Grupo-CChdC/cchdc-governance/tree/0efce09592d818d7762e05569eaa71fd0e274bc3
[Plataforma]: https://github.com/Grupo-CChdC/cchdc-platform/tree/ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f
[Agente]: https://github.com/Grupo-CChdC/cchdc-agent/tree/b77a3c30ac708c755e00252d4deaeed20c8724be
[Blockchain]: https://github.com/Grupo-CChdC/cchdc-blockchain/tree/f22bd7c30583c3ce72cb3c9ebfdb8df2508add12
[Infraestructura]: https://github.com/Grupo-CChdC/cchdc-infra-iac/tree/8d5a79651c35e00bf99a86e9c6bf461287dcb496
[Recibo de Hetzner]: https://github.com/Grupo-CChdC/cchdc-infra-iac/blob/a6a88455e0ba95dc078802f44bb46f3a965b9a0e/docs/evidence/fia-023-release-hetzner-2026-12-14.json
[FIA-014]: https://github.com/Grupo-CChdC/cchdc-infra-iac/issues/5
[PR de RAG]: https://github.com/Grupo-CChdC/cchdc-agent/pull/25
[PR de adaptadores]: https://github.com/Grupo-CChdC/cchdc-platform/pull/35
[Inventario PRE]: https://github.com/Grupo-CChdC/cchdc-governance/blob/385708f11a01d7a4f06a6bae13b7e3b0fa2575fb/docs/delivery/fia-004-public-inventory-2026-12-14.md
[bitácora viva]: https://docs.google.com/spreadsheets/d/1yRg7FhkXPGmKn1W-p0Odrccn43YfgBfhIli-7AyJy60/edit#gid=274610564
[ADR-0002]: https://github.com/Grupo-CChdC/cchdc-governance/blob/0efce09592d818d7762e05569eaa71fd0e274bc3/docs/adr/0002-fuji-y-alcance-l1.md
