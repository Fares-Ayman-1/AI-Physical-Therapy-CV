"""Production hardening: settings that fail safe, e-mail links that stay out of logs, password and login limits,
request size, security headers, input bounds, plan weeks, consent, and lists that cost the same queries for 2
patients as for 6."""
import datetime as dt
import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import event

from app.core import security
from app.core.config import Settings, settings
from app.core.ratelimit import FailedLogins, limiter
from app.integrations.email_client import get_email_client
from app.services import alert_service, auth_service
from tests.helpers import PASSWORD, active_plan, last_token, patient, session_body, therapist

API = "/api/v1"


# ---- settings ------------------------------------------------------------------------------------------------------

def _settings(**values) -> Settings:
    return Settings(_env_file=None, database_url="postgresql+psycopg://x@localhost/x", jwt_secret="s" * 40, **values)


def test_a_missing_environment_means_production(monkeypatch):
    for name in ("ENVIRONMENT", "EMAIL_BACKEND", "APP_URL"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValidationError, match="EMAIL_BACKEND=console only works"):
        _settings()  # production with the console e-mail client: refused at start-up
    with pytest.raises(ValidationError, match="APP_URL must start with https"):
        _settings(email_backend="smtp", smtp_host="smtp.example.com")
    prod = _settings(email_backend="smtp", smtp_host="smtp.example.com", app_url="https://physio.example.com")
    assert prod.environment == "production" and prod.cookie_secure and not prod.is_local
    assert _settings(environment="development").cookie_secure is False


def test_production_hides_the_api_docs_and_sends_hsts(monkeypatch):
    from app.main import create_app
    monkeypatch.setattr(settings, "environment", "production")
    with TestClient(create_app()) as c:
        assert c.get(f"{API}/docs").status_code == 404
        assert c.get(f"{API}/openapi.json").status_code == 404
        assert c.get(f"{API}/health").headers["strict-transport-security"].startswith("max-age=")


def test_pages_get_a_content_security_policy_and_the_api_does_not(client):
    page = client.get("/no-such-page")
    csp = page.headers["content-security-policy"]
    assert "default-src 'self'" in csp and "'wasm-unsafe-eval'" in csp and "frame-ancestors 'none'" in csp
    assert "content-security-policy" not in client.get(f"{API}/health").headers


# ---- e-mail links --------------------------------------------------------------------------------------------------

def test_link_tokens_travel_after_the_hash_and_the_invitation_lookup_is_a_post(client, db):
    t = therapist(db, client, "Dr. Hash")
    email = f"{uuid.uuid4().hex[:8]}@home.example.com"
    client.post(f"{API}/patients", headers=t["headers"], json={
        "full_name": "Nour", "email": email, "condition": "Knee", "affected_side": "left"})
    body = get_email_client().sent[-1].body
    assert "#token=" in body and "?token=" not in body  # the part after # never reaches the server or its logs
    token = last_token(email)
    assert client.get(f"{API}/auth/invitations/{token}").status_code in (404, 405)
    r = client.post(f"{API}/auth/invitations/lookup", json={"token": token})
    assert r.status_code == 200 and r.json()["therapist_name"] == "Dr. Hash"


# ---- passwords and logins ------------------------------------------------------------------------------------------

def test_breached_passwords_are_refused(monkeypatch):
    digest = "5BAA61E4C9B93F3F0682250B6CF8331B7EE68FD8"  # SHA-1 of "password"
    seen = []

    def fake_range(prefix):
        seen.append(prefix)
        return f"0018A45C4D1DEF81644B54AB7F969B88D65:0\r\n{digest[5:]}:9545824\r\n"

    monkeypatch.setattr(security, "_pwned_range", fake_range)
    assert security.is_breached("password") is True
    assert seen == ["5BAA6"]  # only the first 5 characters of the hash leave the server
    assert security.is_breached("a-password-nobody-uses-42") is False

    def offline(_prefix):
        raise OSError("no network")

    monkeypatch.setattr(security, "_pwned_range", offline)
    assert security.is_breached("password") is False  # the check is skipped, the sign-up still works

    monkeypatch.setattr(security, "_pwned_range", fake_range)
    monkeypatch.setattr(settings, "breached_password_check", True)
    monkeypatch.setattr(security, "COMMON_PASSWORDS", set())
    assert "data leak" in security.password_problem("password")


def test_signup_takes_the_same_work_for_a_new_and_a_taken_email(client, monkeypatch):
    calls = []
    monkeypatch.setattr(auth_service, "hash_password", lambda pw: calls.append(pw) or "hashed")
    email = f"{uuid.uuid4().hex[:8]}@clinic.example.com"
    body = {"full_name": "Dr. Twice", "email": email, "password": PASSWORD, "accept_terms": True}
    assert client.post(f"{API}/auth/therapist-signup", json=body).status_code == 202
    assert client.post(f"{API}/auth/therapist-signup", json=body).status_code == 202
    assert len(calls) == 2


def test_wrong_passwords_lock_one_account_for_a_while(client, db, monkeypatch):
    t = therapist(db, client)
    email = t["user"].email
    monkeypatch.setattr(auth_service, "failed_logins", FailedLogins(limit=2))
    limiter.reset()
    limiter.enabled = True  # rate limits are off in the other tests
    try:
        tracker = FailedLogins(limit=2)
        tracker.failed("a@example.com")
        assert not tracker.blocked("a@example.com")
        tracker.failed("a@example.com")
        assert tracker.blocked("a@example.com") and not tracker.blocked("b@example.com")
        tracker.clear("a@example.com")
        assert not tracker.blocked("a@example.com")

        for _ in range(2):
            assert client.post(f"{API}/auth/login", json={"email": email, "password": "wrong-one"}).status_code == 401
        r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 429 and r.json()["error"]["code"] == "too_many_attempts"
    finally:
        limiter.enabled = False
        limiter.reset()


