"""Route legal questions to scoped, verified passages for the Hetzner trial."""
from dataclasses import dataclass
import hashlib
import re
from unicodedata import normalize


@dataclass(frozen=True)
class Passage:
    source: str
    page: int
    label: str
    start: str
    stop: str


PASSAGES = {
    "sale": Passage("LEG-01", 235, "Forma de la compraventa inmobiliaria", r"Art\. 1801\.", r"Los frutos y flores"),
    "transfer": Passage("LEG-01", 92, "Tradición del dominio de bienes raíces", r"Art\. 686\.", r"De la misma manera"),
    "registry": Passage("LEG-02", 7, "Copias, certificados y notas registrales", r"Art\. 50\.", r"No se hará mención"),
    "registry-titles": Passage("LEG-02", 8, "Títulos que se inscriben", r"Art\. 52\.", r"Acerca de la inscripción"),
    "buin-catalog": Passage("INST-01", 1, "Registro de propiedad, CBR Buin-Paine", r"Cert\. de Dominio Vigente", r"Cert\. de Deslindes"),
    "buin-certificates": Passage("INST-01", 1, "Certificados y prohibiciones, CBR Buin-Paine", r"Solicite copias y/o certificados", r"\n\n"),
    "tax": Passage("INST-04", 1, "Finalidad fiscal y alcance del avalúo", r"El Certificado de Avalúo Fiscal es un", r"\n01\b"),
    "signed": Passage("LEG-05", 2, "Firma electrónica y excepciones de solemnidad", r"Artículo 3º\.-", r"La firma electrónica, cualquiera"),
    "planning": Passage("LEG-07", 56, "Zona, normas urbanísticas y número municipal", r"Cada Certificado de Informaciones Previas", r"2\. Línea oficial"),
    "affectation": Passage("LEG-07", 57, "Número y afectación de utilidad pública", r"El Certificado de Informaciones Previas servirá también", r"Respecto de las comunas"),
    "works": Passage("LEG-06", 81, "Permisos de obras y excepciones de la Ordenanza", r"Artículo 116º\.-", r"Deberán cumplir"),
    "roads": Passage("INST-05", 1, "Alcance de la Dirección de Vialidad", r"Si eres una persona natural o jurídica", r"Obtén más información"),
}


def fold(text):
    return "".join(part for part in normalize("NFKD", text.casefold()) if not 0x300 <= ord(part) <= 0x36f)


def plan(question):
    text = fold(question)
    if re.search(r"\b(?:garantiz\w*|certific\w*|asegur\w*|descart\w*)\b", text) and re.search(
            r"\b(?:libre de|sin cargas|sin gravamen|no tiene hipotecas|no hay gravamen|aprobar la compra)\b", text):
        return (), "requires_property_evidence"
    if re.search(r"\b(?:aprobar|apruebas|autorizar|autorizas) la compra\b", text):
        return (), "requires_property_evidence"
    if re.search(r"\d+\s*(?:dias|meses|anos)\b", text) and re.search(
            r"\b(?:oblig\w*|siempre|exig\w*|requisito\w*|todos?|validez|vigencia|requiere)\b", text):
        # The frozen catalog has descriptive sources; it contains no approved
        # local rule tying quantified certificate periods to a jurisdiction.
        return (), "period_not_in_approved_catalog"

    if re.search(r"\b(?:vialidad|expropi\w*)\b", text):
        return ("roads", "affectation"), None
    if re.search(r"\b(?:hash|blockchain|avalanche|huella digital|firma electronica)\b", text):
        return ("signed", "sale", "transfer"), None
    if re.search(r"\b(?:avaluo|sii|servicio de impuestos internos)\b", text):
        return ("tax", "transfer"), None
    if re.search(r"\b(?:cip|informaciones previas|normas urbanisticas)\b", text):
        return ("planning", "affectation"), None
    if re.search(r"\b(?:permiso\w*|ampliacion|ampliar|demolicion|demoler|dom)\b", text):
        return ("works",), None
    if re.search(r"\b(?:buin|paine)\b", text) and re.search(
            r"\b(?:titulo\w*|registral\w*|gravamen\w*|hipoteca\w*|certificad\w*|conservador)\b", text):
        return ("buin-catalog", "buin-certificates", "registry", "registry-titles"), None
    if re.search(r"\b(?:contrato privado|compraventa|perfeccion\w*|venta)\b", text):
        return ("sale",), None
    if re.search(r"\b(?:dominio|transfer\w*|tradicion|inscrip\w*|propietari\w*)\b", text):
        return ("transfer",), None
    return (), "outside_approved_catalog"


def fragment(text, page_hash, passage):
    start = re.search(passage.start, text, flags=re.I)
    end = re.search(passage.stop, text[start.end():], flags=re.I) if start else None
    if not start or not end:
        raise ValueError(f"Missing approved passage in {passage.source}, page {passage.page}")
    content = text[start.start():start.end() + end.start()].rstrip()
    if not 35 <= len(content) <= 1000:
        raise ValueError(f"Unexpected passage length in {passage.source}, page {passage.page}")
    return (passage.page, page_hash, {
        "start": start.start(), "end": start.start() + len(content), "text": content,
        "sha256": hashlib.sha256(content.encode()).hexdigest(),
    })


