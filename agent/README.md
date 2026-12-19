# FIA-029 · Consultar evidencia desde un expediente

`agent.expediente_rag.create_hack_app` compone la API FastAPI existente con
`POST /v1/expedientes/{case_id}/evidence-query`. El cuerpo acepta `question`
como único campo. La plataforma autentica y comprueba permiso y acceso al
expediente antes de ejecutar la recuperación. La organización y el expediente se
obtienen de esa consulta autorizada. [Issue de FIA-029].

La respuesta incluye identificador y versión del expediente, revisión de
embeddings y citas con fuente, versión, página y enlace oficial. El modo
extractivo de LangChain devuelve `review_required` cuando hay evidencia y
`abstained` cuando falta. Ambos requieren revisión humana. `503
evidence_unavailable` indica indisponibilidad del recuperador.

## Componentes y ejecución

- Usar la API de [plataforma `ceb425b`] y el recuperador [RAG `9fc4066`].
  Son dependencias PRE que se resuelven desde sus repositorios de origen.
  El [PR de FIA-028] integró esa revisión en `main` de `cchdc-agent`.
- El empaquetador toma el commit fijado desde el checkout vecino
  `cchdc-agent`. Usar `RAG_CHECKOUT` para indicar otro checkout que tenga
  ese mismo commit.
- En el arranque local, suministrar a la factoría el `Service` y la identidad de
  prueba de la plataforma. Configurar `connect_reader(tenant, case)` con la
  conexión de solo lectura acotada al expediente de la revisión RAG, y
  `embed_question` con el mismo modelo utilizado durante la ingesta. Pasar su
  revisión como `model_revision`.
- Instalar las dependencias directas de prueba y ejecutar desde la raíz:

  ```sh
  python3.12 -m pip install -r agent/requirements-test.txt
  PYTHONPATH="$PLATFORM_CHECKOUT:$RAG_CHECKOUT" python3.12 -m unittest discover -s agent
  ```

Las pruebas de contrato usan la API y la cadena LangChain con un lector de
filas de prueba. Para ejercitar PostgreSQL/pgvector con un contenedor efímero
y la misma API, ejecutar en la VM Linux Lima `tahoe-mac-ci`:

```sh
PYTHONPATH="$PLATFORM_CHECKOUT:$RAG_CHECKOUT" python3.12 -m agent.smoke_expediente_rag
```

## Validación con el expediente en Hetzner

La revisión `5e149800b2a6fd960c7450544a9563aca24a54b8` sirvió la cadena
extractiva de LangChain desde CN-00. En Chromium, `certificado` devolvió
`review_required` con cita en la página 1 y versión de fuente
`d9559e571666580212495d473ff8c3ab9a0da270b42d61cc223b489404697385`.
`astronomía` devolvió `abstained` y la interfaz pidió revisión humana. En
ambos casos, la revisión del modelo léxico sintético fue
`542340bd6e737e49e943e477eadaf43d1ccde610`. La validación se hizo con
una cuenta autorizada del expediente FJ-0001 y está asociada al [CD público].

El piloto usa citas y vectores sintéticos. La revisión del corpus jurídico y
el banco de diez consultas de adopción se conservan en el [seguimiento jurídico].

### Cierre de la integración del piloto

