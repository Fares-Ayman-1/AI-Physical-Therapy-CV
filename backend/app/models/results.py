"""Exercise sessions and their results, as sent by the browser after each exercise: numbers only, never video."""
import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import LANGS, UUIDPK, Base, TimestampMixin, between, one_of


class ExerciseSession(TimestampMixin, Base):
    """One exercise done by a patient. reps_total, reps_correct and best_angle repeat facts of rep_results on
    purpose: a session is written once and read by every dashboard."""
    __tablename__ = "sessions"

    id: Mapped[UUIDPK]
    client_id: Mapped[uuid.UUID] = mapped_column(unique=True)  # made by the browser: a resent session is saved once
    plan_exercise_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plan_exercises.id", ondelete="RESTRICT"))
    started_at: Mapped[dt.datetime]
    ended_at: Mapped[dt.datetime]
    status: Mapped[str] = mapped_column(server_default="completed")
    reps_total: Mapped[int] = mapped_column(SmallInteger)
    reps_correct: Mapped[int] = mapped_column(SmallInteger)
    best_angle: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2))  # weighted score, shown as "accuracy"
    avg_fps: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    rules_version: Mapped[int]
    model_version: Mapped[str | None]  # empty while only rules are used
    # model D (KIMORE's clinical score, 10-50) for a mini squat or shoulder raise; physiotherapist only, a trial
    clinical_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    received_at: Mapped[dt.datetime] = mapped_column(server_default=func.now())

    reps: Mapped[list["RepResult"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by=lambda: [RepResult.set_no, RepResult.rep_no])
    pain_log: Mapped["PainLog | None"] = relationship(cascade="all, delete-orphan", uselist=False)

    __table_args__ = (
        Index(None, "plan_exercise_id", "started_at"),
        Index(None, "started_at"),
        one_of("status", ("completed", "stopped_early")),
        CheckConstraint("reps_total >= 0", name="reps_total_positive"),
        CheckConstraint("reps_correct >= 0", name="reps_correct_positive"),
        CheckConstraint("reps_correct <= reps_total", name="correct_within_total"),
        CheckConstraint("ended_at >= started_at", name="ends_after_start"),
        between("best_angle", 0, 180),
        between("score", 0, 100),
        CheckConstraint("avg_fps > 0", name="avg_fps_positive"),
        between("clinical_score", 0, 50),
    )


# the classes of model B (models/README.md, phase 6): the six app exercises' families and "other"
AI_EXERCISES = ("squat", "sit_to_stand", "shoulder_abduction", "shoulder_flexion", "elbow_flexion", "knee_extension",
                "other")


class RepResult(TimestampMixin, Base):
    """One repetition. The range of motion is computed by the database (peak - start)."""
    __tablename__ = "rep_results"

    id: Mapped[UUIDPK]
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"))
    set_no: Mapped[int] = mapped_column(SmallInteger)
    rep_no: Mapped[int] = mapped_column(SmallInteger)
    start_angle: Mapped[Decimal] = mapped_column(Numeric(5, 1))
    peak_angle: Mapped[Decimal] = mapped_column(Numeric(5, 1))
    rom: Mapped[Decimal] = mapped_column(Numeric(5, 1), Computed("abs(peak_angle - start_angle)", persisted=True))
    duration_ms: Mapped[int]
    is_correct: Mapped[bool]
    quality: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))  # ML quality score; empty until the model exists
    # models B and E (phase 11), for the physiotherapist only: the exercise the rep looks like, its probability,
    # and how normal the movement looks for the planned exercise (0-1); empty for sessions without them
    ai_exercise: Mapped[str | None] = mapped_column(String(32))
    ai_exercise_p: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))

    session: Mapped[ExerciseSession] = relationship(back_populates="reps")
    errors: Mapped[list["RepError"]] = relationship(cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("session_id", "set_no", "rep_no"),
        CheckConstraint("set_no >= 1", name="set_no_positive"),
        CheckConstraint("rep_no >= 1", name="rep_no_positive"),
        between("start_angle", 0, 180),
        between("peak_angle", 0, 180),
        CheckConstraint("duration_ms > 0", name="duration_positive"),
        between("quality", 0, 100),
        one_of("ai_exercise", AI_EXERCISES),
        between("ai_exercise_p", 0, 1),
        between("confidence", 0, 1),
        CheckConstraint("(ai_exercise IS NULL) = (ai_exercise_p IS NULL)", name="ai_exercise_with_p"),
    )


class RepError(TimestampMixin, Base):
    """Which mistakes were found in which repetition (many-to-many)."""
    __tablename__ = "rep_errors"

    rep_result_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rep_results.id", ondelete="CASCADE"), primary_key=True)
    exercise_error_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exercise_errors.id", ondelete="RESTRICT"), primary_key=True, index=True)


class PainLog(TimestampMixin, Base):
    """The 0-10 pain score after a session, one per session."""
    __tablename__ = "pain_logs"

    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True)
    pain: Mapped[int] = mapped_column(SmallInteger)
    note: Mapped[str | None]
    logged_at: Mapped[dt.datetime] = mapped_column(server_default=func.now())

    __table_args__ = (between("pain", 0, 10),)


class SessionSummary(TimestampMixin, Base):
    """The plain-language summary written from the numbers after a session, one row per language."""
    __tablename__ = "session_summaries"

    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True)
    lang: Mapped[str] = mapped_column(primary_key=True)
    body: Mapped[str]
    generated_by: Mapped[str]  # the template or model version that wrote it
    generated_at: Mapped[dt.datetime] = mapped_column(server_default=func.now())

    __table_args__ = (one_of("lang", LANGS),)
