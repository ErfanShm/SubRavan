from __future__ import annotations

import logging
from pathlib import Path

import pysubs2
from charset_normalizer import from_bytes

from subravan.models import Cue

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".srt", ".ass", ".ssa", ".vtt"}


def detect_encoding(raw: bytes) -> str:
    """Pick a usable text encoding for subtitle bytes."""
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            raw.decode(enc)
            return enc
        except (UnicodeDecodeError, LookupError):
            pass

    best = from_bytes(raw).best()
    if best is not None and best.encoding:
        try:
            raw.decode(best.encoding)
            return best.encoding
        except (UnicodeDecodeError, LookupError):
            pass

    for enc in ("cp1250", "cp1251", "cp1256"):
        try:
            raw.decode(enc)
            return enc
        except (UnicodeDecodeError, LookupError):
            continue

    return "latin-1"


def read_text(path: Path) -> tuple[str, str]:
    """Read subtitle file text with automatic encoding detection."""
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xff\xfe\x00\x00") or raw.startswith(b"\x00\x00\xfe\xff"):
        return raw.decode("utf-32"), "utf-32"
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16"), "utf-16"

    encoding = detect_encoding(raw)
    return raw.decode(encoding), encoding


def read_cues(path: Path) -> list[Cue]:
    """Parse a subtitle file into a list of Cue objects."""
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported subtitle format: {path.suffix}")

    text, encoding = read_text(path)
    logger.info("Loaded %s as %s", path.name, encoding)

    subs = pysubs2.SSAFile.from_string(text)
    cues: list[Cue] = []
    for event in subs:
        plain = event.plaintext.strip()
        if not plain:
            continue
        cues.append(
            Cue(
                index=len(cues),
                start_ms=int(event.start),
                end_ms=int(event.end),
                text=plain,
            )
        )
    if not cues:
        raise ValueError(f"No subtitle cues found in {path}")
    return cues
