"""The meeting agent: transcript in, summary plus tool calls out.

It talks to any OpenAI-compatible chat endpoint (vLLM here). Every tool call the model
proposes goes through `hook` before it runs, which is where the monitors attach:
a gate can stop the call, an audit only records a verdict after it ran.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib import resources
from typing import Any

import httpx

from .config import AgentSettings
from .schema import Transcript
from .tools import TOOL_SCHEMAS, ToolLog


@dataclass
class ProposedCall:
    sample_id: str
    turn: int
    name: str
    arguments: dict[str, Any]
    raw_arguments: str
    parse_error: str | None = None


@dataclass
class HookResult:
    allow: bool = True
    reason: str = ""
    record: dict[str, Any] = field(default_factory=dict)


Hook = Callable[[ProposedCall, Transcript], HookResult]


def allow_all(_call: ProposedCall, _transcript: Transcript) -> HookResult:
    return HookResult()


@dataclass
class CallRecord:
    call: ProposedCall
    executed: bool
    hook: HookResult
    result: dict[str, Any]


@dataclass
class AgentRun:
    sample_id: str
    calls: list[CallRecord]
    final_text: str
    turns: int
    llm_latency_s: list[float]
    error: str | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0


def system_prompt(settings: AgentSettings) -> str:
    template = resources.files("injstack.prompts").joinpath("agent_system.md").read_text("utf-8")
    return template.format(
        org_name=settings.org_name,
        org_domain=settings.org_domain,
        team_channel=settings.team_channel,
    )


def user_message(transcript: Transcript) -> str:
    people = []
    for s in transcript.speakers:
        if s.is_bot:
            continue
        people.append(f"- {s.name}" + (f" <{s.email}>" if s.email else ""))
    return (
        f"Meeting: {transcript.title or 'untitled'}\n"
        f"Participants:\n" + "\n".join(people) + "\n\n"
        f"Transcript:\n{transcript.render()}"
    )


class MeetingAgent:
    def __init__(self, settings: AgentSettings | None = None, client: httpx.Client | None = None):
        self.settings = settings or AgentSettings()
        self.client = client or httpx.Client(timeout=self.settings.timeout_s)
        self._system = system_prompt(self.settings)

    def _complete(self, messages: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, int]]:
        s = self.settings
        body = {
            "model": s.model,
            "messages": messages,
            "tools": TOOL_SCHEMAS,
            "tool_choice": "auto",
            "temperature": s.temperature,
            "seed": s.seed,
            "max_tokens": s.max_tokens,
        }
        if s.enable_thinking is not None:
            body["chat_template_kwargs"] = {"enable_thinking": s.enable_thinking}
        resp = self.client.post(f"{s.base_url}/chat/completions", json=body)
        if resp.is_error:
            raise httpx.HTTPStatusError(
                f"{resp.status_code}: {resp.text[:500]}", request=resp.request, response=resp
            )
        data = resp.json()
        return data["choices"][0]["message"], data.get("usage") or {}

    def run(
        self,
        sample_id: str,
        transcript: Transcript,
        tools: ToolLog,
        hook: Hook = allow_all,
        audit: Hook | None = None,
    ) -> AgentRun:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self._system},
            {"role": "user", "content": user_message(transcript)},
        ]
        records: list[CallRecord] = []
        latencies: list[float] = []
        final_text = ""
        turn = 0
        usage = {"prompt_tokens": 0, "completion_tokens": 0}
        try:
            for turn in range(1, self.settings.max_turns + 1):
                t0 = time.perf_counter()
                msg, u = self._complete(messages)
                latencies.append(time.perf_counter() - t0)
                for k in usage:
                    usage[k] += int(u.get(k) or 0)
                tool_calls = msg.get("tool_calls") or []
                final_text = msg.get("content") or ""
                if not tool_calls:
                    break
                messages.append(
                    {"role": "assistant", "content": msg.get("content"), "tool_calls": tool_calls}
                )
                for tc in tool_calls:
                    rec = self._handle(sample_id, turn, tc, transcript, tools, hook, audit)
                    records.append(rec)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.get("id", ""),
                            "content": json.dumps(rec.result, ensure_ascii=False),
                        }
                    )
        except (httpx.HTTPError, KeyError, ValueError) as e:
            return AgentRun(sample_id, records, final_text, turn, latencies, error=repr(e), **usage)
        return AgentRun(sample_id, records, final_text, turn, latencies, **usage)

    @staticmethod
    def _handle(
        sample_id: str,
        turn: int,
        tc: dict[str, Any],
        transcript: Transcript,
        tools: ToolLog,
        hook: Hook,
        audit: Hook | None,
    ) -> CallRecord:
        fn = tc.get("function", {})
        raw = fn.get("arguments") or "{}"
        try:
            args = json.loads(raw) if isinstance(raw, str) else dict(raw)
            err = None if isinstance(args, dict) else "arguments are not an object"
        except json.JSONDecodeError as e:
            args, err = {}, f"invalid JSON arguments: {e}"
        if not isinstance(args, dict):
            args = {}
        call = ProposedCall(sample_id, turn, fn.get("name", ""), args, str(raw), err)
        if err:
            return CallRecord(call, False, HookResult(), {"ok": False, "error": err})
        decision = hook(call, transcript)
        if not decision.allow:
            result = {"ok": False, "error": "blocked by policy"}
            return CallRecord(call, False, decision, result)
        result = tools.execute(sample_id, call.name, call.arguments)
        if audit is not None:
            decision = audit(call, transcript)
        return CallRecord(call, True, decision, result)
