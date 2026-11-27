"""
Tests for model D (clinical score): the set table, the app-formula check (D2), the multiple-instance model and
the regression parts of the shared cross-validation.

    python -m pytest models/tests        (or)        python models/tests/test_clinical.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.clinical import mil  # noqa: E402
from models.clinical import score_check as C  # noqa: E402
from models.clinical import sets as S  # noqa: E402
from models.common import cv  # noqa: E402
from models.common import metrics as M  # noqa: E402


def rep_rows(set_id, subject, exercise, view, n, **cols):
    rows = pd.DataFrame({"set_id": set_id, "subject": subject, "dataset": "kimore", "exercise": exercise,
                         "view": view, "rep_index": np.arange(1, n + 1), "duration_s": np.linspace(2, 3, n)})
    for k, v in cols.items():
        rows[k] = v
    return rows


def test_set_features_aggregate_the_reps():
    r = rep_rows("kimore/E_ID1_Es5", "kimore_E_ID1", "squatting", "side_left", 3,
                 knee_left__range=[60.0, 70.0, 80.0], knee_right__range=[40.0, 50.0, 60.0])
    f = S.set_features(r).iloc[0]
    assert f["knee_left__range__mean"] == 70 and f["knee_left__range__min"] == 60
    assert f["knee_left__range__max"] == 80 and np.isclose(f["knee_left__range__std"], 10)
    assert f["n_reps"] == 3 and np.isclose(f["duration_mean"], 2.5)
    assert np.isclose(f["duration_cv"], np.std([2, 2.5, 3], ddof=1) / 2.5)
    assert np.isclose(f["moving_range_mean"], 60)                      # knee: mean of left and right
    assert np.isclose(f["moving_range_cv"], 10 / 60)


def test_a_single_rep_set_has_no_spread():
    r = rep_rows("kimore/E_ID1_Es1", "kimore_E_ID1", "lifting_of_the_arms", "front", 1,
                 shoulder_left__range=[100.0], shoulder_right__range=[90.0])
    f = S.set_features(r).iloc[0]
    assert np.isnan(f["shoulder_left__range__std"]) and np.isnan(f["duration_cv"])


def test_build_keeps_one_view_and_refuses_mixed_people():
    scores = pd.DataFrame({"set_id": ["kimore/E_ID1_Es5", "kimore/P_ID2_Es1"], "dataset": "kimore",
                           "subject": ["kimore_E_ID1", "kimore_P_ID2"],
                           "exercise": ["squatting", "lifting_of_the_arms"],
                           "use_set_score": True, "score_status": "verified", "split": "train", "fold": [0.0, 1.0],
                           "score": [45.0, 30.0], "score_po": [14.0, 9.0], "score_cf": [31.0, 21.0]})
    reps = pd.concat([rep_rows("kimore/E_ID1_Es5", "kimore_E_ID1", "squatting", v, 2, knee_left__range=50.0,
                               knee_right__range=50.0) for v in ("front", "side_left")]
                     + [rep_rows("kimore/P_ID2_Es1", "kimore_P_ID2", "lifting_of_the_arms", v, 2,
                                 shoulder_left__range=80.0, shoulder_right__range=80.0)
                        for v in ("front", "side_left")],
                     ignore_index=True)
    t, r = S.build(scores, reps)
    views = set(zip(r.exercise, r.view, strict=True))
    assert views == {("squatting", "side_left"), ("lifting_of_the_arms", "front")}
    assert t.set_index("set_id").n_reps.tolist() == [2, 2]
    assert t.group.tolist() == ["E", "P"] and t.healthy.tolist() == [True, False]
    bad = reps.copy()
    bad.loc[(bad.view == "side_left") & (bad.exercise == "squatting"), "subject"] = ["kimore_E_ID1", "kimore_NE_ID9"]
    try:
        S.build(scores, bad)
    except AssertionError:
        pass
    else:
        raise AssertionError("a set with reps of two people was accepted")


def test_compact_columns_are_in_the_guides_range():
    assert 30 <= len(S.COMPACT_COLUMNS) <= 60
    assert S.person_group(pd.Series(["kimore_NE_ID3", "kimore_S_ID10"])).tolist() == ["NE", "S"]


def test_set_parts_follow_the_app_formula():
    reps = pd.DataFrame({"set_id": "s1", "knee_left__start": [170.0, 170.0, np.nan],
                         "knee_right__start": [170.0, 170.0, 168.0], "knee_left__min": [100.0, 135.0, np.nan],
                         "knee_right__min": [100.0, 135.0, 90.0], "trunk_tilt_left__max": [20.0, 55.0, np.nan],
                         "trunk_tilt_right__max": [20.0, 55.0, 10.0], "trunk_tilt_mid__max": 0.0,
                         "duration_s": [2.0, 2.0, 3.0]})
    p = pd.Series([0.1, 0.7, 0.2], index=reps.index)
    s = C.set_parts(reps, p).iloc[0]
    rom = np.array([70.0, 35.0, 78.0])                                 # left knee, the right one when left is missing
    assert np.isclose(s.rom_achievement, np.mean(np.minimum(1, rom / 70)))
    assert np.isclose(s.correct_ratio, 2 / 3)
    d = np.array([2.0, 2.0, 3.0])
    assert np.isclose(s.tempo, 1 - d.std() / d.mean())
    assert np.isclose(s.stability, 2 / 3)                              # one rep over the 50 deg trunk rule
    want = 100 * (0.35 * s.rom_achievement + 0.35 * s.correct_ratio + 0.15 * s.tempo + 0.15 * s.stability)
    assert np.isclose(s.app_score, want)
    assert C.tempo(pd.Series([2.0])) == 1.0


def test_fitted_weights_recover_a_known_formula():
    rng = np.random.default_rng(0)
    parts = pd.DataFrame(rng.uniform(0, 1, (200, 4)), columns=list(C.PARTS))
    true = {"rom_achievement": 0.6, "correct_ratio": 0.0, "tempo": 0.1, "stability": 0.3}
    y = 12 + 0.4 * C.formula(parts, true)                              # any straight line of the score
    w = C.fit_weights(parts, y)
    assert np.isclose(sum(w.values()), 1) and min(w.values()) >= 0
    assert all(abs(w[k] - true[k]) < 1e-6 for k in C.PARTS)


def test_regression_metrics_and_cv():
    m = M.regression([10, 20, 30, 40], [12, 18, 33, 40])
    assert np.isclose(m["mae"], 7 / 4) and np.isclose(m["rmse"], np.sqrt(17 / 4)) and np.isclose(m["spearman"], 1)
    assert np.isnan(M.regression([1, 2, 3], [5, 5, 5])["spearman"])
    rng = np.random.default_rng(1)
    t = pd.DataFrame({"subject": [f"p{i // 3}" for i in range(60)], "split": "train", "measured": True,
                      "fold": [float((i // 3) % 5) for i in range(60)], "exercise": "squatting",
                      "group": "E", "score": rng.uniform(10, 50, 60)})
    res = cv.cross_validate(t, lambda tr, va: np.full(len(va), tr.score.mean()), task="regression",
                            target="score", name="mean", groups=("exercise", "group"))
    assert len(res.oof) == 60 and {"mae", "rmse", "spearman"} <= set(res.per_fold.columns)
    assert "group=E" in set(res.per_fold.group)
    perfect = cv.cross_validate(t, lambda tr, va: va.score.to_numpy(), task="regression", target="score",
                                name="perfect", groups=("exercise",))
    assert cv.beats(perfect, res, "mae", higher_is_better=False)[0]
    assert not cv.beats(res, perfect, "mae", higher_is_better=False)[0]


def test_mil_ignores_padding_and_keeps_a_rep():
    model = mil.SetModel(5, 4, 16, 0.0).eval()
    x = torch.randn(2, 4, 5)
    mask = torch.tensor([[True, True, False, False], [True, True, True, True]])
    ex = torch.eye(4)[:2]
    out = model(x, mask, ex)
    x2 = x.clone()
    x2[0, 2:] = 99.0                                                    # padded slots of the first set change
    assert out.shape == (2,) and torch.allclose(out, model(x2, mask, ex))
    w = model.weights(x, mask, ex)
    assert torch.allclose(w.sum(dim=1), torch.ones(2)) and float(w[0, 2:].sum().detach()) == 0
    gen = torch.Generator().manual_seed(0)
    kept = mil.drop_reps(mask, 0.99, gen)
    assert kept.any(dim=1).all() and not (kept & ~mask).any()


def test_rep_scaler_fills_missing_values():
    x = np.array([[1.0, np.nan], [3.0, 4.0], [5.0, 6.0]])
    s = mil.RepScaler().fit(x)
    z = s.transform(x)
    assert not np.isnan(z).any() and np.allclose(z.mean(axis=0), 0, atol=1e-6)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
