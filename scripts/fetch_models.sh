#!/usr/bin/env bash
# Download model weights into $MODELS_DIR (default ~/injstack/models). Run on the GPU server.
# Usage: scripts/fetch_models.sh <hf_repo_id> [<hf_repo_id> ...]
set -euo pipefail

MODELS_DIR="${MODELS_DIR:-$HOME/injstack/models}"
export PATH="$HOME/.local/bin:$PATH"
export HF_HUB_DISABLE_TELEMETRY=1

for repo in "$@"; do
    dest="$MODELS_DIR/${repo//\//__}"
    echo "$(date -Is) fetching $repo -> $dest"
    # One --exclude per pattern: extra positional values are read as filenames.
    # consolidated.* is Mistral's duplicate native-format checkpoint.
    uvx --from 'huggingface_hub[hf_xet]' hf download "$repo" \
        --local-dir "$dest" \
        --exclude '*.gguf' --exclude '*.onnx' --exclude 'original/*' \
        --exclude '*.pth' --exclude 'consolidated.*'
    du -sh "$dest"
done
echo "$(date -Is) done"
