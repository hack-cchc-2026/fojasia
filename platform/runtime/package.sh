#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
revision=${1:?Indica el commit de FojasIA}
bundle=${2:?Indica un directorio vacío}
platform_repo=${PLATFORM_CHECKOUT:-"$repo/../cchdc-platform"}
rag_repo=${RAG_CHECKOUT:-"$repo/../.worktrees/agent-fia028-rag"}
[[ $revision =~ ^[a-f0-9]{40}$ && -d $bundle && ! -L $bundle && -z $(ls -A "$bundle") ]]
git -C "$repo" archive "$revision" platform agent/expediente_rag.py blockchain property_tracking | tar -x -C "$bundle"
mkdir -p "$bundle/components/platform" "$bundle/components/rag"
git -C "$platform_repo" archive ceb425b4c5b7ff697b9f475ba752d8e00ec5da6f \
  fojasia_api database/migrations requirements-api.txt | tar -x -C "$bundle/components/platform"
git -C "$rag_repo" archive 9fc406692d9c566d26dd0db0b01fc54baa62dc40 \
  fojasia_rag fojasia_ingest sql/pre_rag.sql requirements-rag.txt | tar -x -C "$bundle/components/rag"
