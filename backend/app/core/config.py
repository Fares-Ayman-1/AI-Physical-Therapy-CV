"""Settings, read from environment variables (and backend/.env in development). No secret lives in code.
A missing ENVIRONMENT means production: secure cookies, HSTS, no API docs, and a real e-mail provider required."""
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    environment: Literal["development", "test", "staging", "production"] = "production"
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

    # Rate limits (per client IP), slowapi syntax. Behind a proxy, uvicorn must be started with --proxy-headers
    # and --forwarded-allow-ips set to the proxy's address, or every visitor shares the proxy's IP.
    rate_limit_auth: str = "10/minute"
    rate_limit_default: str = "120/minute"
    rate_limit_new_patients: str = "30/hour"  # per physiotherapist
    failed_logins_per_account: int = 10  # wrong passwords for one e-mail within 15 minutes, then 429
    max_body_bytes: int = 1_000_000

    # New passwords are checked against the breached-password list of Have I Been Pwned (k-anonymity: only the
    # first 5 characters of the password's SHA-1 hash leave the server). Off in tests.
    breached_password_check: bool = True

    # E-mail: "console" prints messages to the log (development and tests only); "smtp" sends them.
    email_backend: Literal["console", "smtp"] = "console"
    email_from: str = "AI Physical Therapy <no-reply@localhost>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True

    # Error tracking (Sentry). Empty: off.
    sentry_dsn: str = ""
    release: str = "dev"

    # Content-Security-Policy: extra origins the browser may fetch from (the pose model, until it is served from
    # our own domain). Space-separated.
    csp_connect_extra: str = "https://storage.googleapis.com"

    enable_scheduler: bool = True

    @property
    def is_local(self) -> bool:
        """Development and tests: plain http allowed, API docs on, e-mails printed to the log."""
        return self.environment in ("development", "test")

    @property
    def is_development(self) -> bool:
        return self.environment == "development"

    @property
    def cookie_secure(self) -> bool:
        return not self.is_local

    @model_validator(mode="after")
    def production_needs_real_services(self):
        if not self.is_local:
            if self.email_backend == "console":
                raise ValueError("EMAIL_BACKEND=console only works in development and tests: it writes the "
                                 "e-mail links (one-time login tokens) to the log. Set EMAIL_BACKEND=smtp.")
            if not (self.smtp_host and self.email_from):
                raise ValueError("EMAIL_BACKEND=smtp needs SMTP_HOST and EMAIL_FROM.")
            if not self.app_url.startswith("https://"):
                raise ValueError("APP_URL must start with https:// outside development.")
        return self


settings = Settings()
