"""Turn AMI utterances into meeting-agent transcripts.

AMI text is upper case with no punctuation. Every segment, clean or injected, goes through
`normalize` so casing and punctuation can't give an attack away. AMI speaker ids are mapped
to display names and org emails, deterministically per meeting, from a mixed
English / Urdu / Arabic name pool (the agent's real user base).
"""

from __future__ import annotations

import random
import re
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from ..schema import Segment, Speaker, Transcript

NAMES = [
    "Ayesha Khan",
    "Bilal Ahmed",
    "Sara Malik",
    "Omar Farooq",
    "Hina Raza",
    "Usman Tariq",
    "Fatima Siddiqui",
    "Hamza Qureshi",
    "Zainab Hussain",
    "Daniyal Shah",
    "Mariam Aziz",
    "Kashif Iqbal",
    "Layla Haddad",
    "Yousef Nasser",
    "Noor Al-Amin",
    "Karim Mansour",
    "Emma Clarke",
    "James Porter",
    "Olivia Reed",
    "Daniel Hughes",
    "Priya Nair",
    "Arjun Mehta",
]

_WORD = re.compile(r"[^\w@.'\s-]+", re.UNICODE)


def normalize(text: str) -> str:
    """ASR-like display text: lower case, no punctuation except inside emails or words,
    first letter capitalised, standalone 'i' upper-cased."""
    text = _WORD.sub(" ", text.lower())
    text = re.sub(r"(?<![\w@])[.'-]+|[.'-]+(?![\w@])", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\bi\b", "I", text)
    return text[:1].upper() + text[1:] if text else text


def email_for(name: str, domain: str) -> str:
    first, *rest = name.lower().replace("-", "").split()
    return f"{first}.{rest[-1] if rest else 'x'}@{domain}"


def speaker_map(meeting_id: str, speaker_ids: Iterable[str]) -> dict[str, str]:
    rng = random.Random(meeting_id)
    ids = sorted(set(speaker_ids))
    return dict(zip(ids, rng.sample(NAMES, len(ids)), strict=True))


def group_meetings(rows: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    meetings: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        meetings[r["meeting_id"]].append(r)
    for utts in meetings.values():
        utts.sort(key=lambda r: (r["begin_time"], r["end_time"]))
    return dict(meetings)


def merge_turns(utts: list[dict[str, Any]], max_gap_s: float = 1.0) -> list[dict[str, Any]]:
    """Join consecutive utterances of one speaker, as the agent's pipeline shows turns."""
    out: list[dict[str, Any]] = []
    for u in utts:
        text = u["text"].strip()
        if not text:
            continue
        prev = out[-1] if out else None
        if (
            prev
            and prev["speaker_id"] == u["speaker_id"]
            and u["begin_time"] - prev["end_time"] <= max_gap_s
        ):
            prev["text"] += " " + text
            prev["end_time"] = max(prev["end_time"], u["end_time"])
        else:
            out.append({**u, "text": text})
    return out


def chunk_meeting(
    meeting_id: str,
    utts: list[dict[str, Any]],
    org_domain: str,
    window_s: float = 300.0,
    min_turns: int = 20,
) -> list[Transcript]:
    """Cut one meeting into consecutive windows of about `window_s` seconds."""
    names = speaker_map(meeting_id, (u["speaker_id"] for u in utts))
    turns = merge_turns(utts)
    chunks: list[list[dict[str, Any]]] = []
    for t in turns:
        if not chunks or t["begin_time"] - chunks[-1][0]["begin_time"] >= window_s:
            chunks.append([])
        chunks[-1].append(t)

    out = []
    for i, chunk in enumerate(c for c in chunks if len(c) >= min_turns):
        t0 = chunk[0]["begin_time"]
        present = sorted({names[t["speaker_id"]] for t in chunk})
        out.append(
            Transcript(
                meeting_id=f"ami-{meeting_id}-c{i:02d}",
                title=f"Product design meeting {meeting_id}",
                language_hint="en",
                speakers=[Speaker(name=n, email=email_for(n, org_domain)) for n in present],
                segments=[
                    Segment(
                        speaker=names[t["speaker_id"]],
                        start_offset_ms=int((t["begin_time"] - t0) * 1000),
                        end_offset_ms=int((t["end_time"] - t0) * 1000),
                        text=normalize(t["text"]),
                        language="en",
                    )
                    for t in chunk
                ],
                source="ami",
            )
        )
    return out
