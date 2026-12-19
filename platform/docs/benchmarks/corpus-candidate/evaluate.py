"""Exercise the candidate catalog in a disposable PostgreSQL with pgvector."""

from dataclasses import replace
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter_ns
from urllib.parse import urlsplit

from psycopg import connect
from psycopg.types.json import Jsonb

from runtime.public_rag import CATALOG, SQL, search_parameters
from runtime.rag_catalog import Context, Guide, Passage, eligible
from runtime.server import lexical_features


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def include(entry, domain, purpose, property_type, jurisdiction, facts, day):
    """Applicability for the review queue. It does not grant permission."""
    return (
        domain in entry["domains"]
        and purpose == entry["purpose"]
        and (not entry["propertyTypes"] or property_type in entry["propertyTypes"])
        and (jurisdiction == entry["jurisdiction"] or jurisdiction.startswith(entry["jurisdiction"] + "-"))
        and (not entry.get("expires") or day <= entry["expires"])
        and not entry.get("revoked")
        and all(facts.get(field) == value for field, value in entry.get("requires", {}).items())
        and all(field in facts and facts[field] != value for field, value in entry.get("exceptions", {}).items())
    )


def observation(applicable, seen, complete, conflict):
    if applicable is False:
        return "no_aplicable"
    if conflict or applicable is None:
        return "requiere_revision"
    if seen:
        return "observado"
    if complete and seen is False:
        return "ausente_verificable"
    return "no_observable"


def record(entry, manifest):
    return entry | {
        "reference": manifest["sources"][entry["source"]],
        "version": manifest["version"],
        "review": manifest["review"],
        "scope": manifest["scope"],
        "asOf": manifest["asOf"],
        "origin": manifest["original"] if entry.get("original") else None,
    }


def store(db, records):
    for item in records:
        digest = sha256(canonical(item).encode()).hexdigest()
        key = item["id"], item["version"]
        db.execute("INSERT INTO staged_passages VALUES (%s,%s,%s,%s,%s::vector) ON CONFLICT DO NOTHING",
                   (*key, digest, Jsonb(item), json.dumps(lexical_features(item["terms"]))))
        observed, = db.execute("SELECT digest FROM staged_passages WHERE (id,version)=(%s,%s)", key).fetchone()
        if observed != digest:
            raise ValueError("conflicting_catalog_version")


def rank(db, entries, question):
    indexed = canonical([{"rank": order, "terms": entry["terms"], "embedding": vector}
                         for order, (entry, vector) in enumerate(entries)])
    rows = db.execute(SQL, search_parameters(question, lexical_features, indexed, limit=3)).fetchall()
    return [entries[position][0] for position, in rows]


def check_public_isolation(manifest, candidates):
    for entry in candidates:
        data = entry["reference"]
        guide = Guide(entry["id"], data["institution"], data["url"], entry["observables"],
                      entry["next"], entry["terms"])
        passage = Passage(guide, entry.get("locator", data["passage"]), entry["version"],
                          data["institution"], entry["source"], tuple(entry["domains"]),
                          (entry["purpose"],), entry["jurisdiction"], review=entry["review"], current=True)
        for domain in passage.domains:
            context = Context(domain, entry["purpose"], entry["jurisdiction"], date.fromisoformat(manifest["asOf"]))
            assert not list(eligible((passage,), context)), entry["id"]
            for scope in ("case", "conversation"):
                restricted = replace(passage, scope=scope, review="approved")
                assert not list(eligible((restricted,), context)), entry["id"]
    assert {p.guide.citationId for p in CATALOG}.isdisjoint(entry["id"] for entry in candidates)


