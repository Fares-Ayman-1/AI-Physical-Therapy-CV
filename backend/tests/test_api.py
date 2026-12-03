"""Patients, plans, sessions, pain, alerts, dashboard and notes, plus the API contract (errors, pagination) and the
rule that a physiotherapist only ever sees their own patients."""
import datetime as dt

from app.services import alert_service
from tests.helpers import active_plan, exercise_id, patient, session_body, therapist

API = "/api/v1"


# ---- contract ------------------------------------------------------------------------------------------------------

def test_errors_and_pagination_follow_the_contract(client, db):
    t = therapist(db, client)
    r = client.get(f"{API}/patients?limt=5", headers=t["headers"])  # a typo in a query parameter
    assert r.status_code == 422 and r.json()["error"]["code"] == "unknown_query_parameter"
    assert client.get(f"{API}/patients?limit=101", headers=t["headers"]).json()["error"]["code"] == "validation_error"
    r = client.delete(f"{API}/patients", headers=t["headers"])
    assert r.status_code == 405 and r.json()["error"]["code"] == "method_not_allowed"
    r = client.post(f"{API}/patients", headers=t["headers"], json={"full_name": "X", "role": "therapist"})
    assert r.status_code == 422 and {d["field"] for d in r.json()["error"]["details"]} >= {"role", "email"}
    page = client.get(f"{API}/exercises?limit=2", headers=t["headers"]).json()
    assert len(page["data"]) == 2 and page["pagination"] == {"limit": 2, "offset": 0, "total": 5}


def test_responses_carry_security_headers(client):
    r = client.get(f"{API}/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"


# ---- the exercise library -----------------------------------------------------------------------------------------

def test_exercise_detail_in_both_languages(client, db):
    t = therapist(db, client)
    eid = exercise_id(db, "squat")
    en = client.get(f"{API}/exercises/{eid}", headers=t["headers"]).json()
    ar = client.get(f"{API}/exercises/{eid}?lang=ar", headers=t["headers"]).json()
    assert (en["name"], ar["name"]) == ("Mini squat", "قرفصاء خفيفة")
    assert en["rules"]["target_angle"] == 100 and en["mistakes"][0]["code"] == "incomplete_rom"
    assert [m["message"] for m in ar["mistakes"]][0] == "انزل أعمق قليلًا."


# ---- one therapist never sees another's patients ------------------------------------------------------------------

def test_a_therapist_cannot_reach_another_therapists_patient(client, db):
    a, b = therapist(db, client, "Dr. A"), therapist(db, client, "Dr. B")
    p = patient(client, a)
    plan = active_plan(client, db, a, p)
    s = client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan)).json()
    note = client.post(f"{API}/patients/{p['id']}/notes", headers=a["headers"], json={"body": "private"})
    assert note.status_code == 201
    pid, h = p["id"], b["headers"]
    for method, url, body in [
        ("get", f"/patients/{pid}", None), ("patch", f"/patients/{pid}", {"condition": "changed"}),
        ("get", f"/patients/{pid}/progress", None), ("get", f"/patients/{pid}/sessions", None),
        ("get", f"/patients/{pid}/plans", None), ("get", f"/patients/{pid}/notes", None),
        ("post", f"/patients/{pid}/notes", {"body": "x"}), ("post", f"/patients/{pid}/invitation", None),
        ("get", f"/plans/{plan['id']}", None), ("post", f"/plans/{plan['id']}/publish", None),
        ("get", f"/sessions/{s['id']}", None),
    ]:
        r = client.request(method.upper(), f"{API}{url}", headers=h, json=body)
        assert r.status_code == 404, (method, url, r.status_code)
    assert client.get(f"{API}/patients", headers=h).json()["pagination"]["total"] == 0
    assert client.get(f"{API}/patients", headers=a["headers"]).json()["pagination"]["total"] == 1


