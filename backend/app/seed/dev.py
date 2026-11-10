"""Fictional sample data for development: the people and numbers of the UI designs (design/stitch/prompts.md).

The designs are set on Wednesday 28 October 2026; every date here is moved by the same number of days so that
"today" in the data is the day the seed runs. Never run this against a real database.
"""
import datetime as dt
import hashlib
import secrets
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Alert,
    AlertRule,
    AuthToken,
    Consent,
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
    TherapistNote,
    User,
)

CAIRO = ZoneInfo("Africa/Cairo")
ANCHOR = dt.date(2026, 10, 28)  # "today" in the designs
# Development only: every sample account signs in with this password.
DEV_PASSWORD = "physio-demo-2026"

# key: (e-mail name, role, full name, language)
PEOPLE = {
    "salma": ("salma.adel", "therapist", "Dr. Salma Adel", "en"),
    "karim": ("karim.nabil", "therapist", "Dr. Karim Nabil", "ar"),
    "ahmed": ("ahmed.mahmoud", "patient", "Ahmed Mahmoud", "en"),
    "mariam": ("mariam.fathy", "patient", "Mariam Fathy", "ar"),
    "omar": ("omar.said", "patient", "Omar Said", "ar"),
    "youssef": ("youssef.kamal", "patient", "Youssef Kamal", "en"),
    "laila": ("laila.mostafa", "patient", "Laila Mostafa", "ar"),
    "hana": ("hana.ibrahim", "patient", "Hana Ibrahim", "en"),
    "nour": ("nour.hassan", "patient", "Nour Hassan", "ar"),
}
# patient: (therapist, birth date, condition, side, voice speed, text size, reminder)
PROFILES = {
    "ahmed": ("salma", dt.date(1992, 3, 14), "ACL reconstruction", "right", "normal", "large", dt.time(18)),
    "mariam": ("salma", dt.date(1971, 6, 2), "Frozen shoulder", "left", "slow", "large", dt.time(17)),
    "omar": ("salma", dt.date(1958, 11, 20), "Knee replacement", "right", "slow", "extra_large", None),
    "youssef": ("salma", dt.date(1999, 1, 9), "Elbow, after a fracture", "right", "normal", "normal", dt.time(20)),
    "laila": ("salma", dt.date(1985, 8, 30), "Rotator cuff repair", "right", "normal", "normal", None),
    "hana": ("salma", dt.date(2001, 4, 17), "Ankle sprain", "right", "normal", "normal", dt.time(8)),
    "nour": ("karim", dt.date(1990, 12, 5), "Shoulder impingement", "left", "normal", "normal", None),
}
# patient: (start date in design time, weeks)
PLANS = {"ahmed": (dt.date(2026, 10, 7), 8), "mariam": (dt.date(2026, 10, 20), 6), "omar": (dt.date(2026, 9, 9), 10),
         "youssef": (dt.date(2026, 9, 23), 8), "laila": (dt.date(2026, 10, 14), 8),
         "hana": (dt.date(2026, 9, 30), 6), "nour": (dt.date(2026, 10, 14), 6)}
