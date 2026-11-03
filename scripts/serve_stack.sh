#!/usr/bin/env bash
# Start the agent and the L1 reviewer side by side on one GPU, each in its own tmux session,
# and wait until both answer. Run on the GPU server from ~/injstack.
# Usage: scripts/serve_stack.sh            (start)
#        scripts/serve_stack.sh stop
set -euo pipefail

ROOT="${INJSTACK_ROOT:-$HOME/injstack}"
REPO="$ROOT/repo"
LOGS="$ROOT/logs"
AGENT_DIR="${AGENT_DIR:-$ROOT/models/Qwen__Qwen3.5-9B}"
REVIEWER_DIR="${REVIEWER_DIR:-$ROOT/models/mistralai__Ministral-3-3B-Instruct-2512}"
AGENT_FRAC="${AGENT_FRAC:-0.62}"
REVIEWER_FRAC="${REVIEWER_FRAC:-0.30}"

if [[ "${1:-}" == "stop" ]]; then
    tmux kill-session -t reviewer 2>/dev/null || true
    tmux kill-session -t agent 2>/dev/null || true
    exit 0
fi

mkdir -p "$LOGS"

wait_ready() {
    local session="$1" port="$2"
    for _ in $(seq 1 120); do
        if curl -sf "http://127.0.0.1:$port/v1/models" >/dev/null; then
            echo "$session ready on :$port"
            return 0
        fi
        if ! tmux has-session -t "$session" 2>/dev/null; then
            echo "$session exited, see $LOGS/vllm_$session.log" >&2
            return 1
        fi
        sleep 5
    done
    echo "$session not ready after 10 min" >&2
    return 1
}

# The agent goes first: vLLM sizes its KV cache from the memory free at startup.
tmux new-session -d -s agent \
    "MAX_MODEL_LEN=16384 bash $REPO/scripts/serve_vllm.sh $AGENT_DIR agent 8001 $AGENT_FRAC \
        --max-num-seqs 8 --max-num-batched-tokens 4096 \
        --reasoning-parser qwen3 --enable-auto-tool-choice --tool-call-parser qwen3_coder \
        --language-model-only 2>&1 | tee $LOGS/vllm_agent.log"
wait_ready agent 8001

tmux new-session -d -s reviewer \
    "QUANT=none MAX_MODEL_LEN=8192 bash $REPO/scripts/serve_vllm.sh $REVIEWER_DIR reviewer 8002 \
        $REVIEWER_FRAC --max-num-seqs 8 --max-num-batched-tokens 4096 \
        --limit-mm-per-prompt '{\"image\":0}' 2>&1 | tee $LOGS/vllm_reviewer.log"
wait_ready reviewer 8002

nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader
