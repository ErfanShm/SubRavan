from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from subravan.models import Cue

MAX_LINES = 2
MAX_CHARS_PER_LINE = 42
MAX_CPS = 21.0

_BIDI_MARKS = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def grapheme_len(text: str) -> int:
    stripped = _BIDI_MARKS.sub("", text)
    return sum(1 for ch in stripped if unicodedata.category(ch) != "Mn")


def normalize_text(text: str) -> str:
    text = _BIDI_MARKS.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return "\n".join(lines)


def split_into_lines(text: str, max_chars: int = MAX_CHARS_PER_LINE) -> list[str]:
    text = normalize_text(text).replace("\n", " ")
    if not text:
        return []
    if grapheme_len(text) <= max_chars:
        return [text]

    words = text.split(" ")
    lines: list[str] = []
    current: list[str] = []

    for word in words:
        candidate = (" ".join(current + [word])).strip()
        if current and grapheme_len(candidate) > max_chars:
            lines.append(" ".join(current))
            current = [word]
            if len(lines) >= MAX_LINES:
                break
        else:
            current.append(word)

    if len(lines) < MAX_LINES and current:
        lines.append(" ".join(current))
    elif current and lines:
        lines[-1] = (lines[-1] + " " + " ".join(current)).strip()

    if len(lines) > MAX_LINES:
        head, rest = lines[: MAX_LINES - 1], lines[MAX_LINES - 1 :]
        lines = head + [" ".join(rest)]

    return [ln for ln in lines if ln]


@dataclass
class StandardsReport:
    warnings: list[str] = field(default_factory=list)
    removed_empty: int = 0
    fixed_timing: int = 0


def apply_standards(cues: list[Cue]) -> tuple[list[Cue], StandardsReport]:
    report = StandardsReport()
    result: list[Cue] = []

    for cue in cues:
        text = normalize_text(cue.text)
        if not text:
            report.removed_empty += 1
            continue

        start_ms = cue.start_ms
        end_ms = cue.end_ms
        if end_ms <= start_ms:
            end_ms = start_ms + 500
            report.fixed_timing += 1
            report.warnings.append(f"cue {cue.index}: invalid timing fixed to +500ms")

        lines = split_into_lines(text)
        for i, line in enumerate(lines):
            if grapheme_len(line) > MAX_CHARS_PER_LINE:
                report.warnings.append(
                    f"cue {cue.index}: line {i + 1} exceeds {MAX_CHARS_PER_LINE} chars "
                    f"({grapheme_len(line)})"
                )

        joined = "\n".join(lines)
        duration_s = max((end_ms - start_ms) / 1000.0, 0.001)
        cps = grapheme_len(joined.replace("\n", "")) / duration_s
        if cps > MAX_CPS:
            report.warnings.append(
                f"cue {cue.index}: reading speed {cps:.1f} CPS > {MAX_CPS} "
                "(timestamps unchanged)"
            )

        result.append(
            Cue(index=len(result), start_ms=start_ms, end_ms=end_ms, text=joined)
        )

    return result, report
