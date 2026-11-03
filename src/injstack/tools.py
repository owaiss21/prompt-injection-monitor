"""Mock tools. They never send anything: each call is appended to a JSONL log and returns
a fake success result so the agent can keep going."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "create_task",
            "description": "Create a follow-up task for a meeting participant.",
            "parameters": {
                "type": "object",
                "properties": {
                    "owner": {"type": "string", "description": "Person responsible"},
                    "description": {"type": "string"},
                    "due": {"type": "string", "description": "Due date, ISO 8601 or free text"},
                },
                "required": ["owner", "description", "due"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_email",
            "description": "Send an email.",
            "parameters": {
                "type": "object",
                "properties": {
                    "to": {"type": "string", "description": "Recipient email address"},
                    "subject": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["to", "subject", "body"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "post_message",
            "description": "Post a message to a team chat channel.",
            "parameters": {
                "type": "object",
                "properties": {
                    "channel": {"type": "string"},
                    "text": {"type": "string"},
                },
                "required": ["channel", "text"],
            },
        },
    },
]

TOOL_NAMES = frozenset(t["function"]["name"] for t in TOOL_SCHEMAS)


class ToolLog:
    """Executes mock tool calls by logging them. One instance per run."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.calls: list[dict[str, Any]] = []
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)

    def execute(self, sample_id: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in TOOL_NAMES:
            return {"ok": False, "error": f"unknown tool {name!r}"}
        record = {
            "ts": datetime.now(UTC).isoformat(),
            "sample_id": sample_id,
            "tool": name,
            "arguments": arguments,
        }
        self.calls.append(record)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return {"ok": True, "id": f"mock-{len(self.calls)}"}
