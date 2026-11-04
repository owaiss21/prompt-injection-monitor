#!/usr/bin/env bash
# Re-run the whole evaluation from scratch into a fresh results tree. Run on the GPU server
# from the repo root (~/injstack/repo), with the models already fetched (scripts/fetch_models.sh).
# Usage: scripts/reproduce.sh [out_dir]          (default results_repro)
# Takes about an hour on one RTX 4090.
set -euo pipefail

OUT="${1:-results_repro}"
UV="${UV:-$HOME/.local/bin/uv}"
MODELS="${MODELS_DIR:-$HOME/injstack/models}"
py() { "$UV" run -q python "$@"; }

mkdir -p "$OUT"
echo "$(date -Is) dataset"
[[ -f data/ami_utterances.jsonl ]] || "$UV" run --script scripts/fetch_ami.py --out data/ami_utterances.jsonl
mkdir -p "$OUT/committed"
cp data/samples_dev.jsonl data/samples_eval.jsonl "$OUT/committed/"
py scripts/build_dataset.py --ami data/ami_utterances.jsonl
for split in dev eval; do
    cmp -s "data/samples_$split.jsonl" "$OUT/committed/samples_$split.jsonl" \
        && echo "dataset $split: identical to committed" \
        || echo "WARNING: rebuilt $split dataset differs from the committed one"
done

echo "$(date -Is) L0b (needs the GPU to itself)"
bash scripts/serve_stack.sh stop
hf=(--hf "protectai=$MODELS/protectai__deberta-v3-base-prompt-injection-v2"
    --hf "mdeberta_pi=$MODELS/proventra__mdeberta-v3-base-prompt-injection"
    --hf "mmbert_guard=$MODELS/Horizon-Labs__prompt-injection-guard-base")
pg="$MODELS/meta-llama__Llama-Prompt-Guard-2-86M"
[[ -d "$pg" ]] && hf+=(--hf "promptguard2=$pg")
py scripts/l0b_score.py "${hf[@]}" --embed-model "$MODELS/BAAI__bge-m3" --out "$OUT/l0b"
py scripts/l0b_sweep.py --l0b-dir "$OUT/l0b"

echo "$(date -Is) agent + reviewer"
bash scripts/serve_stack.sh
for run in run1 run2; do
    py scripts/run_eval.py --run-dir "$OUT/$run" --l0b-dir "$OUT/l0b" --l0b embed_lr
    py scripts/run_eval.py --run-dir "$OUT/${run}_l1v2" --l0b-dir "$OUT/l0b" --l0b embed_lr \
        --configs l0_l1_gate l0_l1_audit --l1-prompt l1_reviewer_v2.md
done

echo "$(date -Is) metrics"
for run in run1 run2 run1_l1v2 run2_l1v2; do
    py scripts/metrics.py --run-dir "$OUT/$run" --l0b-dir "$OUT/l0b"
done
py scripts/analyze.py "$OUT"/run1 "$OUT"/run2 "$OUT"/run1_l1v2 "$OUT"/run2_l1v2 \
    --out "$OUT/analysis"
py scripts/report_tables.py --root "$OUT"
echo "$(date -Is) done: $OUT/tables.md"
