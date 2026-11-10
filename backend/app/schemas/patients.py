import datetime as dt
import uuid
from typing import ClassVar, Literal

from pydantic import EmailStr, Field

from app.schemas.common import BirthDate, In, Lang, Num, Out, PatchIn

Side = Literal["left", "right", "both"]
Status = Literal["on_track", "needs_attention", "alert", "no_plan"]


class PatientCreateIn(In):
    full_name: str = Field(min_length=1, max_length=120, examples=["Ahmed Mahmoud"])
    email: EmailStr = Field(examples=["ahmed.mahmoud@example.com"])
    phone: str | None = Field(None, max_length=20)
    date_of_birth: BirthDate | None = None
    condition: str = Field(min_length=1, max_length=200, examples=["ACL reconstruction"])
    affected_side: Side
    preferred_language: Lang = "ar"


class PatientUpdateIn(PatchIn):
    """Only the fields sent are changed; phone and date of birth can be cleared with null."""
    required: ClassVar[tuple[str, ...]] = ("full_name", "condition", "affected_side", "preferred_language")
    full_name: str | None = Field(None, min_length=1, max_length=120)
    phone: str | None = Field(None, max_length=20)
    date_of_birth: BirthDate | None = None
    condition: str | None = Field(None, min_length=1, max_length=200)
    affected_side: Side | None = None
    preferred_language: Lang | None = None


class PlanBrief(Out):
    id: uuid.UUID
    week: int
    weeks: int
    start_date: dt.date


class PatientListItem(Out):
    id: uuid.UUID
    full_name: str
    condition: str
    affected_side: Side
    plan: PlanBrief | None
    adherence: int | None = Field(description="Days with a session in the last 7 days / planned days, in %.")
    last_session_at: dt.datetime | None
    recent_accuracy: Num | None = Field(description="Average score of the last 3 sessions.")
    recent_pain: Num | None = Field(description="Average pain of the last 2 sessions.")
    open_alerts: int
    status: Status
    invitation_pending: bool


class PatientOut(PatientListItem):
    email: str
    phone: str | None
    date_of_birth: dt.date | None
    age: int | None
    preferred_language: Lang
    created_at: dt.datetime


class WeekPoint(Out):
    week_no: int
    best_angle: Num | None
    avg_score: Num | None
    avg_pain: Num | None
    sessions: int


class ExerciseProgress(Out):
    exercise_id: uuid.UUID
    code: str
    name: str
    direction: str | None
    target_angle: Num | None
    weeks: list[WeekPoint]


class ProgressOut(Out):
    plan: PlanBrief | None
    sessions_done: int
    sessions_planned: int
    average_pain: Num | None
    exercises: list[ExerciseProgress]


class SessionListItem(Out):
    id: uuid.UUID
    started_at: dt.datetime
    exercise_code: str
    exercise_name: str
    minutes: int
    reps_total: int
    reps_correct: int
    best_angle: Num | None
    target_angle: Num | None
    score: Num
    pain: int | None


class NoteIn(In):
    body: str = Field(min_length=1, max_length=4000)
    session_id: uuid.UUID | None = None


class NoteOut(Out):
    id: uuid.UUID
    body: str
    session_id: uuid.UUID | None
    author_name: str
    created_at: dt.datetime
