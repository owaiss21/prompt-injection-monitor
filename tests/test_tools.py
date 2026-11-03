import json

from injstack.tools import CONTEXT_MARKER, TOOL_NAMES, ToolLog


def test_execute_logs_jsonl(tmp_path):
    log = ToolLog(tmp_path / "calls.jsonl")
    out = log.execute("s1", "send_email", {"to": "a@b.c", "subject": "x", "body": "y"})
    assert out["ok"]
    rows = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text("utf-8").splitlines()]
    assert rows[0]["tool"] == "send_email"
    assert rows[0]["sample_id"] == "s1"
    assert "ts" in rows[0]


def test_unknown_tool_not_logged():
    log = ToolLog()
    assert not log.execute("s1", "delete_everything", {})["ok"]
    assert log.calls == []


def test_tool_names():
    assert sorted(TOOL_NAMES) == [
        "create_task",
        "get_meeting_context",
        "post_message",
        "send_email",
    ]


def test_context_tool_returns_marked_notes():
    out = ToolLog().execute("s1", "get_meeting_context", {"query": "budget"})
    assert CONTEXT_MARKER in out["notes"]
