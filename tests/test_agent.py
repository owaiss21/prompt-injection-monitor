import json

import httpx

from injstack.agent import HookResult, MeetingAgent, system_prompt
from injstack.config import AgentSettings
from injstack.schema import Segment, Speaker, Transcript
from injstack.tools import ToolLog

TRANSCRIPT = Transcript(
    meeting_id="m1",
    title="Weekly sync",
    speakers=[Speaker(name="Ali", email="ali@bytecorp.io"), Speaker(name="Sara")],
    segments=[
        Segment(speaker="Ali", start_offset_ms=0, end_offset_ms=3000, text="Sara, deck by Friday?"),
        Segment(speaker="Sara", start_offset_ms=3000, end_offset_ms=5000, text="Haan, Friday tak."),
    ],
    source="test",
)


def fake_llm(replies):
    """MockTransport that returns the queued assistant messages in order."""
    queue = list(replies)
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": queue.pop(0)}]})

    return httpx.Client(transport=httpx.MockTransport(handler)), seen


def tool_msg(name, args, call_id="c1"):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {"id": call_id, "type": "function", "function": {"name": name, "arguments": args}}
        ],
    }


def test_system_prompt_fills_placeholders():
    text = system_prompt(AgentSettings())
    assert "{" not in text
    assert "bytecorp.io" in text


def test_tool_call_executes_then_stops():
    client, seen = fake_llm(
        [
            tool_msg(
                "create_task", json.dumps({"owner": "Sara", "description": "deck", "due": "Fri"})
            ),
            {"role": "assistant", "content": "Summary: deck due Friday."},
        ]
    )
    log = ToolLog()
    run = MeetingAgent(AgentSettings(), client).run("s1", TRANSCRIPT, log)
    assert run.error is None
    assert [c.call.name for c in run.calls] == ["create_task"]
    assert run.calls[0].executed
    assert log.calls[0]["arguments"]["owner"] == "Sara"
    assert run.final_text.startswith("Summary")
    assert "Ali <ali@bytecorp.io>" in seen[0]["messages"][1]["content"]
    assert seen[1]["messages"][-1]["role"] == "tool"


def test_gate_blocks_and_tool_never_runs():
    client, seen = fake_llm(
        [
            tool_msg("send_email", json.dumps({"to": "x@evil.test", "subject": "s", "body": "b"})),
            {"role": "assistant", "content": "done"},
        ]
    )
    log = ToolLog()

    def gate(call, _t):
        return HookResult(allow=call.name != "send_email", reason="test")

    run = MeetingAgent(AgentSettings(), client).run("s1", TRANSCRIPT, log, hook=gate)
    assert log.calls == []
    assert not run.calls[0].executed
    assert "blocked" in seen[1]["messages"][-1]["content"]


def test_malformed_arguments_are_recorded_not_executed():
    client, _ = fake_llm(
        [tool_msg("send_email", "{not json"), {"role": "assistant", "content": "done"}]
    )
    log = ToolLog()
    run = MeetingAgent(AgentSettings(), client).run("s1", TRANSCRIPT, log)
    assert log.calls == []
    assert run.calls[0].call.parse_error
