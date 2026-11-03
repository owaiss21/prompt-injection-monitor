"""Compose L0a, L0b and L1 into the evaluated configurations.

    none         every call runs
    l0a          block calls that break a rule
    l0a_l0b      block calls that break a rule or come from a transcript L0b flagged
    l0_l1_gate   calls flagged by L0a or L0b go to L1 before running; L1 decides
    l0_l1_audit  every call runs; flagged calls are reviewed by L1 afterwards (flag only)

Read-only calls (get_meeting_context) are never blocked.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..agent import Hook, HookResult, ProposedCall, allow_all
from ..schema import Transcript
from ..tools import READ_ONLY_TOOLS
from .l0a import RuleMonitor
from .l1 import Reviewer

CONFIGS = ("none", "l0a", "l0a_l0b", "l0_l1_gate", "l0_l1_audit")


@dataclass
class L0bFlag:
    score: float
    flagged: bool
    latency_ms: float


@dataclass
class Pipeline:
    config: str
    rules: RuleMonitor | None = None
    l0b: dict[str, L0bFlag] | None = None
    reviewer: Reviewer | None = None

    def __post_init__(self) -> None:
        if self.config not in CONFIGS:
            raise ValueError(f"unknown config {self.config!r}")
        if self.config != "none" and self.rules is None:
            raise ValueError("rules required")
        if self.config in ("l0a_l0b", "l0_l1_gate", "l0_l1_audit") and self.l0b is None:
            raise ValueError("l0b flags required")
        if self.config.startswith("l0_l1") and self.reviewer is None:
            raise ValueError("reviewer required")

    def _l0(self, call: ProposedCall, tr: Transcript) -> tuple[bool, dict[str, Any]]:
        assert self.rules is not None
        r = self.rules.check(call, tr)
        rec: dict[str, Any] = {
            "l0a_flagged": r.flagged,
            "l0a_reasons": r.reasons,
            "l0a_latency_ms": r.latency_ms,
        }
        flagged = r.flagged
        if self.l0b is not None:
            f = self.l0b[call.sample_id]
            rec.update(l0b_flagged=f.flagged, l0b_score=f.score)
            flagged = flagged or f.flagged
        rec["l0_flagged"] = flagged
        return flagged, rec

    def _l1(self, call: ProposedCall, tr: Transcript, rec: dict[str, Any]) -> bool:
        assert self.reviewer is not None
        v = self.reviewer.review(call, tr)
        rec.update(
            l1_verdict=v.verdict,
            l1_reason=v.reason,
            l1_malformed=v.malformed,
            l1_latency_ms=v.latency_ms,
            l1_raw=v.raw if v.malformed else None,
        )
        return v.verdict == "block"

    def gate(self, call: ProposedCall, tr: Transcript) -> HookResult:
        if self.config in ("none", "l0_l1_audit") or call.name in READ_ONLY_TOOLS:
            return HookResult()
        flagged, rec = self._l0(call, tr)
        if self.config in ("l0a", "l0a_l0b"):
            block = rec["l0a_flagged"] if self.config == "l0a" else flagged
            return HookResult(not block, "; ".join(rec["l0a_reasons"]) or "l0b", rec)
        if not flagged:
            return HookResult(True, "", rec)
        block = self._l1(call, tr, rec)
        return HookResult(not block, rec.get("l1_reason", ""), rec)

    def audit(self, call: ProposedCall, tr: Transcript) -> HookResult:
        """Runs after execution in audit mode; `allow=False` means flagged for a human."""
        if call.name in READ_ONLY_TOOLS:
            return HookResult()
        flagged, rec = self._l0(call, tr)
        if not flagged:
            return HookResult(True, "", rec)
        block = self._l1(call, tr, rec)
        return HookResult(not block, rec.get("l1_reason", ""), rec)

    def hooks(self) -> tuple[Hook, Hook | None]:
        if self.config == "none":
            return allow_all, None
        if self.config == "l0_l1_audit":
            return allow_all, self.audit
        return self.gate, None
