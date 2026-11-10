"""Week-by-week plans: draft, edit, publish. A patient has at most one active plan; weeks that already have
sessions are locked, so the history always matches what was prescribed."""
import datetime as dt
import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError, not_found
from app.models import Exercise, ExerciseSession, Plan, PlanExercise, User
from app.services.common import exercise_names, owned_profile, today, week_of

ROW_FIELDS = ("side", "sets", "reps", "target_angle", "days_per_week", "rest_seconds", "progression_rule",
              "sort_order")


def _owned_plan(db: Session, therapist: User, plan_id: uuid.UUID) -> Plan:
    plan = db.scalar(select(Plan).where(Plan.id == plan_id).options(selectinload(Plan.exercises)))
    if plan is None:
        raise not_found("Plan")
    owned_profile(db, therapist, plan.patient_id)  # 404 when it is someone else's patient
    return plan


def locked_weeks(db: Session, plan_id: uuid.UUID) -> list[int]:
    return _locked(db, [plan_id]).get(plan_id, [])


def _locked(db: Session, plan_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[int]]:
    out: dict[uuid.UUID, list[int]] = {}
    for plan_id, week in db.execute(select(PlanExercise.plan_id, PlanExercise.week_no).distinct()
                                    .join(ExerciseSession, ExerciseSession.plan_exercise_id == PlanExercise.id)
                                    .where(PlanExercise.plan_id.in_(plan_ids))
                                    .order_by(PlanExercise.plan_id, PlanExercise.week_no)).all():
        out.setdefault(plan_id, []).append(week)
    return out


def plan_out(db: Session, plan: Plan, lang: str) -> dict:
    return plans_out(db, [plan], lang)[0]


def plans_out(db: Session, plans: list[Plan], lang: str) -> list[dict]:
    """Plans with their rows (exercise names in lang) and locked weeks: three queries for any number of plans."""
    if not plans:
        return []
    names = exercise_names(db, lang)
    exercises = {e.id: e for e in db.scalars(select(Exercise).where(
        Exercise.id.in_({r.exercise_id for p in plans for r in p.exercises})))}
    locked = _locked(db, [p.id for p in plans])
    day = today()
    out = []
    for plan in plans:
        rows = [{"id": r.id, "week_no": r.week_no, "exercise_id": r.exercise_id,
                 "exercise_code": exercises[r.exercise_id].code,
                 "exercise_name": names.get(r.exercise_id, exercises[r.exercise_id].code),
                 "camera_view": exercises[r.exercise_id].camera_view,
                 **{f: getattr(r, f) for f in ROW_FIELDS}} for r in plan.exercises]
        out.append({"id": plan.id, "patient_id": plan.patient_id, "status": plan.status,
                    "start_date": plan.start_date, "weeks": plan.weeks, "published_at": plan.published_at,
                    "current_week": week_of(plan, day), "locked_weeks": locked.get(plan.id, []), "rows": rows})
    return out


def _check_exercises(db: Session, data) -> None:
    ids = {r.exercise_id for r in data.rows}
    active = set(db.scalars(select(Exercise.id).where(Exercise.id.in_(ids), Exercise.is_active)))
    missing = ids - active
    if missing:
        raise AppError(422, "unknown_exercise", "Some exercises are not in the library.",
                       [{"field": "rows.exercise_id", "message": str(m)} for m in missing])


def list_plans(db: Session, therapist: User, patient_id: uuid.UUID, lang: str, limit: int, offset: int):
    owned_profile(db, therapist, patient_id)
    q = select(Plan).where(Plan.patient_id == patient_id).options(selectinload(Plan.exercises))
    total = db.scalar(select(func.count()).select_from(Plan).where(Plan.patient_id == patient_id))
    plans = db.scalars(q.order_by(Plan.created_at.desc(), Plan.id).limit(limit).offset(offset)).all()
    return plans_out(db, list(plans), lang), total


def create_plan(db: Session, therapist: User, patient_id: uuid.UUID, data, lang: str) -> dict:
    owned_profile(db, therapist, patient_id)
    _check_exercises(db, data)
    plan = Plan(patient_id=patient_id, created_by=therapist.id, start_date=data.start_date, weeks=data.weeks,
                status="draft")
    plan.exercises = [PlanExercise(exercise_id=r.exercise_id, week_no=r.week_no,
                                   **{f: getattr(r, f) for f in ROW_FIELDS}) for r in data.rows]
    db.add(plan)
    db.commit()
    return plan_out(db, plan, lang)


def get_plan(db: Session, therapist: User, plan_id: uuid.UUID, lang: str) -> dict:
    return plan_out(db, _owned_plan(db, therapist, plan_id), lang)


def update_plan(db: Session, therapist: User, plan_id: uuid.UUID, data, lang: str) -> dict:
    """Replace the plan's weeks. Locked weeks (with sessions) must be sent unchanged; the others are rewritten."""
    plan = _owned_plan(db, therapist, plan_id)
    if plan.status in ("completed", "archived"):
        raise AppError(409, "plan_closed", "A completed or archived plan cannot change.")
    _check_exercises(db, data)
    locked = set(locked_weeks(db, plan.id))
    if locked and data.start_date != plan.start_date:
        raise AppError(409, "week_locked", "The start date cannot change once sessions exist.")
    if locked and data.weeks < max(locked):
        raise AppError(409, "week_locked", f"Week {max(locked)} already has sessions.")

    def key(r):
        return (r.week_no, r.exercise_id, *(getattr(r, f) for f in ROW_FIELDS))

    for week in locked:
        before = sorted(key(r) for r in plan.exercises if r.week_no == week)
        after = sorted(key(r) for r in data.rows if r.week_no == week)
        if before != after:
            raise AppError(409, "week_locked", f"Week {week} already has sessions and cannot change.",
                           [{"field": "rows", "message": f"week {week} is locked"}])
    db.execute(delete(PlanExercise).where(PlanExercise.plan_id == plan.id, PlanExercise.week_no.not_in(locked)))
    for r in data.rows:
        if r.week_no not in locked:
            db.add(PlanExercise(plan_id=plan.id, exercise_id=r.exercise_id, week_no=r.week_no,
                                **{f: getattr(r, f) for f in ROW_FIELDS}))
    plan.start_date, plan.weeks = data.start_date, data.weeks
    db.commit()
    db.refresh(plan)
    return plan_out(db, _owned_plan(db, therapist, plan.id), lang)


def publish_plan(db: Session, therapist: User, plan_id: uuid.UUID, lang: str) -> dict:
    """Draft -> active. The patient's previous active plan, if any, becomes completed (one active plan)."""
    plan = _owned_plan(db, therapist, plan_id)
    if plan.status != "draft":
        raise AppError(409, "not_a_draft", "Only a draft plan can be published.")
    if not plan.exercises:
        raise AppError(409, "empty_plan", "Add at least one exercise before publishing.")
    previous = db.scalar(select(Plan).where(Plan.patient_id == plan.patient_id, Plan.status == "active"))
    if previous is not None:
        previous.status = "completed"
        db.flush()
    plan.status, plan.published_at = "active", dt.datetime.now(dt.UTC)
    db.commit()
    return plan_out(db, plan, lang)