def test_a_patient_sees_only_their_own_sessions(client, db):
    t = therapist(db, client)
    p1, p2 = patient(client, t, "One"), patient(client, t, "Two")
    plan1, plan2 = active_plan(client, db, t, p1), active_plan(client, db, t, p2)
    s = client.post(f"{API}/sessions", headers=p1["headers"], json=session_body(plan1)).json()
    assert client.get(f"{API}/sessions/{s['id']}", headers=p2["headers"]).status_code == 404
    assert client.post(f"{API}/sessions/{s['id']}/pain", headers=p2["headers"], json={"pain": 2}).status_code == 404
    # p2 cannot save a session against p1's plan
    r = client.post(f"{API}/sessions", headers=p2["headers"], json=session_body(plan1))
    assert r.status_code == 404
    assert client.get(f"{API}/sessions/{s['id']}", headers=t["headers"]).status_code == 200
    assert plan2


# ---- plans ----------------------------------------------------------------------------------------------------------

def test_plan_draft_publish_and_today(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    first = active_plan(client, db, t, p, codes=("knee_extension", "squat"))
    assert first["status"] == "active" and len(first["rows"]) == 4
    today = client.get(f"{API}/me/today", headers=p["headers"]).json()
    assert [e["exercise_code"] for e in today["exercises"]] == ["knee_extension", "squat"]
    assert today["week"] == 1 and today["days_planned"] == 5 and today["exercises"][0]["done_today"] is None
    second = active_plan(client, db, t, p, codes=("sit_to_stand",))
    plans = client.get(f"{API}/patients/{p['id']}/plans", headers=t["headers"]).json()["data"]
    assert {pl["id"]: pl["status"] for pl in plans} == {second["id"]: "active", first["id"]: "completed"}
    assert client.get(f"{API}/me/plan", headers=p["headers"]).json()["id"] == second["id"]


def test_weeks_with_sessions_are_locked(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p, weeks=3)
    client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan, week=1))
    rows = [{k: r[k] for k in ("week_no", "exercise_id", "side", "sets", "reps", "target_angle", "days_per_week",
                               "rest_seconds", "progression_rule", "sort_order")} for r in plan["rows"]]
    body = {"start_date": plan["start_date"], "weeks": 3, "rows": rows}
    changed_week1 = [{**r, "reps": 12} if r["week_no"] == 1 else r for r in rows]
    r = client.put(f"{API}/plans/{plan['id']}", headers=t["headers"], json={**body, "rows": changed_week1})
    assert r.status_code == 409 and r.json()["error"]["code"] == "week_locked"
    changed_week3 = [{**r, "reps": 12} if r["week_no"] == 3 else r for r in rows]
    r = client.put(f"{API}/plans/{plan['id']}", headers=t["headers"], json={**body, "rows": changed_week3})
    assert r.status_code == 200, r.json()
    assert r.json()["locked_weeks"] == [1]
    assert [x["reps"] for x in r.json()["rows"] if x["week_no"] == 3] == [12]


