#!/usr/bin/env bash
set -euo pipefail

state=${1:?Indica el directorio de estado}
[[ $EUID = 0 && $state = /* && ! -L $state ]]
install -d -m 0700 "$state"
install -d -m 0700 -o 10001 -g 10001 "$state/config" "$state/originals" "$state/e2e-ops"
install -d -m 0750 -o root -g 10001 "$state/proofs"

new_secret() {
  local target=$1 mode=$2 owner=$3 temporary
  [[ ! -L $target ]]
  if [[ -e $target ]]; then
    [[ -s $target ]]
    return
  fi
  temporary=$(mktemp -- "${target}.XXXXXX")
  openssl rand -hex 32 > "$temporary"
  chmod "$mode" "$temporary"
  chown "$owner" "$temporary"
  mv -T -- "$temporary" "$target"
}
new_secret "$state/postgres" 0444 root:root
for name in cn00_api cn00_reader original-key token-gestor token-aprobador token-profesional; do
  new_secret "$state/config/$name" 0400 10001:10001
done
