import datetime as dt
import uuid
from typing import ClassVar, Literal

from pydantic import Field

from app.schemas.common import In, Lang, Num, Out, PatchIn


class DoneToday(Out):
    session_id: uuid.UUID
    score: Num


class TodayExercise(Out):
    plan_exercise_id: uuid.UUID
    exercise_id: uuid.UUID
    exercise_code: str
    exercise_name: str
    camera_view: str
    side: str
    sets: int
    reps: int
    target_angle: Num | None
    rest_seconds: int
    done_today: DoneToday | None


class LastSession(Out):
    id: uuid.UUID
    exercise_name: str
    started_at: dt.datetime
    reps_total: int
    reps_correct: int
    pain: int | None


class TodayOut(Out):
    date: dt.date
    therapist_name: str
    condition: str
    affected_side: str
    plan_id: uuid.UUID | None
    week: int | None
    weeks: int | None
    days_done: int = Field(description="Days with a session in this plan week.")
    days_planned: int = Field(description="Planned days in this plan week.")
    exercises: list[TodayExercise]
    last_session: LastSession | None


class SettingsIn(PatchIn):
    """Only the fields sent are changed; the reminder can be cleared with null."""
    required: ClassVar[tuple[str, ...]] = ("preferred_language", "voice_enabled", "voice_speed", "text_size")
    preferred_language: Lang | None = None
    voice_enabled: bool | None = None
    voice_speed: Literal["slow", "normal", "fast"] | None = None
    text_size: Literal["normal", "large", "extra_large"] | None = None
    reminder_time: dt.time | None = None


class SettingsOut(Out):
    preferred_language: Lang
    voice_enabled: bool
    voice_speed: str
    text_size: str
    reminder_time: dt.time | None


class ConsentIn(In):
    data_sharing: Literal[True] = Field(description="I agree that my exercise numbers are shared with my "
                                                    "physiotherapist.")
    privacy_notice: Literal[True] = Field(description="I have read the privacy notice.")
