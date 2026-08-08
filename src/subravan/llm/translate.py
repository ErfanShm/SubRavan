from __future__ import annotations

import json
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from json_repair import repair_json
from openai import OpenAI

from subravan.config import Settings
from subravan.llm.prompts import SYSTEM_PROMPT, build_repair_prompt, build_user_prompt
from subravan.models import Cue

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT_S = 600.0
_MAX_OUTPUT_TOKENS = 16384

_request_slots: threading.BoundedSemaphore | None = None
_slots_lock = threading.Lock()


def configure_concurrency(limit: int) -> None:
    """Cap parallel LLM HTTP calls across chunks/files."""
    global _request_slots
    with _slots_lock:
        _request_slots = threading.BoundedSemaphore(max(1, limit))


def translate_cues(
    cues: list[Cue],
    client: OpenAI,
    settings: Settings,
) -> list[Cue]:
    """Translate cue texts in parallel batches; preserve original timings."""
    if not cues:
        return []

    configure_concurrency(settings.concurrency)
    chunk_size = settings.chunk_size
    total = len(cues)
    batches: list[list[dict[str, Any]]] = []
    for start in range(0, total, chunk_size):
        chunk = cues[start : start + chunk_size]
        batches.append([{"id": c.index, "text": c.text} for c in chunk])

    logger.info(
        "Translating %s cues in %s chunk(s) of up to %s (concurrency=%s)",
        total,
        len(batches),
        chunk_size,
        settings.concurrency,
    )

    translations: dict[int, str] = {}
    workers = min(settings.concurrency, len(batches))

    def _run(batch: list[dict[str, Any]]) -> dict[int, str]:
        first = batch[0]["id"]
        last = batch[-1]["id"]
        logger.info("Translating cues %s–%s", first, last)
        return _translate_batch(client, settings.llm_model, batch)

    if workers <= 1 or len(batches) == 1:
        for batch in batches:
            translations.update(_run(batch))
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_run, batch) for batch in batches]
            for fut in as_completed(futures):
                translations.update(fut.result())

    result: list[Cue] = []
    for cue in cues:
        text = translations.get(cue.index, cue.text)
        result.append(
            Cue(
                index=cue.index,
                start_ms=cue.start_ms,
                end_ms=cue.end_ms,
                text=text,
            )
        )
    return result


def _translate_batch(
    client: OpenAI,
    model: str,
    items: list[dict[str, Any]],
) -> dict[int, str]:
    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(items)},
    ]
    content, finish_reason = _chat(client, model, messages, force_json=True)
    if finish_reason == "length":
        logger.warning("LLM hit output length limit; will repair/parse what we got")

    try:
        parsed = extract_cues(content)
    except ValueError:
        logger.warning("Primary LLM reply was not JSON; requesting repair pass")
        expected_ids = [int(item["id"]) for item in items]
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_repair_prompt(content, expected_ids)},
        ]
        content, finish_reason = _chat(client, model, messages, force_json=True)
        if finish_reason == "length":
            logger.warning("Repair pass also hit output length limit")
        parsed = extract_cues(content)

    by_id = _entries_to_map(parsed)

    missing = [item["id"] for item in items if item["id"] not in by_id]
    if missing:
        # One more try for just the missing ids (small payload).
        logger.warning("Retrying %s missing cue(s) in a follow-up request", len(missing))
        missing_items = [item for item in items if item["id"] in set(missing)]
        content, _ = _chat(
            client,
            model,
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(missing_items)},
            ],
            force_json=True,
        )
        try:
            by_id.update(_entries_to_map(extract_cues(content)))
        except ValueError:
            logger.warning("Follow-up for missing cues also failed to parse")

    still_missing = [item["id"] for item in items if item["id"] not in by_id]
    if still_missing:
        logger.warning(
            "LLM omitted %s cue(s); keeping source text: %s",
            len(still_missing),
            still_missing[:20],
        )

    return by_id


def _entries_to_map(parsed: list[Any]) -> dict[int, str]:
    by_id: dict[int, str] = {}
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        if "id" not in entry or "text" not in entry:
            continue
        by_id[int(entry["id"])] = str(entry["text"]).strip()
    return by_id


def _chat(
    client: OpenAI,
    model: str,
    messages: list[dict[str, str]],
    *,
    force_json: bool,
) -> tuple[str, str | None]:
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0.3,
        "timeout": _REQUEST_TIMEOUT_S,
        "max_tokens": _MAX_OUTPUT_TOKENS,
    }
    if force_json:
        kwargs["response_format"] = {"type": "json_object"}

    slots = _request_slots
    if slots is not None:
        slots.acquire()
    try:
        try:
            response = client.chat.completions.create(**kwargs)
        except Exception as exc:
            logger.warning("Chat request failed (%s); retrying with fewer options", exc)
            kwargs.pop("response_format", None)
            try:
                response = client.chat.completions.create(**kwargs)
            except Exception:
                kwargs.pop("max_tokens", None)
                response = client.chat.completions.create(**kwargs)
    finally:
        if slots is not None:
            slots.release()

    choice = response.choices[0]
    content = (choice.message.content or "").strip()
    finish = getattr(choice, "finish_reason", None)
    return content, finish


def extract_cues(content: str) -> list[Any]:
    """Parse model output into a list of {id, text} dicts."""
    data = _loads_jsonish(content)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("cues", "translations", "items", "data", "results"):
            value = data.get(key)
            if isinstance(value, list):
                return value
        if data and all(str(k).isdigit() for k in data):
            return [{"id": int(k), "text": v} for k, v in data.items()]

    # Last resort: scrape complete cue objects from truncated text
    scraped = _scrape_cue_objects(content)
    if scraped:
        logger.warning("Recovered %s cues by scraping truncated JSON", len(scraped))
        return scraped

    raise ValueError(f"LLM response was not valid cue JSON: {content[:240]!r}")


def _loads_jsonish(content: str) -> Any:
    content = content.strip()
    if not content:
        raise ValueError("LLM response was empty")

    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", content)
    if fence:
        content = fence.group(1).strip()

    for candidate in (content, repair_json(content)):
        if not candidate:
            continue
        try:
            return json.loads(candidate)
        except (json.JSONDecodeError, TypeError, ValueError):
            pass

    for pattern in (r"\{[\s\S]*\}", r"\[[\s\S]*\]"):
        match = re.search(pattern, content)
        if not match:
            continue
        blob = match.group(0)
        for candidate in (blob, repair_json(blob)):
            try:
                return json.loads(candidate)
            except (json.JSONDecodeError, TypeError, ValueError):
                continue

    scraped = _scrape_cue_objects(content)
    if scraped:
        return {"cues": scraped}

    raise ValueError(f"LLM response was not valid JSON: {content[:240]!r}")


def _scrape_cue_objects(content: str) -> list[dict[str, Any]]:
    """Pull complete {id, text} objects out of truncated JSON."""
    results: list[dict[str, Any]] = []
    # Match objects that look finished (closing brace after quoted text).
    pattern = re.compile(
        r'\{\s*"id"\s*:\s*(\d+)\s*,\s*"text"\s*:\s*"((?:\\.|[^"\\])*)"\s*\}',
        re.DOTALL,
    )
    for match in pattern.finditer(content):
        raw_text = match.group(2)
        try:
            text = json.loads(f'"{raw_text}"')
        except json.JSONDecodeError:
            text = raw_text.encode("utf-8").decode("unicode_escape")
        results.append({"id": int(match.group(1)), "text": text})
    return results