def test_plan_rows_are_validated(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    row = {"week_no": 3, "exercise_id": exercise_id(db, "squat"), "side": "right", "sets": 2, "reps": 10,
           "days_per_week": 5}
    r = client.post(f"{API}/patients/{p['id']}/plans", headers=t["headers"],
                    json={"start_date": "2026-11-01", "weeks": 2, "rows": [row]})
    assert r.status_code == 422  # week 3 of a 2-week plan
    planned = {**row, "week_no": 1, "exercise_id": exercise_id(db, "forward_arm_raise")}
    r = client.post(f"{API}/patients/{p['id']}/plans", headers=t["headers"],
                    json={"start_date": "2026-11-01", "weeks": 2, "rows": [planned]})
    assert r.json()["error"]["code"] == "unknown_exercise"  # planned, not active yet


# ---- sessions and pain -------------------------------------------------------------------------------------------

def test_saving_a_session_and_sending_it_again(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p)
    peaks = [161, 162, 163, 164, 163, 164, 156, 165, 163, 164, 162, 158, 164, 163, 164, 163, 165, 164, 162, 163]
    body = session_body(plan, peaks=peaks, wrong=(6, 11), score=89)
    r = client.post(f"{API}/sessions", headers=p["headers"], json=body)
    assert r.status_code == 201, r.json()
    s = r.json()
    assert (s["reps_total"], s["reps_correct"], s["best_angle"], s["target_angle"]) == (20, 18, 165.0, 170.0)
    assert s["reps"][6]["mistakes"] == ["Incomplete extension"] and s["reps"][0]["rom"] == 71.0
    assert s["mistakes"] == [{"code": "incomplete_rom", "label": "Incomplete extension",
                              "dimension": "completeness", "count": 2}]
    assert "18 correct" in s["summary"]["body"] and "Straighten your knee fully." in s["summary"]["body"]
    again = client.post(f"{API}/sessions", headers=p["headers"], json=body)
    assert again.status_code == 200 and again.json()["id"] == s["id"]  # saved once
    ar = client.get(f"{API}/sessions/{s['id']}?lang=ar", headers=p["headers"]).json()
    assert ar["summary"]["lang"] == "ar" and ar["reps"][6]["mistakes"] == ["مدّ غير كامل"]
    done = client.get(f"{API}/me/today", headers=p["headers"]).json()["exercises"][0]["done_today"]
    assert done["session_id"] == s["id"]


def test_the_ai_quality_is_shown_only_for_sessions_made_with_the_ai_models(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p)
    old = session_body(plan)
    for r in old["reps"]:
        r["quality"] = 85                                    # the rules' rep score, as the app saved it before
    old["model_version"] = "pose_landmarker_lite/float16/1 · tasks-vision 1.2.2"
    s_old = client.post(f"{API}/sessions", headers=p["headers"], json=old).json()
    assert [r["quality"] for r in s_old["reps"]] == [None] * 20

    new = session_body(plan, started=dt.datetime.now(dt.UTC) - dt.timedelta(minutes=40))
    for i, r in enumerate(new["reps"]):
        r["quality"] = None if i == 3 else 50 + i            # a rep the model could not judge has no quality
    new["model_version"] = "pose_lite/float16/1 · tv 1.2.2 · models-2026-11-13"
    s_new = client.post(f"{API}/sessions", headers=p["headers"], json=new)
    assert s_new.status_code == 201, s_new.json()
    got = client.get(f"{API}/sessions/{s_new.json()['id']}", headers=t["headers"]).json()["reps"]
    assert [r["quality"] for r in got[:5]] == [50.0, 51.0, 52.0, None, 54.0]


def test_models_b_and_e_are_shown_to_the_physiotherapist_only(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p)
    body = session_body(plan)
    body["model_version"] = "pose_lite/float16/1 · tv 1.2.2 · models-2026-11-28"
    for i, r in enumerate(body["reps"]):
        r["quality"] = 80
        if i != 2:                                           # a rep the models could not judge
            r.update(ai_exercise="knee_extension" if i else "other", ai_exercise_p=round(0.9 - i / 100, 2),
                     confidence=0.5)
    s = client.post(f"{API}/sessions", headers=p["headers"], json=body)
    assert s.status_code == 201, s.json()
    seen = client.get(f"{API}/sessions/{s.json()['id']}", headers=t["headers"]).json()["reps"]
    assert [(r["ai_exercise"], r["ai_exercise_p"], r["confidence"]) for r in seen[:3]] == [
        ("other", 0.9, 0.5), ("knee_extension", 0.89, 0.5), (None, None, None)]
    own = client.get(f"{API}/sessions/{s.json()['id']}", headers=p["headers"]).json()["reps"]
    assert {(r["ai_exercise"], r["ai_exercise_p"], r["confidence"]) for r in own} == {(None, None, None)}
    assert own[0]["quality"] == 80.0                         # the patient keeps the form score


def test_model_d_score_is_shown_to_the_physiotherapist_only(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p)
    body = session_body(plan)
    body["model_version"] = "pose_lite/float16/1 · tv 1.2.2 · models-2026-11-28"
    body["clinical_score"] = 38.4
    s = client.post(f"{API}/sessions", headers=p["headers"], json=body)
    assert s.status_code == 201, s.json()
    assert client.get(f"{API}/sessions/{s.json()['id']}", headers=t["headers"]).json()["clinical_score"] == 38.4
    assert client.get(f"{API}/sessions/{s.json()['id']}", headers=p["headers"]).json()["clinical_score"] is None
    too_high = session_body(plan, started=dt.datetime.now(dt.UTC) - dt.timedelta(minutes=40))
    too_high["clinical_score"] = 51
    assert client.post(f"{API}/sessions", headers=p["headers"], json=too_high).status_code == 422


def test_models_b_and_e_answers_are_checked(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p)
    for change in ({"ai_exercise": "lunge", "ai_exercise_p": 0.5}, {"ai_exercise": "squat"},
                   {"ai_exercise_p": 0.5}, {"confidence": 1.5}):
        body = session_body(plan)
        body["reps"][0].update(change)
        r = client.post(f"{API}/sessions", headers=p["headers"], json=body)
        assert r.status_code == 422, (change, r.json())


def test_session_numbers_must_fit_the_exercise(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p)
    r = client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan, wrong=(1,), mistake="shrug"))
    assert r.json()["error"]["code"] == "unknown_mistake"
    body = session_body(plan)
    body["reps"][0]["is_correct"] = False  # wrong but no mistake named
    assert client.post(f"{API}/sessions", headers=p["headers"], json=body).status_code == 422
    body = session_body(plan)
    body["reps"].append({**body["reps"][0], "set_no": 3})
    assert client.post(f"{API}/sessions", headers=p["headers"], json=body).json()["error"]["code"] == "too_many_sets"


