"""Tests run against the separate test database (TEST_DATABASE_URL), never the development one."""
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict


class _TestEnv(BaseSettings):
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[1] / ".env", extra="ignore")
    test_database_url: str


# Environment variables win over backend/.env, so the app below connects to the test database.
os.environ["DATABASE_URL"] = _TestEnv().test_database_url


@pytest.fixture(scope="session")
def client():
    from app.main import create_app
    with TestClient(create_app()) as c:
        yield c


def pytest_report_header():
    return f"database: {os.environ['DATABASE_URL'].rsplit('@', 1)[-1]}"