def measure(db, manifest):
    assert manifest["review"] == "candidate" and manifest["scope"] == "general"
    candidates = [record(entry, manifest) for entry in manifest["entries"]]
    assert len({entry["id"] for entry in candidates}) == len(candidates)
    assert {domain for entry in candidates for domain in entry["domains"]} == {
        "CN-00", "CN-01", "CN-02", "CN-03", "CN-04",
    }
    for entry in candidates:
        reference = entry["reference"]
        assert urlsplit(reference["url"]).scheme == "https"
        assert all(entry[field] for field in ("terms", "observables", "prerequisites", "limit",
                                              "responsible", "channel", "next"))
        assert all(reference[field] for field in ("version", "passage", "institution"))

    db.execute("""CREATE TEMP TABLE staged_passages (
                  id text, version integer, digest text NOT NULL, passage jsonb NOT NULL,
                  embedding vector(384) NOT NULL, PRIMARY KEY(id, version))""")
    example = next(entry for entry in candidates if entry["id"] == "vf-lectura")
    old = example | {"version": 0, "revoked": True}
    expired = example | {"id": "vf-lectura-expired", "expires": "2026-12-18"}
    store(db, [old, expired, *candidates])
    store(db, candidates)
    stored = db.execute("SELECT passage, embedding::text FROM staged_passages ORDER BY id, version").fetchall()
    assert len(stored) == len(candidates) + 2
    try:
        store(db, [example | {"next": "Conflict fixture"}])
    except ValueError as conflict:
        assert str(conflict) == "conflicting_catalog_version"
    else:
        raise AssertionError("A replay changed a recorded passage")
    check_public_isolation(manifest, candidates)

    declaration = {"documento": "escritura", "lectura": "solicitada"}
    cases = (
        ("fiscal", "CN-00", "diagnostico", "departamento-usado", "CL-RM-BUIN",
         {}, "avalúo fiscal rol predial", "sii-avaluo"),
        ("departamento-usado", "CN-01", "diagnostico", "departamento-usado", "CL-RM-BUIN",
         {}, "gravámenes prohibiciones hipotecas", "cbr-cargas"),
        ("indice-buin", "CN-00", "diagnostico", "departamento-usado", "CL-RM-BUIN",
         {}, "foja número año índice propiedad Buin", "cbr-indice-buin"),
        ("dom-buin-sin-canal", "CN-01", "diagnostico", "terreno-urbano", "CL-RM-BUIN",
         {}, "DOM Buin certificado municipal electrónico", "dom-buin-certificado"),
        ("proyecto-prc", "CN-03", "territorio", "proyecto", "CL-RM-BUIN",
         {}, "plan regulador comunal Buin en elaboración", "dom-prc-en-elaboracion"),
        ("terreno-urbano", "CN-03", "territorio", "terreno-urbano", "CL-RM",
         {}, "certificado informaciones previas CIP formulario", "dom-cip"),
        ("terreno-rural", "CN-02", "subdivision", "terreno-rural", "CL-RM",
         {}, "certificación subdivisión SAG predio rústico", "sag-subdivision"),
        ("subsidio", "CN-02", "vivienda", "terreno-rural", "CL-RM",
         {}, "subsidio DS1 construcción sitio propio", "serviu-sitio-propio"),
        ("proyecto-edificacion", "CN-03", "desarrollo", "proyecto", "CL-RM",
         {}, "recepción definitiva permiso obra nueva", "dom-permiso-recepcion"),
        ("proyecto-ambiental", "CN-04", "infraestructura", "proyecto", "CL-RM",
         {}, "pertinencia ambiental ingreso SEIA", "sea-pertinencia"),
        ("autoconsumo", "CN-04", "energia", "proyecto", "CL-RM",
         {}, "conexión fotovoltaica excedentes distribuidora", "sec-autoconsumo"),
        ("regla-observable", "CN-00", "revision-formal", None, "CL",
         declaration, "lectura voz alta escritura", "vf-lectura"),
        ("excepcion-lectura", "CN-00", "revision-formal", None, "CL",
         declaration | {"lectura": "acuerdo-y-lectura-personal"}, "lectura voz alta", None),
        ("evidencia-incompleta", "CN-00", "revision-formal", None, "CL",
         {"documento": "escritura"}, "lectura en voz alta", None),
        ("firma-a-ruego", "CN-00", "revision-formal", None, "CL",
         {"documento": "escritura", "firma": "a-ruego-verificada"}, "firma a ruego pulgar", None),
        ("discrepancia", "CN-00", "revision-formal", None, "CL",
         {}, "discrepancia contradicción entre rol y foja", "vf-discrepancia"),
        ("fuera-de-jurisdiccion", "CN-01", "diagnostico", "terreno-urbano", "CL-RM-OTRA",
         {}, "Domicilio de certificador de la DOM Buin", None),
        ("tipo-no-aplicable", "CN-02", "subdivision", "terreno-urbano", "CL-RM",
         {}, "subdivisión predio SAG", None),
        ("sin-respaldo", "CN-01", "diagnostico", "departamento-usado", "CL",
         {}, "receta bizcocho chocolate", None),
    )
    matches = []
    timings = []
    for label, domain, purpose, property_type, jurisdiction, data, question, expected in cases:
        selected = [(entry, vector) for entry, vector in stored
                    if include(entry, domain, purpose, property_type, jurisdiction, data, manifest["asOf"])]
        assert all(entry["version"] == manifest["version"] and not entry.get("expires")
                   for entry, _ in selected), label
        for _ in range(6):
            start = perf_counter_ns()
            found = rank(db, selected, question)
            timings.append((perf_counter_ns() - start) / 1e6)
        ids = [entry["id"] for entry in found]
        position = ids.index(expected) + 1 if expected in ids else 0
        assert position if expected else not ids, (label, ids)
        assert all(entry["reference"]["passage"] for entry in found), label
        matches.append((expected, position))

    planned = [entry for entry, _ in stored if include(
        entry, "CN-01", "diagnostico", "departamento-usado", "CL-RM-BUIN", {}, manifest["asOf"],
    )]
    plan = sorted(planned, key=lambda entry: entry["priority"])
    assert [entry["id"] for entry in plan] == [
        "sii-avaluo", "cbr-indice-buin", "cbr-dominio", "cbr-cargas", "tgr-contribuciones", "dom-buin-certificado",
    ]
    assert all(entry["next"] and entry["limit"] for entry in plan)
    # Synthetic labels describe evidence visibility, never legal validity.
    observation_cases = (
        ((True, True, True, False), "observado"),
        ((True, False, True, False), "ausente_verificable"),
        ((True, None, False, False), "no_observable"),
        ((False, None, False, False), "no_aplicable"),
        ((True, True, True, True), "requiere_revision"),
        ((None, None, False, False), "requiere_revision"),
    )
    for inputs, expected in observation_cases:
        assert observation(*inputs) == expected
    relevant = sum(expected is not None for expected, _ in matches)
    print(json.dumps({
        "db": db.execute("SELECT current_setting('server_version'), extversion FROM pg_extension WHERE extname='vector'").fetchone(),
        "version": manifest["version"], "candidates": len(candidates), "review": manifest["review"],
        "sourceCount": len(manifest["sources"]), "checklistDigest": manifest["original"]["sha256"],
        "queries": len(cases), "recallAt3": [sum(bool(position) for _, position in matches), relevant],
        "mrrAt3": round(sum(1 / position for _, position in matches if position) / relevant, 3),
        "abstentions": sum(expected is None for expected, _ in matches),
        "p50Ms": round(median(timings), 3), "p95Ms": round(quantiles(timings, n=100, method="inclusive")[94], 3),
        "duplicateRecords": len(stored) - len(candidates) - 2,
        "candidateExclusion": True, "privateScopeExclusion": True, "planEntries": len(plan),
        "observationChecks": len(observation_cases),
    }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    # libpq receives the disposable database credentials from its environment.
    manifest = json.loads(Path(__file__).with_name("catalog.json").read_text())
    with connect(connect_timeout=5) as connection:
        measure(connection, manifest)
