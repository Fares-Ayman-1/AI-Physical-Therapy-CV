"""Monitoring: alert rules, alerts for the physiotherapist, and private notes."""
import datetime as dt
import uuid
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import UUIDPK, Base, TimestampMixin, one_of


class AlertRule(TimestampMixin, Base):
    """A rule that raises alerts. The thresholds are examples, to be agreed with a physiotherapist."""
    __tablename__ = "alert_rules"

    id: Mapped[UUIDPK]
    code: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    description: Mapped[str]
    severity: Mapped[str]
    params: Mapped[dict[str, Any]] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(server_default="true")

    __table_args__ = (one_of("severity", ("high", "medium")),)


class Alert(TimestampMixin, Base):
    """An alert. Open = resolved_at is empty; the severity comes from the rule."""
    __tablename__ = "alerts"

    id: Mapped[UUIDPK]
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.user_id", ondelete="CASCADE"))
    rule_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("alert_rules.id", ondelete="RESTRICT"), index=True)
    session_id: Mapped[uuid.UUID | None] = mapped_column(  # none for "missed sessions"
        ForeignKey("sessions.id", ondelete="SET NULL"), index=True)
    message: Mapped[str]
    resolved_at: Mapped[dt.datetime | None]
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    resolution_note: Mapped[str | None]

    rule: Mapped[AlertRule] = relationship()

    __table_args__ = (
        Index(None, "patient_id"),
        Index("ix_alerts_open", "patient_id", postgresql_where=text("resolved_at IS NULL")),
        Index("uq_alerts_one_open_per_rule", "patient_id", "rule_id", unique=True,
              postgresql_where=text("resolved_at IS NULL")),
        CheckConstraint("resolved_at IS NOT NULL OR resolved_by IS NULL", name="open_has_no_resolver"),
        CheckConstraint("resolved_at IS NULL OR resolved_at >= created_at", name="resolved_after_created"),
    )


class TherapistNote(TimestampMixin, Base):
    """A private note of the physiotherapist about a patient or one session."""
    __tablename__ = "therapist_notes"

    id: Mapped[UUIDPK]
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.user_id", ondelete="CASCADE"))
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    session_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sessions.id", ondelete="SET NULL"), index=True)
    body: Mapped[str]

    __table_args__ = (
        Index(None, "patient_id", "created_at"),
        CheckConstraint("length(trim(body)) > 0", name="body_not_blank"),
    )
