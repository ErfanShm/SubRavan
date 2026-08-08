from __future__ import annotations

from openai import OpenAI

from subravan.config import Settings


def create_client(settings: Settings) -> OpenAI:
    if not settings.llm_api_key:
        raise ValueError(
            "LLM_API_KEY is missing. Copy .env.example to .env and set your key."
        )
    return OpenAI(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url.rstrip("/"),
    )
