"""Sign-up, login and account links. All public except GET /me. The refresh token lives only in an HttpOnly,
SameSite=Strict cookie scoped to /api/v1/auth, so page scripts never see it and other sites cannot send it."""
from fastapi import APIRouter, Cookie, Request, Response, status

from app.core.config import settings
from app.core.deps import DB, CurrentUser
from app.core.ratelimit import AUTH_LIMIT, limiter
from app.schemas.auth import (
    AcceptInvitationIn,
    EmailIn,
    InvitationOut,
    LoginIn,
    ResetPasswordIn,
    SessionOut,
    TherapistSignupIn,
    TokenIn,
    UserOut,
)
from app.schemas.common import Message
from app.services import auth_service as auth

router = APIRouter(tags=["auth"])
COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def _session(response: Response, db, result: auth.Login) -> SessionOut:
    response.set_cookie(COOKIE, result.refresh_token, max_age=settings.refresh_token_days * 86400, path=COOKIE_PATH,
                        httponly=True, secure=settings.cookie_secure, samesite="strict")
    user = UserOut.model_validate(result.user).model_copy(update={"needs_consent": auth.needs_consent(db, result.user)})
    return SessionOut(access_token=result.access_token, expires_in=result.expires_in, user=user)


@router.post("/auth/therapist-signup", status_code=status.HTTP_202_ACCEPTED, response_model=Message,
             summary="Create a physiotherapist account (public); a confirmation e-mail follows")
@limiter.limit(AUTH_LIMIT)
def therapist_signup(request: Request, body: TherapistSignupIn, db: DB):
    auth.signup_therapist(db, body.full_name, body.email, body.password, body.preferred_language, body.accept_terms)
    return Message(message="Check your e-mail to confirm your address.")


@router.post("/auth/verify-email", response_model=Message, summary="Confirm the e-mail address (public)")
@limiter.limit(AUTH_LIMIT)
def verify_email(request: Request, body: TokenIn, db: DB):
    auth.verify_email(db, body.token)
    return Message(message="Your e-mail is confirmed. You can sign in now.")


@router.post("/auth/login", response_model=SessionOut, summary="Sign in (public)",
             responses={401: {"description": "invalid_credentials"}, 403: {"description": "email_not_verified"},
                        429: {"description": "rate_limited or too_many_attempts (wrong passwords for this e-mail)"}})
@limiter.limit(AUTH_LIMIT)
def login(request: Request, response: Response, body: LoginIn, db: DB):
    return _session(response, db, auth.login(db, body.email, body.password, body.role))


@router.post("/auth/refresh", response_model=SessionOut, summary="New access token from the refresh cookie",
             responses={401: {"description": "not_authenticated, invalid_token or token_reused"}})
@limiter.limit(AUTH_LIMIT)
def refresh(request: Request, response: Response, db: DB, refresh_token: str | None = Cookie(None)):
    return _session(response, db, auth.refresh(db, refresh_token))


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out this login")
def logout(response: Response, db: DB, refresh_token: str | None = Cookie(None)):
    auth.logout(db, refresh_token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH, httponly=True, secure=settings.cookie_secure, samesite="strict")


@router.post("/auth/forgot-password", status_code=status.HTTP_202_ACCEPTED, response_model=Message,
             summary="Send a password-reset link (public); same answer whether the e-mail exists or not")
@limiter.limit(AUTH_LIMIT)
def forgot_password(request: Request, body: EmailIn, db: DB):
    auth.forgot_password(db, body.email)
    return Message(message="If an account exists for this e-mail, we have sent a link.")


@router.post("/auth/reset-password", response_model=Message, summary="Choose a new password (public, link token)")
@limiter.limit(AUTH_LIMIT)
def reset_password(request: Request, body: ResetPasswordIn, db: DB):
    auth.reset_password(db, body.token, body.password)
    return Message(message="Your password is changed. Please sign in.")


@router.post("/auth/invitations/lookup", response_model=InvitationOut,
             summary="Who invited this patient (public, link token in the body, never in the address)")
@limiter.limit(AUTH_LIMIT)
def invitation(request: Request, body: TokenIn, db: DB):
    return auth.invitation_info(db, body.token)


@router.post("/auth/accept-invitation", response_model=SessionOut,
             summary="Invited patient creates a password and is signed in (public, link token)")
@limiter.limit(AUTH_LIMIT)
def accept_invitation(request: Request, response: Response, body: AcceptInvitationIn, db: DB):
    return _session(response, db, auth.accept_invitation(db, body.token, body.password))


@router.get("/me", response_model=UserOut, summary="The signed-in user")
def me(user: CurrentUser, db: DB):
    return UserOut.model_validate(user).model_copy(update={"needs_consent": auth.needs_consent(db, user)})
