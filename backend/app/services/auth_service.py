"""Accounts and logins: therapist sign-up and e-mail check, login, refresh-token rotation, logout, password reset
and invitations. Login errors are uniform, and "forgot password" never reveals whether an e-mail exists."""
import datetime as dt
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.core.ratelimit import failed_logins
from app.core.security import hash_password, make_access_token, new_token, password_problem, token_hash, verify_password
from app.integrations.email_client import send_email
from app.models import AuthToken, Consent, PatientProfile, RefreshToken, User

log = logging.getLogger("app.auth")


def _bad_login() -> AppError:
    return AppError(401, "invalid_credentials", "The e-mail or the password is not correct.")


def _bad_link() -> AppError:
    return AppError(400, "invalid_link", "This link is not valid or has expired. Please ask for a new one.")


CONSENT_VERSION = "2026-10"


@dataclass
class Login:
    user: User
    access_token: str
    expires_in: int
    refresh_token: str


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def check_password(password: str) -> None:
    problem = password_problem(password)
    if problem:
        raise AppError(422, "weak_password", problem, [{"field": "password", "message": problem}])


def needs_consent(db: Session, user: User) -> bool:
    if user.role != "patient":
        return False
    given = db.scalars(select(Consent.consent_type).where(
        Consent.user_id == user.id, Consent.notice_version == CONSENT_VERSION, Consent.withdrawn_at.is_(None))).all()
    return not {"data_sharing", "privacy_notice"} <= set(given)


# ---- one-time e-mail links ----------------------------------------------------------------------------------------

def create_link(db: Session, user: User, purpose: str, ttl: dt.timedelta, created_by: uuid.UUID | None = None) -> str:
    """A new one-time link; earlier unused links of the same purpose stop working. Returns the raw token."""
    db.execute(update(AuthToken).where(AuthToken.user_id == user.id, AuthToken.purpose == purpose,
                                       AuthToken.used_at.is_(None)).values(used_at=now()))
    raw = new_token()
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=token_hash(raw), created_by=created_by,
                     expires_at=now() + ttl))
    return raw


def _open_link(db: Session, raw: str, purpose: str) -> AuthToken:
    link = db.scalar(select(AuthToken).where(AuthToken.token_hash == token_hash(raw), AuthToken.purpose == purpose))
    if link is None or link.used_at is not None or link.expires_at <= now():
        raise _bad_link()
    return link


def link_url(path: str, raw: str, lang: str) -> str:
    """The token goes after "#": browsers never send that part to the server, so it stays out of access logs."""
    return f"{settings.app_url}/{lang}/{path}#token={raw}"


# ---- therapist sign-up -------------------------------------------------------------------------------------------

def signup_therapist(db: Session, full_name: str, email: str, password: str, language: str,
                     accept_terms: bool) -> None:
    """Creates the account and sends the confirmation e-mail. An e-mail already in use gets the same answer, so
    the form cannot be used to find out who has an account (the owner of the address is told instead)."""
    if not accept_terms:
        raise AppError(422, "terms_not_accepted", "Please accept the terms and the privacy notice.",
                       [{"field": "accept_terms", "message": "Must be accepted."}])
    check_password(password)
    email = email.lower()
    password_hash = hash_password(password)  # on both paths, so the answer takes as long either way
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        send_email(email, "AI Physical Therapy: sign-up attempt",
                   "Someone tried to create an account with this e-mail, which already has one. "
                   f"If it was you, sign in or reset your password: {settings.app_url}/{language}/sign-in")
        return
    user = User(email=email, password_hash=password_hash, role="therapist", full_name=full_name,
                preferred_language=language)
    db.add(user)
    db.flush()
    raw = create_link(db, user, "email_verification", dt.timedelta(hours=settings.email_verification_hours))
    db.commit()
    _send_verification(user, raw)


def _send_verification(user: User, raw: str) -> None:
    send_email(user.email, "AI Physical Therapy: confirm your e-mail",
               f"Hello {user.full_name},\nconfirm your e-mail address to start using AI Physical Therapy:\n"
               f"{link_url('verify-email', raw, user.preferred_language)}\nThe link works once and expires in "
               f"{settings.email_verification_hours} hours.")


def _resend_verification(db: Session, user: User) -> None:
    """A correct password from an unconfirmed physiotherapist sends a fresh link, so an expired link is never a
    dead end. At most one new link every 5 minutes."""
    recent = db.scalar(select(AuthToken.id).where(
        AuthToken.user_id == user.id, AuthToken.purpose == "email_verification", AuthToken.used_at.is_(None),
        AuthToken.created_at > now() - dt.timedelta(minutes=5)).limit(1))
    if recent is not None:
        return
    raw = create_link(db, user, "email_verification", dt.timedelta(hours=settings.email_verification_hours))
    db.commit()
    _send_verification(user, raw)


def verify_email(db: Session, raw: str) -> None:
    link = _open_link(db, raw, "email_verification")
    user = db.get(User, link.user_id)
    link.used_at = now()
    user.email_verified_at = user.email_verified_at or now()
    db.commit()


# ---- login, refresh, logout --------------------------------------------------------------------------------------

