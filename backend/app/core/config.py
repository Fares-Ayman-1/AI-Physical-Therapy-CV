"""Settings, read from environment variables (and backend/.env in development). No secret lives in code.
A missing ENVIRONMENT means production: secure cookies, HSTS, no API docs, and a real e-mail provider required."""
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    environment: Literal["development", "test", "staging", "production"] = "production"
    database_url: str  # postgres:// and postgresql:// (as hosts give them) are read as psycopg 3 URLs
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

    # Rate limits (per client IP), slowapi syntax. Behind the host's proxy the client IP is read from the header that
    # proxy sets to the visitor's address and overwrites on every request: X-Real-IP on Railway (measured on the live
    # site: X-Forwarded-For ends in a changing internal hop there). Use it only when the app cannot be reached
    # without that proxy. Empty: the connection's own address.
    client_ip_header: str = ""
    rate_limit_auth: str = "10/minute"
    rate_limit_default: str = "120/minute"
    rate_limit_new_patients: str = "30/hour"  # per physiotherapist
    failed_logins_per_account: int = 10  # wrong passwords for one e-mail within 15 minutes, then 429
    max_body_bytes: int = 1_000_000

    # New passwords are checked against the breached-password list of Have I Been Pwned (k-anonymity: only the
    # first 5 characters of the password's SHA-1 hash leave the server). Off in tests.
    breached_password_check: bool = True

    # E-mail: "console" prints messages to the log (development and tests only); "smtp" sends them through an SMTP
    # server; "gmail" through the Gmail API over HTTPS (hosts that block SMTP, like Railway's Hobby plan).
    email_backend: Literal["console", "smtp", "gmail"] = "console"
    email_from: str = "AI Physical Therapy <no-reply@localhost>"
    # Gmail API: an OAuth client of type "Desktop app" and a refresh token for the gmail.send scope
    # (scripts/gmail_token.py gets one). EMAIL_FROM must be that Gmail address.
    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    gmail_refresh_token: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True

    # Error tracking (Sentry). Empty: off.
    sentry_dsn: str = ""
    # The deployed version (shown by /health, sent to Sentry). Railway sets RAILWAY_GIT_COMMIT_SHA itself.
    release: str = Field("dev", validation_alias=AliasChoices("RELEASE", "RAILWAY_GIT_COMMIT_SHA"))

    # Content-Security-Policy: extra origins the pages may fetch from, space-separated. The deployed image serves
    # the pose model itself, so nothing is needed; a frontend built locally loads it from
    # https://storage.googleapis.com, which then has to be listed here.
    csp_connect_extra: str = ""

    # Session summaries written by a language model (Claude). Empty key: off, the template writes them. Only the
    # session's numbers and the exercise's own texts are sent, never a name or an id; any failure falls back to the
    # template.
    anthropic_api_key: str = ""
    summary_model: str = "claude-haiku-5-5"
    summary_timeout_seconds: float = 8.0

    enable_scheduler: bool = True

    @field_validator("database_url")
    @classmethod
    def psycopg_driver(cls, url: str) -> str:
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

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
            if self.email_backend == "smtp" and not self.smtp_host:
                raise ValueError("EMAIL_BACKEND=smtp needs SMTP_HOST and EMAIL_FROM.")
            if self.email_backend == "gmail" and not (self.gmail_client_id and self.gmail_client_secret
                                                      and self.gmail_refresh_token):
                raise ValueError("EMAIL_BACKEND=gmail needs GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET and "
                                 "GMAIL_REFRESH_TOKEN (scripts/gmail_token.py).")
            if not self.app_url.startswith("https://"):
                raise ValueError("APP_URL must start with https:// outside development.")
        return self


settings = Settings()