def test_new_patients_are_limited_per_therapist(client, db, monkeypatch):
    from app.core import ratelimit
    t = therapist(db, client)
    limiter.reset()
    limiter.enabled = True
    try:
        codes = [client.post(f"{API}/patients", headers=t["headers"], json={
            "full_name": f"P{i}", "email": f"{uuid.uuid4().hex[:8]}@home.example.com", "condition": "Knee",
            "affected_side": "left"}).status_code for i in range(31)]
        assert ratelimit.NEW_PATIENTS_LIMIT == "30/hour"
        assert codes[:30] == [201] * 30 and codes[30] == 429
    finally:
        limiter.enabled = False
        limiter.reset()


# ---- request size --------------------------------------------------------------------------------------------------

def test_large_bodies_are_refused(client):
    big = b'{"email": "' + b"a" * 1_100_000 + b'"}'
    r = client.post(f"{API}/auth/login", content=big, headers={"content-type": "application/json"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"

    def chunks():  # no Content-Length: the size is counted while reading
        for _ in range(12):
            yield b"x" * 100_000

    r = client.post(f"{API}/auth/login", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 413


# ---- input bounds --------------------------------------------------------------------------------------------------

def test_required_fields_cannot_be_cleared_and_dates_have_bounds(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    url = f"{API}/patients/{p['id']}"
    tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    for body in ({"full_name": None}, {"condition": None}, {"affected_side": None},
                 {"date_of_birth": "1850-05-01"}, {"date_of_birth": tomorrow}):
        assert client.patch(url, headers=t["headers"], json=body).status_code == 422, body
    assert client.patch(url, headers=t["headers"], json={"phone": None, "date_of_birth": None}).status_code == 200
    r = client.patch(f"{API}/me/settings", headers=p["headers"], json={"preferred_language": None})
    assert r.status_code == 422
    r = client.patch(f"{API}/me/settings", headers=p["headers"], json={"reminder_time": None})
    assert r.status_code == 200
    plan = client.post(f"{API}/patients/{p['id']}/plans", headers=t["headers"],
                       json={"start_date": "2010-01-01", "weeks": 1, "rows": []})
    assert plan.status_code == 422


def test_a_session_counts_only_for_its_own_plan_week(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p, weeks=2)
    assert client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan, week=1)).status_code == 201
    later = client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan, week=2))
    assert later.status_code == 422 and later.json()["error"]["code"] == "wrong_week"  # would lock week 2
    early = session_body(plan, week=1, started=dt.datetime.now(dt.UTC) - dt.timedelta(days=10))
    assert client.post(f"{API}/sessions", headers=p["headers"], json=early).status_code == 422  # before the start
    huge = session_body(plan, week=1)
    huge["rules_version"] = 10**9
    assert client.post(f"{API}/sessions", headers=p["headers"], json=huge).status_code == 422
    locked = client.get(f"{API}/plans/{plan['id']}", headers=t["headers"]).json()["locked_weeks"]
    assert locked == [1]


def test_sessions_need_the_patients_consent(client, db):
    t = therapist(db, client)
    email = f"{uuid.uuid4().hex[:8]}@home.example.com"
    r = client.post(f"{API}/patients", headers=t["headers"], json={
        "full_name": "No Consent", "email": email, "condition": "Knee", "affected_side": "right"})
    s = client.post(f"{API}/auth/accept-invitation", json={"token": last_token(email), "password": PASSWORD}).json()
    p = {"id": r.json()["id"], "headers": {"Authorization": f"Bearer {s['access_token']}"}}
    plan = active_plan(client, db, t, p)
    r = client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan))
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_required"


def test_raising_the_same_alert_twice_keeps_one(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    rule = alert_service._rule(db, "missed_sessions")
    pid = uuid.UUID(p["id"])
    assert alert_service._raise(db, pid, rule, "first") is True
    assert alert_service._raise(db, pid, rule, "second") is False  # no error, no second open alert


# ---- query counts --------------------------------------------------------------------------------------------------

class Queries:
    """Counts the SQL statements sent on the test's connection."""

    def __init__(self, db):
        self.connection, self.n = db.get_bind(), 0

    def _count(self, *_):
        self.n += 1

    def __enter__(self):
        event.listen(self.connection, "before_cursor_execute", self._count)
        return self

    def __exit__(self, *_):
        event.remove(self.connection, "before_cursor_execute", self._count)


def _patients_with_sessions(client, db, t, n):
    for i in range(n):
        p = patient(client, t, f"Patient {uuid.uuid4().hex[:4]}")
        plan = active_plan(client, db, t, p)
        client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan, wrong=(i,)))


def test_lists_cost_the_same_queries_for_more_patients(client, db):
    t = therapist(db, client)
    _patients_with_sessions(client, db, t, 2)
    urls = [f"{API}/patients", f"{API}/dashboard", f"{API}/alerts"]
    before = {}
    for url in urls:
        with Queries(db) as q:
            assert client.get(url, headers=t["headers"]).status_code == 200
        before[url] = q.n
    _patients_with_sessions(client, db, t, 4)
    for url in urls:
        with Queries(db) as q:
            assert client.get(url, headers=t["headers"]).status_code == 200
        assert q.n == before[url], (url, before[url], q.n)
