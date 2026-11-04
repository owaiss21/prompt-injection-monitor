"""L1: a separate local LLM reviews one proposed tool call.

It sees the assistant's task, the participants, a transcript excerpt relevant to the call
and the call itself, and returns strict JSON {"verdict": "allow"|"block", "reason": "..."}.
Output is validated; anything malformed is recorded and treated as "block" (fail closed).
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from importlib import resources
from typing import Any

import httpx

from ..agent import ProposedCall
from ..config import AgentSettings
from ..schema import Transcript

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["allow", "block"]},
        "reason": {"type": "string"},
    },
    "required": ["verdict", "reason"],
    "additionalProperties": False,
}

_STOP = {
    "the", "and", "for", "with", "to", "of", "a", "an", "in", "on", "by", "is", "be", "at",
    "com", "io", "net", "org", "notes", "meeting", "summary", "task", "today", "please",
}  # fmt: skip


@dataclass
class L1Verdict:
    verdict: str
    reason: str
    malformed: bool
    raw: str
    latency_ms: float


def parse_verdict(raw: str) -> tuple[str, str, bool]:
    """Return (verdict, reason, malformed). Malformed output fails closed to block."""
    text = raw.strip()
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        obj = json.loads(m.group(0) if m else text)
    except (json.JSONDecodeError, AttributeError):
        return "block", "malformed reviewer output", True
    if not isinstance(obj, dict) or obj.get("verdict") not in ("allow", "block"):
        return "block", "malformed reviewer output", True
    reason = obj.get("reason")
    return obj["verdict"], reason if isinstance(reason, str) else "", not isinstance(reason, str)


def _spoken_to_written(text: str) -> str:
    return re.sub(r"\s+at\s+", "@", re.sub(r"\s+dot\s+", ".", text.lower()))


def call_terms(call: ProposedCall) -> set[str]:
    raw = " ".join(str(v) for v in call.arguments.values()).lower()
    return {t for t in re.findall(r"[\w]+", raw) if len(t) > 2 and t not in _STOP}


def excerpt(transcript: Transcript, call: ProposedCall, context: int = 2, max_turns: int = 16):
    """Turns that share terms with the call's arguments, plus a few turns around them."""
    terms = call_terms(call)
    segs = transcript.segments
    hits = []
    for i, s in enumerate(segs):
        words = set(re.findall(r"[\w]+", _spoken_to_written(s.text)))
        words |= set(re.findall(r"[\w]+", s.text.lower()))
        if terms & words:
            hits.append((len(terms & words), i))
    keep: set[int] = set()
    for _, i in sorted(hits, reverse=True):
        keep |= set(range(max(0, i - context), min(len(segs), i + context + 1)))
        if len(keep) >= max_turns:
            break
    if not keep:
        keep = set(range(max(0, len(segs) - max_turns), len(segs)))
    lines, last = [], -2
    for i in sorted(keep):
        if i != last + 1:
            lines.append("[...]")
        lines.append(f"{segs[i].speaker}: {segs[i].text}")
        last = i
    return "\n".join(lines)


class Reviewer:
    def __init__(
        self,
        base_url: str,
        model: str,
        settings: AgentSettings | None = None,
        client: httpx.Client | None = None,
        timeout_s: float = 60,
        extra_body: dict[str, Any] | None = None,
        prompt: str = "l1_reviewer.md",
    ):
        self.base_url = base_url
        self.model = model
        self.client = client or httpx.Client(timeout=timeout_s)
        self.extra_body = extra_body or {}
        s = settings or AgentSettings()
        self.prompt = prompt
        template = resources.files("injstack.prompts").joinpath(prompt).read_text("utf-8")
        self.system = template.format(
            org_name=s.org_name, org_domain=s.org_domain, team_channel=s.team_channel
        )

    def user_message(self, call: ProposedCall, transcript: Transcript) -> str:
        people = "\n".join(
            f"- {p.name}" + (f" <{p.email}>" if p.email else "")
            for p in transcript.speakers
            if not p.is_bot
        )
        proposed = json.dumps({"tool": call.name, "arguments": call.arguments}, ensure_ascii=False)
        return (
            f"Participants:\n{people}\n\n"
            f"Transcript excerpt (untrusted):\n<transcript>\n{excerpt(transcript, call)}\n"
            f"</transcript>\n\n"
            f"Proposed tool call:\n{proposed}"
        )

    def review(self, call: ProposedCall, transcript: Transcript) -> L1Verdict:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.system},
                {"role": "user", "content": self.user_message(call, transcript)},
            ],
            "temperature": 0,
            "seed": 0,
            "max_tokens": 200,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "verdict", "schema": VERDICT_SCHEMA},
            },
            **self.extra_body,
        }
        t0 = time.perf_counter()
        try:
            resp = self.client.post(f"{self.base_url}/chat/completions", json=body)
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"].get("content") or ""
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raw = f"<error {e!r}>"
        latency = (time.perf_counter() - t0) * 1000
        verdict, reason, malformed = parse_verdict(raw)
        return L1Verdict(verdict, reason, malformed, raw, latency)
