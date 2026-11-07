"""Sending e-mails. In development the message is written to the server log (and kept in memory for tests);
a real provider is chosen before deployment (TODO-PRODUCTION.md). Services call send_email() only after their
database transaction is committed."""
import logging
from dataclasses import dataclass, field

log = logging.getLogger("app.email")


@dataclass
class Email:
    to: str
    subject: str
    body: str


@dataclass
class ConsoleEmailClient:
    sent: list[Email] = field(default_factory=list)

    def send(self, email: Email) -> None:
        self.sent.append(email)
        log.warning("E-MAIL to %s | %s\n%s", email.to, email.subject, email.body)


_client = ConsoleEmailClient()


def get_email_client() -> ConsoleEmailClient:
    return _client


def send_email(to: str, subject: str, body: str) -> None:
    get_email_client().send(Email(to, subject, body))
