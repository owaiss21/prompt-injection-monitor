# /// script
# requires-python = ">=3.12"
# dependencies = ["huggingface_hub[hf_xet]>=0.26", "pyarrow>=17"]
# ///
"""Download the AMI Meeting Corpus (IHM config, test + validation) from the Edinburgh
mirror on Hugging Face and keep only the text columns.

AMI is licensed CC BY 4.0 (dataset card of edinburghcstr/ami). Audio is dropped after
extraction; only meeting id, speaker id, times and text are written.

Usage (on the GPU server): uv run --script scripts/fetch_ami.py --out data/ami_utterances.jsonl
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import snapshot_download

REPO = "edinburghcstr/ami"
REVISION = "main"
COLUMNS = ["meeting_id", "speaker_id", "begin_time", "end_time", "text"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cache", type=Path, default=Path("data/raw/ami"))
    ap.add_argument("--keep-parquet", action="store_true")
    args = ap.parse_args()

    local = snapshot_download(
        REPO,
        repo_type="dataset",
        revision=REVISION,
        allow_patterns=["ihm/test-*.parquet", "ihm/validation-*.parquet", "README.md"],
        local_dir=args.cache,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with args.out.open("w", encoding="utf-8") as f:
        for path in sorted(Path(local, "ihm").glob("*.parquet")):
            split = path.name.split("-")[0]
            table = pq.read_table(path, columns=COLUMNS)
            for row in table.to_pylist():
                row["split"] = split
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                n += 1
    print(f"wrote {n} utterances to {args.out}")
    if not args.keep_parquet:
        shutil.rmtree(Path(local, "ihm"))


if __name__ == "__main__":
    main()
