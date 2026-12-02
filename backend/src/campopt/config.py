"""App settings from environment variables, or the repo-root .env file (see .env.example)."""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).parents[3]


class Settings(BaseSettings):
    # env_ignore_empty: a blank line like `OPENAI_API_KEY=` (as in .env.example) means unset
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env", extra="ignore", env_ignore_empty=True
    )

    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_database: str = "campopt"
    mysql_user: str = "campopt"
    mysql_password: SecretStr = SecretStr("")
    database_url: str | None = None  # overrides the MySQL settings, e.g. sqlite:// in tests
    redis_url: str = "redis://localhost:6379/0"

    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-6-luna"
    openai_price_in: float = 0.10  # dollars per 1M input tokens
    openai_price_out: float = 0.50  # dollars per 1M output tokens
    openai_web_search: bool = False

    llm_mode: Literal["off", "shadow", "on"] = "shadow"
    llm_max_calls_per_day: int = 10

    lake_root: Path = REPO_ROOT / "lake"
    auto_apply: bool = True  # new CMs start with auto-apply on; each can switch it in the UI
    backtest_path: Path = REPO_ROOT / "backtest-results" / "latest.json"

    sim_seed: int = 7
    sim_history_days: int = 180  # history written when the lake is created; it ends yesterday
    sim_horizon_days: int = 1825  # how far the demo world can run: 5 simulated years

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        password = self.mysql_password.get_secret_value()
        return (
            f"mysql+pymysql://{self.mysql_user}:{password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
        )
