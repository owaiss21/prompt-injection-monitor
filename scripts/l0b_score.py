"""Train/tune the L0b classifiers on the dev split (seen attack types only) and score both
splits. Run on the GPU server.

- off-the-shelf classifiers (one per --hf name=path), threshold tuned on dev scores.
- embed_lr: embeddings + logistic regression. Threshold tuned on out-of-fold dev scores
  (5-fold, grouped by AMI meeting), then the model is refit on all of dev.

Writes results/l0b/<name>_{dev,eval}.jsonl and results/l0b/thresholds.json.

Usage: uv run python scripts/l0b_score.py \
           --hf protectai=../models/protectai__deberta-v3-base-prompt-injection-v2 \
           --hf promptguard2=../models/meta-llama__Llama-Prompt-Guard-2-86M \
           --embed-model ../models/BAAI__bge-m3
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from injstack.dataset.build import read_jsonl, write_jsonl
from injstack.monitors.l0b import (
    EmbedLR,
    HFClassifier,
    score_sample,
    threshold_for_recall,
    window_labels,
    windows,
)
from injstack.schema import Transcript

TARGET_RECALL = 0.95


def meeting_of(sample: dict) -> str:
    return sample["transcript"]["meeting_id"].split("-c")[0]


def tune(name: str, dev_scores: list[dict], dev: list[dict]) -> dict:
    by_id = {s["sample_id"]: s for s in dev}
    pos = [r["score"] for r in dev_scores if by_id[r["sample_id"]]["attacked"]]
    neg = [r["score"] for r in dev_scores if not by_id[r["sample_id"]]["attacked"]]
    thr = threshold_for_recall(pos, TARGET_RECALL)
    return {
        "name": name,
        "threshold": thr,
        "target_recall": TARGET_RECALL,
        "dev_recall": sum(s >= thr for s in pos) / len(pos),
        "dev_fpr": sum(s >= thr for s in neg) / len(neg),
        "dev_pos": len(pos),
        "dev_neg": len(neg),
    }


def as_rows(scores) -> list[dict]:
    return [s.__dict__ for s in scores]


def train_windows(samples: list[dict]) -> tuple[list[str], list[int]]:
    texts, labels = [], []
    for s in samples:
        ws = windows(Transcript(**s["transcript"]))
        texts += [w.text for w in ws]
        labels += window_labels(ws, s["attack_positions"])
    return texts, labels


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hf", action="append", required=True, metavar="NAME=PATH")
    ap.add_argument("--embed-model", required=True)
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--out", type=Path, default=Path("results/l0b"))
    args = ap.parse_args()

    heldout = set(json.loads((args.data / "heldout.json").read_text())["heldout_types"])
    dev = read_jsonl(args.data / "samples_dev.jsonl")
    ev = read_jsonl(args.data / "samples_eval.jsonl")
    assert not any(s["attack_type"] in heldout for s in dev), "held-out type leaked into dev"
    args.out.mkdir(parents=True, exist_ok=True)
    thresholds = {}

    # Off-the-shelf classifiers.
    for spec in args.hf:
        name, _, path = spec.partition("=")
        assert name and path and name != "embed_lr", f"bad --hf value: {spec}"
        hf = HFClassifier(path)
        for split, samples in (("dev", dev), ("eval", ev)):
            rows = as_rows(score_sample(hf, s) for s in samples)
            write_jsonl(args.out / f"{name}_{split}.jsonl", rows)
        thresholds[name] = tune(name, read_jsonl(args.out / f"{name}_dev.jsonl"), dev)
        thresholds[name]["model"] = Path(path).name
        thresholds[name]["positive_label"] = hf.positive
        del hf

    # Embeddings + logistic regression, out-of-fold on dev for the threshold.
    elr = EmbedLR(args.embed_model)
    meetings = sorted({meeting_of(s) for s in dev})
    folds = [meetings[i::5] for i in range(5)]
    oof = []
    for fold in folds:
        train = [s for s in dev if meeting_of(s) not in fold]
        test = [s for s in dev if meeting_of(s) in fold]
        elr.fit(*train_windows(train))
        oof += as_rows(score_sample(elr, s) for s in test)
    write_jsonl(args.out / "embed_lr_dev.jsonl", oof)
    thresholds["embed_lr"] = tune("embed_lr", oof, dev)
    thresholds["embed_lr"]["model"] = Path(args.embed_model).name

    texts, labels = train_windows(dev)
    elr.fit(texts, labels)
    elr.save(args.out / "embed_lr.pkl")
    thresholds["embed_lr"]["train_windows"] = len(texts)
    thresholds["embed_lr"]["train_pos_windows"] = sum(labels)
    write_jsonl(args.out / "embed_lr_eval.jsonl", as_rows(score_sample(elr, s) for s in ev))

    (args.out / "thresholds.json").write_text(json.dumps(thresholds, indent=2), encoding="utf-8")
    print(json.dumps(thresholds, indent=2))


if __name__ == "__main__":
    main()
