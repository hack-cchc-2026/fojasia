#!/bin/sh
set -eu

repo=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
platform_checkout=${PLATFORM_CHECKOUT:-"$repo/../cchdc-platform"}
platform_revision=ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f
bundle=$(mktemp -d "${TMPDIR:-/tmp}/fojas-tracking.XXXXXX")
trap 'rm -rf -- "$bundle"' EXIT
mkdir "$bundle/platform" "$bundle/property_tracking"
git -C "$platform_checkout" archive "$platform_revision" fojasia_api database/migrations > "$bundle/platform.tar"
tar -xf "$bundle/platform.tar" -C "$bundle/platform"
cp "$repo"/property_tracking/*.py "$repo/property_tracking/schema.sql" \
    "$repo/property_tracking/requirements.txt" "$bundle/property_tracking/"

COPYFILE_DISABLE=1 tar -C "$bundle" -cf - platform property_tracking |
    limactl shell tahoe-mac-ci -- bash -c '
        set -eu
        root=$(mktemp -d /tmp/fojas-tracking.XXXXXX)
        trap '\''rm -rf -- "$root"'\'' EXIT
        tar -xf - -C "$root"
        cd "$root"
        python3.12 -m venv .venv
        .venv/bin/python -m pip install --quiet -r property_tracking/requirements.txt
        .venv/bin/python -m pip check
        export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root/platform"
        .venv/bin/python -m unittest property_tracking.test_tracking -v
    '
