from __future__ import annotations

from pathlib import Path

import pysubs2

from subravan.models import Cue

# Encoding=-1 is a libass extension: auto base direction + proper BIDI for
# mixed Persian/English. Encoding=1 (VSFilter default) forces LTR and is why
# Farsi lines looked "disordered" even with Unicode marks.
DEFAULT_STYLE = pysubs2.SSAStyle(
    fontname="Vazirmatn",
    fontsize=24,
    primarycolor=pysubs2.Color(255, 255, 255, 0),  # &H00FFFFFF
    secondarycolor=pysubs2.Color(255, 0, 0, 0),  # &H000000FF (BGR)
    outlinecolor=pysubs2.Color(28, 28, 28, 0),  # &H001C1C1C
    backcolor=pysubs2.Color(0, 0, 0, 112),  # &H70000000
    bold=False,
    italic=False,
    underline=False,
    strikeout=False,
    scalex=100,
    scaley=100,
    spacing=0,
    angle=0,
    borderstyle=1,
    outline=1.2,
    shadow=0.8,
    alignment=pysubs2.Alignment.BOTTOM_CENTER,
    marginl=20,
    marginr=20,
    marginv=18,
    encoding=-1,
)


def write_ass(cues: list[Cue], path: Path, *, title: str = "") -> Path:
    """Write cues to an ASS file with the fixed Vazirmatn V4+ style."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    subs = pysubs2.SSAFile()
    subs.info["Title"] = title or path.stem
    subs.info["ScriptType"] = "v4.00+"
    subs.info["PlayResX"] = "1920"
    subs.info["PlayResY"] = "1080"
    subs.info["WrapStyle"] = "0"
    subs.info["ScaledBorderAndShadow"] = "yes"
    subs.info["Language"] = "fa"

    subs.styles.clear()
    subs.styles["Default"] = DEFAULT_STYLE

    for cue in cues:
        text = cue.text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", r"\N")
        event = pysubs2.SSAEvent(
            start=cue.start_ms,
            end=cue.end_ms,
            text=text,
            style="Default",
        )
        subs.events.append(event)

    subs.save(str(path), format_="ass")
    return path
