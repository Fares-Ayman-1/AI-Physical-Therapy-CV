"""Settings, read from environment variables (and backend/.env in development). No secret lives in code."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    environment: str = "development"
    database_url: str
    app_url: str = "http://localhost:5173"
    # The built frontend (npm run build); served by FastAPI when it exists.
    frontend_dist: Path = BACKEND_DIR.parent / "frontend" / "dist"

    @property
    def is_development(self) -> bool:
        return self.environment == "development"


settings = Settings()
