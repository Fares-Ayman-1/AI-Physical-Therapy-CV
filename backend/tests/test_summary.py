"""Session summaries written by the language model: what it may see, the checks on its answer, and the template
whenever it is off or its answer cannot be used. The model itself is never called in tests."""
import pytest

from app.core.config import settings
from app.services import llm_summary
from tests.helpers import active_plan, patient, session_body, therapist

API = "/api/v1"
PEAKS = [161, 162, 163, 164, 163, 164, 156, 165, 163, 164, 162, 158, 164, 163, 164, 163, 165, 164, 162, 163]

GOOD = {"en": "Well done: you did 20 reps and 18 were correct. Your best angle was 165°, close to your target of "
              "170°. Next time, straighten your knee fully. Tell your physiotherapist if the pain goes up.",
        "ar": "أحسنت: أديت 20 تكرارًا، منها 18 صحيحًا. أفضل زاوية كانت 165° وهي قريبة من هدفك 170°. في المرة "
              "القادمة مدّ ركبتك بالكامل. أخبر أخصائي العلاج الطبيعي إذا زاد الألم."}


@pytest.fixture
def model(monkeypatch):
    """The model switched on, answering with whatever the test puts in answer["texts"]; records what it was sent."""
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    answer = {"texts": GOOD, "sent": []}

    def fake(facts):
        answer["sent"].append(facts)
        return answer["texts"]

    monkeypatch.setattr(llm_summary, "call_model", fake)
    return answer


def _save(client, db):
    t = therapist(db, client)
    p = patient(client, t)
    plan = active_plan(client, db, t, p)
    r = client.post(f"{API}/sessions", headers=p["headers"], json=session_body(plan, peaks=PEAKS, wrong=(6, 11)))
    assert r.status_code == 201, r.json()
    return r.json(), p


def test_without_a_key_the_template_writes_the_summary(client, db, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    s, _ = _save(client, db)
    assert s["summary"]["generated_by"] == "summary-template-v1" and "18 correct" in s["summary"]["body"]


def test_the_model_writes_both_languages_from_the_numbers_only(client, db, model):
    s, p = _save(client, db)
    # saving answers with the template at once; the model's text replaces it after the answer is sent
    assert s["summary"]["generated_by"] == "summary-template-v1"
    en = client.get(f"{API}/sessions/{s['id']}?lang=en", headers=p["headers"]).json()["summary"]
    assert en["body"] == GOOD["en"]
    assert en["generated_by"] == f"{settings.summary_model} · {llm_summary.PROMPT_VERSION}"
    ar = client.get(f"{API}/sessions/{s['id']}?lang=ar", headers=p["headers"]).json()["summary"]
    assert ar["body"] == GOOD["ar"]
    facts = model["sent"][0]
    assert (facts["reps_done"], facts["reps_correct"], facts["best_angle"], facts["target_angle"]) == (20, 18, 165, 170)
    assert facts["mistakes"][0]["reps"] == 2 and "Straighten your knee fully." in facts["mistakes"][0]["en"]
    sent = str(facts)
    assert p["id"] not in sent and s["id"] not in sent and "@" not in sent   # no ids, no e-mail, no name
    assert set(facts) == {"exercise", "status", "reps_done", "reps_correct", "reps_with_a_mistake", "best_angle",
                          "target_angle", "mistakes"}


@pytest.mark.parametrize("bad", [
    {**GOOD, "en": GOOD["en"].replace("18 were", "19 were")},          # a number that is not in the facts
    {**GOOD, "ar": GOOD["en"]},                                          # English where Arabic belongs
    {**GOOD, "en": "Good."},                                             # too short
    {"en": GOOD["en"]},                                                  # a language missing
])
def test_an_answer_that_fails_a_check_falls_back_to_the_template(client, db, model, bad):
    model["texts"] = bad
    s, p = _save(client, db)
    assert len(model["sent"]) == 1
    after = client.get(f"{API}/sessions/{s['id']}", headers=p["headers"]).json()["summary"]
    assert after["generated_by"] == "summary-template-v1"


def test_no_answer_falls_back_to_the_template(client, db, model):
    model["texts"] = None                                                # unreachable, refused or timed out
    s, p = _save(client, db)
    after = client.get(f"{API}/sessions/{s['id']}", headers=p["headers"]).json()["summary"]
    assert after["generated_by"] == "summary-template-v1"


def test_saving_never_waits_for_the_model(client, db, model, monkeypatch):
    """A real test (3 December 2026) waited about 30 s on "Saving your results": saving only queues the model's
    summary for after the answer is sent, and answers with the template."""
    from fastapi import BackgroundTasks

    from app.services import session_service
    queued = []
    monkeypatch.setattr(BackgroundTasks, "add_task", lambda self, fn, *args, **kw: queued.append(fn))
    s, _ = _save(client, db)
    assert model["sent"] == []                                           # not asked while saving
    assert queued == [session_service.rewrite_summary]
    assert s["summary"]["generated_by"] == "summary-template-v1"


def test_arabic_digits_are_checked_like_western_ones():
    facts = llm_summary.facts({"en": "Squat", "ar": "قرفصاء"}, "completed", 10, 9, 95.4, 100, [])
    ar_ok = "أديت ١٠ تكرارات، منها ٩ صحيحة، وأفضل زاوية ٩٥° والهدف ١٠٠°. أخبر أخصائيك إذا زاد الألم."
    en_ok = "You did 10 reps and 9 were correct; best angle 95° against a target of 100°. Tell your physio about pain."
    assert llm_summary.check(facts, {"en": en_ok, "ar": ar_ok}) is None
    assert llm_summary.check(facts, {"en": en_ok, "ar": ar_ok.replace("٩٥", "٩٧")}) is not None


def test_a_pose_error_is_never_the_best_angle():
    """A real test (3 December 2026) saved 7° as an elbow's best angle: peaks under MIN_ANGLE are pose errors."""
    from app.services.session_service import _best
    assert _best([62, 7, 48, 55], "decrease") == 48
    assert _best([7, 12], "decrease") is None
    assert _best([150, 165, 160], "increase") == 165
