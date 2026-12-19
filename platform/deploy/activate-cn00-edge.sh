#!/usr/bin/env bash
set -euo pipefail

[[ $EUID = 0 && $(hostname) = fojasia-mvp-app-01 ]]
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
edge=/etc/fojasia/edge
image=caddy:2@sha256:4851e54a46b206517c574821bb5cc67f170d2156041e9fbc4c9193b45e84a75b
site=fojasia.layontronic.com
compose=(docker compose -p fojasia-pre-edge -f "$edge/compose.json")
https=(curl --silent --show-error --max-time 8 --noproxy '*' --resolve "$site:443:127.0.0.1")

exec 9>/run/lock/fojasia-frontend-publish.lock
flock -n 9
[[ -f $edge/Caddyfile && ! -L $edge/Caddyfile ]]
cmp -s "$edge/compose.json" "$source_dir/compose.json"
docker run --rm --pull=never --network none -v "$source_dir/Caddyfile:/etc/caddy/Caddyfile:ro" \
  "$image" caddy validate --adapter caddyfile --config /etc/caddy/Caddyfile

backup=$(mktemp -d /var/lib/fojasia/.cn00-edge.XXXXXX)
cp "$edge/Caddyfile" "$backup/Caddyfile"
changed=false
restore() {
  result=$?
  if $changed; then
    install -m 0644 "$backup/Caddyfile" "$edge/Caddyfile"
    "${compose[@]}" up -d --pull never --no-build --no-deps --force-recreate edge
  fi
  rm -f -- "$backup/Caddyfile"
  rmdir "$backup"
  exit "$result"
}
trap restore EXIT
if ! cmp -s "$edge/Caddyfile" "$source_dir/Caddyfile"; then
  changed=true
  install -m 0644 "$source_dir/Caddyfile" "$edge/Caddyfile"
  "${compose[@]}" up -d --pull never --no-build --no-deps --force-recreate edge
fi
"${https[@]}" --fail --retry 4 --retry-all-errors --retry-delay 1 "https://$site/v1/cn-00/status" \
  | /usr/bin/python3 -c 'import json,sys; assert json.load(sys.stdin)["status"] == "ok"'
test "$("${https[@]}" -o /dev/null -w '%{http_code}' "https://$site/v1/cn-00")" = 401
test "$("${https[@]}" -o /dev/null -w '%{http_code}' "https://$site/v1/expedientes")" = 404
test "$("${https[@]}" --fail "https://$site/infra-healthz")" = 'FojasIA PRE infrastructure only'
changed=false
