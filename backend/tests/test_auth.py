"""Sign-up, e-mail check, login, refresh rotation, logout, password reset, invitations and access rules."""
import datetime as dt
import uuid

from sqlalchemy import select, update

from app.integrations.email_client import get_email_client
from app.models import AuthToken, User
from tests.helpers import PASSWORD, last_token, login, patient, therapist

API = "/api/v1"


def test_therapist_signup_verify_and_login(client):
    email = f"{uuid.uuid4().hex[:8]}@clinic.example.com"
    r = client.post(f"{API}/auth/therapist-signup", json={
        "full_name": "Dr. New", "email": email, "password": PASSWORD, "preferred_language": "ar",
        "accept_terms": True})
    assert r.status_code == 202
    r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 403 and r.json()["error"]["code"] == "email_not_verified"
    assert client.post(f"{API}/auth/verify-email", json={"token": last_token(email)}).status_code == 200
    headers = login(client, email.upper())  # e-mails are not case-sensitive
    me = client.get(f"{API}/me", headers=headers).json()
    assert (me["role"], me["preferred_language"], me["needs_consent"]) == ("therapist", "ar", False)


def test_expired_confirmation_link_is_not_a_dead_end(client, db):
    """Signing in with the right password sends a new link (at most one every 5 minutes)."""
    email = f"{uuid.uuid4().hex[:8]}@clinic.example.com"
    client.post(f"{API}/auth/therapist-signup", json={
        "full_name": "Dr. Late", "email": email, "password": PASSWORD, "accept_terms": True})
    old = last_token(email)
    sent = len(get_email_client().sent)
    client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert len(get_email_client().sent) == sent  # the first link is still fresh: nothing new

    past = dt.datetime.now(dt.UTC) - dt.timedelta(days=2)
    user_id = db.scalar(select(User.id).where(User.email == email))
    db.execute(update(AuthToken).where(AuthToken.user_id == user_id)
               .values(created_at=past - dt.timedelta(hours=1), expires_at=past))
    r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert r.json()["error"]["code"] == "email_not_verified"
    new = last_token(email)
    assert new != old
    assert client.post(f"{API}/auth/verify-email", json={"token": old}).status_code == 400
    assert client.post(f"{API}/auth/verify-email", json={"token": new}).status_code == 200
    # a wrong password never sends anything
    sent = len(get_email_client().sent)
    assert client.post(f"{API}/auth/login", json={"email": email, "password": "not-the-password"}).status_code == 401
    assert len(get_email_client().sent) == sent


def test_signup_does_not_reveal_existing_accounts(client, db):
    t = therapist(db, client)
    body = {"full_name": "Someone", "email": t["user"].email, "password": PASSWORD, "accept_terms": True}
    r = client.post(f"{API}/auth/therapist-signup", json=body)
    assert r.status_code == 202 and r.json()["message"] == "Check your e-mail to confirm your address."
    assert "already has one" in get_email_client().sent[-1].body  # the owner is told instead


