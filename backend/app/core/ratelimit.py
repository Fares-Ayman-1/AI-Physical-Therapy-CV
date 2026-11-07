"""Rate limits per client IP (slowapi). Auth endpoints get a tighter limit than the rest of the API."""
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings

limiter = Limiter(key_func=get_remote_address, default_limits=[settings.rate_limit_default])
AUTH_LIMIT = settings.rate_limit_auth
