"""Run the pinned local model on retrieved evidence, without the answer key."""

import json
from pathlib import Path
from sys import argv
from time import perf_counter

from fojasia_rag.core import RetrievalError
from fojasia_rag.local_cpu import LocalCPU


cache, retrieval, output = map(Path, argv[1:])
report = json.loads(retrieval.read_text())
generator = LocalCPU(cache)
results = {}
for record in report["results"]:
    request = record.get("inferenceInput")
    if request is None:
        continue
    started = perf_counter()
    try:
        raw = generator(request)
    except RetrievalError as exc:
        results[record["id"]] = {"error": str(exc)}
    else:
        results[record["id"]] = {"raw": raw}
    results[record["id"]]["latencyMs"] = round((perf_counter() - started) * 1000, 3)
    print(f"{record['id']}: local inference finished", flush=True)
with output.open("x") as stream:
    json.dump({"image": generator.spec["image"], "model": generator.spec["model"], "results": results}, stream)
