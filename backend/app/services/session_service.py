"""Saving a finished exercise (session + reps + mistakes in one transaction), the pain score, and the session
report. The browser judges each rep with the exercise rules; the server checks that the numbers fit together,
works out the totals and the best angle itself, writes the plain-language summary, and checks the alert rules."""
import datetime as dt
import uuid
from collections import Counter

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.database import SessionLocal
from app.core.errors import AppError, not_found
from app.models import (
    Exercise,
    ExerciseError,
    ExerciseSession,
    PainLog,
    PatientProfile,
    Plan,
    PlanExercise,
    RepError,
    RepResult,
    SessionSummary,
    User,
)
from app.services import alert_service, auth_service, llm_summary
from app.services.common import TZ, error_texts, exercise_names, session_query, week_of
from app.services.exercise_service import error_ids_by_code

SUMMARY_VERSION = "summary-template-v1"
STOP_PAIN = 7


MIN_ANGLE = 20  # the app's MIN_ANGLE (live/engine/counter.ts): under it the pose was wrong, not the joint


def _best(peaks: list, direction: str | None):
    """The best peak of the session. A peak under MIN_ANGLE is a pose error (a real test saved 7° for an elbow,
    3 December 2026) and never counts as the best angle."""
    peaks = [p for p in peaks if p >= MIN_ANGLE]
    if not peaks or direction not in ("increase", "decrease"):
        return None
    return max(peaks) if direction == "increase" else min(peaks)


def _summaries(exercise: Exercise, names: dict, total: int, correct: int, best, target, top_error) -> dict:
    """The template summaries in both languages, from the numbers only: used when the language model is off or its
    text fails a check (llm_summary)."""
    en_name, ar_name = names["en"], names["ar"]
    en = [f"You finished {en_name.lower()}: {total} reps, {correct} correct."]
    ar = [f"أنهيت تمرين {ar_name}: {total} تكرارًا، منها {correct} صحيحًا."]
    if best is not None and target is not None:
        en.append(f"Your best angle was {best:.0f}°, with a target of {target:.0f}°.")
        ar.append(f"أفضل زاوية كانت {best:.0f}°، والهدف {target:.0f}°.")
    if top_error:
        en.append(f"Next time: {top_error['en']}")
        ar.append(f"في المرة القادمة: {top_error['ar']}")
    else:
        en.append("Every rep was good. Well done!")
        ar.append("كل التكرارات كانت جيدة. أحسنت!")
    en.append("If your pain goes up, tell your physiotherapist.")
    ar.append("إذا زاد الألم فأخبر أخصائي العلاج الطبيعي.")
    return {"en": " ".join(en), "ar": " ".join(ar)}


def new_session() -> Session:
    """A database session of its own, for work done after the answer is sent. Tests replace this function."""
    return SessionLocal()


def rewrite_summary(session_id: uuid.UUID, facts: dict, template: dict) -> None:
    """After the answer is sent: the language model's summary replaces the template when it passes the checks."""
    bodies, generated_by = llm_summary.write(facts, template, SUMMARY_VERSION)
    if generated_by == SUMMARY_VERSION:
        return
    with new_session() as db:
        for lang, body in bodies.items():
            row = db.get(SessionSummary, (session_id, lang))
            if row is not None:
                row.body, row.generated_by = body, generated_by
        db.commit()