def _issue(db: Session, user: User, family_id: uuid.UUID | None = None) -> tuple[RefreshToken, str]:
    raw = new_token()
    token = RefreshToken(id=uuid.uuid4(), user_id=user.id, token_hash=token_hash(raw),
                         family_id=family_id or uuid.uuid4(),
                         expires_at=now() + dt.timedelta(days=settings.refresh_token_days))
    db.add(token)
    return token, raw


def _login(db: Session, user: User, family_id: uuid.UUID | None = None) -> tuple[Login, RefreshToken]:
    token, raw = _issue(db, user, family_id)
    access, expires_in = make_access_token(user.id, user.role)
    return Login(user, access, expires_in, raw), token


def login(db: Session, email: str, password: str, role: str | None) -> Login:
    email = email.lower()
    if failed_logins.blocked(email):
        log.warning("login refused: too many wrong passwords for one account")
        raise AppError(429, "too_many_attempts", "Too many wrong passwords. Please wait 15 minutes or reset your "
                                                 "password.")
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(user.password_hash if user else None, password) or not user.is_active:
        failed_logins.failed(email)
        log.info("login failed")
        raise _bad_login()
    if role and role != user.role:
        raise _bad_login()
    failed_logins.clear(email)
    if user.role == "therapist" and user.email_verified_at is None:
        _resend_verification(db, user)
        raise AppError(403, "email_not_verified", "Please confirm your e-mail address first. We sent you a link.")
    user.last_login_at = now()
    result, _ = _login(db, user)
    db.commit()
    log.info("login: user %s", user.id)
    return result


def refresh(db: Session, raw: str | None) -> Login:
    """Swap a refresh token for a new pair. Reusing an already-replaced token means it was copied: the whole
    family (every token of that login) is revoked and the user must sign in again."""
    if not raw:
        raise AppError(401, "not_authenticated", "Please sign in.")
    # The row stays locked until the commit: two refreshes with the same token run one after the other, and the
    # second one sees the token already replaced (reuse), instead of both getting a new pair.
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash(raw)).with_for_update())
    if token is None:
        raise AppError(401, "invalid_token", "Your session has expired. Please sign in again.")
    if token.revoked_at is not None:
        revoke_family(db, token.family_id)
        db.commit()
        log.warning("refresh token reused: every login of user %s in this family ended", token.user_id)
        raise AppError(401, "token_reused", "Your session was ended for safety. Please sign in again.")
    user = db.get(User, token.user_id)
    if token.expires_at <= now() or user is None or not user.is_active:
        raise AppError(401, "invalid_token", "Your session has expired. Please sign in again.")
    result, new = _login(db, user, token.family_id)
    db.flush()  # the new token must exist before the old one can point to it
    token.revoked_at = now()
    token.replaced_by_id = new.id
    db.commit()
    return result


def revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now()))


def logout(db: Session, raw: str | None) -> None:
    if not raw:
        return
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash(raw)))
    if token is not None:
        revoke_family(db, token.family_id)
        db.commit()


# ---- password reset ----------------------------------------------------------------------------------------------

def forgot_password(db: Session, email: str) -> None:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not user.is_active or user.password_hash is None:
        return  # same answer either way
    raw = create_link(db, user, "password_reset", dt.timedelta(hours=settings.password_reset_hours))
    db.commit()
    send_email(user.email, "AI Physical Therapy: choose a new password",
               f"Hello {user.full_name},\nchoose a new password here:\n"
               f"{link_url('reset-password', raw, user.preferred_language)}\n"
               f"The link works once and expires in {settings.password_reset_hours} hour(s). "
               "If you did not ask for it, you can ignore this e-mail.")


def reset_password(db: Session, raw: str, password: str) -> None:
    check_password(password)
    link = _open_link(db, raw, "password_reset")
    user = db.get(User, link.user_id)
    link.used_at = now()
    user.password_hash = hash_password(password)
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now()))  # signed out everywhere
    db.commit()
    failed_logins.clear(user.email)
    log.info("password reset: user %s", user.id)


# ---- invitations -------------------------------------------------------------------------------------------------

def invitation_info(db: Session, raw: str) -> dict:
    link = _open_link(db, raw, "invitation")
    user = db.get(User, link.user_id)
    profile = db.get(PatientProfile, user.id)
    return {"email": user.email, "full_name": user.full_name, "therapist_name": profile.therapist.full_name,
            "preferred_language": user.preferred_language, "expires_at": link.expires_at}


def accept_invitation(db: Session, raw: str, password: str) -> Login:
    check_password(password)
    link = _open_link(db, raw, "invitation")
    user = db.get(User, link.user_id)
    link.used_at = now()
    user.password_hash = hash_password(password)
    user.email_verified_at = user.email_verified_at or now()  # the link proves the address
    user.last_login_at = now()
    result, _ = _login(db, user)
    db.commit()
    log.info("invitation accepted: user %s", user.id)
    return result


def send_invitation(user: User, therapist: User, raw: str) -> None:
    send_email(user.email, "AI Physical Therapy: your rehab plan is ready",
               f"Hello {user.full_name},\n{therapist.full_name} invited you to follow your rehab plan with "
               f"AI Physical Therapy. Create your password here:\n"
               f"{link_url('accept-invitation', raw, user.preferred_language)}\n"
               f"The link works once and expires in {settings.invitation_days} days.")
