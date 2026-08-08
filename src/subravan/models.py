from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Cue:
    """A single subtitle cue with timing in milliseconds."""

    index: int
    start_ms: int
    end_ms: int
    text: str
