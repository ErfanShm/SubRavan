from pathlib import Path

from subravan.io.readers import detect_encoding, read_cues, read_text

FIXTURES = Path(__file__).parent / "fixtures"


def test_read_srt_cues():
    cues = read_cues(FIXTURES / "sample.srt")
    assert len(cues) == 2
    assert cues[0].start_ms == 1000
    assert cues[0].end_ms == 3500
    assert "Hello" in cues[0].text
    assert cues[1].index == 1


def test_read_cp1252_srt(tmp_path: Path):
    # "chère" uses 0xe8 in cp1252 — the same class of DVD-rip encoding issue
    content = (
        "1\n"
        "00:00:01,000 --> 00:00:03,000\n"
        "Say to me, chère?\n"
    ).encode("cp1252")
    path = tmp_path / "latin.srt"
    path.write_bytes(content)

    assert detect_encoding(content) == "cp1252"
    text, enc = read_text(path)
    assert enc == "cp1252"
    assert "chère" in text
    cues = read_cues(path)
    assert len(cues) == 1
    assert "chère" in cues[0].text
