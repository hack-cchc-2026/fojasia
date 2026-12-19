#!/usr/bin/env bash
set -euo pipefail

[[ $EUID = 0 && $(hostname) = fojasia-mvp-app-01 ]]
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
frontend=/var/lib/fojasia/frontend
edge=/etc/fojasia/edge
libexec=/usr/local/libexec/fojasia-frontend
units=/etc/systemd/system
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
for unit in fojasia-frontend-deploy.service fojasia-frontend-deploy.timer; do
  install -m 0644 "$source_dir/$unit" "$units/$unit"
done
systemd-analyze verify "$units/fojasia-frontend-deploy.service" "$units/fojasia-frontend-deploy.timer"
systemctl daemon-reload
systemctl enable --now fojasia-frontend-deploy.timer
