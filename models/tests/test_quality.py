"""
Tests for model A (rep quality): the app's rules baseline and the classic models.

    python -m pytest models/tests        (or)        python models/tests/test_quality.py
"""
import runpy
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.common import cv  # noqa: E402
from models.common.prep import sample_weights  # noqa: E402
from models.quality import classic as C  # noqa: E402
from models.quality import rules as R  # noqa: E402

LIBRARY = ROOT / "backend" / "app" / "seed" / "library.py"


def _rep(family="squat", **values):
    """One measured repetition with every number the rules read (both sides)."""
    row = {"family": family, "side": None, "duration_s": 3.0, "measured": True, "incorrect": 0}
    for side in ("left", "right"):
        for joint in ("knee", "hip", "shoulder", "elbow"):
            row.update({f"{joint}_{side}__{s}": v for s, v in
                        (("start", 170.0), ("min", 170.0), ("max", 170.0), ("reliable_share", 1.0))})
        row.update({f"trunk_tilt_{side}__{s}": 5.0 for s in ("start", "min", "max")})
    row.update(values)
    return row


# ---------------------------------------------------------------- the rules equal the app's library
def test_rules_use_the_libraries_numbers():
    if not LIBRARY.exists():
        return
    lib = {e["code"]: e for e in runpy.run_path(str(LIBRARY))["EXERCISES"]}
    for family, r in R.RULES.items():
        e = lib[family]
        assert e["measured_joint"] == r["joint"] and e["rules"]["direction"] == r["direction"]
        assert e["rules"]["target_angle"] == r["target"] and e["rules"].get("rom_tolerance", 10) == r["tol"]
        ours = dict(r["checks"])
        for err in e["errors"]:
            d = err["detect"]
            if d["type"] == "rom":
                assert "rom" in ours or r["target"] is None             # no target angle: cannot be checked
            elif d["type"] == "too_fast":
                assert ours["too_fast"] == d["min_seconds"]
            else:
                if d["metric"] in ("shoulder_elevation",):
                    assert any(d["metric"] in x or "shrug" in x for x in R.NOT_COMPUTABLE[family])
                    continue
                assert ours[d["metric"]] == d["threshold"], (family, d)


# ---------------------------------------------------------------- the rules on made-up repetitions
def test_each_squat_rule_fires_on_its_own_mistake():
    t = pd.DataFrame([
        _rep(**{"knee_left__min": 95.0, "knee_right__min": 95.0}),                  # deep enough: no rule
        _rep(**{"knee_left__min": 125.0, "knee_right__min": 125.0}),                # not deep enough: rom
        _rep(**{"knee_left__min": 95.0, "knee_right__min": 95.0, "trunk_tilt_left__max": 60.0}),  # chest drops
        _rep(**{"knee_left__min": 95.0, "knee_right__min": 95.0}, duration_s=1.0),  # too fast
    ])
    c = R.checks(t, "squat")
    assert c.values.tolist() == [[False, False, False], [True, False, False], [False, True, False],
                                 [False, False, True]]
    assert R.predict(t).tolist() == [0.0, 1.0, 1.0, 1.0]


def test_changes_are_measured_from_the_start_and_missing_numbers_never_fire():
    t = pd.DataFrame([
        _rep("elbow_flexion", **{"elbow_left__min": 40.0, "shoulder_left__start": 20.0,
                                 "shoulder_left__max": 50.0, "shoulder_left__min": 20.0}),   # arm drifts 30°
        _rep("elbow_flexion", **{"elbow_left__min": 40.0, "trunk_tilt_left__start": 5.0,
                                 "trunk_tilt_left__min": -8.0}),                          # sways 13° the other way
        _rep("elbow_flexion", **{"elbow_left__min": np.nan, "elbow_right__min": np.nan}),  # never visible
    ])
    c = R.checks(t, "elbow_flexion")
    assert c.upper_arm_drift.tolist() == [True, False, False]
    assert c.trunk_tilt_change.tolist() == [False, True, False]
    assert not c.rom.iloc[2]


