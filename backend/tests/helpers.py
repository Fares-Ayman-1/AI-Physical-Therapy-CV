"""Small helpers for the API tests: accounts, logins, plans and sessions built through the real endpoints."""
import datetime as dt
import re
import uuid

from sqlalchemy import select

from app.core.security import hash_password
from app.integrations.email_client import get_email_client
from app.models import Exercise, User

PASSWORD = "a-good-test-password"


def last_token(to: str) -> str:
    """The token of the newest e-mail link sent to this address."""
    for email in reversed(get_email_client().sent):
        if email.to == to:
            return re.search(r"token=([\w-]+)", email.body).group(1)
    raise AssertionError(f"no e-mail to {to}")


def therapist(db, client, name: str = "Dr. Test") -> dict:
    """A verified physiotherapist, signed in. Returns {"user", "headers"}."""
    email = f"{uuid.uuid4().hex[:8]}@clinic.example.com"
    user = User(email=email, password_hash=hash_password(PASSWORD), role="therapist", full_name=name,
                preferred_language="en", email_verified_at=dt.datetime.now(dt.UTC))
    db.add(user)
    db.flush()
    return {"user": user, "headers": login(client, email)}


def login(client, email: str, password: str = PASSWORD) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.json()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def patient(client, t: dict, name: str = "Pat Test") -> dict:
    """A patient added by therapist t, who accepted the invitation and gave consent. Returns {"id", "headers"}."""
    email = f"{uuid.uuid4().hex[:8]}@home.example.com"
    r = client.post("/api/v1/patients", headers=t["headers"], json={
        "full_name": name, "email": email, "condition": "ACL reconstruction", "affected_side": "right",
        "preferred_language": "en"})
    assert r.status_code == 201, r.json()
    r2 = client.post("/api/v1/auth/accept-invitation", json={"token": last_token(email), "password": PASSWORD})
    assert r2.status_code == 200, r2.json()
    headers = {"Authorization": f"Bearer {r2.json()['access_token']}"}
    client.post("/api/v1/me/consents", headers=headers, json={"data_sharing": True, "privacy_notice": True})
    return {"id": r.json()["id"], "email": email, "headers": headers}


def exercise_id(db, code: str) -> str:
    return str(db.scalar(select(Exercise.id).where(Exercise.code == code)))


def active_plan(client, db, t: dict, p: dict, codes=("knee_extension",), weeks: int = 2,
                start: dt.date | None = None) -> dict:
    """A published plan for patient p with the given exercises in every week. It started 3 days ago, so sessions
    of the last 3 days are still in week 1."""
    start = start or dt.date.today() - dt.timedelta(days=3)
    rows = [{"week_no": w, "exercise_id": exercise_id(db, c), "side": "right", "sets": 2, "reps": 10,
             "target_angle": 170 if c == "knee_extension" else None, "days_per_week": 5, "sort_order": i + 1}
            for w in range(1, weeks + 1) for i, c in enumerate(codes)]
    r = client.post(f"/api/v1/patients/{p['id']}/plans", headers=t["headers"],
                    json={"start_date": start.isoformat(), "weeks": weeks, "rows": rows})
    assert r.status_code == 201, r.json()
    r = client.post(f"/api/v1/plans/{r.json()['id']}/publish", headers=t["headers"])
    assert r.status_code == 200, r.json()
    return r.json()


def session_body(plan: dict, week: int = 1, code: str = "knee_extension", peaks=None, wrong=(), score: float = 85,
                 started: dt.datetime | None = None, mistake: str = "incomplete_rom") -> dict:
    row = next(r for r in plan["rows"] if r["week_no"] == week and r["exercise_code"] == code)
    peaks = peaks or [160 + i % 5 for i in range(20)]
    started = started or dt.datetime.now(dt.UTC) - dt.timedelta(minutes=12)
    rest = 90 if code == "knee_extension" else 2  # the inner knee angle with the lower leg hanging
    reps = [{"set_no": i // 10 + 1, "rep_no": i % 10 + 1, "start_angle": rest, "peak_angle": peak, "duration_ms": 2400,
             "is_correct": i not in wrong, "mistakes": [mistake] if i in wrong else []}
            for i, peak in enumerate(peaks)]
    return {"client_id": str(uuid.uuid4()), "plan_exercise_id": row["id"], "started_at": started.isoformat(),
            "ended_at": (started + dt.timedelta(minutes=10)).isoformat(), "score": score, "rules_version": 1,
            "reps": reps}
