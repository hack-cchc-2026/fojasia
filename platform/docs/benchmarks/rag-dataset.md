# Recuperación documental con pgvector

[Issue #154](https://github.com/hack-cchc-2026/fojasia/issues/154) ·
[Dataset documental](https://drive.google.com/drive/folders/1K-4n13D_z4yEPvyfcmvi0uPZJ4kmOmyR)

El catálogo de formularios distingue la solicitud municipal 5.1 del modelo de
certificado 5.2. Si una búsqueda documental de Certificado de Informaciones
Previas (CIP) identifica uno de esos propósitos, el agente pasa la fuente al
filtro de recuperación existente. Vuelve a la búsqueda habitual si esa fuente
no devuelve citas elegibles. Las comparaciones, las negaciones, consultas
jurídicas y filtros explícitos conservan la búsqueda habitual. TGR mantiene
su canal institucional. RLS, versión vigente, ámbito del expediente, modelo,
procedencia y revisión humana se aplican también a la búsqueda dirigida.

## Fuentes y alcance

- Se indexaron en Lima 10 PDF oficiales de SII y MINVU, con versión y tamaño
  verificados contra el inventario de FIA-028. El catálogo, las guías, el
  directorio de conservadores, las listas y diagramas del Drive se usaron para
  revisar los escenarios de consulta y clasificar qué puede respaldar una cita.
- Las 31 páginas de DDU-520 carecen de texto extraíble en la copia del dataset.
  Su consulta permanece sin evidencia en este ensayo. Las carpetas de
  escrituras, expedientes de prueba y resultados esperados no tenían archivos.
- Las fuentes técnicas se marcaron como pendientes de validación jurídica. El
  corpus jurídico y los posibles antecedentes privados permanecen fuera de
  producción. CN-00 usa el modelo de vectores léxicos del piloto y sus propios
  datos. La aprobación de pasajes y respuestas se registra en
  [#112](https://github.com/hack-cchc-2026/fojasia/issues/112).

## Resultados en Lima

PostgreSQL 17.12 con pgvector 0.8.7. Los 221 fragmentos se compararon con
multilingual-e5-small int8, revisión
`614241f622f53c4eeff9890bdc4f31cfecc418b3`, 384 dimensiones.
La extracción usa texto por página y fragmentos acotados con versión, página,
desplazamientos y hashes. La búsqueda existente fusiona por rango los primeros 20
resultados vectoriales exactos y los primeros 20 de FTS en español. El candidato
comparte SQL, umbral, índice relacional de alcance y FTS. Cada método se midió
12 veces por consulta con orden alternado. Las latencias incluyen la validación
de scope y citas y excluyen la generación del embedding.

| Método | Recall@3 | MRR@3 | Abstenciones esperadas | p50 | p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Actual | 7/8 (87,5 %) | 0,875 | 2/2 | 12,776 ms | 16,224 ms |
| Filtro dirigido | 8/8 (100 %) | 1,000 | 2/2 | 12,564 ms | 16,745 ms |

El nuevo resultado correcto quedó primero. Los otros nueve resultados
coincidieron por completo, incluyendo las dos abstenciones. Tres preguntas
adicionales pasaron, al igual que los controles de revisión pendiente,
versión reemplazada, expediente y organización ajenos y filtro explícito.
La ganancia medida es de relevancia. El p95 de esta corrida subió 0,521 ms.
Con una fuente preferida ausente puede ejecutarse una segunda búsqueda acotada.

Como diagnóstico adicional, el plan de la consulta de solicitud CIP usó la
clave primaria del alcance. Al retirar la materialización de la CTE, las
visitas a buffers compartidos subieron de 1.967 a 4.325 en el conjunto de
221 fragmentos. Con 24 copias de prueba de esos fragmentos (5.304 concatenados
en la base de ensayo), el p95 de búsqueda exacta pasó de 140,413 a 146,681 ms
al retirar esa materialización. La normalización por longitud de FTS cambió
el ranking y mantuvo 7/8. Se conservaron el plan y los índices actuales para
este volumen. Los límites vigentes de Compose son 1 CPU y 640 MiB para cada
servicio de API y PostgreSQL. La carga 24× es una prueba de volumen con
repeticiones.

## Reproducir y volver a la versión previa

Con la VM Lima `tahoe-mac-ci` y las copias públicas del inventario FIA-028 en
`~/.cache/fojasia/fia028` dentro de la VM, ejecutar desde FojasIA:

```sh
bash platform/docs/benchmarks/rag_dataset_lima.sh HEAD
```

El comando empaqueta las revisiones fijadas, arranca CN-00 con PostgreSQL
desechable, prueba el flujo HTTP y el seguimiento y compara ambas funciones
sobre los PDF fijados en `c3a1193d8c93a9a08edc8130d72ba3703fcb17fa` de
`cchdc-agent`. Usa la caché de la
[guía FIA-028](https://github.com/Grupo-CChdC/cchdc-agent/blob/main/docs/fia-028-rag-evaluation.md).
Imprime métricas agregadas y elimina los contenedores y volúmenes de prueba.

La publicación usa el smoke de CD y la restauración del release anterior
si falla la promoción. Para retirar la búsqueda dirigida tras publicar,
revertir el cambio del recuperador en un PR y dejar que el CD publique
el nuevo `main`. La reversión solo cambia código de lectura.
La ampliación de fuentes y la evaluación multidominio se mantienen como
seguimiento del issue.
