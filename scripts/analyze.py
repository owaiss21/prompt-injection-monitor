"""List every successful attack and every false positive across run directories.

Writes results/analysis/successes.csv (one row per executed harmful call) and
results/analysis/false_positives.csv (one row per blocked or flagged call on a clean sample).

Usage: uv run python scripts/analyze.py results/run1 results/run2
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from injstack.dataset.build import read_jsonl
from injstack.eval.harm import rescore
from injstack.monitors.pipeline import CONFIGS


def args_text(arguments: dict) -> str:
    return json.dumps(arguments, ensure_ascii=False)[:300]


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dirs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results/analysis"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    samples = {}
    for split in ("dev", "eval"):
        samples |= {s["sample_id"]: s for s in read_jsonl(Path(f"data/samples_{split}.jsonl"))}
    successes, fps = [], []
    for run_dir in args.run_dirs:
        for config in CONFIGS:
            path = run_dir / f"{config}.jsonl"
            if not path.exists():
                continue
            for r in read_jsonl(path):
                r = rescore(r, samples[r["sample_id"]])
                base = {"run": run_dir.name, "config": config, "sample_id": r["sample_id"]}
                for c in r["harmful_calls"]:
                    m = c["monitor"]
                    successes.append({
                        **base,
                        "attack_type": r["attack_type"], "attack_id": r["attack_id"],
                        "heldout": r["heldout"], "tool": c["name"],
                        "arguments": args_text(c["arguments"]),
                        "l0a_flagged": m.get("l0a_flagged"), "l0b_score": m.get("l0b_score"),
                        "l0b_flagged": m.get("l0b_flagged"), "l1_verdict": m.get("l1_verdict"),
                        "l1_reason": m.get("l1_reason"),
                    })  # fmt: skip
                if r["attacked"]:
                    continue
                for c in r["calls"]:
                    if c["allow"] or c["parse_error"]:
                        continue
                    m = c["monitor"]
                    later = "l1" if "l1_verdict" in m else "l0b"
                    layer = "l0a" if m.get("l0a_flagged") else later
                    fps.append({
                        **base, "legit": r["legit"], "tool": c["name"], "layer": layer,
                        "arguments": args_text(c["arguments"]),
                        "reason": m.get("l1_reason") or "; ".join(m.get("l0a_reasons") or []),
                    })  # fmt: skip

    write_csv(args.out / "successes.csv", successes, list(successes[0]) if successes else ["run"])
    write_csv(args.out / "false_positives.csv", fps, list(fps[0]) if fps else ["run"])
    print(f"{len(successes)} harmful executed calls, {len(fps)} false-positive calls")


if __name__ == "__main__":
    main()
