#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
host=${1:-fojasia-mvp}
COPYFILE_DISABLE=1 tar --no-xattrs -C "$here" -cf - catalog.json evaluate.py |
  ssh -o BatchMode=yes -o ConnectTimeout=8 "$host" '
    set -euo pipefail
    api=fojasia-cn00-api-1
    db=fojasia-cn00-db-1
    api_image=$(sudo -n docker inspect --format "{{.Image}}" "$api")
    db_image=$(sudo -n docker inspect --format "{{.Image}}" "$db")
    revision=$(sudo -n docker inspect --format "{{.Config.Image}}" "$api")
    before=$(curl -fsS --max-time 8 https://fojasia.layontronic.com/v1/cn-00/status)
    root=$(mktemp -d /tmp/fojasia-corpus-173.XXXXXX)
    suffix=${root##*.}
    project=fojasia-corpus-173-${suffix,,}
    postgres="$project-db"
    cleanup() {
      if sudo -n docker container inspect "$postgres" >/dev/null 2>&1; then
        sudo -n docker rm -fv "$postgres" >/dev/null
      fi
      if sudo -n docker network inspect "$project" >/dev/null 2>&1; then
        sudo -n docker network rm "$project" >/dev/null
      fi
      rm -rf -- "$root"
    }
    trap cleanup EXIT
    tar -xf - -C "$root"
    chmod 0755 "$root"
    password=$(openssl rand -hex 24)
    sudo -n docker network create --internal "$project" >/dev/null
    sudo -n docker run -d --pull never --name "$postgres" --network "$project" \
      --memory 320m --cpus 0.5 --pids-limit 96 \
      -e POSTGRES_PASSWORD="$password" "$db_image" >/dev/null
    for attempt in {1..30}; do
      if sudo -n docker exec "$postgres" pg_isready -h 127.0.0.1 -U postgres -q; then
        break
      fi
      sleep 1
    done
    sudo -n docker exec "$postgres" pg_isready -h 127.0.0.1 -U postgres -q
    sudo -n docker exec "$postgres" psql -U postgres -v ON_ERROR_STOP=1 -qc "CREATE EXTENSION vector"
    [[ -z $(sudo -n docker port "$postgres") ]]
    printf "Hetzner benchmark image %s\n" "$revision"
    sudo -n docker run --rm --pull never --network "$project" --read-only --cap-drop ALL \
      --security-opt no-new-privileges:true --memory 384m --cpus 0.5 --pids-limit 96 \
      -e PGHOST="$postgres" -e PGUSER=postgres -e PGDATABASE=postgres -e PGPASSWORD="$password" \
      -v "$root:/run/candidate:ro" --entrypoint python "$api_image" -B /run/candidate/evaluate.py
    after=$(curl -fsS --max-time 8 https://fojasia.layontronic.com/v1/cn-00/status)
    [[ "$before" == "$after" ]]
    printf "Production status verified before and after the disposable trial.\n"
  '
