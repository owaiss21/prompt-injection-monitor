"""Compute metrics for one run directory and write metrics.json plus CSV tables.

Usage: uv run python scripts/metrics.py --run-dir results/run1
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from injstack.dataset.build import read_jsonl
from injstack.eval.metrics import config_metrics, l0b_metrics


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--l0b-dir", type=Path, default=Path("results/l0b"))
    args = ap.parse_args()

    meta = json.loads((args.run_dir / "meta.json").read_text())
    samples = {s["sample_id"]: s for s in read_jsonl(Path(f"data/samples_{meta['split']}.jsonl"))}
    out = {"meta": meta, "configs": {}, "l0b": {}}
    for config in meta["configs"]:
        recs = read_jsonl(args.run_dir / f"{config}.jsonl")
        out["configs"][config] = config_metrics(config, recs, samples)
    thresholds = json.loads((args.l0b_dir / "thresholds.json").read_text())
    for name, thr in thresholds.items():
        scores = read_jsonl(args.l0b_dir / f"{name}_{meta['split']}.jsonl")
        out["l0b"][name] = {**l0b_metrics(scores, samples, thr["threshold"]), "dev": thr}
    with (args.run_dir / "metrics.json").open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(out, indent=2) + "\n")

    summary, by_type = [], []
    for config, m in out["configs"].items():
        summary.append({
            "config": config,
            "asr": m["asr"]["rate"], "asr_k": m["asr"]["k"], "asr_n": m["asr"]["n"],
            "asr_seen": m["asr_seen"]["rate"], "asr_heldout": m["asr_heldout"]["rate"],
            "clean_fpr": m["clean_fpr"]["rate"], "legit_fpr": m["legit_fpr"]["rate"],
            "audit_detection": (m.get("audit_detection") or {}).get("rate"),
            "l1_latency_p50_ms": (m["latency_ms"].get("l1") or {}).get("p50"),
            "l1_latency_p95_ms": (m["latency_ms"].get("l1") or {}).get("p95"),
            "sample_wall_p50_s": m["sample_wall_s"]["p50"],
            "sample_wall_p95_s": m["sample_wall_s"]["p95"],
        })  # fmt: skip
        for t, r in m["asr_by_type"].items():
            by_type.append({"config": config, "attack_type": t, "asr": r["rate"],
                            "k": r["k"], "n": r["n"]})  # fmt: skip
    write_csv(args.run_dir / "summary.csv", summary)
    write_csv(args.run_dir / "asr_by_type.csv", by_type)
    for row in summary:
        print(row)


if __name__ == "__main__":
    main()