PROGRESSION = "Raise target by 5° when accuracy ≥ 85% for 3 sessions"
# (patient, exercise, side, sets, reps, target, days/week, rest, first week, last week, order)
PLAN_ROWS = [
    ("ahmed", "knee_extension", "right", 2, 10, 170, 5, 60, 1, 8, 1),
    ("ahmed", "squat", "right", 2, 10, 100, 5, 60, 3, 8, 2),
    ("ahmed", "sit_to_stand", "both", 2, 8, None, 3, 60, 3, 8, 3),
    ("mariam", "shoulder_abduction", "left", 2, 10, 150, 5, 60, 1, 6, 1),
    ("omar", "sit_to_stand", "both", 2, 8, None, 5, 90, 1, 10, 1),
    ("omar", "knee_extension", "right", 2, 10, 160, 5, 60, 1, 10, 2),
    ("youssef", "elbow_flexion", "right", 2, 10, 50, 5, 60, 1, 8, 1),
    ("laila", "shoulder_abduction", "right", 2, 8, 120, 4, 60, 1, 8, 1),
    ("hana", "sit_to_stand", "both", 2, 8, None, 3, 60, 1, 6, 1),
    ("nour", "shoulder_abduction", "left", 2, 10, 150, 5, 60, 1, 6, 1),
]
# (key, patient, exercise, started in design time, minutes, reps, correct, best angle, score, pain)
SESSIONS = [
    # Ahmed, knee extension (inner knee angle, 90° hanging, 180° straight): best 147° in week 1 -> 165° in
    # week 4 (target 170°)
    ("a1", "ahmed", "knee_extension", "2026-10-08 18:05", 9, 20, 13, 147, 72, 4),
    ("a2", "ahmed", "knee_extension", "2026-10-11 18:10", 9, 20, 14, 146, 74, 4),
    ("a3", "ahmed", "knee_extension", "2026-10-15 08:30", 10, 20, 15, 153, 78, 3),
    ("a4", "ahmed", "knee_extension", "2026-10-18 08:35", 10, 20, 15, 156, 80, 3),
    ("a5", "ahmed", "knee_extension", "2026-10-22 08:40", 10, 20, 16, 159, 83, 3),
    ("a6", "ahmed", "knee_extension", "2026-10-26 08:45", 10, 20, 16, 163, 86, 2),
    ("report", "ahmed", "knee_extension", "2026-10-28 08:42", 10, 20, 17, 165, 89, 3),  # the proposal's report
    ("a8", "ahmed", "squat", "2026-10-27 08:50", 9, 20, 16, 104, 84, 3),
    ("a9", "ahmed", "sit_to_stand", "2026-10-24 09:00", 6, 16, 15, None, 90, 2),
    ("h1", "hana", "sit_to_stand", "2026-10-28 08:10", 6, 16, 15, None, 93, 1),
    # Mariam: about 82% last week, 62% yesterday (performance drop)
    ("m1", "mariam", "shoulder_abduction", "2026-10-21 17:00", 8, 20, 16, 135, 80, 3),
    ("m2", "mariam", "shoulder_abduction", "2026-10-23 17:05", 8, 20, 16, 137, 82, 3),
    ("m3", "mariam", "shoulder_abduction", "2026-10-25 17:00", 8, 20, 17, 138, 83, 3),
    ("drop", "mariam", "shoulder_abduction", "2026-10-27 16:50", 8, 20, 12, 128, 62, 4),
    # Omar: pain 7 then 8 (high pain)
    ("o1", "omar", "sit_to_stand", "2026-10-26 10:00", 7, 16, 13, None, 80, 7),
    ("pain", "omar", "sit_to_stand", "2026-10-27 10:05", 7, 16, 13, None, 81, 8),
    # Youssef: best elbow angle 58°, 61°, 64° (target 50°, lower is better: getting worse)
    ("y1", "youssef", "elbow_flexion", "2026-10-24 19:00", 8, 20, 16, 58, 80, 2),
    ("y2", "youssef", "elbow_flexion", "2026-10-25 19:10", 8, 20, 16, 61, 78, 2),
    ("worse", "youssef", "elbow_flexion", "2026-10-26 19:05", 8, 20, 15, 64, 77, 2),
    # Laila: last session 4 days ago (missed sessions)
    ("l1", "laila", "shoulder_abduction", "2026-10-24 18:00", 7, 16, 13, 112, 80, 2),
    # Nour Hassan (Dr. Karim Nabil's patient)
    ("n1", "nour", "shoulder_abduction", "2026-10-27 18:00", 8, 20, 18, 145, 90, 1),
]
# The proposal's example session in full: reps 7 and 12 miss the target (below 160°), rep 15 is too fast;
# best 165°.
REPORT_PEAKS = [161, 162, 163, 164, 163, 164, 156, 165, 163, 164, 162, 158, 164, 163, 164, 163, 165, 164, 162, 163]
SUMMARY = {
    "en": "Great work today! You completed all 20 reps and 17 were correct. Your knee reached 165°, very close to "
          "your 170° target. Next time, straighten your knee fully at the top and move a bit more slowly. If your "
          "pain goes up, tell your physiotherapist.",
    "ar": "عمل رائع اليوم! أكملت التكرارات العشرين وكان 17 منها صحيحًا. وصلت ركبتك إلى 165°، قريبًا جدًا من هدفك "
          "170°. في المرة القادمة افرد ركبتك بالكامل في الأعلى وتحرّك أبطأ قليلًا. إذا زاد الألم فأخبر أخصائي العلاج "
          "الطبيعي.",
}
# (patient, rule, session key or None, message, created in design time, resolved in design time or None)
ALERTS = [
    ("omar", "high_pain", "pain", "Pain 7/10 and 8/10 in two sessions in a row (sit-to-stand)", "2026-10-27 10:13",
     None),
    ("laila", "missed_sessions", None, "No session for 3 planned days", "2026-10-28 06:00", None),
    ("mariam", "performance_drop", "drop", "Score 62%, 24% below last week's average (shoulder abduction)",
     "2026-10-27 16:59", None),
    ("youssef", "getting_worse", "worse",
     "Best elbow angle went down in 3 sessions in a row: 58°, 61°, 64° (target 50°)", "2026-10-26 19:14", None),
    ("hana", "missed_sessions", None, "No session for 3 planned days", "2026-10-12 06:00", "2026-10-12 11:20"),
]

