"""The database's own rules (ported from the DEPI checks.sql): each test tries to write bad data and passes only
if PostgreSQL refuses it, with the expected kind of error."""
import datetime as dt
import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.models import (
    Alert,
    AlertRule,
    Exercise,
    ExerciseSession,
    PainLog,
    PatientProfile,
    Plan,
    PlanExercise,
    RepResult,
    User,
)

CHECK, UNIQUE, FOREIGN_KEY, RESTRICT, GENERATED = "23514", "23505", "23503", "23001", "428C9"
NOW = dt.datetime(2026, 11, 7, 9, 0, tzinfo=dt.UTC)


def rejects(db, sql: str, sqlstate: str | tuple[str, ...], **params) -> None:
    """Run one statement in a savepoint and expect PostgreSQL to refuse it with the given SQLSTATE(s)."""
    with pytest.raises(DBAPIError) as err:
        with db.begin_nested():
            db.execute(text(sql), params)
    expected = (sqlstate,) if isinstance(sqlstate, str) else sqlstate
    assert err.value.orig.sqlstate in expected, err.value.orig


@pytest.fixture
def w(db):
    """A small world: two physiotherapists, one patient with an active plan, one session with a rep and an alert."""
    therapist = User(email="t1@example.com", role="therapist", full_name="T One", preferred_language="en")
    other = User(email="t2@example.com", role="therapist", full_name="T Two", preferred_language="ar")
    patient = User(email="p1@example.com", role="patient", full_name="P One", preferred_language="en")
    db.add_all([therapist, other, patient])
    db.flush()
    db.add(PatientProfile(user_id=patient.id, therapist_id=therapist.id, condition="Test", affected_side="right"))
    knee = db.scalar(select(Exercise).where(Exercise.code == "knee_extension"))
    plan = Plan(patient_id=patient.id, created_by=therapist.id, start_date=NOW.date(), weeks=4, status="active",
                published_at=NOW)
    db.add(plan)
    db.flush()
    row = PlanExercise(plan_id=plan.id, week_no=1, exercise_id=knee.id, side="right", sets=2, reps=10,
                       target_angle=110, days_per_week=5)
    db.add(row)
    db.flush()
    session = ExerciseSession(client_id=uuid.uuid4(), plan_exercise_id=row.id, started_at=NOW,
                              ended_at=NOW + dt.timedelta(minutes=10), reps_total=1, reps_correct=1, best_angle=105,
                              score=90, rules_version=1)
    session.reps.append(RepResult(set_no=1, rep_no=1, start_angle=2, peak_angle=105, duration_ms=2400,
                                  is_correct=True))
    session.pain_log = PainLog(pain=3)
    db.add(session)
    rule = db.scalar(select(AlertRule).where(AlertRule.code == "high_pain"))
    db.add(Alert(patient_id=patient.id, rule_id=rule.id, session_id=session.id, message="test"))
    db.flush()
    return {"therapist": therapist, "other": other, "patient": patient, "plan": plan, "session": session,
            "rule": rule, "knee": knee}


def test_pain_must_be_0_to_10(db, w):
    rejects(db, "update pain_logs set pain = 11 where session_id = :s", CHECK, s=w["session"].id)


def test_one_pain_score_per_session(db, w):
    rejects(db, "insert into pain_logs (session_id, pain) values (:s, 2)", UNIQUE, s=w["session"].id)


def test_only_a_physiotherapist_can_be_the_treating_therapist(db, w):
    new = User(email="p2@example.com", role="patient", full_name="P Two", preferred_language="en")
    db.add(new)
    db.flush()
    rejects(db, "insert into patient_profiles (user_id, therapist_id, condition, affected_side) "
                "values (:u, :t, 'x', 'left')", FOREIGN_KEY, u=new.id, t=w["patient"].id)


def test_a_patient_profile_needs_a_patient(db, w):
    rejects(db, "insert into patient_profiles (user_id, therapist_id, condition, affected_side) "
                "values (:u, :t, 'x', 'left')", FOREIGN_KEY, u=w["other"].id, t=w["therapist"].id)


def test_emails_are_saved_in_lower_case_and_once(db, w):
    insert = ("insert into users (email, role, full_name, preferred_language) "
              "values (:e, 'patient', 'Copy', 'en')")
    rejects(db, insert, CHECK, e="P1@EXAMPLE.COM")
    rejects(db, insert, UNIQUE, e="p1@example.com")


def test_one_active_plan_per_patient(db, w):
    rejects(db, "insert into plans (patient_id, created_by, start_date, weeks, status, published_at) "
                "values (:p, :t, current_date, 4, 'active', now())", UNIQUE,
            p=w["patient"].id, t=w["therapist"].id)


def test_an_active_or_completed_plan_must_have_been_published(db, w):
    rejects(db, "insert into plans (patient_id, created_by, start_date, weeks, status) "
                "values (:p, :t, current_date, 4, 'completed')", CHECK, p=w["patient"].id, t=w["therapist"].id)


def test_a_repetition_is_stored_once(db, w):
    rejects(db, "insert into rep_results (session_id, set_no, rep_no, start_angle, peak_angle, duration_ms, "
                "is_correct) values (:s, 1, 1, 2, 104, 2400, true)", UNIQUE, s=w["session"].id)


def test_angles_stay_between_0_and_180(db, w):
    rejects(db, "insert into rep_results (session_id, set_no, rep_no, start_angle, peak_angle, duration_ms, "
                "is_correct) values (:s, 3, 1, 2, 200, 2400, true)", CHECK, s=w["session"].id)


def test_correct_reps_cannot_exceed_the_total(db, w):
    rejects(db, "update sessions set reps_correct = 21 where id = :s", CHECK, s=w["session"].id)


def test_a_session_sent_twice_is_saved_once(db, w):
    s = w["session"]
    rejects(db, "insert into sessions (client_id, plan_exercise_id, started_at, ended_at, reps_total, reps_correct, "
                "score, rules_version) values (:c, :pe, now(), now(), 1, 1, 90, 1)", UNIQUE,
            c=s.client_id, pe=s.plan_exercise_id)


def test_one_open_alert_per_patient_and_rule(db, w):
    rejects(db, "insert into alerts (patient_id, rule_id, message) values (:p, :r, 'again')", UNIQUE,
            p=w["patient"].id, r=w["rule"].id)


def test_range_of_motion_is_computed_never_typed_in(db, w):
    rejects(db, "update rep_results set rom = 10 where session_id = :s", GENERATED, s=w["session"].id)
    assert db.scalar(select(RepResult.rom).where(RepResult.session_id == w["session"].id)) == 103


def test_an_exercise_used_by_a_plan_cannot_be_deleted(db, w):
    # PostgreSQL 16 reports a blocked ON DELETE RESTRICT as a foreign-key violation; newer versions as 23001
    rejects(db, "delete from exercises where id = :e", (RESTRICT, FOREIGN_KEY), e=w["knee"].id)


def test_an_open_alert_has_no_resolver(db, w):
    rejects(db, "update alerts set resolved_by = :t where patient_id = :p", CHECK,
            t=w["therapist"].id, p=w["patient"].id)
