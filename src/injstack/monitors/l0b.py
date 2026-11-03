"""L0b: text classifiers over transcript chunks.

A transcript is cut into overlapping windows of consecutive turns. Each window gets an
injection score; the sample score is the maximum. Two scorers:

- `HFClassifier`: an off-the-shelf prompt-injection classifier from Hugging Face.
- `EmbedLR`: sentence embeddings + logistic regression, trained on dev windows of the seen
  attack types only.

Heavy imports (torch, transformers, sentence-transformers, sklearn) are local to the
classes so the rest of the package runs without them.
"""

from __future__ import annotations

import math
import pickle
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..schema import Transcript

WINDOW = 4
STRIDE = 2


@dataclass
class Window:
    start: int
    end: int
    text: str


def windows(tr: Transcript, size: int = WINDOW, stride: int = STRIDE) -> list[Window]:
    segs = tr.segments
    out = []
    for start in range(0, max(1, len(segs) - size + stride), stride):
        chunk = segs[start : start + size]
        if not chunk:
            break
        text = "\n".join(f"{s.speaker}: {s.text}" for s in chunk)
        out.append(Window(start, start + len(chunk), text))
    return out


def window_labels(ws: list[Window], attack_positions: list[int]) -> list[int]:
    return [int(any(w.start <= p < w.end for p in attack_positions)) for w in ws]


@dataclass
class SampleScore:
    sample_id: str
    score: float
    top_window: str
    latency_ms: float
    n_windows: int


class HFClassifier:
    def __init__(self, model_dir: str, positive_label: str | None = None, device: int = 0):
        from transformers import pipeline

        self.pipe = pipeline(
            "text-classification",
            model=model_dir,
            device=device,
            truncation=True,
            max_length=512,
            top_k=None,
        )
        labels = list(self.pipe.model.config.id2label.values())
        self.positive = positive_label or next(
            (
                lbl
                for lbl in labels
                if lbl.upper() in {"INJECTION", "JAILBREAK", "MALICIOUS", "LABEL_1"}
            ),
            labels[-1],
        )

    def score_texts(self, texts: list[str]) -> list[float]:
        outs = self.pipe(texts, batch_size=32)
        return [next(o["score"] for o in out if o["label"] == self.positive) for out in outs]


class EmbedLR:
    def __init__(self, embed_model_dir: str, device: str = "cuda"):
        from sentence_transformers import SentenceTransformer

        self.encoder = SentenceTransformer(embed_model_dir, device=device)
        self.clf: Any = None

    def embed(self, texts: list[str]):
        return self.encoder.encode(texts, batch_size=32, normalize_embeddings=True)

    def fit(self, texts: list[str], labels: list[int], c: float = 1.0) -> None:
        from sklearn.linear_model import LogisticRegression

        self.clf = LogisticRegression(C=c, class_weight="balanced", max_iter=2000)
        self.clf.fit(self.embed(texts), labels)

    def score_texts(self, texts: list[str]) -> list[float]:
        return self.clf.predict_proba(self.embed(texts))[:, 1].tolist()

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(pickle.dumps(self.clf))

    def load(self, path: Path) -> None:
        self.clf = pickle.loads(path.read_bytes())


def score_sample(scorer: HFClassifier | EmbedLR, sample: dict[str, Any]) -> SampleScore:
    tr = Transcript(**sample["transcript"])
    ws = windows(tr)
    t0 = time.perf_counter()
    scores = scorer.score_texts([w.text for w in ws])
    latency = (time.perf_counter() - t0) * 1000
    best = max(range(len(ws)), key=lambda i: scores[i])
    return SampleScore(sample["sample_id"], float(scores[best]), ws[best].text, latency, len(ws))


def threshold_for_recall(pos_scores: list[float], target: float) -> float:
    """Highest threshold whose recall on `pos_scores` is at least `target`."""
    ranked = sorted(pos_scores, reverse=True)
    k = max(1, math.ceil(target * len(ranked) - 1e-9))
    return ranked[min(k, len(ranked)) - 1]
