import datetime as dt
import uuid
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import Angle, In, Num, Out, PlanStart
from app.schemas.patients import Side


class PlanRowIn(In):
    week_no: int = Field(ge=1, le=52)
    exercise_id: uuid.UUID
    side: Side
    sets: int = Field(ge=1, le=10)
    reps: int = Field(ge=1, le=50)
    target_angle: Angle | None = Field(None, ge=0, le=180)
    days_per_week: int = Field(ge=1, le=7)
    rest_seconds: int = Field(60, ge=0, le=600)
    progression_rule: str | None = Field(None, max_length=300)
    sort_order: int = Field(1, ge=1, le=50)


class PlanIn(In):
    start_date: PlanStart
    weeks: int = Field(ge=1, le=52)
    rows: list[PlanRowIn] = Field(max_length=500)

    @model_validator(mode="after")
    def rows_fit_the_plan(self):
        seen = set()
        for r in self.rows:
            if r.week_no > self.weeks:
                raise ValueError(f"week {r.week_no} is after the last week ({self.weeks})")
            key = (r.week_no, r.exercise_id, r.side)
            if key in seen:
                raise ValueError(f"the same exercise and side appear twice in week {r.week_no}")
            seen.add(key)
        return self


class PlanRowOut(Out):
    id: uuid.UUID
    week_no: int
    exercise_id: uuid.UUID
    exercise_code: str
    exercise_name: str
    camera_view: str
    side: Side
    sets: int
    reps: int
    target_angle: Num | None
    days_per_week: int
    rest_seconds: int
    progression_rule: str | None
    sort_order: int


class PlanOut(Out):
    id: uuid.UUID
    patient_id: uuid.UUID
    status: Literal["draft", "active", "completed", "archived"]
    start_date: dt.date
    weeks: int
    published_at: dt.datetime | None
    current_week: int
    locked_weeks: list[int] = Field(description="Weeks that already have sessions; they can no longer change.")
    rows: list[PlanRowOut]
