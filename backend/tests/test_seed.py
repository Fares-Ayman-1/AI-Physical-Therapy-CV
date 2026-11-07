"""The reference data (exercise library, alert rules) and the development sample data."""
import datetime as dt
import json
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from app.models import AlertRule, Exercise, ExerciseError, ExerciseErrorTranslation, ExerciseTranslation
from app.seed.dev import seed_dev
from app.seed.library import EXERCISES
from app.seed.reference import seed_reference

PROTOTYPE = Path(__file__).resolve().parents[2] / "prototype" / "exercises"


def _counts(db):
    return [db.scalar(select(func.count()).select_from(m)) for m in
            (Exercise, ExerciseTranslation, ExerciseError, ExerciseErrorTranslation, AlertRule)]


def test_reference_data_is_complete_and_safe_to_load_twice(db):
    first = _counts(db)
    assert first == [6, 12, 15, 30, 5]
    seed_reference(db)
    assert _counts(db) == first


@pytest.mark.skipif(not PROTOTYPE.exists(), reason="prototype/exercises is not in this checkout")
@pytest.mark.parametrize("code", ["squat", "shoulder_abduction", "elbow_flexion"])
def test_shared_exercises_match_the_prototype(code):
    """The web app and the Python prototype must judge the same movement the same way."""
    proto = json.loads((PROTOTYPE / f"{code}.json").read_text(encoding="utf-8"))
    ours = next(e for e in EXERCISES if e["code"] == code)
    for key in ("angle", "direction", "rest_angle", "enter_angle", "exit_angle", "target_angle", "rom_tolerance",
                "min_rep_seconds", "required"):
        assert ours["rules"][key] == proto[key], key
    assert ours["camera_view"] == proto["camera_view"]
    assert ours["texts"]["en"]["setup_hint"] == proto["setup_hint"]
    for p, o in zip(proto["errors"], ours["errors"], strict=True):
        assert (o["code"], o["dimension"], o["weight"]) == (p["id"], p["dimension"], p["weight"])
        settings = {k: v for k, v in p.items() if k not in ("id", "weight", "dimension", "message")}
        assert {k: v for k, v in o["detect"].items() if k != "id"} == settings
        assert (o["texts"]["en"][1], o["texts"]["ar"][1]) == (p["message"]["en"], p["message"]["ar"])


def test_dev_sample_data_matches_the_designs(db):
    today = dt.date(2026, 10, 28)  # the day the designs are set on
    assert seed_dev(db, today=today) == {"users": 9, "plans": 7, "plan_rows": 74, "sessions": 21}
    q = lambda sql: db.execute(text(sql)).all()  # noqa: E731
    assert q("select count(*) from rep_results")[0][0] == 400
    assert q("select count(*) from rep_errors")[0][0] == 91
    # the proposal's example session: 20 reps, 17 correct, best 105° of 110°, 89%, pain 3
    report = q("select reps_total, reps_correct, best_angle, target_angle, score, pain from v_sessions "
               "where exercise_code = 'knee_extension' and started_at::date = '2026-10-28'")
    assert report == [(20, 17, Decimal("105.0"), Decimal("110.0"), Decimal("89.00"), 3)]
    alerts = q("select patient_name, rule_code from v_open_alerts order by patient_name")
    assert alerts == [("Laila Mostafa", "missed_sessions"), ("Mariam Fathy", "performance_drop"),
                      ("Omar Said", "high_pain"), ("Youssef Kamal", "getting_worse")]
    # each physiotherapist has only their own patients
    karim = q("select u.full_name from patient_profiles p join users u on u.id = p.user_id "
              "join users t on t.id = p.therapist_id where t.email = 'karim.nabil@example.com'")
    assert karim == [("Nour Hassan",)]
