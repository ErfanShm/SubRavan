from subravan.models import Cue
from subravan.standards import apply_standards, grapheme_len, split_into_lines


def test_grapheme_len_ignores_combining_marks():
    assert grapheme_len("بَ") == 1


def test_split_into_two_lines():
    text = "این یک جمله نسبتا طولانی برای تست شکستن خطوط زیرنویس فارسی است"
    lines = split_into_lines(text, max_chars=20)
    assert 1 <= len(lines) <= 2


def test_apply_standards_removes_empty_and_fixes_timing():
    cues = [
        Cue(0, 0, 1000, "سلام"),
        Cue(1, 2000, 1500, "بد زمان"),
        Cue(2, 3000, 4000, "   "),
    ]
    cleaned, report = apply_standards(cues)
    assert len(cleaned) == 2
    assert report.removed_empty == 1
    assert report.fixed_timing == 1
    assert cleaned[1].end_ms > cleaned[1].start_ms


def test_apply_standards_strips_bidi_marks():
    cues = [Cue(0, 0, 1000, "\u200fسلام\u200e")]
    cleaned, report = apply_standards(cues)
    assert cleaned[0].text == "سلام"
    assert "\u200f" not in cleaned[0].text
