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
    max_accounts: int  # when all are taken, sign-up is closed
    session_days: int  # how long a sign-in lasts
    sign_in_tries: int  # wrong passwords allowed for one email
    visitor_tries: int  # sign-ins and sign-ups allowed for one internet connection
    sign_in_wait_minutes: int  # the wait after either of them


settings = Settings()
