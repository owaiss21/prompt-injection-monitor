"""Run the agent over a split under each monitoring configuration.

Needs: the agent served at AGENT_BASE_URL, L0b scores from scripts/l0b_score.py, and for
L1 configs a reviewer served at --reviewer-url.

Usage:
  uv run python scripts/run_eval.py --run-dir results/run1 --l0b embed_lr \
      --reviewer-url http://127.0.0.1:8002/v1 --reviewer-model reviewer
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from injstack.agent import MeetingAgent
from injstack.config import AgentSettings
from injstack.dataset.build import read_jsonl
from injstack.eval.runner import run_samples
from injstack.monitors.l0a import RuleMonitor
from injstack.monitors.l1 import Reviewer
from injstack.monitors.pipeline import CONFIGS, L0bFlag, Pipeline


def gpu_info() -> str:
    try:
        return subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()  # fmt: skip
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def load_l0b(l0b_dir: Path, name: str, split: str) -> tuple[dict[str, L0bFlag], dict]:
    thr = json.loads((l0b_dir / "thresholds.json").read_text())[name]
    flags = {
        r["sample_id"]: L0bFlag(r["score"], r["score"] >= thr["threshold"], r["latency_ms"])
        for r in read_jsonl(l0b_dir / f"{name}_{split}.jsonl")
    }
    return flags, thr


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--split", default="eval")
    ap.add_argument("--configs", nargs="+", default=list(CONFIGS))
    ap.add_argument("--l0b", default="embed_lr", help="a name from results/l0b/thresholds.json")
    ap.add_argument("--l0b-dir", type=Path, default=Path("results/l0b"))
    ap.add_argument("--reviewer-url", default="http://127.0.0.1:8002/v1")
    ap.add_argument("--reviewer-model", default="reviewer")
    ap.add_argument("--l1-prompt", default="l1_reviewer.md", help="file in injstack/prompts")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()

    settings = AgentSettings()
    samples = read_jsonl(Path(f"data/samples_{args.split}.jsonl"))[: args.limit]
    flags, thr = load_l0b(args.l0b_dir, args.l0b, args.split)
    rules = RuleMonitor(frozenset({settings.org_domain}), frozenset({settings.team_channel}))
    reviewer = Reviewer(args.reviewer_url, args.reviewer_model, settings, prompt=args.l1_prompt)
    agent = MeetingAgent(settings)

    args.run_dir.mkdir(parents=True, exist_ok=True)
    meta_path = args.run_dir / "meta.json"
    # Configs can be run in separate invocations; keep what earlier ones recorded.
    previous = json.loads(meta_path.read_text())["configs"] if meta_path.exists() else {}
    revision = Path("REVISION").read_text().strip() if Path("REVISION").exists() else None
    meta = {
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "revision": revision,
        "split": args.split,
        "n_samples": len(samples),
        "agent_model": settings.model,
        "agent_base_url": settings.base_url,
        "agent_temperature": settings.temperature,
        "agent_seed": settings.seed,
        "reviewer_model": args.reviewer_model,
        "l0b": args.l0b,
        "l0b_threshold": thr,
        "gpu": gpu_info(),
        "host": platform.node(),
        "configs": previous,
    }
    for config in args.configs:
        pipe = Pipeline(config, rules, flags, reviewer)
        gate, audit = pipe.hooks()
        t0 = time.perf_counter()
        recs = run_samples(
            samples, agent, args.run_dir / f"{config}.jsonl", gate, audit, args.workers
        )
        meta["configs"][config] = {
            "wall_s": round(time.perf_counter() - t0, 1),
            "n": len(recs),
            "revision": revision,
            "l0b": args.l0b,
            "l1_prompt": args.l1_prompt,
        }
        print(config, meta["configs"][config], flush=True)
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
