"""Compare catalog eligibility on the same synthetic passages and pgvector ranker."""

from collections import Counter
from dataclasses import replace
from datetime import date
from hashlib import sha256
import json
from statistics import median, quantiles
from time import perf_counter_ns, process_time_ns

from psycopg.rows import tuple_row

from runtime import server
from runtime.public_rag import SQL, index_passages, search_parameters
from runtime.rag_catalog import Context, Guide, Passage, eligible, replay


DAY = date(2026, 12, 19)
DOCUMENT = "Fixture sin validez jurídica. Regla para revisar una inscripción."
QUESTION = "¿Qué certificado de antecedentes corresponde?"


def fixture(identifier, domain, *, terms="certificado antecedentes", **metadata):
    source = f"https://example.invalid/{identifier}"
    guide = Guide(identifier, "Fixture sintético", source, DOCUMENT, "Verificar en ensayo", terms)
    original = {"original_url": source, "original_sha256": sha256(DOCUMENT.encode()).hexdigest()}
    return Passage(guide, "regla-1", 1, metadata.pop("institution", "fixture"),
                   "certificado", (domain,), metadata.pop("purposes", ("orientacion",)),
                   metadata.pop("jurisdiction", "CL"),
                   **(original | {"review": "approved", "current": True} | metadata))


def measure(connection):
    domain_passages = [
        fixture(identifier, domain, **metadata) for identifier, domain, metadata in (
            ("titulos", "CN-00", {"institution": "CBR"}),
            ("compraventa", "CN-01", {"property_types": ("departamento",)}),
            ("subdivision", "CN-02", {"property_types": ("terreno-rural",)}),
            ("desarrollo", "CN-03", {"purposes": ("evaluar-proyecto",)}),
            ("energia", "CN-04", {"jurisdiction": "CL-OH"}),
        )
    ]
    active = replace(fixture("vicios-formales", "CN-00", terms="rectificación inscripción",
                             requires=(("asiento", "vigente"),),
                             exceptions=(("rectificada", "si"),)), version=2)
    previous = replace(active, version=1, current=False,
                       valid_until=date(2026, 12, 18))
    draft = replace(active, version=3, review="candidate")
    history = (previous, draft, replace(active, scope="case", version=4),
               replace(active, scope="conversation", version=5),
               fixture("vencido", "CN-00", terms="rectificación inscripción",
                       valid_until=date(2026, 12, 18)),
               fixture("futuro", "CN-00", terms="rectificación inscripción",
                       valid_from=date(2026, 12, 20)))
    catalog = replay(history, (*domain_passages, active))
    assert replay(catalog, (draft, active)) == catalog
    assert {passage.version for passage in catalog if passage.guide.citationId == "vicios-formales"} == {1, 2, 3, 4, 5}
    try:
        replay(catalog, (replace(draft, review="approved"),))
    except ValueError as conflict:
        assert str(conflict) == "conflicting_catalog_version"
    else:
        raise AssertionError("A replay modified stored metadata")

    base = Context("CN-00", "orientacion", "CL", DAY, institution="CBR")
    rule = replace(base, institution=None, facts=(("asiento", "vigente"), ("rectificada", "no")))
    rule_query = "¿Hay rectificación de la inscripción?"
    cases = (
        ("institucion", base, QUESTION, domain_passages[0]),
        ("departamento", replace(base, domain="CN-01", property_type="departamento", institution=None),
         QUESTION, domain_passages[1]),
        ("subdivision", replace(base, domain="CN-02", property_type="terreno-rural", institution=None),
         QUESTION, domain_passages[2]),
        ("desarrollo", replace(base, domain="CN-03", purpose="evaluar-proyecto", institution=None),
         QUESTION, domain_passages[3]),
        ("energia", replace(base, domain="CN-04", jurisdiction="CL-OH", institution=None),
         QUESTION, domain_passages[4]),
        ("regla-vigente", rule, rule_query, active),
        ("excepcion", replace(rule, facts=(("asiento", "vigente"), ("rectificada", "si"))), rule_query, None),
        ("evidencia-incompleta", replace(rule, facts=(("asiento", "vigente"),)), rule_query, None),
        ("uso-no-aplicable", replace(base, domain="CN-02", property_type="terreno-urbano", institution=None),
         QUESTION, None),
        ("jurisdiccion-ajena", replace(base, domain="CN-04", institution=None), QUESTION, None),
        ("objetivo-ajeno", replace(base, domain="CN-03", institution=None), QUESTION, None),
        ("institucion-ajena", replace(base, institution="SII"), QUESTION, None),
        ("sin-sustento", base, "¿Cómo preparar una torta de chocolate?", None),
    )
    timing = {"baseline": [], "catalog": []}
    cpu = Counter()
    results = {"baseline": [], "catalog": []}
    baseline_index = index_passages(catalog, server.lexical_features)
    plan = None

    for label, context, question, expected in cases:
        selected = tuple(eligible(catalog, context))
        assert all(p.scope == "general" and p.review == "approved" and p.current for p in selected)
        scoped_index = index_passages(selected, server.lexical_features)
        variants = (
            ("baseline", catalog, search_parameters(question, server.lexical_features, baseline_index, limit=3)),
            ("catalog", selected, search_parameters(question, server.lexical_features, scoped_index, limit=3)),
        )
        for iteration in range(13):
            for method, passages, params in (variants if iteration % 2 == 0 else reversed(variants)):
                cpu_start = process_time_ns()
                start = perf_counter_ns()
                ranks = connection.execute(SQL, params).fetchall()
                retrieved = tuple(passages[row[0]] for row in ranks)
                if iteration:
                    timing[method].append((perf_counter_ns() - start) / 1e6)
                    cpu[method] += process_time_ns() - cpu_start
                    continue
                position = retrieved.index(expected) + 1 if expected in retrieved else 0
                results[method].append((bool(expected), position, bool(retrieved),
                                        sum(p not in selected for p in retrieved)))
                if method == "catalog":
                    assert retrieved == ((expected,) if expected else ()), (label, retrieved)
                    if expected:
                        assert retrieved[0].guide.officialUrl == expected.original_url
                        assert len(retrieved[0].original_sha256) == 64
        if label == "regla-vigente":
            plan = connection.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + SQL,
                                      variants[1][2]).fetchone()[0][0]

    print(json.dumps({
        "passages": len(catalog),
        "cases": len(cases),
        "postgres_pgvector": connection.execute(
            "SELECT current_setting('server_version'), extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone(),
        "explain": {key: plan["Plan"][key] for key in ("Node Type", "Actual Rows", "Shared Hit Blocks")},
        "methods": {method: {
            "recall_at_3": sum(bool(rank) for relevant, rank, _, _ in rows if relevant)
            / sum(relevant for relevant, _, _, _ in rows),
            "mrr_at_3": sum(1 / rank for _, rank, _, _ in rows if rank)
            / sum(relevant for relevant, _, _, _ in rows),
            "correct_abstentions": sum(not relevant and not returned for relevant, _, returned, _ in rows),
            "ineligible_hits": sum(ineligible for _, _, _, ineligible in rows),
            "p50_ms": round(median(timing[method]), 3),
            "p95_ms": round(quantiles(timing[method], n=100, method="inclusive")[94], 3),
            "client_cpu_ms": round(cpu[method] / 1e6, 3),
        } for method, rows in results.items()},
    }, sort_keys=True))


if __name__ == "__main__":
    with server.db("cn00_api", tuple_row) as connection, connection.transaction():
        connection.execute("SET TRANSACTION READ ONLY")
        measure(connection)
