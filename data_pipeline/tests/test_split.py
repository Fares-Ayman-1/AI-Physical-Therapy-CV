"""
Tests for phase 7 (SPLIT).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_split.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from data_pipeline import split as sp  # noqa: E402
from data_pipeline.labels import read_tables  # noqa: E402


def _people(dataset="kimore", groups=(("a", 10), ("b", 5), ("c", 2))):
    rows = [{"subject": f"{dataset}_{g}{i}", "dataset": dataset, "group": g} for g, n in groups for i in range(n)]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- assigning people
def test_about_a_fifth_of_every_group_is_test_and_the_rest_get_folds():
    p = sp.assign(_people())
    test = p[p.split == "test"].groupby("group").size()
    assert test["a"] == 2 and test["b"] == 1 and "c" not in test           # 20 %; a group of 2 stays in train
    assert p[p.split == "test"].fold.isna().all()
    folds = p[p.split == "train"].fold.astype(int)
    assert set(folds) == set(range(sp.N_FOLDS)) and folds.value_counts().max() - folds.value_counts().min() <= 1


def test_the_split_is_the_same_every_time_and_in_any_order():
    a = sp.assign(_people())
    b = sp.assign(_people().sample(frac=1, random_state=1))                # same people, shuffled rows
    assert a.sort_values("subject").reset_index(drop=True).equals(b.sort_values("subject").reset_index(drop=True))


def test_mobiphysio_is_test_only():
    p = sp.assign(_people("mobiphysio", (("all", 6),)))
    assert (p.split == "test").all() and p.fold.isna().all()


# ---------------------------------------------------------------- the leakage checks catch mistakes
def test_the_checks_catch_leaks():
    people = sp.assign(_people())
    samples = pd.DataFrame({"sample_id": [f"s{i}" for i in range(len(people))], "set_id": [f"r{i}" for i in range(len(people))],
                            "dataset": "kimore", "subject": people.subject, "split": people.split, "fold": people.fold})
    sets = samples.drop(columns="sample_id")
    assert sp.check(people, samples, sets) == []
    leak = pd.concat([samples, samples.iloc[[0]].assign(sample_id="extra", split="test" if samples.split[0] == "train" else "train")])
    assert any("two splits" in x for x in sp.check(people, leak, sets))   # one person in train AND test
    bad = people.copy()
    bad.loc[bad.split == "test", "fold"] = 0
    assert any("test person has a fold" in x for x in sp.check(bad, samples, sets))
    mobi = people.assign(dataset="mobiphysio")
    assert any("test-only" in x for x in sp.check(mobi, samples, sets))


# ---------------------------------------------------------------- scaling uses training rows only
def test_the_scaler_never_sees_test_rows():
    feats = pd.DataFrame({"sample_id": ["a", "b", "c", "d"], "knee__min": [10.0, 20.0, 30.0, 1000.0]})
    split = pd.Series({"a": "train", "b": "train", "c": "train", "d": "test"})
    s1 = sp.fit_scaler(feats, split)
    feats2 = feats.assign(knee__min=[10.0, 20.0, 30.0, -5e6])               # change only the test row
    assert sp.fit_scaler(feats2, split) == s1 and s1["knee__min"]["mean"] == 20.0
    scaled = sp.apply_scaler(feats, s1)
    assert np.isclose(scaled.knee__min[1], 0.0) and np.isclose(scaled.knee__min[2], 1.0)


# ---------------------------------------------------------------- real data (skipped if phase 7 not run)
def test_real_split():
    if not (sp.OUT / "people.csv").exists():
        return
    people = pd.read_csv(sp.OUT / "people.csv")
    samples, sets = pd.read_csv(sp.OUT / "samples.csv"), pd.read_csv(sp.OUT / "sets.csv")
    assert sp.check(people, samples, sets) == []
    labels, set_labels = read_tables()
    assert set(samples.sample_id) == set(labels.sample_id) and set(sets.set_id) == set(set_labels.set_id)
    assert (people[people.dataset == "mobiphysio"].split == "test").all()
    ex = samples[samples.dataset == "execheck"].copy()                     # mirror copy "m0-..." = same person
    name = ex.set_id.str.split("/").str[1]
    orig = dict(zip(name, ex.split))
    mirrors = ex[name.str.startswith("m")]
    pairs = [(orig[n[1:]], s) for n, s in zip(mirrors.set_id.str.split("/").str[1], mirrors.split) if n[1:] in orig]
    assert len(pairs) > 100 and all(a == b for a, b in pairs)            # each mirror with its original
    table = sp.training_table("rep_labelled")
    assert table.use_rep_labelled.all() and table.split.notna().all()
    assert not (table.unit == "multi_rep_file").any() and not (table.cut_reliability == "uncertain").any()
    scores = sp.training_table("set_score")
    assert scores.use_set_score.all() and (scores.score_scope == "set").all()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
