import datetime as dt
import uuid
from typing import Any, Literal

from pydantic import Field

from app.schemas.common import In, Num, Out


class AlertOut(Out):
    id: uuid.UUID
    patient_id: uuid.UUID
    patient_name: str
    rule_code: str
    rule_name: str
    severity: Literal["high", "medium"]
    message: str
    session_id: uuid.UUID | None
    created_at: dt.datetime
    resolved_at: dt.datetime | None
    resolved_by_name: str | None
    resolution_note: str | None


class ResolveIn(In):
    note: str | None = Field(None, max_length=1000)


class AlertRuleOut(Out):
    id: uuid.UUID
    code: str
    name: str
    description: str
    severity: Literal["high", "medium"]
    params: dict[str, Any]
    is_active: bool


class RecentSession(Out):
    session_id: uuid.UUID
    patient_id: uuid.UUID
    patient_name: str
    exercise_name: str
    reps_total: int
    reps_correct: int
    score: Num
    pain: int | None
    started_at: dt.datetime


class MistakeStat(Out):
    exercise_code: str
    exercise_name: str
    reps_with_mistakes: int = Field(description="Share of reps with at least one mistake, last 30 days, in %.")
    most_common: str | None


class PatientAdherence(Out):
    patient_id: uuid.UUID
    patient_name: str
    adherence: int | None


class DashboardOut(Out):
    active_patients: int
    adherence: int | None = Field(description="Average of the patients' 7-day adherence, in %.")
    sessions_today: int
    open_alerts: int
    attention: list[AlertOut] = Field(description="The most recent open alerts (at most 5), most severe first.")
    recent_sessions: list[RecentSession]
    most_mistakes: list[MistakeStat]
    adherence_by_patient: list[PatientAdherence]
