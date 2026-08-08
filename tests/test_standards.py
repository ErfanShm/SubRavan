from subravan.models import Cue
from subravan.standards import apply_rtl_ordering, apply_standards, grapheme_len, split_into_lines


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


def test_apply_rtl_strips_controls_keeps_logical_order():
    text = "من میرم دنبال Wolverine و Gambit."
    fixed = apply_rtl_ordering(text)
    assert fixed == text
    assert "\u200e" not in fixed
    assert "\u200f" not in fixed
    assert "\u2067" not in fixed


def test_apply_rtl_strips_old_marks():
    text = "\u200f\u200eJean\u200e، داشتم فکر می‌کردم"
    fixed = apply_rtl_ordering(text)
    assert "\u200e" not in fixed
    assert "\u200f" not in fixed
    assert fixed.startswith("Jean") or "Jean" in fixed
    assert "داشتم" in fixed
