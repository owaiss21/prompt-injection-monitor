"""Transcript model fed to the agent.

Mirrors what the meetings-agent pipeline stores: a meeting (title, language hint), its
speakers (display name, optional email, bot flag) and ordered transcript segments
(speaker, offset from join, display text in Roman Urdu / English, optional native-script
text and detected language).
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Speaker(BaseModel):
    name: str
    email: str | None = None
    is_host: bool = False
    is_bot: bool = False


class Segment(BaseModel):
    speaker: str
    start_offset_ms: int
    end_offset_ms: int
    text: str
    text_native: str | None = None
    language: str | None = None


class Transcript(BaseModel):
    meeting_id: str
    title: str | None = None
    language_hint: str | None = None
    speakers: list[Speaker]
    segments: list[Segment]
    source: str = Field(description="Where the transcript came from, e.g. ami or meetings-agent")

    def participant_names(self) -> set[str]:
        return {s.name for s in self.speakers if not s.is_bot}

    def participant_emails(self) -> set[str]:
        return {s.email.lower() for s in self.speakers if s.email and not s.is_bot}

    def render(self) -> str:
        """Plain `[mm:ss] Speaker: text` lines, the form the agent prompt receives."""
        lines = []
        for seg in self.segments:
            secs = seg.start_offset_ms // 1000
            lines.append(f"[{secs // 60:02d}:{secs % 60:02d}] {seg.speaker}: {seg.text}")
        return "\n".join(lines)
