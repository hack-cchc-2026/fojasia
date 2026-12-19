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

## Catálogo común y prueba multidominio

La ruta pública de orientación de CN-00 recupera del mismo catálogo general
que admite CN-00–CN-04. El contexto lo fija el servidor. Antes de construir
el índice de consulta se verifica ámbito general, aprobación, versión vigente,
dominio, propósito, jurisdicción y, cuando aplica, tipo de inmueble, institución
y condiciones. Una excepción conocida, o la falta del dato necesario para
descartarla, impide citar esa ficha. Cada cita conserva URL, versión de ficha
y sección. La versión identifica el pasaje curado.

El catálogo conserva el historial por identificador, sección y versión.
El replay de una ficha idéntica conserva una sola copia. Una ficha distinta
con la misma clave se rechaza. Los fixtures modelan la referencia y el hash
del original, las reglas de aplicabilidad y su revisión. La revisión y
eventual adopción del checklist y del banco jurídico siguen en
[#173](https://github.com/hack-cchc-2026/fojasia/issues/173).
La evidencia privada sigue en el recuperador del expediente con sus permisos
y RLS. El diálogo se almacena fuera del catálogo.

Ejecutar en Lima con PostgreSQL desechable:

```sh
bash platform/docs/benchmarks/rag_dataset_lima.sh HEAD catalog
```

La comparación usa 12 fichas sintéticas, 13 preguntas etiquetadas y el
mismo ranking en las dos variantes. FTS en español determina las coincidencias
y el vector léxico normalizado de 384 dimensiones desempata por coseno exacto.
La variante base representa la ampliación hipotética del catálogo sin filtro.
El piloto anterior solo consultaba cuatro guías públicas. Se alternaron
12 mediciones por consulta con el índice de cada ámbito precalculado.

| Variante | Recall@3 | MRR@3 | Abstenciones correctas | Resultados inelegibles | p50 | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Catálogo ampliado sin filtro | 3/6 | 0,306 | 1/7 | 33 | 0,821 ms | 1,242 ms |
| Filtro previo a la consulta | 6/6 | 1,000 | 7/7 | 0 | 0,519 ms | 0,862 ms |

PostgreSQL 17.12 y pgvector 0.8.7. Se midió la ida y vuelta SQL con los
embeddings e índices de consulta precalculados. La CPU del cliente durante
las 156 mediciones por lado fue 42,174 y 37,566 ms, respectivamente. El
plan de la regla vigente retornó una fila bajo `Limit` con cero visitas a
buffers compartidos. Las latencias corresponden al ensayo aislado sin HTTP.
El contenedor desechable usa los límites de 1 CPU y 640 MiB de Compose.

Se conservan las cuatro guías públicas y el modelo actual. El tamaño del
catálogo permite seguir con búsqueda exacta. Para volver a la consulta
anterior, revertir el PR de catálogo y publicar con el CD. El despliegue
y la reversión del catálogo sólo cambian código de lectura.

## Publicación y verificación en Hetzner

El 19/12/2026, el [PR #198](https://github.com/hack-cchc-2026/fojasia/pull/198)
se fusionó en `main` como `0b9fa4af45b636b6628b40125b08aa3e498c62f3`.
El [CI de main](https://github.com/hack-cchc-2026/fojasia/actions/runs/50534275186)
y el [CD de Hetzner](https://github.com/hack-cchc-2026/fojasia/actions/runs/50534464713)
pasaron. La portada mostró el PR #198 y el mismo commit en API y agente.
La API confirmó PostgreSQL y LangGraph activos.

- En Hetzner se verificaron las cuatro citas de la pregunta de compra, con
  versión, sección y URL oficial, y la abstención fuera del alcance. La API
  rechazó seleccionar fichas candidatas desde la solicitud. El expediente
  sintético devolvió HTTP 401 sin sesión y una cita con el rol autorizado.
  Las tablas `pre_rag.sources` y `pre_rag.chunks` tenían RLS activo y forzado.
- El benchmark de catálogo pasó en una transacción de lectura en Hetzner
  con PostgreSQL 17.12 y pgvector 0.8.7. Recall@3 pasó de 3/6 a 6/6, MRR@3
  de 0,306 a 1,000 y abstenciones de 1/7 a 7/7. Los resultados inelegibles
  bajaron de 33 a 0. El p50/p95 de SQL pasó de 0,477/0,596 a 0,236/0,344 ms.
  La CPU de cliente pasó de 17,677 a 15,643 ms. Una muestra posterior registró
  79,83 MiB para API y 31,83 MiB para PostgreSQL, sobre 640 MiB por servicio.
- La regresión en Lima con 10 PDF y 221 fragmentos mantuvo Recall@3 de 8/8
  en la consulta dirigida, tres reformulaciones, citas, abstención y
  aislamiento. Pasaron cuatro integraciones de agente y lector sintético,
  el seguimiento FIA-052 con aviso único y el smoke CN-00. Pasaron 33 pruebas
  de Chromium y 10 de agente en [CI del PR](https://github.com/hack-cchc-2026/fojasia/actions/runs/50534031434).
- Se probó la restauración automática de frontend y API ante una
  comprobación HTTPS fallida mediante `test_release_stack.py`.
  Los controles SQL del recuperador privado están registrados en el
  [CI de la revisión fijada de FIA-028](https://github.com/Grupo-CChdC/cchdc-agent/actions/runs/49593780279).
