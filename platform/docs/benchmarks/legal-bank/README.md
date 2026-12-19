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

## Resultado del 19/12/2026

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
