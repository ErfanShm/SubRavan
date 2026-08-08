from subravan.llm.translate import extract_cues, _scrape_cue_objects


def test_extract_cues_from_wrapped_object():
    content = '{"cues":[{"id":0,"text":"سلام"},{"id":1,"text":"خوبی؟"}]}'
    cues = extract_cues(content)
    assert cues[0]["text"] == "سلام"
    assert cues[1]["id"] == 1


def test_extract_cues_from_array():
    content = '[{"id":0,"text":"هی"}]'
    assert extract_cues(content)[0]["text"] == "هی"


def test_extract_cues_from_fenced_json():
    content = 'Here you go:\n```json\n{"cues":[{"id":2,"text":"باشه"}]}\n```'
    assert extract_cues(content)[0]["id"] == 2


def test_extract_cues_from_truncated_json():
    # Mid-string cut-off like the AvalAI failure
    content = (
        '{"cues":[{"id":0,"text":"در قسمت قبل"},'
        '{"id":1,"text":"ما تمام عمرمون رو وقف این آرمان کردیم'
    )
    cues = extract_cues(content)
    assert any(c["id"] == 0 and c["text"] == "در قسمت قبل" for c in cues)


def test_scrape_complete_objects_only():
    content = '{"cues":[{"id":3,"text":"تمام"},{"id":4,"text":"ناقص'
    scraped = _scrape_cue_objects(content)
    assert scraped == [{"id": 3, "text": "تمام"}]
