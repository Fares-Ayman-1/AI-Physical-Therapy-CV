"""
Tests for the shared model code (models/common) and phase 1.

    python -m pytest models/tests        (or)        python models/tests/test_common.py
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models import foundations as F  # noqa: E402
from models.common import cv, explog  # noqa: E402
from models.common import data as D  # noqa: E402
from models.common import metrics as M  # noqa: E402


def _reps(rows):
    """A small table: (sample_id, dataset, exercise, movement, view, subject, split, fold, correct)."""
    cols = ["sample_id", "dataset", "exercise", "movement", "view", "subject", "split", "fold", "correct"]
    t = pd.DataFrame(rows, columns=cols)
    t["rec_id"] = t.sample_id + "@" + t.view
    t["knee_left__range"] = np.arange(len(t), dtype=float)
    t["n_frames"], t["duration_s"] = 60, 2.0
    return D.add_columns(t)


def _folded(n_people=10, reps=4):
    """Two views per rep (3D data), each person in one fold."""
    rows = []
    for p in range(n_people):
        for r in range(reps):
            for view in ("front", "side_left"):
                rows.append((f"uiprmd/p{p}_r{r}", "uiprmd", "deep_squat", "squat", view, f"uiprmd_p{p}",
                             "train", p % 5, float((p + r) % 2)))
    return _reps(rows)


# ---------------------------------------------------------------- added columns
def test_families_join_datasets_and_look_alikes_stay_out():
    ds = pd.Series(["uiprmd", "execheck", "execheck", "irds", "kimore", "keraal"])
    ex = pd.Series(["sit_to_stand", "leg_extension", "squat", "shoulder_forward_elevation",
                    "lifting_of_the_arms", "flank_stretch"])
    mv = pd.Series([None, None, "squat", None, None, None], dtype=object)
    assert D.family_of(ds, ex, mv).tolist() == ["sit_to_stand", "knee_extension", "squat", "other", "other", "other"]
    t = _reps([("irds/a#r01", "irds", "shoulder_forward_elevation", None, "front", "irds_1", "train", 0, 1.0)])
    assert t.lookalike.all() and (t.family == "other").all()


def test_one_measured_row_per_rep_in_the_app_view_and_never_a_mirror():
    t = _reps([
        ("uiprmd/a#r01", "uiprmd", "deep_squat", "squat", "front", "uiprmd_s1", "train", 0, 1.0),
        ("uiprmd/a#r01", "uiprmd", "deep_squat", "squat", "side_left", "uiprmd_s1", "train", 0, 1.0),     # squat: side
        ("uiprmd/b#r01", "uiprmd", "hurdle_step", None, "front", "uiprmd_s1", "train", 0, 1.0),           # other: front
        ("uiprmd/b#r01", "uiprmd", "hurdle_step", None, "side_right", "uiprmd_s1", "train", 0, 1.0),
        ("keraal/c#r01", "keraal", "flank_stretch", None, "camera", "keraal_p1", "train", 0, 0.0),       # one real view
        ("execheck/0-squat#r01", "execheck", "squat", "squat", "side_left", "execheck_p0", "train", 0, 1.0),
        ("execheck/m0-squat#r01", "execheck", "squat", "squat", "side_left", "execheck_p0", "train", 0, 1.0),  # mirror
    ])
    assert t.measured.tolist() == [False, True, True, False, True, True, False]
    assert t.cam.tolist() == ["front", "side", "front", "side", "unknown", "side", "side"]
    assert t.incorrect.tolist() == [0, 0, 0, 0, 1, 0, 0]
    assert D.mirror_original("execheck/m0-squat#r01") == "execheck/0-squat#r01"


def test_an_unknown_camera_view_is_refused():
    try:
        _reps([("x/a#r01", "uiprmd", "deep_squat", "squat", "top", "s", "train", 0, 1.0)])
    except ValueError as e:
        assert "top" in str(e)
    else:
        raise AssertionError("an unknown view must be refused")


def test_inputs_are_an_allow_list():
    D.check_inputs(["knee_left__range", "n_frames", "duration_s", "family", "cam"])
    for bad in ("dataset", "subject", "fold", "correct", "annotator_a", "error_type_raw", "rep_score",
                "use_rep_labelled", "correct_status", "exercise", "new_column"):
        try:
            D.check_inputs(["knee_left__range", bad])
        except ValueError:
            continue
        raise AssertionError(f"{bad} must not be accepted as an input")


# ---------------------------------------------------------------- folds
def test_folds_keep_people_apart_and_validate_on_measured_rows_only():
    t = _folded()
    fs = cv.folds(t)
    assert len(fs) == 5
    for f in fs:
        assert not set(t.loc[f.train, "subject"]) & set(t.loc[f.val, "subject"])
        assert t.loc[f.val].measured.all() and (t.loc[f.val].view == "side_left").all()
        assert set(t.loc[f.train, "view"]) == {"front", "side_left"}        # training keeps both views
    seen = fs[0].val.append([f.val for f in fs[1:]])
    assert seen.is_unique and len(seen) == t.measured.sum()


def test_folds_refuse_a_person_in_two_folds():
    t = _folded()
    t.loc[t.index[0], "fold"] = 4 if t.loc[t.index[0], "fold"] != 4 else 3
    try:
        cv.folds(t)
    except AssertionError as e:
        assert "people in train and validation" in str(e)
    else:
        raise AssertionError("a person in two folds must be refused")


def test_test_people_never_reach_cross_validation():
    t = pd.concat([_folded(), _folded(3).assign(split="test", fold=np.nan,
                                                 subject=lambda x: x.subject + "_test")], ignore_index=True)
    seen = set()

    def fit_predict(train, val):
        seen.update(train.subject)
        seen.update(val.subject)
        return np.zeros(len(val))

    cv.cross_validate(t, fit_predict, task="binary", target="incorrect", name="t")
    assert not any(s.endswith("_test") for s in seen)
    assert set(t.loc[cv.test_rows(t), "subject"]) == {s for s in t.subject if s.endswith("_test")}


def test_cross_validate_checks_the_prediction_shape_and_keeps_oof_rows():
    t = _folded()
    r = cv.cross_validate(t, lambda tr, va: np.full(len(va), 0.3), task="binary", target="incorrect", name="t")
    assert len(r.oof) == t.measured.sum() and r.oof.sample_id.is_unique
    assert set(r.per_fold.group) == {"all", "dataset=uiprmd", "family=squat"}
    try:
        cv.cross_validate(t, lambda tr, va: np.zeros(3), task="binary", target="incorrect", name="t")
    except ValueError:
        pass
    else:
        raise AssertionError("a wrong prediction shape must be refused")


# ---------------------------------------------------------------- metrics
def test_binary_metrics_on_dummy_answers():
    y = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 0])                         # 20 % incorrect
    assert M.binary(y, np.zeros(10))["f1"] == 0.0                       # always correct
    m = M.binary(y, np.ones(10))                                        # always incorrect
    assert np.isclose(m["f1"], 2 * 0.2 / 1.2) and m["recall"] == 1.0 and np.isclose(m["bal_acc"], 0.5)
    perfect = M.binary(y, y.astype(float))
    assert perfect["f1"] == 1.0 and perfect["roc_auc"] == 1.0 and perfect["brier"] == 0.0
    one_class = M.binary(np.zeros(4), np.full(4, 0.2))
    assert np.isnan(one_class["roc_auc"]) and np.isnan(one_class["pr_auc"])


def test_multiclass_macro_f1_counts_only_present_classes():
    classes = ["a", "b", "c"]
    y = np.array(["a", "a", "b", "b"])
    proba = np.array([[1, 0, 0], [1, 0, 0], [0, 1, 0], [1, 0, 0]], dtype=float)
    m = M.multiclass(y, proba, classes)
    assert np.isclose(m["macro_f1"], (0.8 + 2 / 3) / 2) and np.isnan(m["f1_c"]) and m["accuracy"] == 0.75
    assert M.confusion(y, proba, classes).loc["b", "a"] == 1


def test_the_ladder_rule():
    def result(scores, by_ds):
        rows = [{"fold": k, "group": "all", "f1": s, "n": 1} for k, s in enumerate(scores)]
        rows += [{"fold": k, "group": f"dataset={d}", "f1": v, "n": 1} for d, v in by_ds.items() for k in range(5)]
        return cv.CVResult("r", "binary", pd.DataFrame(), pd.DataFrame(rows))
    old = result([0.70] * 5, {"irds": 0.6, "uiprmd": 0.8})
    assert cv.beats(result([0.75] * 5, {"irds": 0.65, "uiprmd": 0.85}), old, "f1")[0]
    assert not cv.beats(result([0.80, 0.80, 0.80, 0.60, 0.60], {"irds": 0.7, "uiprmd": 0.8}), old, "f1")[0]   # 3 wins
    ok, why = cv.beats(result([0.75] * 5, {"irds": 0.50, "uiprmd": 0.95}), old, "f1")                       # IRDS -0.10
    assert not ok and "irds" in why


def test_a_dataset_where_both_models_are_at_chance_does_not_veto():
    rng = np.random.default_rng(0)

    def result(scores, keraal_f1, keraal_p):
        y = np.tile([0, 1], 50)
        oof = pd.DataFrame({"fold": np.repeat(range(5), 20), "dataset": "keraal", "y": y, "p": keraal_p(y)})
        rows = [{"fold": k, "group": "all", "f1": s, "n": 1} for k, s in enumerate(scores)]
        rows += [{"fold": k, "group": "dataset=keraal", "f1": keraal_f1, "n": 1} for k in range(5)]
        return cv.CVResult("r", "binary", oof, pd.DataFrame(rows))

    noise = lambda y: rng.random(len(y))                                          # noqa: E731 - no signal at all
    learned = lambda y: np.clip(y * 0.6 + rng.random(len(y)) * 0.4, 0, 1)         # noqa: E731
    old = result([0.70] * 5, 0.70, noise)
    ok, why = cv.beats(result([0.75] * 5, 0.60, noise), old, "f1")               # -0.10 on KERAAL, both at chance
    assert ok and "not judged on keraal" in why
    assert not cv.beats(result([0.75] * 5, 0.60, noise), old, "f1", chance_auc=None)[0]    # the strict rule
    assert not cv.beats(result([0.75] * 5, 0.60, learned), result([0.70] * 5, 0.70, learned), "f1")[0]


# ---------------------------------------------------------------- experiment log
def test_running_a_step_again_replaces_its_log_row():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "log.csv"
        args = dict(data="d", inputs="i", settings="s", per_dataset="p", path=path)
        explog.log_run("A-1 logistic", cv_score="F1 0.70", **args)
        explog.log_run("A-2 trees", cv_score="F1 0.80", **args)
        log = explog.log_run("A-1 logistic", cv_score="F1 0.72", **args)
        assert log.model_step.tolist() == ["A-2 trees", "A-1 logistic"] and log.cv_score_mean_sd.iloc[-1] == "F1 0.72"
        assert explog.read_log(path).columns.tolist() == explog.COLUMNS


# ---------------------------------------------------------------- the app and the real data
def test_camera_views_match_the_app_library():
    lib = F.library_views()
    if not lib:
        return                                                          # backend not checked out
    assert lib == {k: v for k, v in D.APP_VIEW.items() if k != "other"}


def test_real_tables_pass_every_check():
    if not (ROOT / "data" / "interim" / "7_split" / "samples.csv").exists():
        return                                                          # data pipeline not run
    a, b = D.quality_table(), D.recognition_table()
    assert F.check_table(a, "a") == [] and F.check_table(b, "b") == []
    assert len(a) == 12065 and a.sample_id.nunique() == 6302 and a.measured.sum() == 5605
    u = b.drop_duplicates("sample_id")
    assert u[u.lookalike].sample_id.nunique() == 1015                  # 844 train + 171 test


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
