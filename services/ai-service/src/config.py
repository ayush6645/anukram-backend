from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).parent.parent


class Settings(BaseSettings):
    """Values come from environment variables, or from .env on a laptop. A missing one stops the start."""

    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", hide_input_in_errors=True)

    database_url: SecretStr
    website_url: str  # changes are accepted only from this website
    website_key: SecretStr  # only our website and services know it; anyone else is refused
    identity_url: str  # where identity-service answers
    gemini_api_key: SecretStr
    gemini_model: str
    youtube_api_key: SecretStr
    daily_ai_uses: int  # for each user; a new lesson needs about 4, a quiz or a question 1
    minimum_match: int  # %; a video below it is not good enough, so the next one is checked


settings = Settings()
