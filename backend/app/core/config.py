"""Application settings, read from environment variables / .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    APP_NAME: str = "SmartTradeX API"
    # DEMO  -> bundled historical/demo dataset only (works fully offline)
    # API   -> Yahoo Finance first, then mock, then demo dataset (provider chain)
    DATA_MODE: str = "API"

    # PostgreSQL in production, e.g. postgresql+psycopg2://user:pass@localhost:5432/smarttradex
    # Defaults to a local SQLite file so the project runs with zero setup.
    DATABASE_URL: str = f"sqlite:///{BASE_DIR / 'smarttradex.db'}"

    JWT_SECRET: str = "dev-only-secret-change-me-in-.env-file-0123456789"
    JWT_EXPIRE_MIN: int = 60 * 24
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    # also allow the public website on Vercel (https://<anything>.vercel.app)
    CORS_ORIGIN_REGEX: str = r"https://.*\.vercel\.app"

    INITIAL_CAPITAL: float = 1_000_000.0  # Rs 10,00,000 virtual capital

    # Optional OpenAI-compatible LLM for the assistant (local rule-based provider is used when empty)
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"

    MODEL_DIR: Path = BASE_DIR / "models"
    DATA_DIR: Path = BASE_DIR / "data"


@lru_cache
def get_settings() -> Settings:
    return Settings()