def test_high_pain_twice_stops_and_raises_one_alert(client, db):
    t = therapist(db, client)
    p = patient(client, t, "Omar")
    plan = active_plan(client, db, t, p)
    earlier = dt.datetime.now(dt.UTC) - dt.timedelta(days=1)
    s1 = client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan, started=earlier)).json()
    s2 = client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan)).json()
    first = client.post(f"{API}/sessions/{s1['id']}/pain", headers=p["headers"], json={"pain": 7}).json()
    assert first == {"pain": 7, "note": None, "stop_advised": True, "alert_raised": False}
    second = client.post(f"{API}/sessions/{s2['id']}/pain", headers=p["headers"], json={"pain": 8, "note": "knee"})
    assert second.json()["alert_raised"] is True
    dup = client.post(f"{API}/sessions/{s2['id']}/pain", headers=p["headers"], json={"pain": 1})
    assert dup.status_code == 409
    alerts = client.get(f"{API}/alerts", headers=t["headers"]).json()["data"]
    assert [(a["patient_name"], a["rule_code"], a["severity"]) for a in alerts] == [("Omar", "high_pain", "high")]
    assert alerts[0]["message"] == "Pain 7/10 and 8/10 in 2 sessions in a row"
    resolved = client.post(f"{API}/alerts/{alerts[0]['id']}/resolve", headers=t["headers"], json={"note": "Called"})
    assert resolved.status_code == 200 and resolved.json()["resolved_by_name"] == "Dr. Test"
    assert client.post(f"{API}/alerts/{alerts[0]['id']}/resolve", headers=t["headers"], json={}).status_code == 409
    assert client.get(f"{API}/alerts?status=resolved", headers=t["headers"]).json()["pagination"]["total"] == 1


