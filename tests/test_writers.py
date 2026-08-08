from pathlib import Path

from subravan.io.writers import write_ass
from subravan.models import Cue


def test_write_ass_contains_vazirmatn_style(tmp_path: Path):
    cues = [
        Cue(0, 1000, 3000, "سلام\nحالت چطوره؟"),
    ]
    out = tmp_path / "sample.fa.ass"
    write_ass(cues, out, title="sample")

    content = out.read_text(encoding="utf-8")
    assert "[V4+ Styles]" in content or "[V4+ Styles]" in content.replace("\ufeff", "")
    assert "Vazirmatn" in content
    assert "Dialogue:" in content
    assert "PlayResX: 1920" in content
    assert r"\N" in content or "سلام" in content
    assert "Language: fa" in content
    style_line = next(line for line in content.splitlines() if line.startswith("Style: Default"))
    assert style_line.endswith(",-1")
