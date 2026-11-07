import datetime as dt
import uuid
from typing import Literal

from pydantic import EmailStr, Field

from app.schemas.common import In, Lang, Out


class TherapistSignupIn(In):
    full_name: str = Field(min_length=1, max_length=120, examples=["Dr. Salma Adel"])
    email: EmailStr = Field(examples=["salma.adel@example.com"])
    password: str = Field(min_length=8, max_length=128)
    preferred_language: Lang = "en"
    accept_terms: bool = Field(description="Must be true: the terms and the privacy notice were accepted.")


class LoginIn(In):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    role: Literal["patient", "therapist"] | None = Field(
        None, description="The role chosen on the sign-in page; when given, it must match the account.")


class TokenIn(In):
    token: str = Field(min_length=20, max_length=200)


class EmailIn(In):
    email: EmailStr


class ResetPasswordIn(In):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class AcceptInvitationIn(ResetPasswordIn):
    pass


class UserOut(Out):
    id: uuid.UUID
    email: str
    role: Literal["patient", "therapist"]
    full_name: str
    preferred_language: Lang
    email_verified_at: dt.datetime | None
    needs_consent: bool = Field(False, description="Patients only: true until the welcome-screen consent is given.")


class SessionOut(Out):
    """A login: the access token for the Authorization header. The refresh token is set as an HttpOnly cookie."""
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Seconds until the access token expires.")
    user: UserOut


class InvitationOut(Out):
    email: str
    full_name: str
    therapist_name: str
    preferred_language: Lang
    expires_at: dt.datetime
