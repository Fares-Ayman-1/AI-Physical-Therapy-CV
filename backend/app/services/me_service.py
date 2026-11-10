"""The patient's own views: today's exercises, settings and consent. Everything is scoped to the caller."""
import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.models import Consent, Exercise, ExerciseSession, PainLog, PatientProfile, Plan, PlanExercise, User
from app.services.auth_service import CONSENT_VERSION
from app.services.common import active_plan, exercise_names, local_date, session_query, today, week_of
from app.services.plan_service import plan_out


def _profile(db: Session, patient: User) -> PatientProfile:
    profile = db.get(PatientProfile, patient.id)
    if profile is None:
        raise not_found("Patient profile")
    return profile


def today_view(db: Session, patient: User, lang: str) -> dict:
    profile = _profile(db, patient)
    day = today()
    plan = active_plan(db, patient.id)
    names = exercise_names(db, lang)
    out = {"date": day, "therapist_name": profile.therapist.full_name, "condition": profile.condition,
           "affected_side": profile.affected_side, "plan_id": None, "week": None, "weeks": None, "days_done": 0,
           "days_planned": 0, "exercises": [], "last_session": None}
    if plan is not None and plan.start_date <= day:
        week = week_of(plan, day)
        week_start = plan.start_date + dt.timedelta(days=7 * (week - 1))
        rows = db.execute(select(PlanExercise, Exercise).join(Exercise, Exercise.id == PlanExercise.exercise_id)
                          .where(PlanExercise.plan_id == plan.id, PlanExercise.week_no == week)
                          .order_by(PlanExercise.sort_order, Exercise.code)).all()
        done = {pe_id: (sid, score) for pe_id, sid, score in db.execute(
            session_query(ExerciseSession.plan_exercise_id, ExerciseSession.id, ExerciseSession.score)
            .where(PlanExercise.plan_id == plan.id, local_date(ExerciseSession.started_at) == day)
            .order_by(ExerciseSession.started_at)).all()}
        out.update(plan_id=plan.id, week=week, weeks=plan.weeks,
                   days_planned=max((pe.days_per_week for pe, _ in rows), default=0),
                   days_done=db.scalar(session_query(func.count(func.distinct(local_date(ExerciseSession.started_at))))
                                       .where(PlanExercise.plan_id == plan.id,
                                              local_date(ExerciseSession.started_at) >= week_start,
                                              local_date(ExerciseSession.started_at) <= day)))
        out["exercises"] = [{"plan_exercise_id": pe.id, "exercise_id": ex.id, "exercise_code": ex.code,
                             "exercise_name": names.get(ex.id, ex.code), "camera_view": ex.camera_view,
                             "side": pe.side, "sets": pe.sets, "reps": pe.reps, "target_angle": pe.target_angle,
                             "rest_seconds": pe.rest_seconds,
                             "done_today": {"session_id": done[pe.id][0], "score": done[pe.id][1]}
                             if pe.id in done else None} for pe, ex in rows]
    last = db.execute(session_query(ExerciseSession, PlanExercise.exercise_id, PainLog.pain)
                      .outerjoin(PainLog, PainLog.session_id == ExerciseSession.id)
                      .where(Plan.patient_id == patient.id)
                      .order_by(ExerciseSession.started_at.desc()).limit(1)).first()
    if last is not None:
        s, exercise_id, pain = last
        out["last_session"] = {"id": s.id, "exercise_name": names.get(exercise_id, ""), "started_at": s.started_at,
                               "reps_total": s.reps_total, "reps_correct": s.reps_correct, "pain": pain}
    return out


def my_plan(db: Session, patient: User, lang: str) -> dict:
    plan = active_plan(db, patient.id)
    if plan is None:
        raise not_found("Active plan")
    return plan_out(db, plan, lang)


def get_settings(db: Session, patient: User) -> dict:
    profile = _profile(db, patient)
    return {"preferred_language": patient.preferred_language, "voice_enabled": profile.voice_enabled,
            "voice_speed": profile.voice_speed, "text_size": profile.text_size,
            "reminder_time": profile.reminder_time}


def update_settings(db: Session, patient: User, data) -> dict:
    profile = _profile(db, patient)
    changes = data.model_dump(exclude_unset=True)
    language = changes.pop("preferred_language", None)
    if language is not None:
        patient.preferred_language = language
    for field, value in changes.items():
        if value is None and field != "reminder_time":
            continue  # only the reminder can be cleared
        setattr(profile, field, value)
    db.commit()
    return get_settings(db, patient)


def give_consent(db: Session, patient: User) -> None:
    for kind in ("data_sharing", "privacy_notice"):
        exists = db.scalar(select(Consent.id).where(Consent.user_id == patient.id, Consent.consent_type == kind,
                                                    Consent.notice_version == CONSENT_VERSION))
        if exists is None:
            db.add(Consent(user_id=patient.id, consent_type=kind, notice_version=CONSENT_VERSION))
    db.commit()
