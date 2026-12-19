# Curación del catálogo compartido · #173

El [catálogo de ensayo](catalog.json) prepara 31 fichas candidatas con 23
referencias institucionales. Cada ficha registra la fuente y el pasaje,
jurisdicción, objetivo, inmueble cuando corresponde, evidencia esperada,
condiciones, responsable y próximo paso. Los enlaces tienen una fecha de
consulta o una versión verificable. La ficha y su procedencia se versionan
como una unidad. Los ejemplos del ensayo usan contextos sintéticos.

## Cobertura

| Dominio | Fichas del ensayo |
| --- | --- |
| CN-00 | Identificación fiscal, dominio vigente, jurisdicción e índice de CBR, contribuciones y revisión formal de documentos. |
| CN-01 | Cargas, alcance de certificados, documentos de compra, antecedentes urbanísticos y evaluación de alternativas. |
| CN-02 | Construcción en sitio propio según el llamado habitacional y certificación SAG de subdivisión de predios rústicos. |
| CN-03 | Formularios de permisos y recepciones, contexto urbanístico y requisitos informativos del financiamiento. |
| CN-04 | Pertinencia ambiental, conexión de generación distribuida e informe de Vialidad cuando corresponde. |

Para Buin se distinguen cuatro fuentes. La DOM publica su canal de
certificados, MINVU permite contrastar cobertura de trámites, el Portal IPT
expone instrumentos y su estado y Transparencia queda como referencia
candidata para localizar publicaciones. La propuesta municipal de PRC se
registra por su etapa. La evidencia predial de DOM Buin sigue pendiente
de un canal electrónico específico acreditado. El diagnóstico conserva los
resultados fiscales y registrales disponibles mientras comprueba ese
antecedente. [Canal y evidencia institucional](../../../../institutional_lookup/hetzner-2026-12-19.md)

## Checklist versionado

Se conserva el [original v1.0](https://docs.google.com/document/d/1fU0ucaWYVW-_BL6CpCmJeQ_KkO-2vkw_/edit)
en Drive. El catálogo fija su fecha de modificación y SHA-256 del array
ordenado de textos devueltos por Google Docs, serializado como JSON UTF-8
sin salto final. La huella identifica la extracción textual de esa revisión.
Se descompusieron sus doce apartados en trece fichas candidatas con pasaje
de origen y contraste oficial.

- Lectura, firma a ruego y protocolo se tratan como comprobaciones de
  evidencia y de la modalidad aplicable. El artículo 407 contempla el
  acuerdo para lectura por los otorgantes. Para firma a ruego se contrasta
  el artículo 408. El artículo 415 sirve para comprobar el concepto de
  protocolización. [Código Orgánico de Tribunales](https://www.bcn.cl/leychile/navegar?idNorma=25563)
- Para firma electrónica se pide identificar la modalidad y el acto
  antes de citar las excepciones. El canal registral digital se verifica
  por oficina y operación, considerando el régimen transitorio.
  [Ley 19.799](https://www.bcn.cl/leychile/navegar?idNorma=196640) · [Ley 21.772](https://www.bcn.cl/leychile/N?f=2026-04-02&i=1217156)
- La consulta compara ámbito de certificados, vigencia, procedencia y
  discrepancias. La coincidencia de huellas acredita integridad técnica
  de la versión cotejada. Una ausencia verificable exige una copia
  completa y evidencia observable. El conflicto o la incertidumbre de
  aplicabilidad se deriva a revisión profesional.

El banco original RAG-01 a RAG-10 conserva la aceptación y decisión de
adopción registradas en [#112](https://github.com/hack-cchc-2026/fojasia/issues/112).
El catálogo candidato permanece fuera del índice público y de los
expedientes. Cualquier activación requiere constancia de revisión por
versión y pasaje, y autorización propia. La aplicación al expediente y
el diagnóstico conversacional continúan en
[#178](https://github.com/hack-cchc-2026/fojasia/issues/178).

## Ensayo privado en Hetzner

Desde la raíz del repo:

```bash
bash platform/docs/benchmarks/corpus-candidate/run-hetzner.sh
```

El ensayo reutiliza las imágenes instaladas de PostgreSQL y del runtime
para crear una red interna temporal. Ingiere las fichas, sus huellas y
vectores en una tabla de ensayo. La repetición conserva un registro por
identificador y versión. Se comprueban el conflicto de hash, el historial
revocado, la caducidad, la exclusión de candidatos, la separación de
expedientes y conversaciones y las abstenciones. La prueba usa el SQL
textual en español y el vector léxico de 384 dimensiones de #154. Evalúa
recuperación y trazabilidad de candidatos en la VM, con un plan preliminar
ordenado por alcance y prioridad. La validación jurídica de afirmaciones
tiene su propio registro. El comando compara el estado productivo antes
y después y retira la base y la red de ensayo.

El 19/12/2026 pasó en Hetzner con el runtime
`0b9fa4af45b636b6628b40125b08aa3e498c62f3`, PostgreSQL 17.12 y
pgvector 0.8.7. De 19 consultas, las 13 con respaldo recuperaron la ficha
esperada en el primer lugar (Recall@3 13/13, MRR@3 1,000) y se comprobaron
las seis abstenciones. Pasaron seis controles de observación y el plan de
seis pasos para un departamento usado. El replay dejó cero duplicados.
La prueba de exclusión cubrió las 31 fichas candidatas y los ámbitos de
expediente y conversación. Las latencias p50 y p95 fueron 0,854 y
1,476 ms en el banco de pruebas, medidas sin HTTP ni inferencia generativa.

El equipo autorizó el cierre de la curación y el ensayo de #173.
