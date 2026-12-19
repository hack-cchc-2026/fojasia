#!/bin/sh
set -eu

repo=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
platform_checkout=${PLATFORM_CHECKOUT:-"$repo/../cchdc-platform"}
platform_revision=ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f
mode=${1:-test}
if [ "$#" -gt 0 ]; then shift; fi
case "$mode" in
    test|demo) ;;
    *) printf 'Uso: sh property_tracking/run-lima.sh [test|demo [--port PUERTO] [--interval SEGUNDOS]]\n' >&2; exit 2 ;;
esac
bundle=$(mktemp -d "${TMPDIR:-/tmp}/fojas-tracking.XXXXXX")
guest_root=''
cleanup() {
    if [ -S "$bundle/ssh" ]; then
        ssh -F "$ssh_config" -S "$bundle/ssh" -O exit lima-tahoe-mac-ci >/dev/null 2>&1 || true
    fi
    if [ -n "$guest_root" ]; then
        limactl shell tahoe-mac-ci -- bash -c '
            root=$1
            if [[ -f "$root/demo.pid" ]]; then
                pid=$(cat "$root/demo.pid")
                if [[ $(readlink "/proc/$pid/cwd" 2>/dev/null) = "$root" ]]; then
                    kill -INT "$pid" || true
                    for attempt in {1..40}; do
                        [[ $(readlink "/proc/$pid/cwd" 2>/dev/null) = "$root" ]] || break
                        sleep .25
                    done
                    if [[ $(readlink "/proc/$pid/cwd" 2>/dev/null) = "$root" ]]; then
                        printf "La demo sigue activa en Lima (PID %s).\n" "$pid" >&2
                        exit 1
                    fi
                fi
            fi
            rm -rf -- "$root"
        ' -- "$guest_root"
    fi
    rm -rf -- "$bundle"
}
trap cleanup EXIT
mkdir "$bundle/platform" "$bundle/property_tracking" "$bundle/web"
git -C "$platform_checkout" archive "$platform_revision" fojasia_api database/migrations > "$bundle/platform.tar"
tar -xf "$bundle/platform.tar" -C "$bundle/platform"
cp "$repo"/property_tracking/*.py "$repo/property_tracking/schema.sql" \
    "$repo/property_tracking/requirements.txt" "$bundle/property_tracking/"
if [ "$mode" = demo ]; then
    port=18082
    next_is_port=false
    for arg in "$@"; do
        if "$next_is_port"; then
            port=$arg
            next_is_port=false
        else
            case "$arg" in
                --port) next_is_port=true ;;
                --port=*) port=${arg#--port=} ;;
            esac
        fi
    done
    case "$port" in ''|*[!0-9]*) printf 'Puerto de demo inválido.\n' >&2; exit 2 ;; esac
    if "$next_is_port" || [ "$port" -lt 1024 ] || [ "$port" -gt 65535 ]; then
        printf 'Usa un puerto de demo entre 1024 y 65535.\n' >&2
        exit 2
    fi
    if [ -n "${CN00_HTML:-}" ]; then
        cp "$CN00_HTML" "$bundle/web/cn-00.html"
    else
        mkdir "$bundle/web/cn-00"
        cp "$repo"/platform/public/index.html "$repo"/web/property-demo/cn00/app.js \
            "$repo"/platform/public/delivery.js "$repo"/platform/public/styles.css \
            "$repo"/platform/public/copia-sintetica.pdf "$bundle/web/cn-00/"
    fi
    mkdir "$bundle/web/property-demo"
    cp "$repo"/web/property-demo/index.html "$repo"/web/property-demo/style.css \
        "$repo"/web/property-demo/properties.js "$bundle/web/property-demo/"
    ssh_config=$(limactl ls --format='{{.SSHConfigFile}}' tahoe-mac-ci)
    ssh -F "$ssh_config" -S "$bundle/ssh" -o ControlMaster=yes -o ControlPersist=no \
        -o BatchMode=yes -o ExitOnForwardFailure=yes -fNT \
        -L "127.0.0.1:$port:127.0.0.1:$port" lima-tahoe-mac-ci
fi

guest_root=$(limactl shell tahoe-mac-ci -- mktemp -d /tmp/fojas-tracking.XXXXXX)
COPYFILE_DISABLE=1 tar --no-xattrs -C "$bundle" -cf - platform property_tracking web |
    limactl shell tahoe-mac-ci -- tar -xf - -C "$guest_root"

limactl shell tahoe-mac-ci -- bash -c '
        set -eu
        root=$1
        mode=$2
        shift 2
        cd "$root"
        python3.12 -m venv .venv
        .venv/bin/python -m pip install --quiet -r property_tracking/requirements.txt
        .venv/bin/python -m pip check
        export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root/platform"
        if [ "$mode" = demo ]; then
            # A local Ctrl+C closes the SSH session. Keep the demo alive until
            # the host cleanup sends SIGINT specifically to its process.
            if [ -f web/cn-00.html ]; then
                set -- --cn00-html web/cn-00.html "$@"
            else
                set -- --cn00-platform web/cn-00 "$@"
            fi
            setsid .venv/bin/python -m property_tracking.demo "$@" \
                > demo.log 2>&1 < /dev/null &
            pid=$!
            printf "%s\n" "$pid" > demo.pid
            tail --pid="$pid" -n +1 -f demo.log
            wait "$pid"
        else
            .venv/bin/python -m unittest property_tracking.test_tracking -v
        fi
    ' -- "$guest_root" "$mode" "$@"
