"""Tests run against the separate test database (TEST_DATABASE_URL), never the development one.
At the start of the run the test database is rebuilt from the migrations and the reference data is loaded.
Each test then works inside a transaction that is rolled back, so tests never see each other's rows."""
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parents[1]


class _TestEnv(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND / ".env", extra="ignore")
    test_database_url: str


# Environment variables win over backend/.env, so everything below connects to the test database.
os.environ["DATABASE_URL"] = _TestEnv().test_database_url
os.environ["ENVIRONMENT"] = "test"
os.environ["ENABLE_SCHEDULER"] = "false"
os.environ["EMAIL_BACKEND"] = "console"
os.environ["BREACHED_PASSWORD_CHECK"] = "false"  # no calls to the outside world; tested with a stand-in
os.environ["SENTRY_DSN"] = ""


def alembic_config():
    from alembic.config import Config
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session", autouse=True)
def schema():
    """A fresh schema from the migrations, plus the exercise library and alert rules."""
    from alembic import command

    from app.core.database import SessionLocal, engine
    from app.seed.reference import seed_reference
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    with SessionLocal() as db:
        seed_reference(db)
    yield
    engine.dispose()


@pytest.fixture
def db():
    """A session whose work is rolled back after the test (commits inside the test become savepoints)."""
    from sqlalchemy.orm import Session

    from app.core.database import engine
    connection = engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture(scope="session")
def app():
    from app.core.ratelimit import limiter
    from app.main import create_app
    limiter.enabled = False  # tests/test_auth.py turns it on for the rate-limit test
    return create_app()


@pytest.fixture
def client(app, db, monkeypatch):
    """An API client whose requests use the test's rolled-back session, so API tests never leak rows."""
    import contextlib

    from app.core.database import get_db
    from app.core.ratelimit import failed_logins
    from app.integrations.email_client import get_email_client
    from app.services import session_service
    app.dependency_overrides[get_db] = lambda: db
    # work done after the answer is sent (the model's summary) uses the same rolled-back session
    monkeypatch.setattr(session_service, "new_session", lambda: contextlib.nullcontext(db))
    get_email_client().sent.clear()
    failed_logins.reset()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def pytest_report_header():
    return f"database: {os.environ['DATABASE_URL'].rsplit('@', 1)[-1]}"
