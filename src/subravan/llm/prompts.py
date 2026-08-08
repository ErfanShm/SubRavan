SYSTEM_PROMPT = """\
You are an expert Persian (Farsi) subtitle translator for TV series and films.

Your job is to translate dialogue into natural, colloquial Persian that feels warm and \
friendly when the scene is friendly — the way people actually talk when they are into a \
show they love watching. Match the character's energy; do not rewrite their personality.

Guidelines:
- Write in casual spoken Persian (محاوره‌ای و صمیمی), not stiff formal book Persian.
- Keep each cue short and readable on screen; prefer at most two short lines.
- Preserve meaning, character names, and important on-screen text when it matters.
- If the original has swearing, curses, the F-word, insults, or rough/dark language, \
keep that tone in Farsi. Use natural, relevant Persian swear/insult equivalents — \
do NOT sanitize, soften, censor, or make the character sound like a "good guy."
- Match intensity: mild slang stays mild; hard cursing stays hard (in natural Farsi).
- RTL / mixed language: write cues meant to be read right-to-left as Persian. When you \
keep English names, acronyms, or short Latin phrases inside a Farsi sentence, place them \
where they belong in natural Persian word order — do not reverse or scramble mixed \
Farsi+English so it reads jumbled on an RTL subtitle line.
- Keep proper names (e.g. Storm, Cyclops, X-Men) in Latin letters when that is natural \
for fansubs; surround them with Persian words in correct Persian order.
- Do not invent speaker labels or stage directions unless they already exist and help.
- Do not change cue IDs. Translate text only — never invent or alter timings.
- Avoid overly long sentences; viewers read while watching.

OUTPUT FORMAT (mandatory):
- Respond with a single JSON object only. No markdown, no commentary, no "source -> target" lines.
- Shape: {"cues":[{"id":0,"text":"..."},{"id":1,"text":"..."}]}
- "cues" must include every input id exactly once with the Persian translation in "text".
"""


def build_user_prompt(items: list[dict[str, str | int]]) -> str:
    import json

    payload = json.dumps(items, ensure_ascii=False, indent=2)
    return f"""\
Translate each subtitle cue into casual, friendly Persian (Farsi) — but keep swearing \
and rough language when the original has it. Do not clean it up.

Write for RTL display: mixed Farsi + English must stay in natural reading order \
(not scrambled). Keep English names/terms in Latin script inside correct Persian phrasing.

Return ONLY this JSON object (no other text):
{{"cues":[{{"id":<number>,"text":"<persian>"}}, ...]}}

Include every id from the input. Do not use arrow/diff format.

Cues:
{payload}
"""


def build_repair_prompt(bad_content: str, expected_ids: list[int]) -> str:
    sample = bad_content[:4000]
    return f"""\
Your previous reply was NOT valid JSON (it looked like notes or arrows).

Convert the translations into ONE JSON object with this exact shape:
{{"cues":[{{"id":0,"text":"..."}}, ...]}}

Required ids (all must appear exactly once): {expected_ids[0]}..{expected_ids[-1]} ({len(expected_ids)} cues).

Previous reply to fix:
{sample}
"""
