"""The physiotherapist's dashboard: KPIs, alerts needing attention, recent sessions and the most common mistakes."""
import datetime as dt
from collections import Counter, defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (Exercise, ExerciseSession, PainLog, PatientProfile, Plan, PlanExercise, RepError, RepResult,
                        User)
from app.services import alert_service
from app.services.common import adherence_7d, error_texts, exercise_names, local_date, session_query, today


def dashboard(db: Session, therapist: User, lang: str) -> dict:
    day = today()
    names = exercise_names(db, lang)
    patients = db.execute(select(PatientProfile.user_id, User.full_name, Plan)
                          .join(User, User.id == PatientProfile.user_id)
                          .outerjoin(Plan, (Plan.patient_id == PatientProfile.user_id) & (Plan.status == "active"))
                          .where(PatientProfile.therapist_id == therapist.id).order_by(User.full_name)).all()
    adherence = [{"patient_id": pid, "patient_name": name, "adherence": adherence_7d(db, pid, plan, day)}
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
    reps = db.execute(session_query(PlanExercise.exercise_id, RepResult.id, RepResult.is_correct)
                      .join(RepResult, RepResult.session_id == ExerciseSession.id)
                      .join(PatientProfile, PatientProfile.user_id == Plan.patient_id)
                      .where(PatientProfile.therapist_id == therapist.id,
                             local_date(ExerciseSession.started_at) > day - dt.timedelta(days=30))).all()
    total, wrong = Counter(), Counter()
    for eid, _, ok in reps:
        total[eid] += 1
        wrong[eid] += not ok
    errors = db.execute(session_query(PlanExercise.exercise_id, RepError.exercise_error_id)
                        .join(RepResult, RepResult.session_id == ExerciseSession.id)
                        .join(RepError, RepError.rep_result_id == RepResult.id)
                        .join(PatientProfile, PatientProfile.user_id == Plan.patient_id)
                        .where(PatientProfile.therapist_id == therapist.id,
                               local_date(ExerciseSession.started_at) > day - dt.timedelta(days=30))).all()
    by_exercise: dict = defaultdict(Counter)
    for eid, error_id in errors:
        by_exercise[eid][error_id] += 1
    texts = error_texts(db, lang)
    codes = dict(db.execute(select(Exercise.id, Exercise.code)).all())
    stats = [{"exercise_code": codes[eid], "exercise_name": names.get(eid, codes[eid]),
              "reps_with_mistakes": round(100 * wrong[eid] / total[eid]),
              "most_common": texts.get(by_exercise[eid].most_common(1)[0][0], ("",))[0]
              if by_exercise[eid] else None} for eid in total]
    return sorted(stats, key=lambda s: -s["reps_with_mistakes"])
