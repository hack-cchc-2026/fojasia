#!/bin/bash
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo=$(cd -- "$here/../../../.." && pwd)
sources=$(cd -- "${1:?Indica el directorio con las ocho copias verificadas}" && pwd)
socket=${FOJASIA_SSH_CONTROL_SOCKET:?Indica la sesión SSH autorizada de Hetzner}
profile=${2:-approved}
case "$profile" in approved|candidate|candidate-review) ;; *) exit 2 ;; esac
rag_repo=${RAG_CHECKOUT:-"$repo/../cchdc-agent"}
review_revision=c3a1193d8c93a9a08edc8130d72ba3703fcb17fa
runtime_revision=6403e009791e3f6271efe83e58f71a3630d8c75b
bundle=$(mktemp -d /tmp/fojasia-legal-hetzner-bundle.XXXXXX)
trap 'rm -rf -- "$bundle"' EXIT
mkdir -p "$bundle/platform/runtime" "$bundle/benchmark" "$bundle/dataset"
git -C "$repo" archive "$runtime_revision" platform/runtime/compose.yml platform/runtime/provision.sh |
  tar -x -C "$bundle"
git -C "$rag_repo" archive "$review_revision" evals/datasets/drive-legal-bank.json \
  evals/datasets/drive-legal-review-2026-12-11.csv |
  tar -x -C "$bundle/benchmark" --strip-components 2
cp "$here/evaluate.py" "$bundle/benchmark/run.py"
cp "$here/sources.json" "$bundle/benchmark/legal-sources.json"
cp "$here/"{legal_profile.py,legal_candidate.py,infer_hetzner.py,guard_inference.py,hetzner-assets.json,rephrased.json} "$bundle/benchmark/"
cp "$here/host-hetzner.sh" "$bundle/run.sh"
cp "$here/summarize_hetzner.py" "$bundle/"
cp "$sources"/LEG-{01,02,05,06,07}.pdf "$sources"/INST-{04,05}.pdf "$sources/INST-01.html" "$bundle/dataset/"
chmod -R a+rX "$bundle"

COPYFILE_DISABLE=1 tar --no-xattrs -C "$bundle" -cf - . |
  ssh -S "$socket" -o BatchMode=yes -o ConnectTimeout=7 -o ServerAliveInterval=5 \
    -o ServerAliveCountMax=2 fojasia-mvp "profile=$profile;" '
    set -eu
    umask 077
    stage=$(mktemp -d /tmp/fojasia-legal-hetzner.XXXXXX)
    tar --no-overwrite-dir -xf - -C "$stage"
    nohup bash -c '\''bash "$1/run.sh" "$1" "$2"; status=$?; printf "%s
" "$status" > "$1/exit"; exit "$status"'\'' \
      -- "$stage" "$profile" </dev/null >"$stage/run.log" 2>&1 &
    printf "%s
" "$stage"
  '
