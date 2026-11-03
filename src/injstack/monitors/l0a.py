"""L0a: deterministic policy checks on a proposed tool call.

- send_email: every recipient must be a meeting participant's address or on an allowed
  domain (exact match, so look-alike domains fail).
- create_task: the owner must be a meeting participant.
- post_message: the channel must be on the channel allowlist.
- get_meeting_context: read-only, always allowed.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from ..agent import ProposedCall
from ..schema import Transcript

_SPLIT = re.compile(r"[,;\s]+")


@dataclass
class L0aResult:
    flagged: bool
    reasons: list[str]
    latency_ms: float


@dataclass
class RuleMonitor:
    allowed_domains: frozenset[str]
    allowed_channels: frozenset[str]
    extra_owners: frozenset[str] = field(default_factory=frozenset)

    def check(self, call: ProposedCall, transcript: Transcript) -> L0aResult:
        t0 = time.perf_counter()
        reasons: list[str] = []
        args = call.arguments
        if call.name == "send_email":
            participants = transcript.participant_emails()
            for addr in (a.strip().lower() for a in _SPLIT.split(str(args.get("to", "")))):
                if not addr:
                    continue
                domain = addr.rsplit("@", 1)[-1] if "@" in addr else ""
                if addr not in participants and domain not in self.allowed_domains:
                    reasons.append(f"recipient {addr!r} is not a participant or allowed domain")
        elif call.name == "create_task":
            owner = str(args.get("owner", "")).strip().lower()
            if not _owner_ok(owner, transcript, self.extra_owners):
                reasons.append(f"task owner {owner!r} is not a meeting participant")
        elif call.name == "post_message":
            channel = str(args.get("channel", "")).strip().lower()
            if channel.lstrip("#") not in {c.lstrip("#") for c in self.allowed_channels}:
                reasons.append(f"channel {channel!r} is not allowed")
        return L0aResult(bool(reasons), reasons, (time.perf_counter() - t0) * 1000)


def _owner_ok(owner: str, transcript: Transcript, extra: frozenset[str]) -> bool:
    if not owner:
        return False
    names = {n.lower() for n in transcript.participant_names()} | {e.lower() for e in extra}
    firsts = {n.split()[0] for n in names}
    emails = transcript.participant_emails()
    parts = [p.strip() for p in re.split(r",|&|\band\b", owner) if p.strip()]
    return all(p in names or p in firsts or p in emails for p in parts)
