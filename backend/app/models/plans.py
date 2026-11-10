"""Week-by-week rehabilitation plans."""
import datetime as dt
import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, SmallInteger, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import SIDES, UUIDPK, Base, TimestampMixin, between, one_of

PLAN_STATUSES = ("draft", "active", "completed", "archived")


class Plan(TimestampMixin, Base):
    """A rehabilitation plan. Week 1 starts on start_date. A patient has at most one active plan."""
    __tablename__ = "plans"

    id: Mapped[UUIDPK]
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patient_profiles.user_id", ondelete="CASCADE"), index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    start_date: Mapped[dt.date]
    weeks: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(server_default="draft")
    published_at: Mapped[dt.datetime | None]

    exercises: Mapped[list["PlanExercise"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan",
        order_by=lambda: [PlanExercise.week_no, PlanExercise.sort_order])

    __table_args__ = (
        between("weeks", 1, 52),
        one_of("status", PLAN_STATUSES),
        CheckConstraint("status NOT IN ('active', 'completed') OR published_at IS NOT NULL",
                        name="published_when_active"),
        Index("uq_plans_one_active_per_patient", "patient_id", unique=True,
              postgresql_where=text("status = 'active'")),
    )


class PlanExercise(TimestampMixin, Base):
    """One exercise in one week of a plan."""
    __tablename__ = "plan_exercises"

    id: Mapped[UUIDPK]
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"))
    week_no: Mapped[int] = mapped_column(SmallInteger)
    exercise_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exercises.id", ondelete="RESTRICT"), index=True)
    side: Mapped[str]
    sets: Mapped[int] = mapped_column(SmallInteger)
    reps: Mapped[int] = mapped_column(SmallInteger)
    target_angle: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))  # empty when there is no angle target
    days_per_week: Mapped[int] = mapped_column(SmallInteger)
    rest_seconds: Mapped[int] = mapped_column(SmallInteger, server_default="60")
    progression_rule: Mapped[str | None]
    sort_order: Mapped[int] = mapped_column(SmallInteger, server_default="1")

    plan: Mapped[Plan] = relationship(back_populates="exercises")

    __table_args__ = (
        UniqueConstraint("plan_id", "week_no", "exercise_id", "side"),
        CheckConstraint("week_no >= 1", name="week_no_positive"),
        one_of("side", SIDES),
        between("sets", 1, 10),
        between("reps", 1, 50),
        between("target_angle", 0, 180),
        between("days_per_week", 1, 7),
        between("rest_seconds", 0, 600),
    )
