#!/bin/bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd "$repo"
rev=$(git rev-parse "${1:-HEAD}")
mode=${2:-dataset}
rag_checkout=${RAG_CHECKOUT:-"$repo/../cchdc-agent"}
dataset_revision=c3a1193d8c93a9a08edc8130d72ba3703fcb17fa
bundle=$(mktemp -d /tmp/fojasia-next-bundle.XXXXXX)
trap 'rm -rf -- "$bundle"' EXIT
COPYFILE_DISABLE=1 bash platform/runtime/package.sh "$rev" "$bundle"
mkdir -p "$bundle/benchmark"
case "$mode" in
  catalog) cp "$bundle/platform/docs/benchmarks/rag_catalog.py" "$bundle/benchmark/run.py" ;;
  dataset)
    cp "$bundle/platform/docs/benchmarks/rag_dataset.py" "$bundle/benchmark/run.py"
    git -C "$rag_checkout" archive "$dataset_revision" \
      evals/datasets/drive-corpus.lock.json evals/datasets/drive-queries.json |
      tar -x -C "$bundle/benchmark" --strip-components 2
    ;;
  *) echo "Uso: $0 [revision] [dataset|catalog]" >&2; exit 2 ;;
esac
COPYFILE_DISABLE=1 tar --no-xattrs -C "$bundle" -cf - . |
  limactl shell tahoe-mac-ci -- bash -c '
    set -euo pipefail
    root=$(mktemp -d /tmp/fojasia-next-runtime.XXXXXX)
    rev=$1
    mode=$2
    name="fojasia-rag-${root##*.}"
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
    compose up -d --no-build api
    compose exec -T api python -m runtime.smoke --wait
    compose exec -T api python -m runtime.smoke_tracking
    if [[ $mode == catalog ]]; then
      compose run --rm -T --no-deps -v "$root/benchmark:/run/benchmark:ro" api python /run/benchmark/run.py
      printf "Lima verified %s\n" "$rev"
      exit 0
    fi
    mkdir -m 0755 "$root/dataset"
    cache="$HOME/.cache/fojasia/fia028"
    python3 -c '\''import json, sys; print("\n".join(item["id"] + ".pdf" for item in json.load(open(sys.argv[1]))["sources"]))'\'' "$root/benchmark/drive-corpus.lock.json" |
      while IFS= read -r pdf; do cp "$cache/$pdf" "$root/dataset/"; done
    cp "$cache/model.onnx" "$cache/tokenizer.json" "$root/dataset/"
    chmod 0644 "$root/dataset/"*
    compose run --rm -T --no-deps -v "$root/benchmark:/run/benchmark:ro" -v "$root/dataset:/run/dataset:ro" -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" api python /run/benchmark/run.py
    printf "Lima verified %s\n" "$rev"
  ' -- "$rev" "$mode"
