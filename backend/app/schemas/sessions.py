import datetime as dt
import uuid
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import Angle, In, Lang, Num, Out, Ratio, Score

AIExercise = Literal["squat", "sit_to_stand", "shoulder_abduction", "shoulder_flexion", "elbow_flexion",
                     "knee_extension", "other"]                 # model B's classes (app/models/results.py)


class RepIn(In):
    set_no: int = Field(ge=1, le=10)
    rep_no: int = Field(ge=1, le=50)
    start_angle: Angle = Field(ge=0, le=180)
    peak_angle: Angle = Field(ge=0, le=180)
    duration_ms: int = Field(gt=0, le=120_000)
    is_correct: bool
    quality: Score | None = Field(None, ge=0, le=100)
    mistakes: list[str] = Field(default_factory=list, max_length=10,
                                description="Mistake codes of the exercise, e.g. incomplete_rom.")
    ai_exercise: AIExercise | None = Field(None, description="Model B: the exercise the rep looks like.")
    ai_exercise_p: Ratio | None = Field(None, ge=0, le=1, description="Model B: its probability.")
    confidence: Ratio | None = Field(None, ge=0, le=1,
                                     description="Model E: how normal the movement looks for the planned exercise.")

    @model_validator(mode="after")
    def correct_means_no_mistakes(self):
        if self.is_correct == bool(self.mistakes):
            raise ValueError("a rep is correct exactly when it has no mistakes")
        if (self.ai_exercise is None) != (self.ai_exercise_p is None):
            raise ValueError("ai_exercise and ai_exercise_p come together")
        return self


class SessionIn(In):
    """Sent by the browser after an exercise: numbers only, never video."""
    client_id: uuid.UUID = Field(description="Made by the browser; sending the same session again saves it once.")
    plan_exercise_id: uuid.UUID
    started_at: dt.datetime
    ended_at: dt.datetime
    status: Literal["completed", "stopped_early"] = "completed"
    score: Score = Field(ge=0, le=100, description="Weighted score from the exercise rules, shown as accuracy.")
    avg_fps: Num | None = Field(None, gt=0, le=240)
    rules_version: int = Field(ge=1, le=10_000)
    model_version: str | None = Field(None, max_length=60)
    clinical_score: Angle | None = Field(None, ge=0, le=50,
                                         description="Model D: KIMORE's clinical score (10-50) of a mini squat or "
                                                     "shoulder-raise session; physiotherapist only.")
    reps: list[RepIn] = Field(max_length=500)

    @model_validator(mode="after")
    def consistent(self):
        if self.started_at.tzinfo is None or self.ended_at.tzinfo is None:
            raise ValueError("times must include a time zone")
        if self.ended_at < self.started_at:
            raise ValueError("ended_at is before started_at")
        if len({(r.set_no, r.rep_no) for r in self.reps}) != len(self.reps):
            raise ValueError("a repetition appears twice")
        return self


class PainIn(In):
    pain: int = Field(ge=0, le=10)
    note: str | None = Field(None, max_length=1000)


class PainOut(Out):
    pain: int
    note: str | None
    stop_advised: bool = Field(description="True at 7 or more: stop for today and contact the physiotherapist.")
    alert_raised: bool


class RepOut(Out):
    rep: int = Field(description="Number across all sets (1, 2, 3...).")
    set_no: int
    rep_no: int
    start_angle: Num
    peak_angle: Num
    rom: Num
    duration_ms: int
    is_correct: bool
    mistakes: list[str] = Field(description="Mistake labels in the reader's language.")
    quality: Num | None = Field(description="The AI model's form score 0-100 (100 = like a correct rep), for sessions "
                                "recorded with the AI models; null otherwise (older sessions saved the rules' score).")
    ai_exercise: str | None = Field(None, description="Physiotherapist only: the exercise the rep looks like to model "
                                    "B (null for the patient and for sessions without it).")
    ai_exercise_p: Num | None = Field(None, description="Physiotherapist only: model B's probability of it.")
    confidence: Num | None = Field(None, description="Physiotherapist only: model E's movement confidence 0-1.")


class MistakeCount(Out):
    code: str
    label: str
    dimension: str
    count: int


class SummaryOut(Out):
    lang: Lang
    body: str
    generated_by: str


class SessionReportOut(Out):
    id: uuid.UUID
    client_id: uuid.UUID
    patient_id: uuid.UUID
    patient_name: str
    exercise_id: uuid.UUID
    exercise_code: str
    exercise_name: str
    week_no: int
    started_at: dt.datetime
    ended_at: dt.datetime
    minutes: int
    status: str
    reps_total: int
    reps_correct: int
    best_angle: Num | None
    target_angle: Num | None
    score: Num
    clinical_score: Num | None = Field(None, description="Physiotherapist only: model D's "
                                      "clinical score (KIMORE's scale, 10-50), a trial; null otherwise.")
    pain: int | None
    reps: list[RepOut]
    mistakes: list[MistakeCount]
    summary: SummaryOut | None
