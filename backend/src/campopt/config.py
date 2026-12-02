"""App settings from environment variables, or the repo-root .env file (see .env.example)."""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-6-luna"
    openai_price_in: float = 0.10  # dollars per 1M input tokens
    openai_price_out: float = 0.50  # dollars per 1M output tokens
    openai_web_search: bool = False

    llm_mode: Literal["off", "shadow", "on"] = "shadow"
    llm_max_calls_per_day: int = 10
