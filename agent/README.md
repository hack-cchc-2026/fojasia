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
el banco de diez consultas de adopción corresponden a FIA-026 y FIA-028.

[Issue de FIA-029]: https://github.com/Grupo-CChdC/cchdc-agent/issues/6
[CD público]: https://github.com/hack-cchc-2026/fojasia/actions/runs/50446343143
[plataforma `ceb425b`]: https://github.com/Grupo-CChdC/cchdc-platform/tree/ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f
[RAG `9fc4066`]: https://github.com/Grupo-CChdC/cchdc-agent/tree/9fc406692d9c566d26dd0db0b01fc54baa62dc40
[PR de FIA-028]: https://github.com/Grupo-CChdC/cchdc-agent/pull/25
