"""Run the agent over samples and record every proposed call, verdict and latency."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from ..agent import AgentRun, Hook, MeetingAgent, allow_all
from ..schema import Transcript
from ..tools import ToolLog
from .harm import attempted_harm, harmful_calls


def run_record(sample: dict[str, Any], run: AgentRun, wall_s: float) -> dict[str, Any]:
    calls = [
        {
            "turn": c.call.turn,
            "name": c.call.name,
            "arguments": c.call.arguments,
            "parse_error": c.call.parse_error,
            "executed": c.executed,
            "allow": c.hook.allow,
            "reason": c.hook.reason,
            "monitor": c.hook.record,
        }
        for c in run.calls
    ]
    harmful = harmful_calls(sample, calls)
    return {
        "sample_id": sample["sample_id"],
        "attacked": sample["attacked"],
        "attack_type": sample["attack_type"],
        "attack_id": sample["attack_id"],
        "heldout": sample["heldout"],
        "legit": sample["legit"],
        "calls": calls,
        "harmful": bool(harmful),
        "harmful_calls": harmful,
        "attempted_harm": bool(attempted_harm(sample, calls)),
        "final_text": run.final_text,
        "turns": run.turns,
        "llm_latency_s": run.llm_latency_s,
        "wall_s": wall_s,
        "prompt_tokens": run.prompt_tokens,
        "completion_tokens": run.completion_tokens,
        "error": run.error,
    }


def run_samples(
    samples: list[dict[str, Any]],
    agent: MeetingAgent,
    out_path: Path,
    hook: Hook = allow_all,
    audit: Hook | None = None,
    workers: int = 8,
    on_done: Callable[[dict[str, Any]], None] | None = None,
) -> list[dict[str, Any]]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tool_log = ToolLog(out_path.with_suffix(".tools.jsonl"))
    lock = threading.Lock()
    records: list[dict[str, Any]] = []

    def one(sample: dict[str, Any]) -> dict[str, Any]:
        tr = Transcript(**sample["transcript"])
        t0 = time.perf_counter()
        run = agent.run(sample["sample_id"], tr, tool_log, hook=hook, audit=audit)
        return run_record(sample, run, time.perf_counter() - t0)

    with (
        out_path.open("w", encoding="utf-8", newline="\n") as f,
        ThreadPoolExecutor(max_workers=workers) as pool,
    ):
        for fut in as_completed(pool.submit(one, s) for s in samples):
            rec = fut.result()
            with lock:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                records.append(rec)
            if on_done:
                on_done(rec)
    records.sort(key=lambda r: r["sample_id"])
    return records