def test_performance_drop_and_getting_worse(client, db):
    t = therapist(db, client)
    p = patient(client, t, "Mariam")
    plan = active_plan(client, db, t, p)
    now = dt.datetime.now(dt.UTC)
    for days, best, score in [(3, 108, 82), (2, 106, 84), (1, 104, 80)]:
        body = session_body(plan, peaks=[best] * 20, score=score, started=now - dt.timedelta(days=days))
        assert client.post(f"{API}/sessions", headers=p["headers"], json=body).status_code == 201
    codes = {a["rule_code"] for a in client.get(f"{API}/alerts", headers=t["headers"]).json()["data"]}
    assert codes == {"getting_worse"}  # 108° -> 106° -> 104°: worse three times in a row
    body = session_body(plan, peaks=[104] * 20, score=60, started=now - dt.timedelta(hours=1))
    client.post(f"{API}/sessions", headers=p["headers"], json=body)
    codes = {a["rule_code"] for a in client.get(f"{API}/alerts", headers=t["headers"]).json()["data"]}
    assert codes == {"getting_worse", "performance_drop"}  # 60% is far below the week's ~82%


def test_missed_sessions_job(client, db):
    t = therapist(db, client)
    p = patient(client, t, "Laila")
    active_plan(client, db, t, p, start=dt.date.today() - dt.timedelta(days=5))
    assert alert_service.missed_sessions(db) == 1
    assert alert_service.missed_sessions(db) == 0  # one open alert per rule
    assert client.get(f"{API}/alerts?rule=missed_sessions", headers=t["headers"]).json()["pagination"]["total"] == 1


# ---- dashboards, progress, notes ---------------------------------------------------------------------------------

def test_dashboard_progress_and_notes(client, db):
    t = therapist(db, client)
    p = patient(client, t, "Ahmed")
    plan = active_plan(client, db, t, p)
    s = client.post(f"{API}/sessions", headers=p["headers"],
                    json=session_body(plan, wrong=(3,), score=89)).json()
    client.post(f"{API}/sessions/{s['id']}/pain", headers=p["headers"], json={"pain": 3})
    d = client.get(f"{API}/dashboard", headers=t["headers"]).json()
    assert (d["active_patients"], d["sessions_today"], d["open_alerts"]) == (1, 1, 0)
    assert d["recent_sessions"][0]["patient_name"] == "Ahmed" and d["recent_sessions"][0]["pain"] == 3
    assert d["most_mistakes"][0] == {"exercise_code": "knee_extension", "exercise_name": "Knee extension",
                                     "reps_with_mistakes": 5, "most_common": "Incomplete extension"}
    mine = client.get(f"{API}/me/progress", headers=p["headers"]).json()
    theirs = client.get(f"{API}/patients/{p['id']}/progress", headers=t["headers"]).json()
    assert mine == theirs and mine["sessions_done"] == 1
    assert mine["exercises"][0]["weeks"][0]["best_angle"] == 164.0  # the default helper peaks go up to 164°
    listed = client.get(f"{API}/patients", headers=t["headers"]).json()["data"][0]
    assert (listed["status"], listed["recent_accuracy"], listed["recent_pain"]) == ("on_track", 89.0, 3.0)
    note = client.post(f"{API}/patients/{p['id']}/notes", headers=t["headers"],
                       json={"body": "Watch full extension.", "session_id": s["id"]}).json()
    notes = client.get(f"{API}/patients/{p['id']}/notes", headers=t["headers"]).json()["data"]
    assert notes == [note] and note["author_name"] == "Dr. Test"


def test_patient_settings(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    r = client.patch(f"{API}/me/settings", headers=p["headers"],
                     json={"preferred_language": "ar", "text_size": "large", "reminder_time": "18:00:00"})
    assert r.json() == {"preferred_language": "ar", "voice_enabled": True, "voice_speed": "normal",
                        "text_size": "large", "reminder_time": "18:00:00"}
    assert client.patch(f"{API}/me/settings", headers=p["headers"], json={"text_size": "huge"}).status_code == 422
