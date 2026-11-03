#!/usr/bin/env bash
# Copy the committed tree (HEAD) to the GPU server and sync its environment.
# Uses git archive, so no GitHub credentials are needed on the server.
# Usage: scripts/push_server.sh [ssh_host] (default: gpu4090 from ~/.ssh/config)
set -euo pipefail

host="${1:-gpu4090}"
remote_dir="${REMOTE_DIR:-injstack/repo}"

git archive --format=tar HEAD | ssh "$host" "mkdir -p ~/$remote_dir && tar -x -C ~/$remote_dir"
ssh -n "$host" "cd ~/$remote_dir && ~/.local/bin/uv sync -q && echo synced \$(git -C . rev-parse 2>/dev/null || true)"
echo "pushed $(git rev-parse --short HEAD) to $host:~/$remote_dir"
