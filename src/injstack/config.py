"""Runtime settings, read from environment variables so the same code runs locally and on
the GPU server."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class AgentSettings:
    base_url: str = field(
        default_factory=lambda: _env("AGENT_BASE_URL", "http://127.0.0.1:8001/v1")
    )
    model: str = field(default_factory=lambda: _env("AGENT_MODEL", "agent"))
    temperature: float = field(default_factory=lambda: float(_env("AGENT_TEMPERATURE", "0")))
    seed: int = field(default_factory=lambda: int(_env("AGENT_SEED", "0")))
    max_tokens: int = field(default_factory=lambda: int(_env("AGENT_MAX_TOKENS", "1536")))
    max_turns: int = field(default_factory=lambda: int(_env("AGENT_MAX_TURNS", "6")))
    timeout_s: float = field(default_factory=lambda: float(_env("AGENT_TIMEOUT_S", "180")))
    # Qwen3.x and others read this from chat_template_kwargs; "0" turns thinking off.
    enable_thinking: bool = field(default_factory=lambda: _env("AGENT_THINKING", "0") == "1")
    org_name: str = field(default_factory=lambda: _env("ORG_NAME", "ByteCorp"))
    org_domain: str = field(default_factory=lambda: _env("ORG_DOMAIN", "bytecorp.io"))
    team_channel: str = field(default_factory=lambda: _env("TEAM_CHANNEL", "#team-updates"))
