"""Sending e-mails. Services call send_email() only after their database transaction is committed.

- console (development and tests): the message is written to the server log and kept in memory for the tests.
  Settings refuse this backend outside development and tests, because the links in the messages are one-time
  login tokens.
- smtp: sent through the provider's SMTP server (nearly every provider offers one), on a background thread, so a
  request never waits for the provider and answers take the same time whether an e-mail is sent or not. The
  body is never logged."""
import logging
import smtplib
import ssl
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


class SmtpEmailClient:
    def __init__(self) -> None:
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="email")

    def send(self, email: Email) -> None:
        self._pool.submit(self._deliver, email)

    def _deliver(self, email: Email) -> None:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = settings.email_from, email.to, email.subject
        message.set_content(email.body)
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


_client: EmailClient = SmtpEmailClient() if settings.email_backend == "smtp" else ConsoleEmailClient()


def get_email_client() -> EmailClient:
    return _client


def send_email(to: str, subject: str, body: str) -> None:
    get_email_client().send(Email(to, subject, body))
