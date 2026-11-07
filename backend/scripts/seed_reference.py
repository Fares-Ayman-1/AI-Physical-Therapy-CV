"""Load (or update) the exercise library and the alert rules. Run after `alembic upgrade head`, in every environment.
    python scripts/seed_reference.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal  # noqa: E402
from app.seed.reference import seed_reference  # noqa: E402

if __name__ == "__main__":
    with SessionLocal() as db:
        print("reference data:", seed_reference(db))
