#!/usr/bin/env bash
set -euo pipefail

revision=${1:?Indica el commit integrado}
[[ $EUID = 0 && $(hostname) = fojasia-mvp-app-01 && $revision =~ ^[0-9a-f]{40}$ ]]
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
[[ $bundle = "/opt/fojasia/cn00/releases/$revision" ]]
export FOJASIA_STATE=/var/lib/fojasia/cn00
export FOJASIA_REVISION=$revision
export FOJASIA_EDGE_NETWORK=fojasia-pre-edge_edge
compose=(docker compose -p fojasia-cn00 -f "$bundle/platform/runtime/compose.yml")
if [[ -f $bundle/platform/runtime/compose.lookup.yml && -f $FOJASIA_STATE/config/sii-assessment-access.json ]]; then
  compose+=(-f "$bundle/platform/runtime/compose.lookup.yml")
fi
exec 9>/run/lock/fojasia-cn00-install.lock
flock -n 9

docker network inspect "$FOJASIA_EDGE_NETWORK" >/dev/null
bash "$bundle/platform/runtime/provision.sh" "$FOJASIA_STATE"
printf '%s\n' "$revision" > "$bundle/platform/runtime/revision"
chmod 0644 "$bundle/platform/runtime/revision"
"${compose[@]}" build api
"${compose[@]}" up -d --wait db
"${compose[@]}" run --rm -T --no-deps \
  -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" api python -m runtime.bootstrap
"${compose[@]}" up -d api
"${compose[@]}" exec -T api python - <<'PY'
import json
import time
from urllib.error import URLError
from urllib.request import urlopen

for _ in range(30):
    try:
        with urlopen("http://127.0.0.1:8080/v1/cn-00/status", timeout=2) as response:
            assert json.load(response)["status"] == "ok"
        break
    except URLError:
        time.sleep(1)
else:
    raise SystemExit("La API integrada no está lista")
PY