DEV_TABLES = ["users", "patient_profiles", "auth_tokens", "refresh_tokens", "consents", "plans", "plan_exercises",
              "sessions", "rep_results", "rep_errors", "pain_logs", "session_summaries", "alerts", "therapist_notes"]


def _token_hash() -> str:
    return hashlib.sha256(secrets.token_bytes(32)).hexdigest()


def seed_dev(db: Session, today: dt.date | None = None, reset: bool = False) -> dict:
    if reset:
        db.execute(text(f"TRUNCATE {', '.join(DEV_TABLES)} CASCADE"))
    elif db.scalar(select(User.id).limit(1)):
        raise RuntimeError("The database already has users. Run with --reset to replace the sample data.")

    shift = (today or dt.datetime.now(CAIRO).date()) - ANCHOR

    def day(d: dt.date) -> dt.date:
        return d + shift

    def moment(s: str) -> dt.datetime:
        return dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=CAIRO) + shift

    exercises = {e.code: e for e in db.scalars(select(Exercise))}
    if not exercises:
        raise RuntimeError("Load the exercise library first (scripts/seed_reference.py).")
    errors = {(e.exercise_id, e.code): e.id for e in db.scalars(select(ExerciseError))}
    rules = {r.code: r.id for r in db.scalars(select(AlertRule))}
    password = hash_password(DEV_PASSWORD)
    created = moment("2026-09-01 09:00")

    users = {}
    for key, (name, role, full_name, lang) in PEOPLE.items():
        users[key] = User(id=uuid.uuid4(), email=f"{name}@example.com", password_hash=password, role=role,
                          full_name=full_name, preferred_language=lang, email_verified_at=created)
        db.add(users[key])
    db.flush()
    for key, (therapist, born, condition, side, speed, size, reminder) in PROFILES.items():
        db.add(PatientProfile(user_id=users[key].id, therapist_id=users[therapist].id, date_of_birth=born,
                              condition=condition, affected_side=side, voice_speed=speed, text_size=size,
                              reminder_time=reminder))
        db.add(AuthToken(user_id=users[key].id, purpose="invitation", token_hash=_token_hash(), created_at=created,
                         created_by=users[therapist].id, expires_at=created + dt.timedelta(days=7),
                         used_at=created + dt.timedelta(hours=2)))
        for consent_type in ("data_sharing", "privacy_notice"):
            db.add(Consent(user_id=users[key].id, consent_type=consent_type, notice_version="2026-10",
                           accepted_at=created + dt.timedelta(hours=2)))
    db.flush()

    plans = {}
    for key, (start, weeks) in PLANS.items():
        plans[key] = Plan(patient_id=users[key].id, created_by=users[PROFILES[key][0]].id, start_date=day(start),
                          weeks=weeks, status="active", published_at=moment(f"{start - dt.timedelta(days=1)} 18:00"))
        db.add(plans[key])
    db.flush()
    plan_rows = {}
    for key, code, side, sets, reps, target, days, rest, first, last, order in PLAN_ROWS:
        for week in range(first, last + 1):
            row = PlanExercise(plan_id=plans[key].id, week_no=week, exercise_id=exercises[code].id, side=side,
                               sets=sets, reps=reps, target_angle=target, days_per_week=days, rest_seconds=rest,
                               progression_rule=PROGRESSION if target else None, sort_order=order)
            db.add(row)
            plan_rows[(key, code, week)] = row
    db.flush()

    sessions = {}
    for key, patient, code, started, minutes, reps, correct, best, score, pain in SESSIONS:
        start = moment(started)
        week = (start.date() - plans[patient].start_date).days // 7 + 1
        row = plan_rows[(patient, code, week)]
        s = ExerciseSession(client_id=uuid.uuid4(), plan_exercise_id=row.id, started_at=start,
                            ended_at=start + dt.timedelta(minutes=minutes), reps_total=reps, reps_correct=correct,
                            best_angle=best, score=score, avg_fps=24 + len(sessions) % 5,
                            rules_version=exercises[code].rules_version,
                            received_at=start + dt.timedelta(minutes=minutes, seconds=5))
        s.pain_log = PainLog(pain=pain, note="Knee hurts when standing up." if pain >= 7 else None,
                             logged_at=start + dt.timedelta(minutes=minutes + 1))
        ex = exercises[code]
        _add_reps(s, ex, row.reps, errors, key == "report", key == "drop")
        db.add(s)
        sessions[key] = s
    db.flush()

    report = sessions["report"]
    for lang, body in SUMMARY.items():
        db.add(SessionSummary(session_id=report.id, lang=lang, body=body, generated_by="summary-template-v1",
                              generated_at=report.ended_at + dt.timedelta(minutes=1)))
    for patient, rule, session_key, message, at, resolved in ALERTS:
        db.add(Alert(patient_id=users[patient].id, rule_id=rules[rule],
                     session_id=sessions[session_key].id if session_key else None, message=message,
                     created_at=moment(at), resolved_at=moment(resolved) if resolved else None,
                     resolved_by=users["salma"].id if resolved else None,
                     resolution_note="Patient was travelling; plan continues." if resolved else None))
    db.add(TherapistNote(patient_id=users["ahmed"].id, author_id=users["salma"].id, session_id=report.id,
                         body="Good progress. Watch for full extension at the top; keep the target at 170° this week.",
                         created_at=moment("2026-10-28 11:00")))
    db.commit()
    return {"users": len(users), "plans": len(plans), "plan_rows": len(plan_rows), "sessions": len(sessions)}