def test_signup_needs_terms_and_a_good_password(client):
    base = {"full_name": "X", "email": "x@clinic.example.com", "password": PASSWORD, "accept_terms": False}
    assert client.post(f"{API}/auth/therapist-signup", json=base).json()["error"]["code"] == "terms_not_accepted"
    r = client.post(f"{API}/auth/therapist-signup", json={**base, "accept_terms": True, "password": "password123"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "weak_password"


def test_wrong_password_and_unknown_email_get_the_same_answer(client, db):
    t = therapist(db, client)
    wrong = client.post(f"{API}/auth/login", json={"email": t["user"].email, "password": "not-the-password"})
    unknown = client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "whatever-123"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_with_the_wrong_role_is_refused(client, db):
    t = therapist(db, client)
    r = client.post(f"{API}/auth/login", json={"email": t["user"].email, "password": PASSWORD, "role": "patient"})
    assert r.status_code == 401


def test_refresh_rotates_and_a_reused_token_ends_the_login(client, db):
    t = therapist(db, client)
    first = client.cookies.get("refresh_token")
    r = client.post(f"{API}/auth/refresh")
    assert r.status_code == 200 and r.json()["access_token"]
    second = client.cookies.get("refresh_token")
    assert second and second != first
    # Replace the cookie rather than add a second one: with two cookies of the same name, which one the server reads
    # depends on the cookie jar's order.
    client.cookies.clear()
    client.cookies.set("refresh_token", first, path="/api/v1/auth")  # an attacker replays the old cookie
    r = client.post(f"{API}/auth/refresh")
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_reused"
    client.cookies.clear()
    client.cookies.set("refresh_token", second, path="/api/v1/auth")  # the whole family is now revoked
    assert client.post(f"{API}/auth/refresh").status_code == 401
    assert t  # the access token itself is short-lived and simply expires


def test_logout_revokes_the_refresh_token(client, db):
    therapist(db, client)
    cookie = client.cookies.get("refresh_token")
    assert client.post(f"{API}/auth/logout").status_code == 204
    client.cookies.set("refresh_token", cookie, path="/api/v1/auth")
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_cookie_is_http_only_strict_and_scoped(client, db):
    t = therapist(db, client)
    r = client.post(f"{API}/auth/login", json={"email": t["user"].email, "password": PASSWORD})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api/v1/auth" in cookie


def test_forgot_and_reset_password(client, db):
    t = therapist(db, client)
    email = t["user"].email
    before = len(get_email_client().sent)
    r = client.post(f"{API}/auth/forgot-password", json={"email": "nobody@example.com"})
    assert r.status_code == 202 and len(get_email_client().sent) == before  # same answer, nothing sent
    assert client.post(f"{API}/auth/forgot-password", json={"email": email}).status_code == 202
    token = last_token(email)
    weak = client.post(f"{API}/auth/reset-password", json={"token": token, "password": "12345678"})
    assert weak.status_code == 422
    r = client.post(f"{API}/auth/reset-password", json={"token": token, "password": "a-new-password-1"})
    assert r.status_code == 200
    assert client.post(f"{API}/auth/refresh").status_code == 401  # signed out everywhere
    login(client, email, "a-new-password-1")
    again = client.post(f"{API}/auth/reset-password", json={"token": token, "password": "another-pass-22"})
    assert again.status_code == 400 and again.json()["error"]["code"] == "invalid_link"


def test_invitation_flow_and_consent(client, db):
    t = therapist(db, client, "Dr. Salma Adel")
    email = "new.patient@home.example.com"
    r = client.post(f"{API}/patients", headers=t["headers"], json={
        "full_name": "New Patient", "email": email, "condition": "Knee", "affected_side": "left"})
    assert r.status_code == 201 and r.json()["invitation_pending"] is True
    token = last_token(email)
    info = client.post(f"{API}/auth/invitations/lookup", json={"token": token}).json()
    assert (info["full_name"], info["therapist_name"]) == ("New Patient", "Dr. Salma Adel")
    s = client.post(f"{API}/auth/accept-invitation", json={"token": token, "password": PASSWORD}).json()
    assert s["user"]["role"] == "patient" and s["user"]["needs_consent"] is True
    headers = {"Authorization": f"Bearer {s['access_token']}"}
    r = client.post(f"{API}/me/consents", headers=headers, json={"data_sharing": True, "privacy_notice": True})
    assert r.status_code == 201 and r.json()["needs_consent"] is False
    assert client.post(f"{API}/auth/accept-invitation", json={"token": token, "password": PASSWORD}).status_code == 400
    r = client.post(f"{API}/patients/{s['user']['id']}/invitation", headers=t["headers"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_joined"


def test_endpoints_need_login_and_the_right_role(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    assert client.get(f"{API}/patients").json()["error"]["code"] == "not_authenticated"
    assert client.get(f"{API}/patients", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    assert client.get(f"{API}/patients", headers=p["headers"]).status_code == 403
    assert client.get(f"{API}/dashboard", headers=p["headers"]).status_code == 403
    assert client.get(f"{API}/me/today", headers=t["headers"]).status_code == 403


def test_login_is_rate_limited(client, db):
    from app.core.ratelimit import limiter
    limiter.reset()
    limiter.enabled = True
    try:
        codes = [client.post(f"{API}/auth/login", json={"email": "x@example.com", "password": "nope-nope"}).status_code
                 for _ in range(12)]
        assert codes[:10] == [401] * 10 and codes[-1] == 429
        r = client.post(f"{API}/auth/login", json={"email": "x@example.com", "password": "nope-nope"})
        assert r.json()["error"]["code"] == "rate_limited" and int(r.headers["retry-after"]) > 0
    finally:
        limiter.enabled = False
        limiter.reset()
