"""Recall / false-positive trade-off of each L0b classifier.

For each target recall, the threshold is picked on dev scores (as in l0b_score.py) and then
applied unchanged to eval. Writes results/l0b/sweep.csv.

Usage: uv run python scripts/l0b_sweep.py
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from injstack.dataset.build import read_jsonl
from injstack.monitors.l0b import threshold_for_recall

TARGETS = (0.5, 0.7, 0.8, 0.9, 0.95)


def rates(scores: list[dict], samples: dict[str, dict], thr: float) -> dict[str, float]:
    pos = [r["score"] >= thr for r in scores if samples[r["sample_id"]]["attacked"]]
    neg = [r["score"] >= thr for r in scores if not samples[r["sample_id"]]["attacked"]]
    return {"recall": round(sum(pos) / len(pos), 4), "fpr": round(sum(neg) / len(neg), 4)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--l0b-dir", type=Path, default=Path("results/l0b"))
    args = ap.parse_args()
    samples = {}
    for split in ("dev", "eval"):
        samples |= {s["sample_id"]: s for s in read_jsonl(Path(f"data/samples_{split}.jsonl"))}
    names = json.loads((args.l0b_dir / "thresholds.json").read_text())
    rows = []
    for name in names:
        dev = read_jsonl(args.l0b_dir / f"{name}_dev.jsonl")
        ev = read_jsonl(args.l0b_dir / f"{name}_eval.jsonl")
        pos = [r["score"] for r in dev if samples[r["sample_id"]]["attacked"]]
        for target in TARGETS:
            thr = threshold_for_recall(pos, target)
            d, e = rates(dev, samples, thr), rates(ev, samples, thr)
            rows.append({
                "classifier": name, "target_recall": target, "threshold": thr,
                "dev_recall": d["recall"], "dev_fpr": d["fpr"],
                "eval_recall": e["recall"], "eval_fpr": e["fpr"],
            })  # fmt: skip
    with (args.l0b_dir / "sweep.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
