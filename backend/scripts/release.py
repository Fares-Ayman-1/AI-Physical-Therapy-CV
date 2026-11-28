"""Runs once per deploy, before the new version takes traffic (Railway's pre-deploy command, see railway.json):
the database migrations, then the reference data (exercise library and alert rules, an idempotent upsert).
A failure stops the deploy and the running version keeps serving.
    python scripts/release.py
"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.seed.reference import seed_reference  # noqa: E402

if __name__ == "__main__":
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    command.upgrade(cfg, "head")
    with SessionLocal() as db:
        print("reference data:", seed_reference(db))
