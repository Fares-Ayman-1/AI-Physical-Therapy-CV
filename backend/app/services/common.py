"""Helpers shared by the services: local dates, plan weeks, ownership checks, adherence and texts per language."""
import datetime as dt
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import not_found
from app.models import (
    ExerciseErrorTranslation,
    ExerciseSession,
    ExerciseTranslation,
    PatientProfile,
    Plan,
    PlanExercise,
    User,
)

TZ = ZoneInfo(settings.time_zone)


def today() -> dt.date:
    return dt.datetime.now(TZ).date()


def local_date(column):
    """SQL: the local calendar day of a timestamptz column."""
    return func.date(func.timezone(settings.time_zone, column))


def week_of(plan: Plan, day: dt.date) -> int:
    """The plan week a day falls in (week 1 starts on start_date); clipped to the plan length."""
    return max(1, min(plan.weeks, (day - plan.start_date).days // 7 + 1))


def lang_of(user: User, lang: str | None) -> str:
    return lang or user.preferred_language


def owned_profile(db: Session, therapist: User, patient_id: uuid.UUID) -> PatientProfile:
    """A therapist's own patient, or 404 (the same answer as for a patient that does not exist)."""
    profile = db.get(PatientProfile, patient_id)
    if profile is None or profile.therapist_id != therapist.id:
        raise not_found("Patient")
    return profile


def active_plan(db: Session, patient_id: uuid.UUID) -> Plan | None:
    return db.scalar(select(Plan).where(Plan.patient_id == patient_id, Plan.status == "active"))


def exercise_names(db: Session, lang: str) -> dict[uuid.UUID, str]:
    rows = db.execute(select(ExerciseTranslation.exercise_id, ExerciseTranslation.name)
                      .where(ExerciseTranslation.lang == lang)).all()
    return dict(rows)


def error_texts(db: Session, lang: str) -> dict[uuid.UUID, tuple[str, str]]:
    rows = db.execute(select(ExerciseErrorTranslation.exercise_error_id, ExerciseErrorTranslation.label,
                             ExerciseErrorTranslation.message).where(ExerciseErrorTranslation.lang == lang)).all()
    return {r[0]: (r[1], r[2]) for r in rows}


def session_query(*columns):
    """SELECT columns FROM sessions joined to their plan row and plan, for filtering by patient."""
    return (select(*(columns or (ExerciseSession,))).select_from(ExerciseSession)
            .join(PlanExercise, PlanExercise.id == ExerciseSession.plan_exercise_id)
            .join(Plan, Plan.id == PlanExercise.plan_id))


def adherence_7d(db: Session, patient_id: uuid.UUID, plan: Plan | None,
                 day: dt.date | None = None) -> int | None:
    """Days with a session in the last 7 days, as a share of the planned days per week (0-100)."""
    return adherence_many(db, {patient_id: plan} if plan else {}, day).get(patient_id)


def adherence_many(db: Session, plans: dict[uuid.UUID, Plan],
                   day: dt.date | None = None) -> dict[uuid.UUID, int | None]:
    """adherence_7d for many patients at once ({patient_id: active plan}), in two queries."""
    if not plans:
        return {}
    day = day or today()
    planned = {(plan_id, week): n for plan_id, week, n in db.execute(
        select(PlanExercise.plan_id, PlanExercise.week_no, func.max(PlanExercise.days_per_week))
        .where(PlanExercise.plan_id.in_([p.id for p in plans.values()]))
        .group_by(PlanExercise.plan_id, PlanExercise.week_no)).all()}
    done = dict(db.execute(
        select(Plan.patient_id, func.count(func.distinct(local_date(ExerciseSession.started_at))))
        .select_from(ExerciseSession)
        .join(PlanExercise, PlanExercise.id == ExerciseSession.plan_exercise_id)
        .join(Plan, Plan.id == PlanExercise.plan_id)
        .where(Plan.patient_id.in_(list(plans)),
               local_date(ExerciseSession.started_at) > day - dt.timedelta(days=7),
               local_date(ExerciseSession.started_at) <= day)
        .group_by(Plan.patient_id)).all())
    out: dict[uuid.UUID, int | None] = {}
    for patient_id, plan in plans.items():
        n = planned.get((plan.id, week_of(plan, day)))
        out[patient_id] = min(100, round(100 * done.get(patient_id, 0) / n)) if n else None
    return out
