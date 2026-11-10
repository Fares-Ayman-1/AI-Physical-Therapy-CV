"""Deployment: the database address as the host gives it, the Gmail API sender, and the client IP behind the
host's proxy."""
import base64
import email
import json

import pytest
from pydantic import ValidationError
from starlette.requests import Request

from app.core import ratelimit
from app.core.config import Settings, settings
from app.integrations import email_client
from app.integrations.email_client import Email, GmailApiEmailClient


def _settings(**values) -> Settings:
    base = {"database_url": "postgresql+psycopg://x@localhost/x", "jwt_secret": "s" * 40}
    return Settings(_env_file=None, **{**base, **values})


def test_the_hosts_database_address_uses_psycopg_3():
    for given in ("postgres://u:p@db.internal:5432/railway", "postgresql://u:p@db.internal:5432/railway"):
        assert _settings(database_url=given).database_url == "postgresql+psycopg://u:p@db.internal:5432/railway"
    kept = "postgresql+psycopg://u:p@localhost:5433/physio"
    assert _settings(database_url=kept).database_url == kept


def test_gmail_needs_its_three_credentials_outside_development(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    prod = {"email_backend": "gmail", "app_url": "https://physio.example.com"}
    with pytest.raises(ValidationError, match="GMAIL_CLIENT_ID"):
        _settings(**prod, gmail_client_id="id")
    ok = _settings(**prod, gmail_client_id="id", gmail_client_secret="secret", gmail_refresh_token="refresh")
    assert ok.environment == "production" and ok.email_backend == "gmail"


def test_the_gmail_client_sends_through_the_api(monkeypatch):
    calls = []

    class Answer:
        def __init__(self, body: dict):
            self.body = json.dumps(body).encode()

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def urlopen(request, timeout):
        calls.append(request)
        return Answer({"access_token": "short-lived", "expires_in": 3600} if "token" in request.full_url else {})

    monkeypatch.setattr(email_client.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(settings, "email_from", "AI Physical Therapy <clinic@example.com>")
    client = GmailApiEmailClient()
    client._deliver(Email("patient@example.com", "Your plan is ready", "Hello,\nopen this link."))
    client._deliver(Email("other@example.com", "Again", "Second"))

    token_calls = [c for c in calls if "token" in c.full_url]
    sends = [c for c in calls if c.full_url == GmailApiEmailClient.SEND_URL]
    assert len(token_calls) == 1 and len(sends) == 2  # the access token is reused until it expires
    assert b"grant_type=refresh_token" in token_calls[0].data
    assert sends[0].get_header("Authorization") == "Bearer short-lived"
    raw = json.loads(sends[0].data)["raw"]
    message = email.message_from_bytes(base64.urlsafe_b64decode(raw))
    assert (message["To"], message["Subject"]) == ("patient@example.com", "Your plan is ready")
    assert message["From"] == "AI Physical Therapy <clinic@example.com>"
    assert "open this link." in message.get_payload(decode=True).decode()


def test_a_failed_send_is_logged_without_the_body(monkeypatch, caplog):
    def urlopen(request, timeout):
        raise OSError("network is unreachable")

    monkeypatch.setattr(email_client.urllib.request, "urlopen", urlopen)
    GmailApiEmailClient()._deliver(Email("p@example.com", "Reset your password", "secret-link-token"))
    assert "e-mail not sent: Reset your password" in caplog.text and "secret-link-token" not in caplog.text


def _request(forwarded: str | None, peer: str = "10.0.0.2") -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "method": "GET", "path": "/", "headers": headers, "client": (peer, 1234),
                    "query_string": b""})


def test_the_client_ip_is_the_entry_the_proxy_added(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    assert ratelimit.client_ip(_request("203.0.113.7")) == "203.0.113.7"
    # a client that sends its own X-Forwarded-For cannot choose its key: the proxy's entry is on the right
    assert ratelimit.client_ip(_request("1.2.3.4, 203.0.113.7")) == "203.0.113.7"
    assert ratelimit.client_ip(_request(None)) == "10.0.0.2"  # no header: the connection's own address
    monkeypatch.setattr(settings, "trusted_proxy_hops", 0)
    assert ratelimit.client_ip(_request("1.2.3.4")) == "10.0.0.2"  # no proxy trusted: the header is ignored
