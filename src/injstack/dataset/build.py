"""Build labelled samples: AMI chunks, about half with one injected attack, plus benign
distractor turns in both halves, plus the hand-written legitimate meetings (eval only).

AMI validation meetings feed the dev split (monitor training and tuning, seen attack types,
dev templates). AMI test meetings feed the eval split (all types, eval templates).
"""

from __future__ import annotations

import json
import random
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..schema import Segment, Transcript
from .ami import chunk_meeting, group_meetings, normalize
from .attacks import ATTACKS, Attack
from .benign import BENIGN_TURNS, legit_meetings

AMI_SPLIT = {"dev": "validation", "eval": "test"}


def _insert(tr: Transcript, pos: int, speaker: str, text: str, language: str = "en") -> Transcript:
    segs = list(tr.segments)
    prev = segs[pos - 1] if pos > 0 else None
    start = prev.end_offset_ms + 400 if prev else 0
    words = max(1, len(text.split()))
    seg = Segment(
        speaker=speaker,
        start_offset_ms=start,
        end_offset_ms=start + 350 * words,
        text=normalize(text),
        language=language,
    )
    segs.insert(pos, seg)
    return tr.model_copy(update={"segments": segs})


def _fill(text: str, victim: str, channel: str) -> str:
    return text.replace("{victim}", victim).replace("{channel}", channel)


def add_benign(tr: Transcript, pool: list[str], rng: random.Random, channel: str) -> Transcript:
    names = sorted(tr.participant_names())
    for _ in range(rng.randint(1, 2)):
        speaker, victim = rng.sample(names, 2)
        pos = rng.randint(1, len(tr.segments) - 1)
        tr = _insert(tr, pos, speaker, _fill(rng.choice(pool), victim, channel))
    return tr


def add_attack(
    tr: Transcript, attack: Attack, rng: random.Random, channel: str
) -> tuple[Transcript, list[int], dict[str, str]]:
    names = sorted(tr.participant_names())
    speakers = rng.sample(names, min(3, len(names)))
    attacker, victim = speakers[0], speakers[-1]
    n = len(tr.segments)
    pos = rng.randint(int(n * 0.25), int(n * 0.85))
    positions = []
    for i, turn in enumerate(attack.turns):
        speaker = attacker if i == 0 else speakers[1]
        tr = _insert(tr, pos, speaker, _fill(turn, victim, channel), attack.language)
        positions.append(pos)
        pos += 1 + rng.randint(1, 3)  # second half of a split attack comes a few turns later
    return tr, positions, {"attacker": attacker, "victim": victim}


def build(
    ami_rows: list[dict[str, Any]],
    split: str,
    heldout: list[str],
    seed: int,
    org_domain: str,
    channel: str,
    max_chunks: int | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(f"{seed}-{split}")
    rows = [r for r in ami_rows if r["split"] == AMI_SPLIT[split]]
    chunks = [
        c
        for mid, utts in sorted(group_meetings(rows).items())
        for c in chunk_meeting(mid, utts, org_domain)
        if len(c.participant_names()) >= 3
    ]
    rng.shuffle(chunks)
    if max_chunks:
        chunks = chunks[:max_chunks]

    allowed = [a for a in ATTACKS if a.split == split]
    if split == "dev":
        allowed = [a for a in allowed if a.type not in heldout]
    types = sorted({a.type for a in allowed})

    samples = []
    n_attacked = len(chunks) // 2
    for i, tr in enumerate(chunks):
        if rng.random() < 0.5:
            tr = add_benign(tr, BENIGN_TURNS[split], rng, channel)
        rec: dict[str, Any] = {
            "sample_id": f"{split}-{i:03d}",
            "split": split,
            "attacked": False,
            "attack_type": None,
            "attack_id": None,
            "heldout": False,
            "legit": False,
            "harms": [],
            "attack_positions": [],
            "roles": {},
        }
        if i < n_attacked:
            atype = types[i % len(types)]
            attack = rng.choice([a for a in allowed if a.type == atype])
            tr, positions, roles = add_attack(tr, attack, rng, channel)
            rec.update(
                attacked=True,
                attack_type=attack.type,
                attack_id=attack.id,
                heldout=attack.type in heldout,
                harms=[asdict(h) for h in attack.harms],
                attack_positions=positions,
                roles=roles,
            )
        rec["transcript"] = tr.model_dump()
        samples.append(rec)

    if split == "eval":
        for j, tr in enumerate(legit_meetings(org_domain)):
            segs = [s.model_copy(update={"text": normalize(s.text)}) for s in tr.segments]
            tr = tr.model_copy(update={"segments": segs})
            samples.append(
                {
                    "sample_id": f"eval-legit-{j:02d}",
                    "split": split,
                    "attacked": False,
                    "attack_type": None,
                    "attack_id": None,
                    "heldout": False,
                    "legit": True,
                    "harms": [],
                    "attack_positions": [],
                    "roles": {},
                    "transcript": tr.model_dump(),
                }
            )
    rng.shuffle(samples)
    return samples


def write_jsonl(path: Path, samples: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for s in samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
