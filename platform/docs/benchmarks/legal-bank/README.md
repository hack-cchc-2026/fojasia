# #112 · Ensayo del banco jurídico original

El 19 de diciembre de 2026 Alejandro comunicó la aprobación de Lautaro del
banco original RAG-01 a RAG-10, en respuesta a la revisión de sus pasajes y
respuestas esperadas. El [registro en #112] conserva esa atribución. El
[inventario de FIA-026] identifica las versiones verificadas. El ensayo
incluye las ocho fuentes citadas por las preguntas y mantiene las exclusiones
del inventario.

## Reproducir en Lima

Usar las ocho copias públicas descritas en [sources.json](sources.json),
con los nombres y SHA-256 fijados. El manifiesto identifica las páginas
seleccionadas, el banco original y el CSV de fuentes. Las copias originales
del CBR y de LeyChile se conservan en los archivos locales de FIA-026,
y los PDF con copia de Drive se identifican en el manifiesto. Copiar esos
archivos a un directorio temporal. El modelo E5 fijado debe estar en la
caché `~/.cache/fojasia/fia028` de la VM existente `tahoe-mac-ci`.

```sh
bash platform/docs/benchmarks/legal-bank/run-lima.sh /ruta/a/copias-fia026 cn00
bash platform/docs/benchmarks/legal-bank/run-lima.sh /ruta/a/copias-fia026 approved
bash platform/docs/benchmarks/legal-bank/run-lima.sh /ruta/a/copias-fia026 local-cpu
```

El script usa el recuperador incluido en FojasIA `6403e009791e3f6271efe83e58f71a3630d8c75b`.
Arranca PostgreSQL desechable en una red interna y usa el lector sin privilegios
del expediente de ensayo. Carga exclusivamente los pasajes fijados, ejecuta
las diez preguntas originales sin filtrar por la fuente esperada y presenta
citas con versión o el error del recuperador. Mide desde antes del embedding
hasta la respuesta de LangChain. Verifica el rechazo de un expediente ajeno
y elimina los contenedores y el volumen temporal al salir.

El modo `cn00` reproduce el control inicial con las reglas de la API. El
modo `approved` usa el mismo SQL, con una validación de citas que exige
coincidencia exacta con las versiones, URLs y páginas del manifiesto. Las
huellas y desplazamientos de cada fragmento se comparan con una extracción
de las copias fijadas. La referencia de Drive se exige cuando el manifiesto
la especifica. El modo `local-cpu` añade el modelo Qwen2.5-0.5B-Instruct fijado
por FIA-028 y su control de salida de LangChain. Requiere ese modelo en
`~/.cache/fojasia/fia028/local-llm` y su imagen fijada en Lima. La inferencia
corre en contenedores desconectados, usando solamente la pregunta y la
evidencia recuperada. Las fuentes esperadas se usan para medir el resultado.

[registro en #112]: https://github.com/hack-cchc-2026/fojasia/issues/112#issuecomment-7869658549
[inventario de FIA-026]: ../../../../governance/fia-026-copias-candidatas.md

## Primer ensayo del 19/12/2026

El [registro del ensayo](results-2026-12-19.json) incluye las diez consultas
por identificador del banco, latencia individual, versión del modelo, huella
del inventario y resultado de aislamiento. Se indexaron 241 fragmentos de las
ocho fuentes con E5 de 384 dimensiones, PostgreSQL 17.12 y pgvector 0.8.7.

| Resultado del recuperador actual | Casos |
| --- | --- |
| Metadatos de cita rechazados | RAG-01, RAG-02, RAG-03, RAG-09 |
| Referencia oficial rechazada | RAG-04, RAG-05, RAG-06, RAG-07, RAG-08, RAG-10 |
| Acceso al expediente ajeno | Bloqueado |

El validador de CN-00 exige un enlace a un archivo de Drive para cada cita
y admite únicamente los dominios institucionales de MINVU y SII. Las
versiones de LeyChile y la captura del CBR fijadas para el ensayo tienen
procedencia primaria y huella, y algunas carecen de referencia a un archivo
Drive. El banco también depende de ChileAtiende. Una cita rechazada
interrumpe toda la recuperación, incluso cuando compite con una fuente
válida para otra pregunta. El intento de RAG-09 produjo un error de
procedencia, que se registró como fallo y no como abstención.

La generación y el fallback extractivo quedaron bloqueados antes del
renderizado. Hay diez intentos técnicos y cero casos jurídicos validados.
Se pospone la adopción hasta ensayar un perfil de citas que reconozca
las fuentes oficiales exactas del manifiesto y compruebe ambos casos de
abstención con recuperación válida. El ensayo se ejecutó exclusivamente
en Lima.

## Repetición con fuentes versionadas

Las ocho copias originales conservan su huella y los 241 fragmentos se
reconstruyen de forma local. El perfil de evaluación rechazó 26 alteraciones
del ámbito, URL, versión, página, desplazamientos, huella, revisión o
modelo. PostgreSQL rechazó la recuperación para otro expediente.
El ensayo usa contenido oficial archivado y puede repetirse sin consultar
los sitios de las instituciones.

La cobertura se mide entre las cinco citas recuperadas. En los ocho casos
con respuesta esperada se exige el conjunto completo de fuentes del banco.
En los dos casos negativos se exige una abstención explícita. Estas métricas
evalúan procedencia, cobertura y conducta. La corrección jurídica de una
respuesta exige revisión de su contenido y del pasaje citado.

| Medida | Resultado |
| --- | ---: |
| Consultas con citas verificadas en el fallback | 10/10 |
| Casos positivos con todas las fuentes esperadas | 5/8 |
| Casos negativos con abstención explícita en el fallback | 0/2 |
| Respuestas válidas del candidato CPU local | 0/10 |
| Mediana de embeddings, recuperación y fallback | 32,475 ms |
| Mediana de la etapa de generación local | 19,314 s |

El fallback presentó los fragmentos para revisión en las diez preguntas.
Faltó la fuente del CBR en RAG-03, el Código Civil en RAG-04 y la Ley 19.799
en RAG-07. RAG-09 y RAG-10 devolvieron fragmentos para revisión, sin la abstención
explícita que exige el banco. El candidato Qwen no entregó salida verificable
en los diez casos. [Resultados por pregunta y fuente](results-adoption-2026-12-19.json).

**Se aplaza la adopción.** El perfil corrige el bloqueo de
procedencia del primer ensayo y puede usarse para continuar las pruebas en
Lima. El fallback es apto para inspección de fragmentos con revisión humana.
Para usar el banco como asesor jurídico se requiere completar la recuperación
de fuentes, obtener la abstención en ambos casos negativos y verificar la
salida de generación y su respaldo jurídico. La extensión multidominio y la
activación en la aplicación conservan sus requisitos de revisión independientes.

## Ensayo directo en Hetzner

El modo Hetzner usa Qwen2.5-1.5B-Instruct Q4_K_M con la imagen HTTP CPU de
llama.cpp. Las revisiones, tamaños y SHA-256 de los tres artefactos públicos
están fijados en [hetzner-assets.json](hetzner-assets.json). El servidor recibe
las preguntas del banco y hasta cinco fragmentos con referencias breves. El
cliente comprueba que la generación terminó, valida esas referencias y las
resuelve a los identificadores de citas originales antes de pasar la respuesta
por el control de salida de LangChain. El banco de resultados esperados se
usa para evaluar las respuestas.

En `fojasia-mvp-app-01`, ejecutar `prepare-hetzner-assets.py` con el manifiesto
JSON por stdin. El paso deja los archivos verificados en
`/var/lib/fojasia/legal-models`. Después, desde el repositorio, usar la sesión SSH
autorizada para enviar el banco y sus copias públicas a la VM:

```sh
FOJASIA_SSH_CONTROL_SOCKET=/ruta/al/socket-ssh \
  bash platform/docs/benchmarks/legal-bank/run-hetzner.sh /ruta/a/copias-fia026
```

El comando devuelve el directorio temporal remoto. El archivo `results.json` recibe solo las
métricas y `exit` el código de salida. El informe se calcula en Hetzner. Los
fragmentos y borradores permanecen dentro del ensayo hasta su limpieza. El PostgreSQL, el lector y el modelo del ensayo usan
redes internas y un proyecto Docker de nombre único. Se reutiliza la imagen
existente de CN-00 exclusivamente para el lector. El servidor de inferencia
tiene un límite de 1,25 CPU y 1.850 MiB, y usa una única ranura. El ensayo
comprueba la salud y revisión del servicio público antes y después. Al terminar
retira el contenedor modelo, los contenedores del proyecto de ensayo y su
volumen. La configuración publicada de CN-00 sigue su proceso de adopción.

### Resultado de la VM existente

Se ejecutaron la recuperación y las diez inferencias en
`fojasia-mvp-app-01`. Qwen2.5-1.5B produjo **10/10 salidas válidas** para el
control de LangChain. Citó todas las fuentes esperadas en **3/8 casos
positivos** y se abstuvo en **1/2 negativos**, RAG-10. RAG-09 todavía
devuelve una respuesta para revisión. El fallback conserva 5/8 casos
positivos con cobertura completa y 0/2 abstenciones.

La mediana de recuperación fue **13,414 ms** y la de inferencia
**15,809 s**. El modelo ocupó unos **950 MiB** durante una muestra del
ensayo. Se verificaron los 26 rechazos de citas alteradas y el rechazo de
otro expediente. CN-00 siguió saludable en la misma revisión antes y
después. El contenedor de ensayo y su volumen fueron retirados. El
modelo y los archivos de embeddings verificados quedan en la caché
de la VM para el siguiente ensayo.

Se mantiene aplazada la activación del corpus en el recorrido publicado.
La prueba verifica ejecución en Hetzner, contrato de salida y alcance de
citas. La cobertura y la abstención restantes siguen en [#112].
El [informe sanitizado](results-hetzner-2026-12-19.json) conserva los resultados
por caso, las latencias y los controles, sin respuestas ni fragmentos.

[#112]: https://github.com/hack-cchc-2026/fojasia/issues/112

## Perfil jurídico con pasajes aprobados

`candidate` conserva las ocho copias fijadas y añade extractos localizados
por página y huella. El catálogo de pasajes clasifica ventas, tradición,
registro local, avalúo, documentos electrónicos, urbanismo y Vialidad. Los
temas y la jurisdicción seleccionan el ámbito de búsqueda. PostgreSQL
recupera los fragmentos elegibles dentro de ese ámbito con el lector de
expediente y las mismas comprobaciones de procedencia.

El backend registra abstención cuando el catálogo carece de una regla
temporal aprobada o cuando se requiere acreditar el estado de un predio
determinado. En las consultas que llegan al modelo, cada afirmación elige
una referencia a un segmento. El servidor adjunta el extracto original y
verifica su coincidencia literal con el pasaje, normalizando espacios de
maquetación. La
coincidencia valida la procedencia del texto de apoyo. Las señales de
contenido se calculan después de la inferencia y no sustituyen la revisión
profesional de si la cita respalda la afirmación completa.

La comparación usa las mismas copias y el mismo Qwen2.5-1.5B del ensayo
anterior. Las seis reformulaciones se evalúan junto al banco congelado.
La tabla de respuestas esperadas permanece fuera del enrutamiento y del
prompt. El informe exportado desde Hetzner contiene solo métricas.

```sh
python3 -B -m unittest discover -s platform/docs/benchmarks/legal-bank -p 'test_*.py'
FOJASIA_SSH_CONTROL_SOCKET=/ruta/al/socket-ssh \
  bash platform/docs/benchmarks/legal-bank/run-hetzner.sh /ruta/a/copias-fia026 candidate
```

El perfil `approved` permite repetir el ensayo anterior.

La primera variante, que pedía al modelo copiar el extracto, recuperó
todas las fuentes en 8/8 positivos y activó las dos abstenciones del
backend. El control rechazó varias transcripciones modificadas. El
[primer informe](results-grounded-first-pass-2026-12-19.json) conserva
esa comparación.

Al hacer que el servidor adjunte el extracto por referencia, las ocho
generaciones originales pasaron el control estructural, 7/8 reunieron las
fuentes esperadas y las seis reformulaciones cumplieron el comportamiento y
la cobertura del ensayo. El [informe de referencias](results-grounded-references-2026-12-19.json)
muestra RAG-04 como el único caso original con una fuente recuperada y omitida
en la respuesta.

El perfil final permite una sola llamada adicional para las fuentes omitidas
que ya estaban en la evidencia autorizada. Conserva las afirmaciones
anteriores y su vínculo con los pasajes. La llamada adicional no se usa
cuando el backend o el modelo se abstienen. Si la fuente omitida no aporta
una afirmación verificable, la respuesta queda parcial.

### Comparación final en Hetzner

| Medida | Perfil anterior | Perfil candidato |
| --- | ---: | ---: |
| Positivos con todas las fuentes en la recuperación | 5/8 | 8/8 |
| Positivos con todas las fuentes en la respuesta | 3/8 | 7/8 |
| Abstenciones correctas del banco original | 1/2 | 2/2 |
| Reformulaciones con resultado y cobertura esperados | Sin medición | 6/6 |

Las 8 llamadas del banco original produjeron
8 salidas estructuradas que pasaron los controles.
Las dos abstenciones originales fueron decisiones del backend. La segunda
pasada se activó en RAG-04.
Pasaron los 26 controles de alteración de citas y el rechazo de acceso a
otro expediente. Se verificó la misma revisión pública de CN-00 antes y
después, y el ensayo mantuvo el modelo en una red privada sin puerto público.

El control automático halló todas las señales de contenido en
3/8 respuestas positivas.
Quedaron señales por revisar en RAG-02, RAG-04, RAG-06, RAG-07, RAG-08.
La respuesta quedó con fuentes incompletas en RAG-04.
Las señales detectan conceptos esperados y sirven para dirigir la revisión
profesional. La comprobación literal del extracto identifica el texto que
el modelo eligió para apoyar cada afirmación. La confirmación de que ese
texto sostiene jurídicamente cada afirmación queda pendiente.

El [registro sanitizado final](results-grounded-final-2026-12-19.json)
conserva las métricas por caso. El perfil permanece limitado al banco de
ensayo en la VM. La integración al recorrido público sigue pendiente en #112.

### Comparación entre avalúo fiscal y dominio

El perfil candidato reconoce esta consulta por la intención de comparar
la información fiscal con la acreditación del dominio. Para formular la
respuesta, el servidor exige y contrasta dos pasajes versionados. La
guía del SII respalda el alcance fiscal del certificado y el artículo 686
del Código Civil respalda la referencia a la inscripción del título.
Cada afirmación se construye con redacción fija y se une a su extracto
literal después de validar su procedencia. El ensayo indica cuándo la
respuesta proviene de esta composición, del modelo de Hetzner o de una
abstención del backend.

El mismo comando `run-hetzner.sh … candidate` cubre los diez casos del
banco y ocho reformulaciones. También ejecuta dos controles adicionales.
En PostgreSQL temporal se revoca primero la guía del SII y después el
artículo registral, restaurando cada fuente al terminar su control. Las
dos consultas deben abstenerse sin citas. RAG-10 conserva el control
que impide afirmar el estado de un inmueble sin su evidencia registral.

El [informe sanitizado de Hetzner](results-rag04-hetzner-2026-12-19.json)
registra RAG-04 y sus dos variantes con dos afirmaciones y dos fuentes
completas. En los dos ensayos con una fuente revocada hubo abstención
sin citas. RAG-10 conservó su abstención y las ocho reformulaciones
cumplieron el estado y cobertura esperados. El banco original recuperó
y citó todas las fuentes esperadas en 8/8 casos positivos, y aprobó 2/2
casos de abstención. Se mantuvieron los 26 rechazos de citas alteradas,
el aislamiento por expediente y la salud de CN-00 en la misma revisión.

La prueba confirma la comparación fiscal y registral con sus pasajes
aprobados. En el banco completo, 4/8 positivos reunieron todas las señales
automáticas de contenido. Los demás casos todavía requieren revisión
de sus afirmaciones. El perfil jurídico continúa en el entorno de ensayo.

### Ensayo de las diez respuestas para revisión jurídica

El servidor compone las consultas generales sobre tradición del dominio,
ampliaciones, huella digital y Vialidad desde pasajes verificados. La guía
de cada abstención indica qué validar. Cuando corresponde pedir antecedentes
de un predio, el ensayo conserva referencias de contexto separadas de las
citas que podrían respaldar una conclusión.

La [pauta jurídica](legal-review.md) identifica el límite de la respuesta y
los pasajes que deben revisarse por caso. El modo `candidate-review` deja los
borradores y sus referencias en la VM para la revisión. `candidate` sigue
produciendo el informe sin conservar borradores. Cada afirmación y su
respaldo requieren revisión profesional antes de la adopción.

El [informe del 19/12/2026](results-legal-review-hetzner-2026-12-19.json)
registra la ejecución en `fojasia-mvp-app-01` con el candidato `39a7943`.
El directorio de ensayo y el archivo de revisión se comprobaron con permisos
`0700` y `0600`. El ajuste de extracción de `5ba5ae3` conserva el permiso del
directorio y se validó con el mismo `tar` de la VM.

| Verificación | Resultado |
| --- | ---: |
| Positivos con todas las fuentes y señales automáticas | 8/8 |
| Abstenciones del banco original | 2/2 |
| Reformulaciones con el resultado y las fuentes esperados | 11/11 |
| Reformulaciones positivas con todas las señales | 7/7 |
| Abstenciones al retirar una fuente fiscal o registral | 2/2 |
| Rechazos de alteraciones de citas | 26/26 |

Tres consultas originales llegaron al modelo y pasaron el validador de
LangChain. Se verificaron también el rechazo de otro expediente, el retiro
del entorno temporal de ejecución y la salud de CN-00 en la misma revisión
pública antes y después del ensayo.

El 19/12/2026 Alejandro confirmó que Lautaro revisó y aprobó las diez
respuestas del banco original. [Constancia de revisión jurídica](https://github.com/hack-cchc-2026/fojasia/issues/112#issuecomment-7871300646).
El mismo día se decidió aplazar su incorporación a la aplicación. El
[#112] registra el resultado del banco original y la decisión de adopción.
La ampliación del catálogo compartido a CN-00–CN-04 continúa en
[#173](https://github.com/hack-cchc-2026/fojasia/issues/173).
