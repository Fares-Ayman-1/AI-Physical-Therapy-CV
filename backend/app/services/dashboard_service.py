"""The physiotherapist's dashboard: KPIs, alerts needing attention, recent sessions and the most common mistakes."""
import datetime as dt

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import Exercise, ExerciseSession, PainLog, PatientProfile, Plan, PlanExercise, RepError, RepResult, User
from app.services import alert_service
from app.services.common import adherence_many, error_texts, exercise_names, local_date, session_query, today


def dashboard(db: Session, therapist: User, lang: str) -> dict:
    day = today()
    names = exercise_names(db, lang)
    patients = db.execute(select(PatientProfile.user_id, User.full_name, Plan)
                          .join(User, User.id == PatientProfile.user_id)
                          .outerjoin(Plan, (Plan.patient_id == PatientProfile.user_id) & (Plan.status == "active"))
                          .where(PatientProfile.therapist_id == therapist.id).order_by(User.full_name)).all()
    by_patient = adherence_many(db, {pid: plan for pid, _, plan in patients if plan is not None}, day)
    adherence = [{"patient_id": pid, "patient_name": name, "adherence": by_patient.get(pid)}
                 for pid, name, plan in patients if plan is not None]
    values = [a["adherence"] for a in adherence if a["adherence"] is not None]
    mine = session_query().where(Plan.patient_id.in_([p[0] for p in patients]))

    recent = db.execute(session_query(ExerciseSession, PlanExercise.exercise_id, Plan.patient_id, User.full_name,
                                      PainLog.pain)
                        .join(User, User.id == Plan.patient_id)
                        .join(PatientProfile, PatientProfile.user_id == Plan.patient_id)
                        .outerjoin(PainLog, PainLog.session_id == ExerciseSession.id)
                        .where(PatientProfile.therapist_id == therapist.id)
                        .order_by(ExerciseSession.started_at.desc()).limit(10)).all()
    attention, open_total = alert_service.list_alerts(db, therapist, "open", None, 5, 0)
    return {
        "active_patients": sum(1 for p in patients if p[2] is not None),
        "adherence": round(sum(values) / len(values)) if values else None,
        "sessions_today": db.scalar(select(func.count()).select_from(
            mine.where(local_date(ExerciseSession.started_at) == day).subquery())),
        "open_alerts": open_total,
        "attention": attention,
        "recent_sessions": [{"session_id": s.id, "patient_id": pid, "patient_name": name,
                             "exercise_name": names.get(eid, ""), "reps_total": s.reps_total,
                             "reps_correct": s.reps_correct, "score": s.score, "pain": pain,
                             "started_at": s.started_at} for s, eid, pid, name, pain in recent],
        "most_mistakes": _most_mistakes(db, therapist, day, names, lang),
        "adherence_by_patient": adherence,
    }


def _most_mistakes(db: Session, therapist: User, day: dt.date, names: dict, lang: str) -> list[dict]:
    """Per exercise, over the last 30 days: the share of reps with a mistake, and the most common mistake.
    Counted by the database (GROUP BY), not row by row."""
    mine = (session_query()
            .join(RepResult, RepResult.session_id == ExerciseSession.id)
            .join(PatientProfile, PatientProfile.user_id == Plan.patient_id)
            .where(PatientProfile.therapist_id == therapist.id,
                   local_date(ExerciseSession.started_at) > day - dt.timedelta(days=30)))
    totals = db.execute(mine.with_only_columns(PlanExercise.exercise_id, func.count(RepResult.id),
                                               func.sum(case((RepResult.is_correct, 0), else_=1)))
                        .group_by(PlanExercise.exercise_id)).all()
    if not totals:
        return []
    top: dict = {}
    for eid, error_id, _n in db.execute(
            mine.with_only_columns(PlanExercise.exercise_id, RepError.exercise_error_id, func.count().label("n"))
            .join(RepError, RepError.rep_result_id == RepResult.id)
            .group_by(PlanExercise.exercise_id, RepError.exercise_error_id)
            .order_by(PlanExercise.exercise_id, func.count().desc(), RepError.exercise_error_id)).all():
        top.setdefault(eid, error_id)  # rows come most frequent first within each exercise
    texts = error_texts(db, lang)
    codes = dict(db.execute(select(Exercise.id, Exercise.code).where(Exercise.id.in_([t[0] for t in totals]))).all())
    stats = [{"exercise_code": codes[eid], "exercise_name": names.get(eid, codes[eid]),
              "reps_with_mistakes": round(100 * wrong / total),
              "most_common": texts.get(top[eid], ("",))[0] if eid in top else None} for eid, total, wrong in totals]
    return sorted(stats, key=lambda s: -s["reps_with_mistakes"])
