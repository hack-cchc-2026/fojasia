# FIA-026 · Cierre del inventario documental

Para [FIA-026], el [inventario jurídico] y el [CSV revisado por Lautaro el 11/12]
identifican once fuentes aceptadas, dos pendientes y tres excluidas.
La [evidencia del agente] identifica las cuatro copias aceptadas que ya tenían
huella revisada (`LEG-06`, `LEG-07`, `INST-04` e `INST-05`). El 19/12 se
comprobó que el CSV de Lautaro coincide con el publicado y que los seis PDF
archivados en Drive conservan las huellas del inventario original, incluidos
los dos de Santiago que el CSV excluye para Buin-Paine (`INST-02`, `INST-03`).

## Capturas institucionales del 19/12/2026

Se guardaron dos copias HTML locales con su fecha, URL, tamaño y SHA-256.
Son catálogos públicos de referencia. En `INST-01` se localizaron las entradas
de dominio vigente, gravámenes y prohibiciones. En `INST-06` se localizaron las
referencias a deuda, movimientos y pago de contribuciones. Estas comprobaciones
identifican el contenido de las capturas y no amplían su alcance a otros trámites.

| Fuente | Publicación | Bytes | SHA-256 de la captura |
| --- | --- | ---: | --- |
| `INST-01` | [Catálogo del CBR de Buin-Paine] | 16.762 | `5317e624d372d4e59ee1e8b997e0ed126cb2cd4634a04868dceb69c8d6745b71` |
| `INST-06` | [Certificados de contribuciones · Centro de Ayuda TGR] | 38.549 | `b64eb23415d8b94fbd4d019ba01cf456a77dd57d38f3d06d43c58e5995e1a6cf` |

## Versiones normativas verificadas el 19/12/2026

Se conservaron las exportaciones PDF de LeyChile y se verificaron la fecha que
figura en la portada y la página física de cada localizador. Las huellas
identifican las copias conservadas fuera de Git. LeyChile puede incluir la
fecha de generación en una exportación posterior.

| Fuente de LeyChile | Versión | Localizador en el PDF | Bytes | SHA-256 de la copia |
| --- | --- | --- | ---: | --- |
| `LEG-01` · [Código Civil] | 28/08/2025 | Art. 686, p. 92. Art. 1801, p. 235. | 1.773.648 | `4ce6cdd4d91d9f282d1cb60e2bafeed3ae1e228ca963218de83b5e9ecc23660f` |
| `LEG-02` · [Registro Conservatorio] | 02/04/2026 | Art. 13, p. 4. Arts. 50–51, p. 7. Art. 52, p. 8. | 109.645 | `83c54fb2b47e3481a8ed56bcca9184d266bb4b1e1851ec4f1754d05c979a4f56` |
| `LEG-03` · [Ley 21.772] | 02/04/2026 | Art. 2, n.º 1, p. 19. N.º 13, p. 22. | 132.695 | `21a78a231dd1645550d003376a27fae7a31481e3c9f0abcdbe42cef1aac6ea1d` |
| `LEG-04` · [Código Orgánico de Tribunales] | 02/04/2026 | Art. 403, p. 112. | 658.874 | `49b0062a9d45691b35edafd4eeba747a4625911df13386cf68d6349b79e56638` |
| `LEG-05` · [Ley 19.799] | 01/03/2024 | Art. 3, p. 2. | 79.492 | `ca928252acda0ef0d58475714b36f353cbf06b184a39f889bc9814140a2e1e42` |

## Alcance del cierre

El 19/12 el responsable de la entrega dio por finalizado el trabajo con los
antecedentes disponibles. Se conserva la revisión del CSV del 11/12 sobre los
16 registros, con las 11 referencias aceptadas en esa revisión, dos pendientes
(`LEG-08` y `LEG-09`) y tres excluidas (`LEG-10`, `INST-02` e `INST-03`).

La comprobación de versiones y localizadores de las copias nuevas es técnica.
Quedó sin constancia una revisión posterior de esos pasajes por Lautaro y de
las condiciones del piloto por Fernando. Los dos registros pendientes quedan
fuera del inventario utilizable y se mantienen las exclusiones registradas.
El corpus jurídico queda sin ingesta, y el [banco de FIA-028] conserva sus diez
consultas pendientes de ejecución jurídica.

[FIA-026]: https://github.com/hack-cchc-2026/fojasia/issues/4
[inventario jurídico]: https://docs.google.com/document/d/11aU8bVI4ss0qWKaLMy4hvOCVkX0iyscTBrKxdcd-RNI/edit
[CSV revisado por Lautaro el 11/12]: https://github.com/Grupo-CChdC/cchdc-agent/blob/4300ae52dded69956e4fd6a9a3d5d1c905dfcdd8/evals/datasets/drive-legal-review-2026-12-11.csv
[evidencia del agente]: https://github.com/Grupo-CChdC/cchdc-agent/blob/4300ae52dded69956e4fd6a9a3d5d1c905dfcdd8/docs/evidence/fia-028-reviewed-source-readiness-2026-12-11.json
[Catálogo del CBR de Buin-Paine]: https://www.cbrbuin.cl/
[Certificados de contribuciones · Centro de Ayuda TGR]: https://portal-ayuda.tgr.cl/ayuda/obtener-certificados-y-comprobantes/certificados-de-contribuciones
[Código Civil]: https://www.bcn.cl/leychile/Navegar?idNorma=172986&idVersion=2025-08-28
[Registro Conservatorio]: https://www.bcn.cl/leychile/Navegar?idNorma=255400&idVersion=2026-04-02
[Ley 21.772]: https://www.bcn.cl/leychile/N?f=2026-04-02&i=1217156
[Código Orgánico de Tribunales]: https://www.bcn.cl/leychile/Navegar?idNorma=25563&idVersion=2026-04-02
[Ley 19.799]: https://www.bcn.cl/leychile/Navegar?idNorma=196640&idVersion=2024-03-01
[banco de FIA-028]: https://github.com/hack-cchc-2026/fojasia/issues/14
