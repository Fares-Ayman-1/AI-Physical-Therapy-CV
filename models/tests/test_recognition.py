"""
Tests for model B (exercise recognition): the 2-second windows and the classic models on them.

    python -m pytest models/tests        (or)        python models/tests/test_recognition.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.common import tabular as T  # noqa: E402
from models.recognition import classic as C  # noqa: E402
from models.recognition import windows as W  # noqa: E402


# ---------------------------------------------------------------- windows
def test_short_reps_are_padded_with_their_rest_pose_and_long_ones_sliced():
    short = np.arange(40, dtype=float).reshape(20, 2)                          # 20 frames
    w = W.cut(short, 0, window=60)
    assert w.shape == (60, 2)
    assert (w[:20] == short[0]).all() and (w[20:40] == short).all() and (w[40:] == short[-1]).all()
    long = np.arange(200, dtype=float).reshape(100, 2)
    assert (W.cut(long, 30, window=60) == long[30:90]).all()


def test_window_starts_are_centred_or_random_but_always_the_same():
    assert W.starts(40, "a") == [("centre", 0)]                                 # short: one padded window
    s = W.starts(100, "x@front")
    assert s[0] == ("centre", 20) and [k for k, _ in s] == ["centre", "random_1", "random_2"]
    assert all(0 <= start <= 40 for _, start in s)
    assert W.starts(100, "x@front") == s and W.starts(100, "y@front") != s     # fixed per rec_id


# ---------------------------------------------------------------- models on windows
def _toy(n_reps=60, seed=0):
    """Reps of squat (big knee range) and other (small), 2 windows each, both in the windows table."""
    rng = np.random.default_rng(seed)
    fam = np.where(np.arange(n_reps) % 2 == 0, "squat", "other")
    rows = pd.DataFrame({"rec_id": [f"r{i}@front" for i in range(n_reps)],
                         "sample_id": [f"r{i}" for i in range(n_reps)], "family": fam})
    win = []
    for r, f in zip(rows.rec_id, fam, strict=True):
        for kind in ("centre", "random_1"):
            big = f == "squat"
            w = {"rec_id": r, "window": kind}
            w.update({f"{j}_{s}__range": rng.normal(15, 3) for j in ("hip", "shoulder", "elbow")
                      for s in ("left", "right")})                                # small: no other rule fires
            w.update({"knee_left__range": (80 if big else 10) + rng.normal(0, 5),
                      "knee_right__range": (75 if big else 12) + rng.normal(0, 5)})
            win.append(w)
    return rows, pd.DataFrame(win)


def test_a_model_on_windows_gives_all_seven_class_probabilities():
    rows, win = _toy()
    cols = ["knee_left__range", "knee_right__range", "hip_left__range"]
    small = {"logistic": {"C": 1.0}, "lgbm": dict(T.START["lgbm"], n_estimators=30, min_child_samples=5),
             "xgb": dict(T.START["xgb"], n_estimators=30)}
    for kind, params in small.items():
        p = C.fit_predict(kind, params, cols, win)(rows.iloc[:40], rows.iloc[40:])
        assert p.shape == (20, len(C.CLASSES)) and np.allclose(p.sum(axis=1), 1), kind
        assert p[:, [i for i, c in enumerate(C.CLASSES) if c not in ("squat", "other")]].max() == 0  # unseen classes
        pred = np.asarray(C.CLASSES)[p.argmax(axis=1)]
        assert (pred == rows.family.iloc[40:].to_numpy()).mean() > 0.9, kind


def test_validation_uses_only_the_centred_window():
    rows, win = _toy()
    c = C.centre_windows(rows.iloc[:5], win)
    assert (c.window == "centre").all() and list(c.index) == list(rows.rec_id.iloc[:5])


def test_fingerprints_add_the_gain_shares_over_exercises():
    a = {"result": None, "datasets": [], "gain_share": pd.Series({"x__max": 0.5, "y__min": 0.3, "z__std": 0.2})}
    b = {"result": None, "datasets": [], "gain_share": pd.Series({"y__min": 0.6, "w__end": 0.4})}
    top = C.fingerprints({"squat": a, "shoulder_abduction": b})
    assert top[:2] == ["y__min", "x__max"] and set(top) == {"x__max", "y__min", "z__std", "w__end"}


def test_the_angle_rule_and_the_model_check_in_the_verification_table():
    rows, win = _toy(8)
    rows.index = range(100, 108)
    oof = pd.DataFrame({"y": rows.family.to_numpy()}, index=rows.index)
    for c in C.CLASSES:                                                          # a perfect model
        oof[f"p_{c}"] = (rows.family == c).astype(float).to_numpy()
    v = C.verification(oof, rows, win).set_index("planned exercise").loc["squat"]
    assert v["model: accepts it"] == "100%" and v["model: accepts something else"] == "0%"
    assert v["rule: accepts it"] == "100%" and v["rule: accepts something else"] == "0%"   # knee range 80 vs 10


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