def create_session(db: Session, patient: User, data, later=None) -> tuple[dict, bool]:
    """Returns (report, created). Sending the same client_id again returns the saved session unchanged.
    later(fn, *args): runs fn after the answer is sent (the router's background tasks); None skips the model."""
    if auth_service.needs_consent(db, patient):
        raise _no_consent()
    saved = _saved(db, patient, data.client_id)
    if saved is not None:
        return saved, False

    row = db.scalar(select(PlanExercise).join(Plan, Plan.id == PlanExercise.plan_id)
                    .where(PlanExercise.id == data.plan_exercise_id, Plan.patient_id == patient.id,
                           Plan.status == "active"))
    if row is None:
        raise not_found("Plan exercise")
    if data.ended_at > dt.datetime.now(dt.UTC) + dt.timedelta(minutes=5):
        raise AppError(422, "time_in_future", "The session ends in the future.")
    plan = db.get(Plan, row.plan_id)
    day = data.started_at.astimezone(TZ).date()
    if day < plan.start_date or row.week_no != week_of(plan, day):
        # Only the plan week the session falls in: a session sent for a later week would lock that week.
        raise AppError(422, "wrong_week", "This exercise is not in the plan for the day of the session.")
    if any(r.set_no > row.sets for r in data.reps):
        raise AppError(422, "too_many_sets", f"This exercise has {row.sets} sets.")
    exercise = db.get(Exercise, row.exercise_id)
    codes = error_ids_by_code(db, exercise.id)
    unknown = {m for r in data.reps for m in r.mistakes} - codes.keys()
    if unknown:
        raise AppError(422, "unknown_mistake", "Some mistake codes do not belong to this exercise.",
                       [{"field": "reps.mistakes", "message": code} for code in sorted(unknown)])

    direction = exercise.rules.get("direction")
    best = _best([r.peak_angle for r in data.reps], direction)
    session = ExerciseSession(id=uuid.uuid4(), client_id=data.client_id, plan_exercise_id=row.id,
                              started_at=data.started_at, ended_at=data.ended_at, status=data.status,
                              reps_total=len(data.reps), reps_correct=sum(r.is_correct for r in data.reps),
                              best_angle=best, score=data.score, avg_fps=data.avg_fps,
                              rules_version=data.rules_version, model_version=data.model_version,
                              clinical_score=data.clinical_score)
    for r in data.reps:
        rep = RepResult(set_no=r.set_no, rep_no=r.rep_no, start_angle=r.start_angle, peak_angle=r.peak_angle,
                        duration_ms=r.duration_ms, is_correct=r.is_correct, quality=r.quality,
                        ai_exercise=r.ai_exercise, ai_exercise_p=r.ai_exercise_p, confidence=r.confidence)
        rep.errors = [RepError(exercise_error_id=codes[m]) for m in dict.fromkeys(r.mistakes)]
        session.reps.append(rep)
    db.add(session)

    counts = Counter(m for r in data.reps for m in r.mistakes)
    texts = {lang: error_texts(db, lang) for lang in ("en", "ar")}
    # most frequent first: the label and the patient's advice of each mistake, in both languages
    ranked = [{"code": code, "reps": n, "label": {lang: texts[lang][codes[code]][0] for lang in texts},
               "advice": {lang: texts[lang][codes[code]][1] for lang in texts}} for code, n in counts.most_common()]
    top = ranked[0]["advice"] if ranked else None
    names = {lang: exercise_names(db, lang).get(exercise.id, exercise.code) for lang in ("en", "ar")}
    template = _summaries(exercise, names, session.reps_total, session.reps_correct, best, row.target_angle, top)
    facts = llm_summary.facts(names, data.status, session.reps_total, session.reps_correct, best, row.target_angle,
                              [{"en": f"{m['label']['en']}: {m['advice']['en']}",
                                "ar": f"{m['label']['ar']}: {m['advice']['ar']}", "reps": m["reps"]} for m in ranked])
    # The template first, so saving never waits for the language model; it rewrites the summary after the answer
    # is sent (rewrite_summary). A real test (3 December 2026) waited about 30 s on "Saving your results".
    for lang, body in template.items():
        db.add(SessionSummary(session_id=session.id, lang=lang, body=body, generated_by=SUMMARY_VERSION))
    if later is not None and llm_summary.enabled():
        later(rewrite_summary, session.id, facts, template)
    db.flush()
    alert_service.after_session(db, patient.id, session, exercise.code, direction)
    try:
        db.commit()
    except IntegrityError:
        # The same session sent twice at the same moment (a retry while the first try was still running).
        db.rollback()
        saved = _saved(db, patient, data.client_id)
        if saved is None:
            raise
        return saved, False
    return report(db, patient, session.id, patient.preferred_language), True


def _no_consent() -> AppError:
    return AppError(403, "consent_required", "Please give your consent on the welcome screen first.")


def _saved(db: Session, patient: User, client_id: uuid.UUID) -> dict | None:
    existing = db.scalar(select(ExerciseSession).where(ExerciseSession.client_id == client_id))
    if existing is None:
        return None
    if _patient_of(db, existing.id) != patient.id:
        raise AppError(409, "client_id_in_use", "This session id is already used.")
    return report(db, patient, existing.id, patient.preferred_language)


def _patient_of(db: Session, session_id: uuid.UUID) -> uuid.UUID | None:
    return db.scalar(session_query(Plan.patient_id).where(ExerciseSession.id == session_id))


