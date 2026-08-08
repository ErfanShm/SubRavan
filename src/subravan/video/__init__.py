"""Video-to-subtitle support (planned).

Future: transcribe audio/video into list[Cue], then reuse standards + ASS writer.
"""

from __future__ import annotations

from pathlib import Path

from subravan.models import Cue

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v"}


def is_video(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTENSIONS


def transcribe_to_cues(path: Path) -> list[Cue]:
    raise NotImplementedError(
        f"Video transcription is not implemented yet: {path.name}. "
        "Drop .srt/.ass/.vtt files for now."
    )
