#!/usr/bin/env bash
set -euo pipefail
[[ $(hostname) = fojasia-mvp-app-01 ]]
root=$(cd -- "${1:?Indica el directorio de ensayo}" && pwd)
[[ $root = /tmp/fojasia-legal-hetzner.* && ! -L $root ]]
profile=${2:-approved}
review_args=()
if [[ $profile = candidate-review ]]; then
  profile=candidate
  review_args=(--private-review)
fi
umask 077
rev=6403e009791e3f6271efe83e58f71a3630d8c75b
project="fojasia-legal-htz-${root##*.}"
project=${project,,}
cache=/var/lib/fojasia/legal-models
export FOJASIA_STATE="$root/state" FOJASIA_REVISION="$rev" FOJASIA_EDGE_NETWORK="$project-edge"

compose() {
  sudo -n env FOJASIA_STATE="$FOJASIA_STATE" FOJASIA_REVISION="$FOJASIA_REVISION" \
    FOJASIA_EDGE_NETWORK="$FOJASIA_EDGE_NETWORK" docker compose \
    -p "$project" -f "$root/platform/runtime/compose.yml" "$@"
}
model="$project-model"
made_edge=0
cleanup() {
  local status=$? failed=0
  trap - EXIT
  if (( made_edge )); then
    if sudo -n docker container inspect "$model" >/dev/null 2>&1; then
      sudo -n docker rm -f "$model" >/dev/null || failed=1
    fi
    compose down --volumes --remove-orphans || failed=1
    sudo -n docker network rm "$FOJASIA_EDGE_NETWORK" || failed=1
  fi
  sudo -n rm -rf -- "$root/state" || failed=1
  if (( status == 0 && failed )); then status=1; fi
  exit "$status"
}
trap cleanup EXIT

# Check headroom and use only the existing immutable CN-00 image as a benchmark worker.
min_available_kb=2600000
available_kb=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
(( available_kb >= min_available_kb ))
sudo -n docker image inspect "fojasia-cn00:$rev" --format '{{.Id}}'
python3 - "$root/benchmark/hetzner-assets.json" "$cache" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
lock = json.loads(Path(sys.argv[1]).read_text())
for asset in [lock["model"], *lock["embeddings"]]:
    path = Path(sys.argv[2]) / asset["filename"]
    if path.is_symlink() or not path.is_file() or path.stat().st_size != asset["bytes"]:
        raise SystemExit(f"Invalid asset: {path.name}")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != asset["sha256"]:
            raise SystemExit(f"Invalid digest: {path.name}")
PY
curl --silent --show-error --fail --max-time 10 https://fojasia.layontronic.com/v1/cn-00/status > "$root/status-before.json"
sudo -n bash "$root/platform/runtime/provision.sh" "$FOJASIA_STATE"
sudo -n docker network create --internal "$FOJASIA_EDGE_NETWORK"
made_edge=1
compose up -d --wait --no-build --pull never db
compose run --rm -T --no-deps --pull never \
  -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" api python -m runtime.bootstrap

# Run retrieval first, so the embedding worker and model do not peak simultaneously.
touch "$root/dataset/model.onnx" "$root/dataset/tokenizer.json"
printf "%s\n" "Hetzner: running the legal retrievals"
compose run --rm -T --no-deps --pull never \
  -v "$root/benchmark:/run/benchmark:ro" -v "$root/dataset:/run/dataset:ro" \
  -v "$cache/model.onnx:/run/dataset/model.onnx:ro" -v "$cache/tokenizer.json:/run/dataset/tokenizer.json:ro" \
  -v "$FOJASIA_STATE/postgres:/run/fojasia-postgres:ro" api \
  python /run/benchmark/run.py --profile "$profile" --include-evidence --environment hetzner > "$root/benchmark/retrieval.json"
chmod 0644 "$root/benchmark/retrieval.json"

read -r image file alias < <(python3 - "$root/benchmark/hetzner-assets.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    lock = json.load(stream)
print(lock["image"], lock["model"]["filename"], lock["model"]["alias"])
PY
)
sudo -n docker run -d --name "$model" --network "$FOJASIA_EDGE_NETWORK" --network-alias legal-model \
  --pull never --read-only --cap-drop ALL --security-opt no-new-privileges:true \
  --cpus 1.25 --memory 1850m --memory-swap 1850m --pids-limit 96 --user 10001:10001 \
  --tmpfs /tmp:rw,noexec,nosuid,size=32m -v "$cache/$file:/models/legal.gguf:ro" \
  --entrypoint /app/llama-server "$image" -m /models/legal.gguf --alias "$alias" \
  --host 0.0.0.0 --port 8080 --ctx-size 2048 --parallel 1 --threads 2 --gpu-layers 0
[[ $(sudo -n docker port "$model") = "" ]]
printf "%s\n" "Hetzner: running the legal model requests"
if ! compose run --rm -T --no-deps --pull never -v "$root/benchmark:/run/benchmark:ro" api \
     python /run/benchmark/infer_hetzner.py > "$root/benchmark/inference.json"; then
  sudo -n docker logs --tail 15 "$model" >&2
  exit 1
fi
chmod 0644 "$root/benchmark/inference.json"
sudo -n docker inspect "$model" --format 'model={{.Name}} image={{.Image}} private={{.HostConfig.NetworkMode}}'
compose run --rm -T --no-deps --pull never -v "$root/benchmark:/run/benchmark:ro" api \
  python /run/benchmark/guard_inference.py > "$root/benchmark/result.json"
curl --silent --show-error --fail --max-time 10 https://fojasia.layontronic.com/v1/cn-00/status > "$root/status-after.json"
python3 "$root/summarize_hetzner.py" "$root" "${review_args[@]}" > "$root/results.json"
rm -f -- "$root/benchmark/"{retrieval,inference,result}.json
printf '%s\n' "Hetzner: the sanitized report is in results.json"