FISCAL_COMPARISON = (
    ("INST-04",
     "El certificado de avalúo fiscal del SII informa el avalúo vigente y no acredita el dominio de la propiedad.",
     "indicar el avalúo fiscal vigente de la propiedad",
     "Este certificado no acredita el dominio de la propiedad."),
    ("LEG-01",
     "Según el artículo 686 del Código Civil, la tradición del dominio de un bien raíz se efectúa inscribiendo el título en el Registro del Conservador.",
     "Art. 686. Se efectuará la tradición del dominio de los bienes raíces",
     "inscripción del título en el Registro del Conservador."),
)


def fiscal_comparison(question, evidence):
    """Compose a general comparison only from both verified statutory passages."""
    topics, reason = plan(question)
    text = fold(question)
    concerns_title = re.search(r"\b(?:dominio|duen[oa]s?|propietari\w*|titular\w*|inscrip\w*)\b", text)
    asks_comparison = re.search(r"\b(?:acredit\w*|prueb\w*|probar|demuestr\w*|demostrar|basta|diferencia)\b", text)
    if reason or topics != ("tax", "transfer") or not concerns_title or not asks_comparison:
        return None

    return compose_from_passages(evidence, FISCAL_COMPARISON)


def compose_from_passages(evidence, rules):
    claims = []
    for source, statement, start, end in rules:
        for item in evidence:
            if item["source"] != source:
                continue
            quote = " ".join(normalize("NFC", item["quote"]).split())
            left = quote.find(start)
            right = quote.find(end, left + len(start)) if left >= 0 else -1
            if right >= 0:
                claims.append({"statement": statement, "citationId": item["citationId"],
                               "excerpt": quote[left:right + len(end)]})
                break
        else:
            return []
    return claims


GENERAL_COMPARISONS = {
    ("transfer",): (
        r"\b(?:firm\w*|transf\w*|adquir\w*|tradicion|inscrip\w*)\b",
        (("LEG-01",
          "La firma de la escritura por sí sola no acredita la transferencia. Según el artículo 686 del Código Civil, la tradición del dominio se efectúa con la inscripción del título en el Registro del Conservador.",
          FISCAL_COMPARISON[1][2], FISCAL_COMPARISON[1][3]),),
    ),
    ("works",): (
        r"^(?=.*\bamplia\w*\b).*\b(?:permis\w*|exent\w*|excepcion\w*|requier\w*|necesit\w*)\b",
        (("LEG-06",
          "Como regla general, una ampliación requiere permiso de la Dirección de Obras Municipales. El artículo 116 encarga a la Ordenanza General señalar las excepciones y los casos en que se habilitan otras técnicas. Aplicar una excepción requiere revisar las características de la obra.",
          "Artículo 116º.- La construcción", "los permisos a que se refiere este inciso."),),
    ),
    ("signed", "sale", "transfer"): (
        r"\b(?:sustitu\w*|reempla\w*|equival\w*|acredit\w*|basta|en lugar|sirve)\b",
        (
            ("LEG-05",
             "Una huella digital permite comparar la integridad de un archivo. Por sí sola no acredita la identidad de los firmantes ni la firma electrónica regulada por el artículo 3 de la Ley 19.799. Ese artículo contempla una excepción cuando la solemnidad no puede cumplirse por documento electrónico.",
             "Artículo 3º.- Los actos y contratos", "cumplirse mediante documento electrónico;"),
            ("LEG-01",
             "La compraventa de bienes raíces requiere escritura pública. Registrar un hash o huella digital por sí solo no acredita el cumplimiento de esa solemnidad.",
             "La venta de los bienes raíces", "escritura pública."),
            ("LEG-01",
             "La tradición del dominio de un bien raíz requiere la inscripción del título en el Registro del Conservador. La huella por sí sola tampoco acredita esa inscripción.",
             FISCAL_COMPARISON[1][2], FISCAL_COMPARISON[1][3]),
        ),
    ),
    ("roads", "affectation"): (
        r"\b(?:alcance|demuestr\w*|acredit\w*|descart\w*|cub\w*|sirve|diferencia)\b",
        (
            ("INST-05",
             "El informe se limita a la expropiación por obras de la Dirección de Vialidad. Su alcance no permite descartar afectaciones de la municipalidad o del SERVIU.",
             "Si eres una persona natural o jurídica", "debido a obras de la Dirección de Vialidad."),
            ("LEG-07",
             "El Certificado de Informaciones Previas también sirve como certificado de número y de afectación de utilidad pública del predio. Para consultar por otras afectaciones, pide la información a la autoridad correspondiente.",
             "El Certificado de Informaciones Previas servirá también", "afectación de utilidad pública del predio."),
        ),
    ),
}


def general_comparison(question, evidence):
    topics, reason = plan(question)
    profile = GENERAL_COMPARISONS.get(topics)
    if reason or profile is None or not re.search(profile[0], fold(question)):
        return None
    return compose_from_passages(evidence, profile[1])


def review_context(question, reason):
    """Offer next steps without using context documents as proof of a property result."""
    if reason == "period_not_in_approved_catalog":
        return (), "Solicitar la norma específica y confirmar su vigencia y alcance con el CBR competente."
    if reason == "requires_property_evidence":
        topics = ("registry", "registry-titles")
        if re.search(r"\b(?:avaluo|sii)\b", fold(question)):
            topics = ("tax",) + topics
        return topics, "Solicitar el dominio vigente, la cadena de títulos y los certificados registrales pertinentes. Derivar a revisión profesional."
    return (), None
