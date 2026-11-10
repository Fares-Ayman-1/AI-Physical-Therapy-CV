"""Logging and error tracking. Log lines never hold passwords, tokens or e-mail bodies; Sentry gets no request
bodies, cookies, auth headers or local variables (patients' data must not leave for a third party)."""
import logging
import sys

from app.core.config import settings


def setup_logging() -> None:
    """The app's own loggers (app.*) write to stdout, where the host collects them."""
    logger = logging.getLogger("app")
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def _scrub(event, _hint):
    request = event.get("request") or {}
    for key in ("data", "cookies", "query_string"):
        request.pop(key, None)
    return event


def setup_sentry() -> None:
    if not settings.sentry_dsn:
        return
    import sentry_sdk
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        release=settings.release,
        send_default_pii=False,
        include_local_variables=False,
        max_request_body_size="never",
        traces_sample_rate=0.0,
        before_send=_scrub,
    )
