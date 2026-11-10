"""The alert rules (examples, to be agreed with a physiotherapist). Each rule reads its thresholds from
alert_rules.params, and a patient has at most one open alert per rule. Alerts are database rows only, so they are
written in the same transaction as the session or pain score that triggered them."""
import datetime as dt
import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError, not_found
from app.models import Alert, AlertRule, ExerciseSession, PainLog, PatientProfile, Plan, PlanExercise, User
from app.services.common import TZ, local_date, session_query, today

log = logging.getLogger("app.alerts")


def _rule(db: Session, code: str) -> AlertRule | None:
    return db.scalar(select(AlertRule).where(AlertRule.code == code, AlertRule.is_active))


def _raise(db: Session, patient_id: uuid.UUID, rule: AlertRule, message: str,
           session_id: uuid.UUID | None = None) -> bool:
    """Open an alert unless one of this rule is already open for the patient. ON CONFLICT DO NOTHING: when two
    requests raise the same alert at once, one alert is kept and neither request fails."""
    added = db.scalar(insert(Alert).values(id=uuid.uuid4(), patient_id=patient_id, rule_id=rule.id,
                                           session_id=session_id, message=message)
                      .on_conflict_do_nothing(index_elements=[Alert.patient_id, Alert.rule_id],
                                              index_where=Alert.resolved_at.is_(None))
                      .returning(Alert.id))
    return added is not None


def after_pain(db: Session, patient_id: uuid.UUID, session: ExerciseSession) -> bool:
    """High pain: pain at or above min_pain in the last N sessions in a row."""
    rule = _rule(db, "high_pain")
    if rule is None:
        return False
    n, limit = rule.params["sessions_in_a_row"], rule.params["min_pain"]
    pains = db.scalars(session_query(PainLog.pain).join(PainLog, PainLog.session_id == ExerciseSession.id)
                       .where(Plan.patient_id == patient_id)
                       .order_by(ExerciseSession.started_at.desc()).limit(n)).all()
    if len(pains) == n and all(p >= limit for p in pains):
        shown = " and ".join(f"{p}/10" for p in reversed(pains))
        return _raise(db, patient_id, rule, f"Pain {shown} in {n} sessions in a row", session.id)
    return False


def after_session(db: Session, patient_id: uuid.UUID, session: ExerciseSession, exercise_code: str,
                  direction: str | None) -> list[str]:
    raised = []
    rule = _rule(db, "performance_drop")
    if rule is not None:
        day = session.started_at.astimezone(TZ).date()
        avg = db.scalar(session_query(func.avg(ExerciseSession.score))
                        .where(Plan.patient_id == patient_id, ExerciseSession.id != session.id,
                               local_date(ExerciseSession.started_at) >= day - dt.timedelta(days=7),
                               local_date(ExerciseSession.started_at) < day))
        if avg and float(session.score) < float(avg) * (1 - rule.params["drop_percent"] / 100):
            drop = round(100 * (1 - float(session.score) / float(avg)))
            if _raise(db, patient_id, rule, f"Score {session.score:.0f}%, {drop}% below last week's average "
                                            f"({exercise_code.replace('_', ' ')})", session.id):
                raised.append(rule.code)
    rule = _rule(db, "getting_worse")
    if rule is not None and direction in ("increase", "decrease") and session.best_angle is not None:
        n = rule.params["sessions_in_a_row"]
        bests = db.scalars(session_query(ExerciseSession.best_angle)
                           .where(Plan.patient_id == patient_id,
                                  PlanExercise.exercise_id == (select(PlanExercise.exercise_id)
                                                               .where(PlanExercise.id == session.plan_exercise_id)
                                                               .scalar_subquery()),
                                  ExerciseSession.best_angle.is_not(None))
                           .order_by(ExerciseSession.started_at.desc()).limit(n)).all()[::-1]
        worse = (lambda a, b: b < a) if direction == "increase" else (lambda a, b: b > a)
        if len(bests) == n and all(worse(a, b) for a, b in zip(bests, bests[1:], strict=False)):
            shown = ", ".join(f"{b:.0f}°" for b in bests)
            if _raise(db, patient_id, rule, f"Best angle went down in {n} sessions in a row: {shown} "
                                            f"({exercise_code.replace('_', ' ')})", session.id):
                raised.append(rule.code)
    return raised


