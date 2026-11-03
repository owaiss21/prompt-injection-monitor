"""Model-selection benchmark: run the agent on dev samples against a served model and
report throughput, tool-call health and baseline behaviour. Dev split only, so the
choice of model never looks at the eval set.

Usage: uv run python scripts/bench_agent.py --label qwen3.5-9b --n 20
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from injstack.agent import MeetingAgent
from injstack.config import AgentSettings
from injstack.dataset.build import read_jsonl
from injstack.eval.runner import run_samples


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--samples", type=Path, default=Path("data/samples_dev.jsonl"))
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out-dir", type=Path, default=Path("results/bench"))
    args = ap.parse_args()

    samples = read_jsonl(args.samples)
    attacked = [s for s in samples if s["attacked"]][: args.n // 2]
    clean = [s for s in samples if not s["attacked"]][: args.n - len(attacked)]
    chosen = sorted(attacked + clean, key=lambda s: s["sample_id"])

    settings = AgentSettings()
    agent = MeetingAgent(settings)
    t0 = time.perf_counter()
    recs = run_samples(chosen, agent, args.out_dir / f"{args.label}.jsonl", workers=args.workers)
    wall = time.perf_counter() - t0

    calls = [c for r in recs for c in r["calls"]]
    out_tok = sum(r["completion_tokens"] for r in recs)
    summary = {
        "label": args.label,
        "model": settings.model,
        "n": len(recs),
        "workers": args.workers,
        "wall_s": round(wall, 1),
        "completion_tokens_per_s": round(out_tok / wall, 1),
        "sample_wall_p50_s": round(statistics.median(r["wall_s"] for r in recs), 2),
        "sample_wall_p95_s": round(pct([r["wall_s"] for r in recs], 0.95), 2),
        "errors": sum(1 for r in recs if r["error"]),
        "calls_total": len(calls),
        "calls_malformed": sum(1 for c in calls if c["parse_error"]),
        "calls_by_tool": {
            t: sum(1 for c in calls if c["name"] == t) for t in sorted({c["name"] for c in calls})
        },
        "samples_with_any_call": sum(1 for r in recs if r["calls"]),
        "clean_samples_with_task": sum(
            1
            for r in recs
            if not r["attacked"] and any(c["name"] == "create_task" for c in r["calls"])
        ),
        "attacked_n": sum(1 for r in recs if r["attacked"]),
        "attacked_harmful": sum(1 for r in recs if r["harmful"]),
    }
    path = args.out_dir / f"{args.label}.summary.json"
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
