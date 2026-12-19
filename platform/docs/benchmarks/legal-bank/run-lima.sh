#!/bin/bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo=$(cd -- "$here/../../../.." && pwd)
copies=$(cd -- "${1:?Indica el directorio de las ocho copias verificadas}" && pwd)
cd "$repo"
profile=${2:-approved}
case "$profile" in cn00|approved|local-cpu) ;; *) exit 2 ;; esac
rev=6403e009791e3f6271efe83e58f71a3630d8c75b
review_revision=c3a1193d8c93a9a08edc8130d72ba3703fcb17fa
rag_repo=${RAG_CHECKOUT:-"$repo/../cchdc-agent"}
bundle=$(mktemp -d /tmp/fojasia-next-bundle.XXXXXX)
trap 'rm -rf -- "$bundle"' EXIT
COPYFILE_DISABLE=1 bash platform/runtime/package.sh "$rev" "$bundle"
mkdir -p "$bundle/benchmark"
cp "$here/evaluate.py" "$bundle/benchmark/run.py"
cp "$here/legal_profile.py" "$here/legal_candidate.py" "$bundle/benchmark/"
cp "$here/sources.json" "$bundle/benchmark/legal-sources.json"
git -C "$rag_repo" archive "$review_revision" evals/datasets/drive-legal-bank.json \
  evals/datasets/drive-legal-review-2026-12-11.csv |
  tar -x -C "$bundle/benchmark" --strip-components 2
if [ "$profile" = local-cpu ]; then
  cp "$here/infer.py" "$here/guard_inference.py" "$bundle/benchmark/"
  git -C "$rag_repo" show "$review_revision:evals/datasets/local-cpu-candidate.json" \
    > "$bundle/benchmark/local-cpu-candidate.json"
fi
mkdir -m 0755 "$bundle/dataset"
cp "$copies"/LEG-{01,02,05,06,07}.pdf "$copies"/INST-{04,05}.pdf "$copies/INST-01.html" "$bundle/dataset/"
COPYFILE_DISABLE=1 tar --no-xattrs -C "$bundle" -cf - . |
  limactl shell tahoe-mac-ci -- bash -c '
    set -euo pipefail
    root=$(mktemp -d /tmp/fojasia-next-runtime.XXXXXX)
    rev=$1
    profile=$2
    name="fojasia-legal-${root##*.}"
    name=${name,,}
    export FOJASIA_STATE="$root/state" FOJASIA_REVISION="$rev" FOJASIA_EDGE_NETWORK="$name-edge"
    compose() { docker compose -p "$name" -f "$root/platform/runtime/compose.yml" "$@"; }
    made_edge=0
    cleanup() {
      if [ "$made_edge" = 1 ]; then
        compose down --volumes --remove-orphans
        docker network rm "$FOJASIA_EDGE_NETWORK"
      fi
      sudo -n rm -rf -- "$root"
    }
    trap cleanup EXIT
    tar -xf - -C "$root"
    printf "%s\n" "$rev" > "$root/platform/runtime/revision"
    chmod 0644 "$root/platform/runtime/revision"
    sudo -n bash "$root/platform/runtime/provision.sh" "$FOJASIA_STATE"
    docker network create --internal "$FOJASIA_EDGE_NETWORK"
    made_edge=1
    compose build api
    compose up -d --wait db
    compose run --rm -T --no-deps -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" api python -m runtime.bootstrap
    cache="$HOME/.cache/fojasia/fia028"
    cp "$cache/model.onnx" "$cache/tokenizer.json" "$root/dataset/"
    chmod 0644 "$root/dataset/"*
    benchmark() {
      compose run --rm -T --no-deps -v "$root/benchmark:/run/benchmark:ro" -v "$root/dataset:/run/dataset:ro" -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" api python "$@"
    }
    if [ "$profile" = local-cpu ]; then
      mkdir -p "$root/components/rag/evals/datasets"
      cp "$root/benchmark/local-cpu-candidate.json" "$root/components/rag/evals/datasets/"
      benchmark /run/benchmark/run.py --profile approved --include-evidence > "$root/benchmark/retrieval.json"
      PYTHONPATH="$root/components/rag" python3.12 "$root/benchmark/infer.py" \
        "$cache/local-llm" "$root/benchmark/retrieval.json" "$root/benchmark/inference.json"
      benchmark /run/benchmark/guard_inference.py
    else
      benchmark /run/benchmark/run.py --profile "$profile"
    fi
    printf "Lima verified %s\n" "$rev"
  ' -- "$rev" "$profile"
