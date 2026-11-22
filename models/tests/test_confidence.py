"""
Tests for model E (movement confidence): the tracking failures, the detectors, the confidence mapping and the
session rule.

    python -m pytest models/tests        (or)        python models/tests/test_confidence.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.confidence import detectors as DT  # noqa: E402
from models.confidence import failures as F  # noqa: E402
from models.confidence import simple as E  # noqa: E402


def _rep(n=40):
    """A rep [n, 13, 2]: the right arm swings, everything else stands still."""
    rng = np.random.default_rng(0)
    p = rng.normal(0, 0.01, size=(n, 13, 2)) + np.arange(13)[None, :, None] * 0.1
    swing = np.sin(np.linspace(0, np.pi, n))
    p[:, F.J["right_wrist"], 0] += swing
    p[:, F.J["right_elbow"], 0] += 0.5 * swing
    return p


# ---------------------------------------------------------------- tracking failures
def test_failures_are_reproducible_and_keep_the_shape():
    p = _rep()
    for kind in F.KINDS:
        a = F.break_rep(p, kind, F.rng_for("ds/x#r01@front", kind))
        b = F.break_rep(p, kind, F.rng_for("ds/x#r01@front", kind))
        assert a.shape == p.shape
        assert np.array_equal(a, b, equal_nan=True), kind
        assert not np.array_equal(a, p, equal_nan=True), kind


def test_each_failure_breaks_what_it_says():
    p = _rep()
    legs = F.break_rep(p, "legs_missing", F.rng_for("r", "legs_missing"))
    assert np.isnan(legs[:, F.LEGS]).all()
    assert np.isfinite(np.delete(legs, F.LEGS, axis=1)).all()

    frozen = F.break_rep(p, "frozen", F.rng_for("r", "frozen"))
    assert F.most_moving(p) == F.J["right_wrist"]
    assert np.allclose(frozen[:, F.J["right_wrist"]], p[0, F.J["right_wrist"]])
    assert np.array_equal(frozen[:, F.J["right_elbow"]], p[:, F.J["right_elbow"]])   # the elbow is above the wrist

    swap = F.break_rep(p, "swap", F.rng_for("r", "swap"))
    changed = np.flatnonzero((swap != p).any(axis=(1, 2)))
    assert np.array_equal(swap[changed[0]:changed[-1] + 1, F.J["left_wrist"]],
                          p[changed[0]:changed[-1] + 1, F.J["right_wrist"]])
    assert 0.4 * len(p) - 1 <= len(changed) <= 0.6 * len(p) + 1
    assert changed[0] > 0 and changed[-1] < len(p) - 1                   # the middle of the rep, not the ends

    jump = F.break_rep(p, "jump", F.rng_for("r", "jump"))
    moved = (jump != p).any(axis=2)
    assert moved.any(axis=0).sum() == 1                                   # one joint
    assert F.JUMP_FRAMES[0] <= moved.any(axis=1).sum() <= F.JUMP_FRAMES[1]
    step = np.linalg.norm(jump - p, axis=2).max()
    assert F.JUMP[0] - 1e-9 <= step <= F.JUMP[1] + 1e-9

    jitter = F.break_rep(p, "jitter", F.rng_for("r", "jitter"))
    assert abs(np.std(jitter - p) - F.JITTER) < 0.02


# ---------------------------------------------------------------- detectors
def _normal(n=400, d=10, k=3, seed=1):
    """Normal reps that live near a k-dimensional plane in d dimensions."""
    rng = np.random.default_rng(seed)
    basis = rng.normal(size=(k, d))
    return rng.normal(size=(n, k)) @ basis + rng.normal(0, 0.05, size=(n, d)), basis


def test_mahalanobis_scores_outliers_higher():
    X, basis = _normal()
    det = DT.Mahalanobis(k=3).fit(X)
    inside = det.score(X[:50])
    far = det.score(X[:50] + 6 * basis[0])
    assert (far > np.median(inside)).mean() > 0.95


def test_the_residual_sees_what_the_components_miss():
    X, basis = _normal()
    off = np.linalg.svd(basis)[2][-1]                                     # a direction off the plane
    plain, both = DT.Mahalanobis(k=3).fit(X), DT.Mahalanobis(k=3, residual=True).fit(X)
    y = X[:50] + 1.0 * off * X.std()
    gain_plain = np.median(plain.score(y)) / np.median(plain.score(X[:50]))
    gain_both = np.median(both.score(y)) / np.median(both.score(X[:50]))
    assert gain_both > 5 * gain_plain


def test_missing_values_and_constant_columns():
    X, _ = _normal(d=6)
    X[::3, 0] = np.nan
    X[:, 1] = np.nan                                                      # never known
    X[:, 2] = 7.0                                                         # never varies
    det = DT.Mahalanobis(k=3).fit(X)
    assert det.fill[1] == 0.0 and det.sd[2] == 1.0
    assert np.isfinite(det.score(X)).all()
    for d in (DT.IForest(), DT.KNN(k=5)):
        assert np.isfinite(d.fit(X).score(X)).all()


def test_knn_is_zero_on_its_own_points():
    X, _ = _normal(n=50)
    assert np.allclose(DT.KNN(k=1).fit(X).score(X), 0.0, atol=1e-6)


# ---------------------------------------------------------------- score -> confidence
def test_confidence_is_the_share_of_less_normal_held_out_reps():
    held = np.array([1.0, 2.0, 3.0, 4.0])
    assert DT.confidence(np.array([0.0, 2.0, 2.5, 4.0, 9.0]), held).tolist() == [1.0, 0.5, 0.5, 0.0, 0.0]


def test_stretch_keeps_the_order_and_the_alert_point():
    c = np.linspace(0, 1, 101)
    assert np.array_equal(DT.stretch(c, 0.2, 0.2), c)                     # the plain mapping is unchanged
    for at in (0.1, 0.05, 0.03, 0.01):
        s = DT.stretch(c, at, 0.2)
        assert (np.diff(s) > 0).all() and s[0] == 0 and abs(s[-1] - 1) < 1e-12
        assert DT.stretch(np.array([at]), at, 0.2)[0] <= 0.2              # exactly `at` stays at the alert's 0.2
        assert ((s <= 0.2) == (c <= at + 1e-12)).all()


# ---------------------------------------------------------------- sessions and views
def test_sessions_chunk_one_persons_reps_and_apply_the_rule():
    s = pd.DataFrame({"fold": 0, "family": "squat", "subject": "a", "rec_id": [f"r{i:02d}" for i in range(23)]})
    conf = pd.Series([0.1] * 6 + [0.9] * 4 + [0.9] * 10 + [0.1] * 3, index=s.index)
    out = E.sessions(s, conf, ["fold", "family", "subject"])
    assert out.reps.tolist() == [10, 10]                                  # the last 3 reps are too few
    assert out.fires.tolist() == [True, False]


def test_in_view_follows_the_app_camera():
    t = pd.DataFrame({"dataset": ["irds", "irds", "keraal"], "view": ["front", "side_left", "camera"]})
    assert E.in_view(t, "squat").tolist() == [False, True, True]          # the app films squats from the side
    assert E.in_view(t, "shoulder_abduction").tolist() == [True, False, True]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
