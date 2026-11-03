#!/usr/bin/env bash
# Serve a local model with vLLM's OpenAI-compatible server. Run on the GPU server.
# Usage: scripts/serve_vllm.sh <model_dir> <served_name> <port> <gpu_mem_fraction> [vllm flags...]
# Example:
#   scripts/serve_vllm.sh models/Qwen__Qwen3.5-9B agent 8001 0.55 \
#       --reasoning-parser qwen3 --enable-auto-tool-choice --tool-call-parser qwen3_coder \
#       --language-model-only
set -euo pipefail

model_dir="$1"; name="$2"; port="$3"; frac="$4"; shift 4
VENV="${VLLM_VENV:-$HOME/injstack/.venv-vllm}"

export HF_HUB_OFFLINE=1
export VLLM_NO_USAGE_STATS=1
export DO_NOT_TRACK=1
# The server has no CUDA toolkit (nvcc), so FlashInfer's JIT sampler can't build.
export VLLM_USE_FLASHINFER_SAMPLER="${VLLM_USE_FLASHINFER_SAMPLER:-0}"

# QUANT=none for checkpoints that are already quantized (e.g. Ministral 3 ships FP8).
quant=()
[[ "${QUANT:-fp8}" != "none" ]] && quant=(--quantization "${QUANT:-fp8}")

exec "$VENV/bin/vllm" serve "$model_dir" \
    --served-model-name "$name" \
    --host 127.0.0.1 --port "$port" \
    --gpu-memory-utilization "$frac" \
    --max-model-len "${MAX_MODEL_LEN:-16384}" \
    "${quant[@]}" \
    --seed 0 \
    "$@"