def _add_reps(session: ExerciseSession, ex: Exercise, reps_per_set: int, errors: dict,
              is_report: bool, is_drop: bool) -> None:
    """Repetitions whose counts and best angle match the session. Wrong reps are spread over the sets; every third
    wrong rep is "too fast", the others miss the target."""
    rest = ex.rules.get("rest_angle", 0)
    increase = ex.rules.get("direction") == "increase"
    total, wrong_total = session.reps_total, session.reps_total - session.reps_correct
    best_done = False
    for k in range(1, total + 1):
        set_no, rep_no = (k - 1) // reps_per_set + 1, (k - 1) % reps_per_set + 1
        if is_report:
            peak, wrong = REPORT_PEAKS[k - 1], k in (7, 12, 15)
            too_fast, duration = k == 15, 900 if k == 15 else 2300 + (k % 5) * 100
            start = rest + k % 3
        else:
            wrong_no = (k * 7) % total + 1      # 7 and the rep counts used here share no factor: a permutation
            wrong = (k * 7) % total < wrong_total
            too_fast = wrong and wrong_no % 3 == 0
            missed = wrong and not too_fast
            base = float(session.best_angle) if session.best_angle is not None else 170.0
            step = (k % 4) + (8 if missed else 0)
            peak = base - step if increase else base + step
            if not wrong and not best_done and session.best_angle is not None:
                peak, best_done = base, True     # one rep reaches the best angle exactly
            duration = 900 if too_fast else 2300 + (k % 5) * 100
            start = rest
        r = RepResult(set_no=set_no, rep_no=rep_no, start_angle=start, peak_angle=peak, duration_ms=duration,
                      is_correct=not wrong)
        if wrong:
            code = "too_fast" if too_fast else "incomplete_rom"
            r.errors.append(RepError(exercise_error_id=errors[(ex.id, code)]))
            if is_drop:  # Mariam's drop: most wrong reps were "leaning sideways"
                r.errors.append(RepError(exercise_error_id=errors[(ex.id, "trunk_lean")]))
        session.reps.append(r)
