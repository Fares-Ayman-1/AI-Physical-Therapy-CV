"""The exercise library (the knowledge base): exercises, the mistakes each one detects, and their texts per language."""
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import ARRAY, CheckConstraint, ForeignKey, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import LANGS, UUIDPK, Base, TimestampMixin, between, one_of


class Exercise(TimestampMixin, Base):
    """An exercise a physiotherapist can prescribe. `rules` holds example thresholds a physiotherapist must confirm."""
    __tablename__ = "exercises"

    id: Mapped[UUIDPK]
    code: Mapped[str] = mapped_column(unique=True)  # same name as prototype/exercises/<code>.json
    camera_view: Mapped[str]
    measured_joint: Mapped[str]
    default_target_angle: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    demo_video_url: Mapped[str | None]
    rules: Mapped[dict[str, Any]] = mapped_column(JSONB)
    rules_version: Mapped[int] = mapped_column(server_default="1")
    is_active: Mapped[bool] = mapped_column(server_default="true")

    translations: Mapped[list["ExerciseTranslation"]] = relationship(cascade="all, delete-orphan")
    errors: Mapped[list["ExerciseError"]] = relationship(cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("code ~ '^[a-z][a-z0-9_]*$'", name="code_format"),
        one_of("camera_view", ("front", "side")),
        one_of("measured_joint", ("elbow", "shoulder", "hip", "knee", "trunk")),
        between("default_target_angle", 0, 180),
        CheckConstraint("rules_version > 0", name="rules_version_positive"),
    )


class ExerciseTranslation(TimestampMixin, Base):
    """The exercise guide texts, one row per language."""
    __tablename__ = "exercise_translations"

    exercise_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"), primary_key=True)
    lang: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    purpose: Mapped[str | None]
    muscles: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    steps: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    setup_hint: Mapped[str | None]

    __table_args__ = (one_of("lang", LANGS),)


class ExerciseError(TimestampMixin, Base):
    """A mistake an exercise can detect, with its quality group and the points it costs in the score."""
    __tablename__ = "exercise_errors"

    id: Mapped[UUIDPK]
    exercise_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"))
    code: Mapped[str]
    dimension: Mapped[str]
    weight: Mapped[Decimal] = mapped_column(Numeric(4, 1))

    translations: Mapped[list["ExerciseErrorTranslation"]] = relationship(cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("exercise_id", "code"),
        one_of("dimension", ("completeness", "alignment", "stability", "tempo")),
        CheckConstraint("weight > 0", name="weight_positive"),
    )


class ExerciseErrorTranslation(TimestampMixin, Base):
    """A mistake's short label (reports) and live feedback message, one row per language."""
    __tablename__ = "exercise_error_translations"

    exercise_error_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exercise_errors.id", ondelete="CASCADE", name="fk_exercise_error_translations_error"),
        primary_key=True)
    lang: Mapped[str] = mapped_column(primary_key=True)
    label: Mapped[str]
    message: Mapped[str]

    __table_args__ = (one_of("lang", LANGS),)
