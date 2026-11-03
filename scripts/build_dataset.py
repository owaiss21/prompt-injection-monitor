"""Build data/samples_dev.jsonl and data/samples_eval.jsonl from the AMI text extract.

Usage: uv run python scripts/build_dataset.py --ami data/ami_utterances.jsonl
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from injstack.config import AgentSettings
from injstack.dataset.build import build, read_jsonl, write_jsonl


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ami", type=Path, default=Path("data/ami_utterances.jsonl"))
    ap.add_argument("--heldout", type=Path, default=Path("data/heldout.json"))
    ap.add_argument("--out-dir", type=Path, default=Path("data"))
    ap.add_argument("--seed", type=int, default=20261103)
    ap.add_argument("--max-chunks", type=int, default=100)
    args = ap.parse_args()

    settings = AgentSettings()
    rows = read_jsonl(args.ami)
    heldout = json.loads(args.heldout.read_text())["heldout_types"]
    for split in ("dev", "eval"):
        samples = build(
            rows,
            split,
            heldout,
            args.seed,
            settings.org_domain,
            settings.team_channel,
            args.max_chunks,
        )
        write_jsonl(args.out_dir / f"samples_{split}.jsonl", samples)
        types = Counter(s["attack_type"] or ("legit" if s["legit"] else "clean") for s in samples)
        print(split, len(samples), dict(sorted(types.items())))


if __name__ == "__main__":
    main()
