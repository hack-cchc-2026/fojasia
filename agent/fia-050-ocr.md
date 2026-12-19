# FIA-050 · Evaluación OCR de documentos de ensayo

El 19/12/2026 se evaluó Apple Vision sobre las dos páginas ficticias de
[FIA-042]. Core Graphics rasterizó la página 1 de cada PDF a 96, 150 y 300
dpi sobre fondo blanco. Vision recibió las imágenes, sin la capa de texto
del PDF, con `VNRecognizeTextRequest` en modo `.accurate`, idioma `es-ES`
y procesamiento por CPU. Se compararon el expediente FJ-0001 y el campo de
superficie contra el [manifiesto de resultados esperados].

| PDF | Superficie esperada | Texto extraído a 96, 150 y 300 dpi | Resultado |
| --- | --- | --- | --- |
| `original.pdf` | 100,0 m² | `Superficie de ensayo: 100.0 m2` | El valor coincide tras normalizar. |
| `alterado.pdf` | 120,0 m² | `Superficie de ensayo: 120.0 m2` | Conserva la diferencia de 20,0 m². |

Las seis imágenes conservaron `FJ-0001`. Hubo 12 coincidencias de 12 campos
al normalizar el separador decimal y la unidad. La superficie literal varió
en las seis imágenes. El procesamiento predeterminado falló al crear el
buffer de imagen en el Mac del ensayo. Con CPU se completaron las seis
extracciones. La muestra tiene dos páginas limpias y no estima rendimiento
en escaneos degradados, tablas o documentos de producción.

Mantener OCR fuera del piloto P0. Si se incorpora después, conservar el texto
extraído, señalar la normalización y derivar discrepancias al profesional.
El PDF original y su integridad permanecen independientes del resultado OCR.

[Issue FIA-050]: https://github.com/hack-cchc-2026/fojasia/issues/37
[FIA-042]: https://github.com/Grupo-CChdC/cchdc-governance/tree/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/demo/fia-042
[manifiesto de resultados esperados]: https://github.com/Grupo-CChdC/cchdc-governance/blob/1e6ed3e3711af6482a0b8c2ea40ca47fcfe5d928/docs/demo/fia-042/manifest.json
