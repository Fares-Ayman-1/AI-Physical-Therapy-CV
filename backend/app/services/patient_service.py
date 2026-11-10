"""A physiotherapist's patients: list, add (with an e-mail invitation), view, edit, progress, sessions and notes.
Every function takes the therapist and only ever touches that therapist's own patients."""
import datetime as dt
import uuid
from collections import defaultdict

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, not_found
from app.models import (
    Alert,
    AlertRule,
    Exercise,
    ExerciseSession,
    PainLog,
    PatientProfile,
    Plan,
    PlanExercise,
    TherapistNote,
    User,
)
from app.services import auth_service
from app.services.common import (
    active_plan,
    adherence_many,
    exercise_names,
    local_date,
    owned_profile,
    session_query,
    today,
    week_of,
)


def _plan_brief(plan: Plan | None, day: dt.date) -> dict | None:
    return None if plan is None else {"id": plan.id, "week": week_of(plan, day), "weeks": plan.weeks,
                                      "start_date": plan.start_date}


def _summaries(db: Session, profiles: list[PatientProfile], day: dt.date) -> list[dict]:
    """The list row of each patient: plan week, adherence, recent accuracy and pain, open alerts and status.
    A fixed number of queries however many patients there are."""
    ids = [p.user_id for p in profiles]
    if not ids:
        return []
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids)))}
    plans = {pl.patient_id: pl for pl in db.scalars(select(Plan).where(Plan.patient_id.in_(ids),
                                                                       Plan.status == "active"))}
    adherence = adherence_many(db, plans, day)
    newest = func.row_number().over(partition_by=Plan.patient_id,
                                    order_by=ExerciseSession.started_at.desc()).label("n")
    ranked = (session_query(Plan.patient_id, ExerciseSession.started_at, ExerciseSession.score, PainLog.pain, newest)
              .outerjoin(PainLog, PainLog.session_id == ExerciseSession.id)
              .where(Plan.patient_id.in_(ids)).subquery())
    recent: dict[uuid.UUID, list] = defaultdict(list)
    for r in db.execute(select(ranked).where(ranked.c.n <= 3).order_by(ranked.c.patient_id, ranked.c.n)).all():
        recent[r.patient_id].append(r)
    alerts: dict[uuid.UUID, list[str]] = defaultdict(list)
    for patient_id, severity in db.execute(select(Alert.patient_id, AlertRule.severity)
                                           .join(AlertRule, AlertRule.id == Alert.rule_id)
                                           .where(Alert.patient_id.in_(ids), Alert.resolved_at.is_(None))).all():
        alerts[patient_id].append(severity)
    out = []
    for profile in profiles:
        pid = profile.user_id
        user, plan, rows, open_ = users[pid], plans.get(pid), recent[pid], alerts[pid]
        scores = [r.score for r in rows]
        pains = [r.pain for r in rows[:2] if r.pain is not None]
        status = ("alert" if "high" in open_ else "needs_attention" if open_ else "no_plan" if plan is None
                  else "on_track")
        out.append({"id": user.id, "full_name": user.full_name, "condition": profile.condition,
                    "affected_side": profile.affected_side, "plan": _plan_brief(plan, day),
                    "adherence": adherence.get(user.id),
                    "last_session_at": rows[0].started_at if rows else None,
                    "recent_accuracy": round(sum(scores) / len(scores), 1) if scores else None,
                    "recent_pain": round(sum(pains) / len(pains), 1) if pains else None,
                    "open_alerts": len(open_), "status": status, "invitation_pending": user.password_hash is None})
    return out


def list_patients(db: Session, therapist: User, search: str | None, limit: int, offset: int) -> tuple[list, int]:
    q = (select(PatientProfile).join(User, User.id == PatientProfile.user_id)
         .where(PatientProfile.therapist_id == therapist.id))
    if search:
        like = f"%{search.lower()}%"
        q = q.where(or_(func.lower(User.full_name).like(like), func.lower(PatientProfile.condition).like(like)))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    profiles = db.scalars(q.order_by(User.full_name, User.id).limit(limit).offset(offset)).all()
    return _summaries(db, list(profiles), today()), total


def get_patient(db: Session, therapist: User, patient_id: uuid.UUID) -> dict:
    profile = owned_profile(db, therapist, patient_id)
    user, day = profile.user, today()
    age = None
    if profile.date_of_birth:
        b = profile.date_of_birth
        age = day.year - b.year - ((day.month, day.day) < (b.month, b.day))
    return {**_summaries(db, [profile], day)[0], "email": user.email, "phone": profile.phone,
            "date_of_birth": profile.date_of_birth, "age": age, "preferred_language": user.preferred_language,
            "created_at": user.created_at}


def create_patient(db: Session, therapist: User, data) -> dict:
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise AppError(409, "email_in_use", "An account with this e-mail already exists.",
                       [{"field": "email", "message": "Already in use."}])
    user = User(id=uuid.uuid4(), email=email, role="patient", full_name=data.full_name,
                preferred_language=data.preferred_language)
    db.add(user)
    db.flush()
    db.add(PatientProfile(user_id=user.id, therapist_id=therapist.id, date_of_birth=data.date_of_birth,
                          phone=data.phone, condition=data.condition, affected_side=data.affected_side))
    raw = auth_service.create_link(db, user, "invitation", dt.timedelta(days=settings.invitation_days),
                                   created_by=therapist.id)
    db.commit()
    auth_service.send_invitation(user, therapist, raw)  # after the commit: no e-mail for a rolled-back patient
    return get_patient(db, therapist, user.id)


