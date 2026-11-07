"""People and access: users, patient profiles, one-time e-mail links, refresh tokens, consents."""
import datetime as dt
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import LANGS, SIDES, UUIDPK, Base, TimestampMixin, one_of

ROLES = ("patient", "therapist")


class User(TimestampMixin, Base):
    """Everyone who signs in: patients and physiotherapists (one login page, two roles)."""
    __tablename__ = "users"

    id: Mapped[UUIDPK]
    email: Mapped[str] = mapped_column(unique=True)  # always saved in lower case (checked below)
    password_hash: Mapped[str | None]                # empty until an invited patient sets a password
    role: Mapped[str]
    full_name: Mapped[str]
    preferred_language: Mapped[str]
    is_active: Mapped[bool] = mapped_column(server_default="true")
    email_verified_at: Mapped[dt.datetime | None]
    last_login_at: Mapped[dt.datetime | None]

    patient_profile: Mapped["PatientProfile | None"] = relationship(
        back_populates="user", primaryjoin="User.id == PatientProfile.user_id",
        foreign_keys="PatientProfile.user_id", uselist=False)

    __table_args__ = (
        UniqueConstraint("id", "role"),  # lets other tables require a given role (see PatientProfile)
        CheckConstraint("email = lower(email)", name="email_lower_case"),
        CheckConstraint("position('@' in email) > 1", name="email_has_at"),
        one_of("role", ROLES),
        CheckConstraint("length(trim(full_name)) > 0", name="full_name_not_blank"),
        one_of("preferred_language", LANGS),
    )


class PatientProfile(TimestampMixin, Base):
    """One row per patient: clinical context, the treating physiotherapist and app settings.
    The two role columns let the database itself check that user_id is a patient and therapist_id a therapist."""
    __tablename__ = "patient_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_role: Mapped[str] = mapped_column(server_default="patient")
    therapist_id: Mapped[uuid.UUID] = mapped_column(index=True)
    therapist_role: Mapped[str] = mapped_column(server_default="therapist")
    date_of_birth: Mapped[dt.date | None]
    phone: Mapped[str | None]
    condition: Mapped[str]
    affected_side: Mapped[str]
    voice_enabled: Mapped[bool] = mapped_column(server_default="true")
    voice_speed: Mapped[str] = mapped_column(server_default="normal")
    text_size: Mapped[str] = mapped_column(server_default="normal")
    reminder_time: Mapped[dt.time | None]  # stored only: reminders are not sent in this version

    user: Mapped[User] = relationship(back_populates="patient_profile",
                                      primaryjoin="User.id == PatientProfile.user_id", foreign_keys=[user_id])
    therapist: Mapped[User] = relationship(primaryjoin="User.id == PatientProfile.therapist_id",
                                           foreign_keys=[therapist_id])

    __table_args__ = (
        ForeignKeyConstraint(["user_id", "user_role"], ["users.id", "users.role"], ondelete="CASCADE",
                             name="fk_patient_profiles_user_is_patient"),
        ForeignKeyConstraint(["therapist_id", "therapist_role"], ["users.id", "users.role"], ondelete="RESTRICT",
                             name="fk_patient_profiles_therapist_is_therapist"),
        CheckConstraint("user_role = 'patient'", name="user_role_patient"),
        CheckConstraint("therapist_role = 'therapist'", name="therapist_role_therapist"),
        CheckConstraint("date_of_birth > DATE '1900-01-01'", name="date_of_birth_range"),
        one_of("affected_side", SIDES),
        one_of("voice_speed", ("slow", "normal", "fast")),
        one_of("text_size", ("normal", "large", "extra_large")),
    )


class AuthToken(TimestampMixin, Base):
    """One-time e-mail links: invitation, password reset, e-mail confirmation. Only a hash of the token is kept."""
    __tablename__ = "auth_tokens"

    id: Mapped[UUIDPK]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str]
    token_hash: Mapped[str] = mapped_column(unique=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    expires_at: Mapped[dt.datetime]
    used_at: Mapped[dt.datetime | None]

    __table_args__ = (
        Index(None, "user_id", "purpose"),
        one_of("purpose", ("invitation", "password_reset", "email_verification")),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        CheckConstraint("used_at IS NULL OR used_at >= created_at", name="used_after_created"),
    )


class RefreshToken(TimestampMixin, Base):
    """One login session's refresh token (hashed). Each refresh replaces it; reusing an old one revokes the family."""
    __tablename__ = "refresh_tokens"

    id: Mapped[UUIDPK]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(unique=True)
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    expires_at: Mapped[dt.datetime]
    revoked_at: Mapped[dt.datetime | None]
    replaced_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("refresh_tokens.id", ondelete="SET NULL"), index=True)

    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
    )


class Consent(TimestampMixin, Base):
    """The consent boxes of the welcome screen, with the version of the text (Egypt Law 151/2020)."""
    __tablename__ = "consents"

    id: Mapped[UUIDPK]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    consent_type: Mapped[str]
    notice_version: Mapped[str]
    accepted_at: Mapped[dt.datetime] = mapped_column(server_default=func.now())
    withdrawn_at: Mapped[dt.datetime | None]

    __table_args__ = (
        UniqueConstraint("user_id", "consent_type", "notice_version"),
        one_of("consent_type", ("data_sharing", "privacy_notice")),
        CheckConstraint("withdrawn_at IS NULL OR withdrawn_at >= accepted_at", name="withdrawn_after_accepted"),
    )
