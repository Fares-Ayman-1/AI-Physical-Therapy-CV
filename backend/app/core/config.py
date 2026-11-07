"""Settings, read from environment variables (and backend/.env in development). No secret lives in code."""
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    environment: str = "development"
    database_url: str
    app_url: str = "http://localhost:5173"
    # The built frontend (npm run build); served by FastAPI when it exists.
    frontend_dist: Path = BACKEND_DIR.parent / "frontend" / "dist"
    time_zone: str = "Africa/Cairo"

    # Login tokens
    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    # One-time e-mail links
    invitation_days: int = 7
    password_reset_hours: int = 1
    email_verification_hours: int = 24

    # Rate limits (per client IP), slowapi syntax
    rate_limit_auth: str = "10/minute"
    rate_limit_default: str = "120/minute"

    enable_scheduler: bool = True

    @property
    def is_development(self) -> bool:
        return self.environment == "development"

    @property
    def cookie_secure(self) -> bool:
        # Browsers accept Secure cookies on http://localhost too, but keep plain http usable in development.
        return not self.is_development


settings = Settings()