def update_patient(db: Session, therapist: User, patient_id: uuid.UUID, data) -> dict:
    profile = owned_profile(db, therapist, patient_id)
    changes = data.model_dump(exclude_unset=True)
    for field in ("full_name", "preferred_language"):
        if field in changes:
            setattr(profile.user, field, changes.pop(field))
    for field, value in changes.items():
        setattr(profile, field, value)
    db.commit()
    return get_patient(db, therapist, patient_id)


def resend_invitation(db: Session, therapist: User, patient_id: uuid.UUID) -> None:
    profile = owned_profile(db, therapist, patient_id)
    if profile.user.password_hash is not None:
        raise AppError(409, "already_joined", "This patient has already created a password.")
    raw = auth_service.create_link(db, profile.user, "invitation", dt.timedelta(days=settings.invitation_days),
                                   created_by=therapist.id)
    db.commit()
    auth_service.send_invitation(profile.user, therapist, raw)


# ---- progress and sessions (shared by the therapist's and the patient's views) ------------------------------------

def progress(db: Session, patient_id: uuid.UUID, lang: str) -> dict:
    plan = active_plan(db, patient_id)
    day = today()
    names = exercise_names(db, lang)
    rows = db.execute(
        session_query(PlanExercise.exercise_id, PlanExercise.week_no,
                                          func.max(PlanExercise.target_angle).label("target"),
                                          func.count(ExerciseSession.id).label("n"),
                                          func.max(ExerciseSession.best_angle).label("best_max"),
                                          func.min(ExerciseSession.best_angle).label("best_min"),
                                          func.round(func.avg(ExerciseSession.score), 1).label("score"),
                                          func.round(func.avg(PainLog.pain), 1).label("pain"))
        .outerjoin(PainLog, PainLog.session_id == ExerciseSession.id)
        .where(Plan.patient_id == patient_id, Plan.id == (plan.id if plan else None))
        .group_by(PlanExercise.exercise_id, PlanExercise.week_no)
        .order_by(PlanExercise.exercise_id, PlanExercise.week_no)).all()
    exercises: dict[uuid.UUID, dict] = {}
    for r in rows:
        ex = exercises.get(r.exercise_id)
        if ex is None:
            e = db.get(Exercise, r.exercise_id)
            direction = e.rules.get("direction")
            ex = exercises[r.exercise_id] = {"exercise_id": e.id, "code": e.code, "name": names.get(e.id, e.code),
                                             "direction": direction, "target_angle": r.target, "weeks": []}
        best = r.best_min if ex["direction"] == "decrease" else r.best_max
        ex["weeks"].append({"week_no": r.week_no, "best_angle": best, "avg_score": r.score, "avg_pain": r.pain,
                            "sessions": r.n})
        ex["target_angle"] = r.target
    done = sum(w["sessions"] for e in exercises.values() for w in e["weeks"])
    planned = 0
    if plan:
        current = week_of(plan, day)
        planned = db.scalar(select(func.coalesce(func.sum(PlanExercise.days_per_week), 0))
                            .where(PlanExercise.plan_id == plan.id, PlanExercise.week_no <= current))
    pain = db.scalar(session_query(func.round(func.avg(PainLog.pain), 1))
                     .join(PainLog, PainLog.session_id == ExerciseSession.id)
                     .where(Plan.patient_id == patient_id,
                            local_date(ExerciseSession.started_at) > day - dt.timedelta(days=28)))
    return {"plan": _plan_brief(plan, day), "sessions_done": done, "sessions_planned": planned,
            "average_pain": pain, "exercises": list(exercises.values())}


def list_sessions(db: Session, patient_id: uuid.UUID, lang: str, limit: int, offset: int) -> tuple[list, int]:
    names = exercise_names(db, lang)
    q = (session_query(ExerciseSession, PlanExercise, Exercise.code, PainLog.pain)
         .join(Exercise, Exercise.id == PlanExercise.exercise_id)
         .outerjoin(PainLog, PainLog.session_id == ExerciseSession.id)
         .where(Plan.patient_id == patient_id))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.execute(q.order_by(ExerciseSession.started_at.desc()).limit(limit).offset(offset)).all()
    return [{"id": s.id, "started_at": s.started_at, "exercise_code": code,
             "exercise_name": names.get(pe.exercise_id, code),
             "minutes": round((s.ended_at - s.started_at).total_seconds() / 60), "reps_total": s.reps_total,
             "reps_correct": s.reps_correct, "best_angle": s.best_angle, "target_angle": pe.target_angle,
             "score": s.score, "pain": pain} for s, pe, code, pain in rows], total


# ---- notes ---------------------------------------------------------------------------------------------------------

def list_notes(db: Session, therapist: User, patient_id: uuid.UUID, limit: int, offset: int) -> tuple[list, int]:
    owned_profile(db, therapist, patient_id)
    q = (select(TherapistNote, User.full_name).join(User, User.id == TherapistNote.author_id)
         .where(TherapistNote.patient_id == patient_id))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.execute(q.order_by(TherapistNote.created_at.desc()).limit(limit).offset(offset)).all()
    return [_note(n, name) for n, name in rows], total


def _note(n: TherapistNote, author: str) -> dict:
    return {"id": n.id, "body": n.body, "session_id": n.session_id, "author_name": author, "created_at": n.created_at}


def add_note(db: Session, therapist: User, patient_id: uuid.UUID, body: str, session_id: uuid.UUID | None) -> dict:
    owned_profile(db, therapist, patient_id)
    if session_id is not None:
        owner = db.scalar(session_query(Plan.patient_id).where(ExerciseSession.id == session_id))
        if owner != patient_id:
            raise not_found("Session")
    note = TherapistNote(patient_id=patient_id, author_id=therapist.id, session_id=session_id, body=body)
    db.add(note)
    db.commit()
    return _note(note, therapist.full_name)

