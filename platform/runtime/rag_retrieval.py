"""Prefer the matching official form for explicit document lookups."""

from dataclasses import replace
import re
from unicodedata import normalize

from fojasia_rag.store import retrieve


CIP = re.compile(r"\b(?:cip|certificado de informaciones previas)\b")
REQUEST = re.compile(r"\b(?:solicitud|solicitar|pedir|tramitar)\b")
ISSUED_MODEL = re.compile(
    r"\b(?:modelo|ejemplo|formato)\s+(?:de(?:l)?\s+)?(?:(?:un|el)\s+)?"
    r"(?:cip|certificado de informaciones previas)\b"
)
AMBIGUOUS = re.compile(r"\b(?:diferencia|diferencias|comparar|versus|vs|no)\b")


def preferred_source(query):
    if query.source is not None or query.purpose != "document_lookup":
        return None
    text = " ".join(normalize("NFKD", query.text.casefold()).encode("ascii", "ignore").decode().split())
    if not CIP.search(text) or AMBIGUOUS.search(text):
        return None
    request = REQUEST.search(text)
    issued_model = ISSUED_MODEL.search(text)
    if request and not issued_model:
        return "minvu-5-1-solicitud-cip"
    if issued_model and not request:
        return "minvu-5-2-modelo-cip"
    return None


def retrieve_document(connection, query, embedding, *, model_revision):
    query.validate()
    source = preferred_source(query)
    if source:
        result = retrieve(connection, replace(query, source=source), embedding, model_revision=model_revision)
        if result["citations"]:
            return result
    return retrieve(connection, query, embedding, model_revision=model_revision)
