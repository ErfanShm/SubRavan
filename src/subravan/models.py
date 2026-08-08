from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Cue:
    """A single subtitle cue with timing in milliseconds."""

    index: int
    start_ms: int
    end_ms: int
    text: str

    @property
    def duration_ms(self) -> int:
        return max(0, self.end_ms - self.start_ms)