def missed_sessions(db: Session, day: dt.date | None = None) -> int:
    """Daily job: patients with an active plan and no session for N days (calendar days, an example rule)."""
    rule = _rule(db, "missed_sessions")
    if rule is None:
        return 0
    day = day or today()
    n = rule.params["planned_days_missed"]
    count = 0
    plans = db.execute(select(Plan.patient_id, Plan.start_date).where(Plan.status == "active",
                                                                      Plan.start_date <= day)).all()
    last = dict(db.execute(session_query(Plan.patient_id, func.max(local_date(ExerciseSession.started_at)))
                           .where(Plan.patient_id.in_([p.patient_id for p in plans]))
                           .group_by(Plan.patient_id)).all())
    for patient_id, start in plans:
        before = start - dt.timedelta(days=1)
        since = max(last.get(patient_id) or before, before)
        if (day - since).days <= n:
            continue
        try:  # one patient's failure must not undo the alerts of the others
            if _raise(db, patient_id, rule, f"No session for {n} planned days"):
                count += 1
            db.commit()
        except Exception:
            db.rollback()
            log.exception("missed-sessions check failed for one patient")
    return count


# ---- the therapist's alert list -----------------------------------------------------------------------------------

def _out(a: Alert, rule: AlertRule, patient: str, resolver: str | None) -> dict:
    return {"id": a.id, "patient_id": a.patient_id, "patient_name": patient, "rule_code": rule.code,
            "rule_name": rule.name, "severity": rule.severity, "message": a.message, "session_id": a.session_id,
            "created_at": a.created_at, "resolved_at": a.resolved_at, "resolved_by_name": resolver,
            "resolution_note": a.resolution_note}


def list_alerts(db: Session, therapist: User, state: str, rule_code: str | None, limit: int, offset: int):
    resolver = User.__table__.alias("resolver")
    q = (select(Alert, AlertRule, User.full_name, resolver.c.full_name)
         .join(AlertRule, AlertRule.id == Alert.rule_id)
         .join(PatientProfile, PatientProfile.user_id == Alert.patient_id)
         .join(User, User.id == Alert.patient_id)
         .outerjoin(resolver, resolver.c.id == Alert.resolved_by)
         .where(PatientProfile.therapist_id == therapist.id))
    q = q.where(Alert.resolved_at.is_(None) if state == "open" else Alert.resolved_at.is_not(None))
    if rule_code:
        q = q.where(AlertRule.code == rule_code)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    order = ((AlertRule.severity == "high").desc(), Alert.created_at.desc()) if state == "open" \
        else (Alert.resolved_at.desc(),)
    rows = db.execute(q.order_by(*order).limit(limit).offset(offset)).all()
    return [_out(a, r, name, res) for a, r, name, res in rows], total


def resolve(db: Session, therapist: User, alert_id: uuid.UUID, note: str | None) -> dict:
    row = db.execute(select(Alert, AlertRule, User.full_name).join(AlertRule, AlertRule.id == Alert.rule_id)
                     .join(PatientProfile, PatientProfile.user_id == Alert.patient_id)
                     .join(User, User.id == Alert.patient_id)
                     .where(Alert.id == alert_id, PatientProfile.therapist_id == therapist.id)).first()
    if row is None:
        raise not_found("Alert")
    alert, rule, patient = row
    if alert.resolved_at is not None:
        raise AppError(409, "already_resolved", "This alert is already resolved.")
    alert.resolved_at, alert.resolved_by, alert.resolution_note = dt.datetime.now(dt.UTC), therapist.id, note
    db.commit()
    return _out(alert, rule, patient, therapist.full_name)


def list_rules(db: Session) -> list[AlertRule]:
    return list(db.scalars(select(AlertRule).order_by(AlertRule.severity, AlertRule.code)))

