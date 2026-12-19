# FojasIA

[**Abrir la demo en Hetzner**](https://fojasia.layontronic.com/) ·
Hack 2026 CChC, track Agentes para la cadena de valor

Antes de evaluar una compraventa, hay que reunir antecedentes de varias
instituciones, comprobar que pertenecen al mismo inmueble y saber qué falta.
FojasIA reúne ese trabajo en una conversación y un expediente. Orienta según
el objetivo, propone consultas, reúne evidencia autorizada y explica
discrepancias, faltantes y próximos pasos. El gestor coordina el caso, el
aprobador decide sobre las acciones y el profesional revisa la evidencia antes
de emitir una conclusión.

## Cómo ver la demo

1. Abre la portada y entra en [**Agente**](https://fojasia.layontronic.com/#agente).
   El QR permanente está **arriba a la derecha**. Puedes preguntar por los
   antecedentes de una compra o consultar el avalúo fiscal simple con un
   rol predial y una comuna autorizados para el ensayo.
2. En **Área de trabajo**, usa el enlace personal que entrega el equipo.
   Abre **CN-00 · Estudio de títulos** y el expediente sintético **FJ-0001**.
   Recorre el checklist, la solicitud simulada, la aprobación por rol, la
   recepción y la revisión del documento. El expediente conserva la
   **Entrega pendiente** mientras falten antecedentes.
3. En **Agente**, la conversación queda a la izquierda, la actividad de
   Playwright y sus vistas sanitizadas al centro, y el plan a la derecha.
   El piloto conserva el historial al recargar y muestra el avance de la
   consulta pública al SII. [Evidencia del workspace](https://github.com/hack-cchc-2026/fojasia/issues/157#issuecomment-7874245762)
4. En **Mis propiedades**, activa el seguimiento una vez. La primera
   observación simulada establece la referencia. La revisión siguiente
   corre en el servidor con la pestaña cerrada. Al reabrir se ve un solo
   aviso con los dos avalúos, sus períodos y un próximo paso. Una revisión
   con el mismo monto conserva el aviso existente. [Recorrido reproducible](web/property-demo/README.md)
5. En **Verificar en Fuji**, el manifiesto se compara con el recibo que
   corresponde a su origen. **Cero Reparo** muestra por separado la lectura
   de infraestructura institucional en la red de pruebas. [Guion de la demo](governance/fia-046-demo-script-5min.md)

## Arquitectura desplegada

```text
Navegador
  └─ HTTPS en Hetzner (Caddy)
      ├─ Frontend · portada, QR, workspace y vistas de CN-00
      └─ FastAPI · permisos por rol, expediente y tareas de servidor
          ├─ LangGraph · orquestación de consultas y propuestas
          │   ├─ LangChain + pgvector · recuperación con citas
          │   └─ Lector privado Playwright · portales institucionales
          ├─ PostgreSQL · versiones documentales, estados y avisos
          └─ Avalanche Fuji · consulta de recibos y contratos de prueba
```

La API comprueba la cuenta y el expediente antes de acceder a evidencia
privada. El servicio Playwright ejecuta las operaciones permitidas y
devuelve procedencia, estado y vistas sanitizadas cuando hay una región
segura. La recuperación devuelve una cita con su versión o se abstiene
cuando falta respaldo. El contrato de entrega conserva los bloqueos y
las aprobaciones vinculados a la versión documental.
[Plataforma](platform/README.md) · [Evidencia del agente](agent/README.md)

La verificación de Fuji acredita la integridad del ejemplar frente al
recibo consultado. La revisión jurídica corresponde al profesional.
Las operaciones de participantes y las escrituras de Fuji están
deshabilitadas en la demo. [Matriz técnica de lectura](blockchain/docs/fia-034-freeze-candidate.md)

## Fuentes y estado del piloto

| Fuente o recorrido | Resultado acreditado |
| --- | --- |
| SII · avalúo fiscal simple | Lectura pública oficial verificada. La consulta dentro de FJ-0001 sigue pendiente de activar y validar el vínculo privado autorizado. |
| TGR · certificado de contribuciones | El lector en Hetzner llegó al control interactivo. El certificado quedó pendiente de confirmación y el agente se abstiene ante preguntas sobre deuda sin evidencia. |
| CBR de Buin · índice de propiedad | Canal asistido por foja, número y año. Pendiente el resultado registral asociado al expediente. |
| DOM Buin y SERVIU | Las fuentes municipales aportan contexto general. La comprobación municipal del predio está pendiente. SERVIU conserva el formulario de prueba y sus antecedentes faltantes. |
| CN-00 y Mis propiedades | Expediente, documentos y seguimiento de ensayo con datos sintéticos. El aviso de simulación se conserva en PostgreSQL. |

[Validación del lector y las fuentes](institutional_lookup/hetzner-2026-12-19.md) ·
[Integración de evidencia de CN-00](https://github.com/hack-cchc-2026/fojasia/issues/127) ·
[Validación oficial por expediente](https://github.com/hack-cchc-2026/fojasia/issues/178#issuecomment-7874600328)

- **Conocimiento público.** La orientación usa cuatro guías oficiales
  seleccionadas sobre dominio, gravámenes, contribuciones y avalúo. El
  catálogo filtra por procedencia y vigencia antes de ordenar pasajes.
  [Recuperación y pruebas de #154](platform/docs/benchmarks/rag-dataset.md)
- **Evidencia privada.** Los resultados autorizados quedan en su expediente,
  con referencia, fecha y versión. PostgreSQL limita la lectura por
  organización y caso. Las capturas omiten campos identificables.
- **Corpus candidato.** Las fichas de CN-00 a CN-04 se ensayaron en un
  entorno desechable de Hetzner y siguen fuera de las respuestas
  productivas. El banco jurídico original conserva su evaluación y su
  decisión de adopción aplazada. [Catálogo #173](platform/docs/benchmarks/corpus-candidate/README.md) ·
  [Evaluación del banco](platform/docs/benchmarks/legal-bank/README.md)

## Evolución por escenario

| Escenario | Alcance |
| --- | --- |
| **CN-00 · Estudio de títulos** | Recorrido principal del piloto, con expediente versionado, evidencias y control por rol. |
| **CN-01 · Compraventa** | Orientación disponible con guías generales. El diagnóstico proactivo SII–CBR–DOM y el plan según el objetivo y la evidencia siguen en desarrollo. |
| **CN-02 · Vivienda y SERVIU** | Hoja de ruta para subsidios, factibilidad, subdivisión y antecedentes del terreno. |
| **CN-03 · Desarrollo y financiamiento** | Hoja de ruta para permisos, recepciones y revisión de antecedentes financieros. |
| **CN-04 · Energía e infraestructura** | Hoja de ruta para accesos, restricciones territoriales y requisitos sectoriales. |

La evolución del asesor y del monitoreo usa un catálogo común. Las
consultas se habilitan según fuente, jurisdicción y permisos del caso.
[Diagnóstico por propiedad y seguimiento de CN-01](https://github.com/hack-cchc-2026/fojasia/issues/178)

## Repositorio y pruebas

| Carpeta | Contenido |
| --- | --- |
| [`platform/`](platform/README.md) | Frontend, API, orquestación, publicación y pruebas de navegación. |
| [`agent/`](agent/README.md) | Recuperación y citas del expediente. |
| [`institutional_lookup/`](institutional_lookup/README.md) | Lector Playwright, operaciones versionadas y portales ficticios para pruebas. |
| [`property_tracking/`](property_tracking/README.md) y [`web/property-demo/`](web/property-demo/README.md) | Revisiones programadas, avisos y demo aislada. |
| [`blockchain/`](blockchain/docs/fia-034-freeze-candidate.md) | Contratos, descriptores y evidencia de las lecturas Fuji. |
| [`governance/`](governance/decisiones-hack.md) | Guiones, decisiones y seguimiento de la hackatón. |

Para abrir la portada local, ejecuta desde la raíz y entra en
[127.0.0.1:8080](http://127.0.0.1:8080/). Este comando sirve los archivos
del frontend. Las consultas requieren la API del entorno integrado.

```sh
python3 -m http.server 8080 --bind 127.0.0.1 --directory platform/public
```

Para probar con respuestas sintéticas, usa Python 3.12, Node.js compatible
con `node --test` y Chromium de Playwright. Desde la raíz:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install playwright==1.62.0
python -m playwright install chromium
node --test platform/tests/delivery.test.cjs
python -B platform/deploy/auto_publish.py --check platform/public
python -B platform/tests/browser_navigation.py
```

El [ensayo integrado](platform/README.md#ensayar-el-servicio-integrado) requiere
Linux con Docker Compose y los checkouts autorizados de las dependencias
fijadas. Usa un entorno de ensayo separado. Para la alerta existe una
[reproducción con base efímera](web/property-demo/README.md).

## Equipo y evidencia de entrega

Las postas aceptadas asignan a Lorenzo y Alejandro el recorrido del
expediente y el seguimiento, a Lautaro la revisión profesional y a Pablo
la verificación del manifiesto. [Guion y responsables](governance/fia-042-guion-cn00.md#recorrido-de-ensayo)

La comprobación por HTTPS del **19 de diciembre de 2026** observó el
frontend `d581331` y API y agente `0b9fa4a`, con PostgreSQL y LangGraph
activos. El pie de la web muestra las revisiones que sirve cada publicación.
El candidato, el acta y los pendientes del freeze se siguen en
[#34](https://github.com/hack-cchc-2026/fojasia/issues/34).

[Bitácora de decisiones](governance/decisiones-hack.md) ·
[Bitácora FIA y carta Gantt](https://docs.google.com/spreadsheets/d/1yRg7FhkXPGmKn1W-p0Odrccn43YfgBfhIli-7AyJy60/edit)
