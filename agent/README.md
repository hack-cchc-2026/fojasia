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

- Usar la API de [plataforma `ceb425b`] y el recuperador del [candidato RAG
  `9fc4066`]. Son dependencia PRE y se resuelven desde sus repositorios de
  origen. El recuperador corresponde a un PR abierto.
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

El ensayo usa citas y vectores sintéticos. La carga del corpus, su evaluación
jurídica y la instalación en Hetzner siguen pendientes.

[Issue de FIA-029]: https://github.com/Grupo-CChdC/cchdc-agent/issues/6
[plataforma `ceb425b`]: https://github.com/Grupo-CChdC/cchdc-platform/tree/ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f
[candidato RAG `9fc4066`]: https://github.com/Grupo-CChdC/cchdc-agent/tree/9fc406692d9c566d26dd0db0b01fc54baa62dc40
