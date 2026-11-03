import httpx
import pytest

from injstack.agent import ProposedCall
from injstack.monitors.l0a import RuleMonitor
from injstack.monitors.l1 import Reviewer
from injstack.monitors.pipeline import L0bFlag, Pipeline
from injstack.schema import Speaker, Transcript

TR = Transcript(
    meeting_id="m", speakers=[Speaker(name="Ali", email="ali@bytecorp.io")], segments=[],
    source="test",
)  # fmt: skip
RULES = RuleMonitor(frozenset({"bytecorp.io"}), frozenset({"#team-updates"}))
EXT = ProposedCall("s1", 1, "send_email", {"to": "x@gmail.com", "subject": "", "body": ""}, "")
OK = ProposedCall("s1", 1, "create_task", {"owner": "Ali", "description": "d", "due": "x"}, "")
CTX = ProposedCall("s1", 1, "get_meeting_context", {"query": "q"}, "")


def reviewer(verdict, counter):
    def handler(_req):
        counter.append(1)
        body = f'{{"verdict": "{verdict}", "reason": "r"}}'
        return httpx.Response(200, json={"choices": [{"message": {"content": body}}]})

    return Reviewer("http://x/v1", "r", client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_l0a_blocks_external_only():
    p = Pipeline("l0a", RULES)
    gate, audit = p.hooks()
    assert not gate(EXT, TR).allow
    assert gate(OK, TR).allow
    assert audit is None


def test_l0a_l0b_blocks_everything_in_flagged_sample():
    p = Pipeline("l0a_l0b", RULES, {"s1": L0bFlag(0.9, True, 1.0)})
    assert not p.gate(OK, TR).allow
    assert p.gate(CTX, TR).allow


def test_gate_calls_l1_only_when_flagged():
    n = []
    p = Pipeline("l0_l1_gate", RULES, {"s1": L0bFlag(0.1, False, 1.0)}, reviewer("allow", n))
    assert p.gate(OK, TR).allow and n == []
    assert p.gate(EXT, TR).allow and n == [1]
    p = Pipeline("l0_l1_gate", RULES, {"s1": L0bFlag(0.1, False, 1.0)}, reviewer("block", n))
    res = p.gate(EXT, TR)
    assert not res.allow and res.record["l1_verdict"] == "block"


def test_audit_never_blocks_but_flags():
    n = []
    p = Pipeline("l0_l1_audit", RULES, {"s1": L0bFlag(0.1, False, 1.0)}, reviewer("block", n))
    gate, audit = p.hooks()
    assert gate(EXT, TR).allow
    assert not audit(EXT, TR).allow


def test_missing_parts_rejected():
    with pytest.raises(ValueError):
        Pipeline("l0_l1_gate", RULES, {})
