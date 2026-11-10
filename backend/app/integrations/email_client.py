"""Sending e-mails. Services call send_email() only after their database transaction is committed.

- console (development and tests): the message is written to the server log and kept in memory for the tests.
  Settings refuse this backend outside development and tests, because the links in the messages are one-time
  login tokens.
- smtp: sent through the provider's SMTP server (nearly every provider offers one).
- gmail: sent through the Gmail API over HTTPS, as the Gmail account that authorised the app (for hosts that block
  SMTP ports, such as Railway's Hobby plan).
Both real clients send on a background thread, so a request never waits for the provider and answers take the
same time whether an e-mail is sent or not. Bodies and tokens are never logged."""
import base64
import json
import logging
import smtplib
import ssl
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Protocol

from app.core.config import settings

log = logging.getLogger("app.email")


@dataclass
class Email:
    to: str
    subject: str
    body: str


class EmailClient(Protocol):
    def send(self, email: Email) -> None: ...


@dataclass
class ConsoleEmailClient:
    sent: list[Email] = field(default_factory=list)

    def send(self, email: Email) -> None:
        self.sent.append(email)
        log.warning("E-MAIL to %s | %s\n%s", email.to, email.subject, email.body)


def _message(email: Email) -> EmailMessage:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.email_from, email.to, email.subject
    message.set_content(email.body)
    return message


class SmtpEmailClient:
    def __init__(self) -> None:
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="email")

    def send(self, email: Email) -> None:
        self._pool.submit(self._deliver, email)

    def _deliver(self, email: Email) -> None:
        message = _message(email)
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
                if settings.smtp_starttls:
                    smtp.starttls(context=ssl.create_default_context())
                if settings.smtp_username:
                    smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(message)
            log.info("e-mail sent: %s", email.subject)
        except (OSError, smtplib.SMTPException):
            log.exception("e-mail not sent: %s", email.subject)


class GmailApiEmailClient:
    """Gmail API: a short-lived access token from the refresh token (renewed when it expires), then
    users.messages.send with the whole message, base64url-encoded."""
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"

    def __init__(self) -> None:
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="email")
        self._lock = threading.Lock()
        self._token, self._expires = "", 0.0

    def send(self, email: Email) -> None:
        self._pool.submit(self._deliver, email)

    def _access_token(self) -> str:
        with self._lock:
            if self._token and time.monotonic() < self._expires - 60:
                return self._token
            form = urllib.parse.urlencode({
                "client_id": settings.gmail_client_id, "client_secret": settings.gmail_client_secret,
                "refresh_token": settings.gmail_refresh_token, "grant_type": "refresh_token"}).encode()
            with urllib.request.urlopen(urllib.request.Request(self.TOKEN_URL, data=form), timeout=20) as r:
                answer = json.loads(r.read())
            self._token = answer["access_token"]
            self._expires = time.monotonic() + int(answer.get("expires_in", 3600))
            return self._token

    def _deliver(self, email: Email) -> None:
        raw = base64.urlsafe_b64encode(_message(email).as_bytes()).decode()
        try:
            request = urllib.request.Request(
                self.SEND_URL, data=json.dumps({"raw": raw}).encode(),
                headers={"Authorization": f"Bearer {self._access_token()}", "Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=20):
                pass
            log.info("e-mail sent: %s", email.subject)
        except (OSError, ValueError, KeyError) as e:  # HTTPError is an OSError; its URL holds no secret
            log.error("e-mail not sent: %s (%s)", email.subject, e)


def _make_client() -> EmailClient:
    if settings.email_backend == "smtp":
        return SmtpEmailClient()
    if settings.email_backend == "gmail":
        return GmailApiEmailClient()
    return ConsoleEmailClient()


_client: EmailClient = _make_client()


def get_email_client() -> EmailClient:
    return _client


def send_email(to: str, subject: str, body: str) -> None:
    get_email_client().send(Email(to, subject, body))
