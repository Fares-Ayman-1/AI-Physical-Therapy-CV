"""Fill a DEVELOPMENT database with the fictional sample people of the designs. Refuses outside development.
    python scripts/seed_dev.py            # into an empty database
    python scripts/seed_dev.py --reset    # replace the sample people, plans, sessions and alerts
Every sample account signs in with the password in app/seed/dev.py (DEV_PASSWORD), e.g. salma.adel@example.com.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.seed.dev import seed_dev  # noqa: E402
from app.seed.reference import seed_reference  # noqa: E402

if __name__ == "__main__":
    if not settings.is_development:
        sys.exit(f"Refusing: ENVIRONMENT is '{settings.environment}', not 'development'.")
    with SessionLocal() as db:
        print("reference data:", seed_reference(db))
        print("sample data:", seed_dev(db, reset="--reset" in sys.argv))
