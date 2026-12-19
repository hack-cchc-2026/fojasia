#!/usr/bin/env bash
set -euo pipefail

[[ $EUID = 0 && $(hostname) = fojasia-mvp-app-01 ]]
[[ $# -le 1 && ( $# = 0 || $1 = --enable-cd ) ]]
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
frontend=/var/lib/fojasia/frontend
edge=/etc/fojasia/edge
libexec=/usr/local/libexec/fojasia-frontend
work=/var/lib/fojasia/cd
[[ -d $frontend/releases && ! -L $frontend && ! -L $frontend/releases ]]
current=$(readlink "$frontend/current")
[[ $current =~ ^releases/[0-9a-f]{40}(-ci|-stack)?$ && -f $frontend/$current/index.html ]]
test "$(curl --silent --show-error --fail --max-time 8 --noproxy '*' \
  --resolve fojasia.layontronic.com:443:127.0.0.1 https://fojasia.layontronic.com/infra-healthz)" \
  = 'FojasIA PRE infrastructure only'

image=$(docker inspect -f '{{.Config.Image}}' fojasia-cn00-api-1)
[[ $image =~ ^fojasia-cn00:([0-9a-f]{40})$ ]]
runtime=/opt/fojasia/cn00/releases/${BASH_REMATCH[1]}
[[ -d $runtime/components/platform && -d $runtime/components/rag ]]
install -d -m 0700 "$work" "$work/docker"
ln -sfnT "$runtime" "$work/baseline"
install -d -m 0755 "$libexec" "$libexec/edge-baseline"
install -m 0644 "$edge/Caddyfile" "$edge/compose.json" "$libexec/edge-baseline/"
install -m 0644 "$source_dir/auto_publish.py" "$source_dir/release_stack.py" "$libexec/"
if [[ $(docker inspect -f '{{if index .NetworkSettings.Networks "fojasia-institutional_fixtures"}}yes{{end}}' fojasia-cn00-api-1) = yes ]]; then
  touch "$work/lookup-enabled"
fi
if [[ ${1:-} = --enable-cd ]]; then
  for unit in fojasia-frontend-deploy.service fojasia-frontend-deploy.timer; do
    install -m 0644 "$source_dir/$unit" "/etc/systemd/system/$unit"
  done
  systemd-analyze verify /etc/systemd/system/fojasia-frontend-deploy.{service,timer}
  systemctl daemon-reload
  systemctl enable --now fojasia-frontend-deploy.timer
fi
