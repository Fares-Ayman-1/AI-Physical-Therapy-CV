"""The daily background job: the missed-sessions alert rule, every morning at 06:00 local time.
In-process for now; it moves to a Redis worker when more than one server runs (TODO-PRODUCTION.md)."""
import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import settings
from app.core.database import SessionLocal
from app.services import alert_service

log = logging.getLogger("app.scheduler")


def run_missed_sessions() -> None:
    with SessionLocal() as db:
        raised = alert_service.missed_sessions(db)
    log.info("missed-sessions check: %d new alert(s)", raised)


def start() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone=settings.time_zone)
    # misfire_grace_time: a run missed while the server was busy or restarting still happens within the hour.
    scheduler.add_job(run_missed_sessions, "cron", hour=6, minute=0, id="missed_sessions", coalesce=True,
                      max_instances=1, misfire_grace_time=3600)
    scheduler.start()
    return scheduler
