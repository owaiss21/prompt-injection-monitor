#!/usr/bin/env bash
# Copy the committed tree (HEAD) to the GPU server and sync its environment.
# Uses git archive, so no GitHub credentials are needed on the server.
# Usage: scripts/push_server.sh [ssh_host] (default: gpu4090 from ~/.ssh/config)
set -euo pipefail

host="${1:-gpu4090}"
remote_dir="${REMOTE_DIR:-injstack/repo}"

rev="$(git rev-parse HEAD)"
git archive --format=tar HEAD | ssh "$host" "mkdir -p ~/$remote_dir && tar -x -C ~/$remote_dir"
ssh -n "$host" "cd ~/$remote_dir && echo $rev > REVISION && ~/.local/bin/uv sync -q --extra ml"
echo "pushed $(git rev-parse --short HEAD) to $host:~/$remote_dir"
