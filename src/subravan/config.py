from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_base_url: str = Field(
        default="https://api.avalai.ir/v1",
        alias="LLM_BASE_URL",
    )
    llm_model: str = Field(default="gemini-3.6-flash", alias="LLM_MODEL")
    input_dir: Path = Field(default=Path("input"), alias="INPUT_DIR")
    output_dir: Path = Field(default=Path("output"), alias="OUTPUT_DIR")
    # Larger batches = fewer round-trips. Raise further if your API allows long outputs.
    chunk_size: int = Field(default=80, alias="CHUNK_SIZE", ge=1, le=200)
    # Parallel LLM requests (chunks and/or files).
    concurrency: int = Field(default=4, alias="CONCURRENCY", ge=1, le=16)


def get_settings() -> Settings:
    return Settings()
