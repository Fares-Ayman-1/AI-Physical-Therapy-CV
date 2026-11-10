"""Rate limits. Per client IP (slowapi) for the API, tighter for the auth endpoints; per physiotherapist for adding
patients; and per account for wrong passwords. Counted in memory: one server for now (TODO-PRODUCTION.md).
Behind the host's proxy the client IP comes from X-Forwarded-For, counted from the right (client_ip)."""
import threading
import time
from collections import deque

import jwt
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings
from app.core.security import decode_access_token


def client_ip(request: Request) -> str:
    """The visitor's address. Each proxy appends the address it received the request from, so with N trusted
    proxies in front the N-th entry from the right is the visitor; entries further left come from the client and
    are ignored (they can be faked)."""
    hops = settings.trusted_proxy_hops
    if hops:
        chain = [p.strip() for v in request.headers.getlist("x-forwarded-for") for p in v.split(",") if p.strip()]
        if len(chain) >= hops:
            return chain[-hops]
    return get_remote_address(request)


limiter = Limiter(key_func=client_ip, default_limits=[settings.rate_limit_default])
AUTH_LIMIT = settings.rate_limit_auth
NEW_PATIENTS_LIMIT = settings.rate_limit_new_patients


def user_key(request: Request) -> str:
    """The signed-in user (from the access token), or the IP when there is none."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        try:
            return "user:" + decode_access_token(header[7:])["sub"]
        except jwt.PyJWTError:
            pass
    return client_ip(request)


class FailedLogins:
    """Wrong passwords per e-mail address in a sliding window. Past the limit, that account answers 429 until the
    window has passed, whatever IP the attempts come from (a slow guess from many addresses)."""

    def __init__(self, limit: int, window_seconds: int = 15 * 60):
        self.limit, self.window = limit, window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> deque[float]:
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        return hits

    def blocked(self, email: str) -> bool:
        if not limiter.enabled:
            return False
        with self._lock:
            hits = self._recent(email, time.monotonic())
            if not hits:
                self._hits.pop(email, None)
            return len(hits) >= self.limit

    def failed(self, email: str) -> None:
        with self._lock:
            self._recent(email, time.monotonic()).append(time.monotonic())

    def clear(self, email: str) -> None:
        with self._lock:
            self._hits.pop(email, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


failed_logins = FailedLogins(settings.failed_logins_per_account)
