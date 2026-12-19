"""Retrieve public property guidance without consulting the expediente corpus."""

from dataclasses import asdict, dataclass
import json
import re
from unicodedata import normalize

from fojasia_rag.core import vector
from fojasia_rag.langchain_adapter import run_chain
from fojasia_rag.store import lexical_query


@dataclass(frozen=True)
class Guide:
    citationId: str
    source: str
    officialUrl: str
    quote: str
    action: str
    terms: str


GUIDES = (
    Guide(
        "dominio-vigente",
        "ChileAtiende · Dominio vigente",
        "https://www.chileatiende.gob.cl/fichas/436/1/pdf",
        "La inscripción con vigencia permite identificar a quién figura inscrito el inmueble.",
        "Pide al vendedor la foja, el número y el año de inscripción. Solicita el dominio vigente al Conservador competente y coteja al titular inscrito con el vendedor y el inmueble.",
        "dominio vigente titularidad propietario dueño vendedor inscripción título escritura foja",
    ),
    Guide(
        "gravamenes-prohibiciones",
        "ChileAtiende · Hipotecas, gravámenes y prohibiciones",
        "https://www.chileatiende.gob.cl/fichas/457/1/pdf",
        "El certificado del Conservador informa las inscripciones de hipotecas, gravámenes y prohibiciones vinculadas a una propiedad.",
        "Pide el certificado de hipotecas, gravámenes y prohibiciones. Si aparece una carga o restricción, revisa con quien haga el estudio de títulos su efecto y cómo se resolvería antes de comprometer el pago.",
        "hipotecas gravámenes prohibiciones embargo litigio cargas restricciones alzamiento",
    ),
    Guide(
        "contribuciones-tgr",
        "ChileAtiende · Deuda de contribuciones",
        "https://www.chileatiende.gob.cl/fichas/4393/1/pdf",
        "La TGR emite por rol un certificado que detalla las cuotas de contribuciones adeudadas o acredita que no existen deudas.",
        "Solicita a la TGR el certificado de deuda de contribuciones del rol correcto. Si hay deuda, aclara con el vendedor cómo se pagará y comprueba el respaldo antes del cierre.",
        "contribuciones deuda tesorería tgr cuotas morosidad tributaria impagas",
    ),
    Guide(
        "alcance-avaluo",
        "SII · Alcance del avalúo fiscal",
        "https://www.sii.cl/servicios_online/docs/guia_certificado_de_avaluo_fiscal.pdf",
        "El certificado informa el avalúo fiscal del bien raíz y no acredita su dominio.",
        "Usa el avalúo como antecedente tributario. Para evaluar el precio de compra, contrasta el precio pedido con una tasación comercial y con el estado del inmueble.",
        "avalúo fiscal valor precio comercial tasación mercado impuesto valor fiscal",
    ),
)
PURCHASE = re.compile(r"\b(?:compr(?:ar|a|aventa)|vender|reserv(?:a|ar)|ofert(?:a|ar)|estudio de titulos)\b")

# Rank only the allowlisted guides supplied as query parameters. No private
# tables, external requests or schema changes are required.
SQL = """
WITH question AS (
  SELECT websearch_to_tsquery('spanish', %s) AS words, %s::vector AS embedding
), eligible AS (
  SELECT guide.id, guide.rank, guide.embedding::vector AS embedding,
         to_tsvector('spanish', guide.terms) AS words
  FROM jsonb_to_recordset(%s::jsonb)
       AS guide(id text, rank int, terms text, embedding text)
)
SELECT id FROM eligible CROSS JOIN question
WHERE eligible.words @@ question.words
ORDER BY ts_rank_cd(eligible.words, question.words) DESC,
         eligible.embedding <=> question.embedding, rank
LIMIT 4
"""


def build_public_rag(connect, embed):
    by_id = {guide.citationId: guide for guide in GUIDES}
    indexed = json.dumps([
        {"id": guide.citationId, "rank": rank, "terms": guide.terms,
         "embedding": json.dumps(vector(embed(guide.terms)))}
        for rank, guide in enumerate(GUIDES)
    ])

    def ask(question, parcel=None):
        normalized = normalize("NFKD", question.casefold()).encode("ascii", "ignore").decode()
        purchase = bool(PURCHASE.search(normalized))
        expanded = question + " dominio vigente gravámenes contribuciones avalúo fiscal" if purchase else question
        lexical = lexical_query(expanded)

        def retrieve(_question):
            with connect() as connection, connection.transaction():
                connection.execute("SET TRANSACTION READ ONLY")
                rows = connection.execute(SQL, (lexical, json.dumps(vector(embed(expanded))), indexed)).fetchall()
            selected = {row[0] for row in rows}
            ordered = [guide.citationId for guide in GUIDES if guide.citationId in selected] if purchase else [row[0] for row in rows]
            return {"externalExecutionAllowed": False,
                    "citations": [asdict(by_id[identifier]) for identifier in ordered]}

        result = run_chain(question, retrieve)
        if not result["citations"]:
            result["answer"] = "No encontré una fuente pública pertinente para responder. Puedo ayudarte a revisar dominio, gravámenes, contribuciones o avalúo fiscal."
        elif purchase:
            subject = f"Para el rol {parcel['block']}-{parcel['lot']} de {parcel['commune']}, " if parcel else "Para este inmueble, "
            result["answer"] = subject + "la compra queda por evaluar con un estudio de títulos. Empieza por la inscripción vigente y verifica los demás antecedentes antes de comprometer un pago."
        else:
            result["answer"] = "Estos son los pasos respaldados por las fuentes públicas que encontré. El estado de cada antecedente del inmueble se confirma con su documento oficial."
        return result

    return ask