Alejandro confirmó el 19/12/2026 la aceptación del alcance sintético de
FIA-029. El [PR #3] integra la consulta con el expediente autorizado. El
[PR #104] corrige el empaquetado del recuperador y quedó instalado en Hetzner
como `da9d2f5ea805ef4b364c599d5371395f3529bbc1`, según su [CD verificado].

Se revalidó el endpoint de FJ-0001 en Hetzner sobre la revisión instalada
`cf4395cf3044021702f36c6c2214410405a730ab`. Con la credencial del rol
profesional, `certificado` devolvió `review_required` y citó
`cn00-inscripcion`, página 1, versión
`d9559e571666580212495d473ff8c3ab9a0da270b42d61cc223b489404697385`.
`astronomía` devolvió `abstained`, sin citas y con revisión humana requerida.
Ambas respuestas identificaron el modelo léxico de revisión
`542340bd6e737e49e943e477eadaf43d1ccde610` y el modo `extractive_fallback_no_llm`.

La suite de Chromium comprueba que Evidencia muestra el pasaje, la fuente,
la página y la versión, y que retira la cita al mostrar la abstención. Las
cinco pruebas del contrato cubren autorización, límites de entrada, cita
versionada, abstención y control de ámbito de la conexión. El corpus jurídico
permanece sin activar. [Seguimiento jurídico].

## FIA-028 · Diez consultas del piloto sintético

Alejandro aceptó este alcance de cierre para FIA-028. El 19/12/2026 se
ejecutaron las diez consultas contra FJ-0001 en el contenedor API de Hetzner,
revisión `cf4395cf3044021702f36c6c2214410405a730ab`, mediante el endpoint de
consulta del expediente. El recorrido usa LangChain Core `1.9.3`,
PostgreSQL/pgvector y el vectorizador léxico sintético de revisión
`542340bd6e737e49e943e477eadaf43d1ccde610`. El modo observado fue
`extractive_fallback_no_llm` y las diez respuestas exigían revisión humana.

Las cinco búsquedas con respaldo citaron `cn00-inscripcion`, página 1,
versión `d9559e571666580212495d473ff8c3ab9a0da270b42d61cc223b489404697385`.
El evaluador comprobó la huella del texto citado y que las abstenciones
venían sin citas. Las latencias incluyen la consulta HTTP de loopback dentro
del contenedor.

| Caso | Consulta | Resultado | Cita | Latencia (ms) |
| --- | --- | --- | --- | ---: |
| SYN-01 | certificado | Revisión requerida | Inscripción, p. 1 | 34,59 |
| SYN-02 | inscripción | Revisión requerida | Inscripción, p. 1 | 24,86 |
| SYN-03 | cotejar el rol | Revisión requerida | Inscripción, p. 1 | 23,38 |
| SYN-04 | propiedad | Revisión requerida | Inscripción, p. 1 | 24,54 |
| SYN-05 | antecedente | Revisión requerida | Inscripción, p. 1 | 28,25 |
| SYN-06 | astronomía | Abstención | Sin cita | 24,11 |
| SYN-07 | meteorología | Abstención | Sin cita | 25,52 |
| SYN-08 | microscopía | Abstención | Sin cita | 24,04 |
| SYN-09 | paleontología | Abstención | Sin cita | 23,44 |
| SYN-10 | cartografía lunar | Abstención | Sin cita | 24,09 |

Pasaron 10/10. Las 47 versiones instaladas coincidieron con el [lock de RAG],
incluidos LangSmith `0.16.12` y meteorjson `3.13.0`. La huella SHA-256 del lock
instalado fue `eca664cbd3e18c98124a50f3bcccada02c8143f520fb88ce5bd91fa6a13a68b2`.
La [CI de RAG] del componente conserva la auditoría y el SBOM de esas versiones.

El evaluador se puede reproducir usando el contenedor CN-00 existente. La
credencial del rol profesional se lee dentro del contenedor y el informe
JSON registra el resultado de cada caso.

```sh
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes fojasia-mvp \
  'sudo -n docker exec -i fojasia-cn00-api-1 python -B -' \
  < agent/evaluate_synthetic_rag.py
```

El banco jurídico original sigue en 0/10 ejecutados, con la aprobación de
respuestas de referencia y la evaluación pendientes. [Issue de FIA-028] ·
[Seguimiento jurídico].

[Issue de FIA-029]: https://github.com/hack-cchc-2026/fojasia/issues/19
[PR #3]: https://github.com/hack-cchc-2026/fojasia/pull/3
[PR #104]: https://github.com/hack-cchc-2026/fojasia/pull/104
[CD verificado]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50458255346
[CD público]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50446343143
[plataforma `ceb425b`]: https://github.com/Grupo-CChdC/cchdc-platform/tree/ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f
[RAG `9fc4066`]: https://github.com/Grupo-CChdC/cchdc-agent/tree/9fc406692d9c566d26dd0db0b01fc54baa62dc40
[PR de FIA-028]: https://github.com/Grupo-CChdC/cchdc-agent/pull/25
[Issue de FIA-028]: https://github.com/hack-cchc-2026/fojasia/issues/14
[seguimiento jurídico]: https://github.com/hack-cchc-2026/fojasia/issues/112
[lock de RAG]: https://github.com/Grupo-CChdC/cchdc-agent/blob/9fc406692d9c566d26dd0db0b01fc54baa62dc40/requirements-rag.txt
[CI de RAG]: https://github.com/Grupo-CChdC/cchdc-agent/actions/runs/49593780279