def test_the_working_side_is_the_named_side_or_the_better_visible_one():
    t = pd.DataFrame([_rep(side="right", **{"knee_left__reliable_share": 1.0, "knee_right__reliable_share": 0.1}),
                      _rep(**{"knee_left__reliable_share": 0.2, "knee_right__reliable_share": 0.9}),
                      _rep()])
    assert R.working_side(t, "knee").tolist() == ["right", "right", "left"]


def test_exercises_without_rules_get_no_prediction():
    t = pd.DataFrame([_rep("shoulder_flexion"), _rep("other"), _rep("squat")])
    p = R.predict(t)
    assert p.isna().tolist() == [True, True, False]


# ---------------------------------------------------------------- weights
def test_every_rep_weighs_the_same_and_the_classes_are_balanced():
    t = pd.DataFrame({"sample_id": ["a", "a", "b", "c", "c", "d"], "incorrect": [1, 1, 0, 0, 0, 0]})
    w = sample_weights(t)
    assert np.isclose(w[0] + w[1], w[2]) and np.isclose(w.mean(), 1.0)            # 2 views = 1 rep
    wb = sample_weights(t, "incorrect")
    assert np.isclose(wb[t.incorrect == 1].sum(), wb[t.incorrect == 0].sum())     # 1 incorrect rep vs 3 correct


# ---------------------------------------------------------------- the models train and predict
def _toy(n=120, seed=0):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    t = pd.DataFrame({"sample_id": [f"s{i // 2}" for i in range(n)], "knee_left__range": x,
                      "knee_left__min": rng.normal(size=n), "n_frames": 60, "duration_s": 2.0,
                      "family": rng.choice(["squat", "other"], size=n), "cam": "front",
                      "incorrect": (x + 0.3 * rng.normal(size=n) > 0).astype(int)})
    t.loc[::7, "knee_left__min"] = np.nan                                         # missing values are allowed
    return t


def test_every_model_kind_fits_and_gives_probabilities():
    t = _toy()
    cols = ["knee_left__range", "knee_left__min", "n_frames", "duration_s", "family", "cam"]
    small = {"logistic": {"C": 1.0},
             "rf": {"n_estimators": 20, "max_depth": 4, "min_samples_leaf": 2, "max_features": "sqrt"},
             "lgbm": dict(C.START["lgbm"], n_estimators=30, min_child_samples=5),
             "xgb": dict(C.START["xgb"], n_estimators=30)}
    for kind, params in small.items():
        p = C.fit_predict(kind, params, cols)(t.iloc[:80], t.iloc[80:])
        assert p.shape == (40,) and ((p >= 0) & (p <= 1)).all(), kind
        assert ((p > 0.5) == t.incorrect.iloc[80:].astype(bool)).mean() > 0.7, kind   # learns the easy rule


def test_a_forbidden_column_is_refused_at_training_time():
    t = _toy().assign(dataset="irds")
    try:
        C.fit("logistic", {"C": 1.0}, ["knee_left__range", "dataset"], t)
    except ValueError as e:
        assert "dataset" in str(e)
    else:
        raise AssertionError("the dataset name must never be a model input")


def test_out_of_fold_predictions_can_be_combined_and_rescored():
    oof = pd.DataFrame({"fold": [0, 0, 1, 1], "dataset": "irds", "family": ["squat", "other", "squat", "other"],
                        "y": [1, 0, 1, 0], "p": [0.9, 0.1, 0.2, 0.3]})
    r = cv.from_oof("x", "binary", oof)
    assert r.score("f1").tolist() == [1.0, 0.0]
    assert set(r.per_fold.group) == {"all", "dataset=irds", "family=squat", "family=other"}
    ok, why = cv.beats_on(pd.Series([0.8, 0.8, 0.8, 0.8, 0.7]), pd.Series([0.7, 0.7, 0.7, 0.7, 0.75]))
    assert ok and "4/5" in why


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
