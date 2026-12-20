#!/usr/bin/env bash
set -Eeuo pipefail

revision=${1:-}
[[ $revision =~ ^[0-9a-f]{40}$ && $EUID = 0 ]]
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
edge_dir=/etc/fojasia/edge
frontend=/var/lib/fojasia/frontend
release="$frontend/releases/$revision"
site=fojasia.layontronic.com
compose=(docker compose -p fojasia-pre-edge -f "$edge_dir/compose.json")
files=(index.html app.js delivery.js styles.css logo.webp favicon.png copia-sintetica.pdf portada-predial.jpg video-proceso.mp4)

exec 9>/run/lock/fojasia-frontend-publish.lock
flock -n 9
[[ -d $edge_dir && ! -L $edge_dir ]]
for name in Caddyfile compose.json; do
  [[ -f $edge_dir/$name && ! -L $edge_dir/$name && -f $source_dir/$name && ! -L $source_dir/$name ]]
done
if ! cmp -s "$edge_dir/Caddyfile" "$source_dir/Caddyfile" ||
   ! cmp -s "$edge_dir/compose.json" "$source_dir/compose.json"; then
  (
    cd "$edge_dir"
    sha256sum --check --status <<'BASELINE'
79522544e3aafc969f5025a1d553d999830d5b57972d5082a80362acc74afaf1  Caddyfile
5fe7aa696dd3753898e672fc2f7e1f69b60160ef6b62b3c398958e2bde602eb8  compose.json
BASELINE
  ) || (
    cd "$edge_dir"
    sha256sum --check --status <<'STANDALONE'
b1ff37ba48753921412c51da44cf5d7edd9fce109c8e3d5fd224c1aabfd803f0  Caddyfile
94d43714f92fc176b7cdb773614c08dffa1e1542b9570a2bbd39125021fcd481  compose.json
STANDALONE
  ) || { printf 'La configuración de edge cambió desde las bases revisadas.\n' >&2; exit 1; }
fi

[[ $("${compose[@]}" ps --services --status running edge) = edge ]]
candidate=(docker compose -p fojasia-pre-edge -f "$source_dir/compose.json")
"${candidate[@]}" config --quiet
docker run --rm --pull=never --network none -v "$source_dir/Caddyfile:/etc/caddy/Caddyfile:ro" \
  'caddy:2@sha256:4851e54a46b206517c574821bb5cc67f170d2156041e9fbc4c9193b45e84a75b' \
  caddy validate --adapter caddyfile --config /etc/caddy/Caddyfile

for name in "$frontend" "$frontend/releases" "$release"; do
  [[ ! -L $name ]]
done
install -d -m 0755 "$frontend" "$frontend/releases" "$release"
for name in "${files[@]}"; do
  from="$source_dir/../public/$name"
  [[ -f $from && ! -L $from && ! -L $release/$name ]]
  if [[ -e $release/$name ]]; then
    cmp "$from" "$release/$name"
  else
    install -m 0644 "$from" "$release/$name"
  fi
done

old_link=''
if [[ -L $frontend/current ]]; then
  old_link=$(readlink "$frontend/current")
  [[ $old_link =~ ^releases/[0-9a-f]{40}(-ci|-stack)?$ ]]
else
  [[ ! -e $frontend/current ]]
fi

backup=$(mktemp -d "$frontend/.publish.XXXXXX")
cp "$edge_dir/Caddyfile" "$edge_dir/compose.json" "$backup/"
restore=false
finish() {
  result=$?
  if $restore; then
    set +e
    install -m 0644 "$backup/Caddyfile" "$edge_dir/Caddyfile"
    install -m 0644 "$backup/compose.json" "$edge_dir/compose.json"
    if [[ -n $old_link ]]; then
      ln -sfn -- "$old_link" "$frontend/current"
    else
      rm -f -- "$frontend/current"
    fi
    if ! "${compose[@]}" up -d --pull never --no-build --no-deps --force-recreate edge; then
      printf 'La restauración de edge requiere revisión. Respaldo: %s\n' "$backup" >&2
      exit 1
    fi
  fi
  rm -rf -- "$backup"
  exit "$result"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

restore=true
ln -s -- "releases/$revision" "$backup/current"
mv -Tf -- "$backup/current" "$frontend/current"
install -m 0644 "$source_dir/Caddyfile" "$edge_dir/Caddyfile"
install -m 0644 "$source_dir/compose.json" "$edge_dir/compose.json"
# The Compose spec can stay the same while the bind-mounted Caddyfile changes.
"${compose[@]}" up -d --pull never --no-build --no-deps --force-recreate edge

https=(curl --silent --show-error --max-time 8 --noproxy '*' --resolve "$site:443:127.0.0.1")
"${https[@]}" --fail --retry 4 --retry-all-errors --retry-delay 1 "https://$site/" -o "$backup/index.html"
cmp "$backup/index.html" "$release/index.html"
for name in "${files[@]:1}"; do
  "${https[@]}" --fail "https://$site/$name" | cmp - "$release/$name"
done
test "$("${https[@]}" --fail "https://$site/infra-healthz")" = 'FojasIA PRE infrastructure only'
"${https[@]}" --fail "https://$site/v1/cn-00/status" | /usr/bin/python3 -c 'import json,sys; assert json.load(sys.stdin)["status"] == "ok"'
test "$("${https[@]}" -o /dev/null -w '%{http_code}' "https://$site/v1/cn-00")" = 401
restore=false
printf 'frontend_revision=%s https=%s\n' "$revision" "https://$site/"
