"""The migration chain: from an empty database to the latest version and back, and no drift from the models."""
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from app.core.database import engine
from app.models import Base
from app.seed.reference import seed_reference
from tests.conftest import alembic_config

TABLES = {"users", "patient_profiles", "auth_tokens", "refresh_tokens", "consents", "exercises",
          "exercise_translations", "exercise_errors", "exercise_error_translations", "plans", "plan_exercises",
          "sessions", "rep_results", "rep_errors", "pain_logs", "session_summaries", "alert_rules", "alerts",
          "therapist_notes"}


def _tables() -> set[str]:
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_every_table_and_view_exists_at_head():
    assert _tables() == TABLES
    assert set(inspect(engine).get_view_names()) == {"v_sessions", "v_open_alerts"}


def test_models_and_migrations_agree():
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def test_chain_runs_down_to_empty_and_back_up():
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    assert _tables() == set()
    command.upgrade(cfg, "head")
    assert _tables() == TABLES
    with engine.connect() as conn:
        assert conn.scalar(text("select version_num from alembic_version")) == "0007"
    from app.core.database import SessionLocal
    with SessionLocal() as db:  # put the reference data back for the other tests
        seed_reference(db)