def _can_see(db: Session, viewer: User, patient_id: uuid.UUID | None) -> bool:
    if patient_id is None:
        return False
    if viewer.role == "patient":
        return viewer.id == patient_id
    profile = db.get(PatientProfile, patient_id)
    return profile is not None and profile.therapist_id == viewer.id


def add_pain(db: Session, patient: User, session_id: uuid.UUID, pain: int, note: str | None) -> dict:
    session = db.get(ExerciseSession, session_id)
    if session is None or _patient_of(db, session_id) != patient.id:
        raise not_found("Session")
    if auth_service.needs_consent(db, patient):
        raise _no_consent()
    if db.get(PainLog, session_id) is not None:
        raise AppError(409, "pain_already_logged", "The pain score of this session is already saved.")
    db.add(PainLog(session_id=session_id, pain=pain, note=note))
    db.flush()
    raised = alert_service.after_pain(db, patient.id, session)
    db.commit()
    return {"pain": pain, "note": note, "stop_advised": pain >= STOP_PAIN, "alert_raised": raised}


def uses_ai_models(model_version: str | None) -> bool:
    """Sessions recorded with the AI models name their bundle ("... · models-2026-11-13"); before that, the app saved
    the rules' rep score as the quality, which must not be shown as the model's."""
    return bool(model_version) and "models-" in model_version


def report(db: Session, viewer: User, session_id: uuid.UUID, lang: str) -> dict:
    """The session report: for the patient who did it, or their physiotherapist (404 for anyone else)."""
    row = db.execute(session_query(ExerciseSession, PlanExercise, Plan.patient_id)
                     .where(ExerciseSession.id == session_id)
                     .options(selectinload(ExerciseSession.reps).selectinload(RepResult.errors))).first()
    if row is None or not _can_see(db, viewer, row.patient_id):
        raise not_found("Session")
    s, pe, patient_id = row
    exercise = db.get(Exercise, pe.exercise_id)
    texts = error_texts(db, lang)
    errors = {e.id: e for e in db.scalars(select(ExerciseError).where(ExerciseError.exercise_id == exercise.id))}
    counts: Counter = Counter()
    ai = uses_ai_models(s.model_version)
    for_therapist = ai and viewer.role == "therapist"          # models B and E: the physiotherapist only
    reps = []
    for i, r in enumerate(s.reps, start=1):
        labels = []
        for e in r.errors:
            counts[e.exercise_error_id] += 1
            labels.append(texts.get(e.exercise_error_id, (errors[e.exercise_error_id].code, ""))[0])
        reps.append({"rep": i, "set_no": r.set_no, "rep_no": r.rep_no, "start_angle": r.start_angle,
                     "peak_angle": r.peak_angle, "rom": r.rom, "duration_ms": r.duration_ms,
                     "is_correct": r.is_correct, "mistakes": labels, "quality": r.quality if ai else None,
                     "ai_exercise": r.ai_exercise if for_therapist else None,
                     "ai_exercise_p": r.ai_exercise_p if for_therapist else None,
                     "confidence": r.confidence if for_therapist else None})
    mistakes = [{"code": errors[eid].code, "label": texts.get(eid, (errors[eid].code, ""))[0],
                 "dimension": errors[eid].dimension, "count": n} for eid, n in counts.most_common()]
    summary = db.get(SessionSummary, (s.id, lang)) or db.get(SessionSummary, (s.id, "en"))
    pain = db.get(PainLog, s.id)
    patient = db.get(User, patient_id)
    return {"id": s.id, "client_id": s.client_id, "patient_id": patient_id, "patient_name": patient.full_name,
            "exercise_id": exercise.id, "exercise_code": exercise.code,
            "exercise_name": exercise_names(db, lang).get(exercise.id, exercise.code), "week_no": pe.week_no,
            "started_at": s.started_at, "ended_at": s.ended_at,
            "minutes": round((s.ended_at - s.started_at).total_seconds() / 60), "status": s.status,
            "reps_total": s.reps_total, "reps_correct": s.reps_correct, "best_angle": s.best_angle,
            "target_angle": pe.target_angle, "score": s.score,
            "clinical_score": s.clinical_score if for_therapist else None,
            "pain": pain.pain if pain else None, "reps": reps,
            "mistakes": mistakes,
            "summary": {"lang": summary.lang, "body": summary.body, "generated_by": summary.generated_by}
            if summary else None}
