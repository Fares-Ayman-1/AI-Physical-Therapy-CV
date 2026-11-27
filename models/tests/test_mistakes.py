"""
Tests for model C1 (KERAAL error types): the table, leave-one-person-out, the ladder rule and the per-exercise
models.

    python -m pytest models/tests        (or)        python models/tests/test_mistakes.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.mistakes import keraal as K  # noqa: E402
from models.mistakes import lopo as L  # noqa: E402
from models.mistakes import table as TB  # noqa: E402


def keraal_rows():
    rec = ["keraal/G1A-RTK-R1-Brest-022", "keraal/G2A-ELK-S3-Roscoff-004", "keraal/G3-CTK-P1T1-Unknown-E2B3-4",
           "keraal/G3-CTK-P1T1-Unknown-C-5", "keraal/G1A-ELK-R2-Brest-001", "irds/x"]
    return pd.DataFrame({"rec_id": rec, "dataset": ["keraal"] * 5 + ["irds"],
                         "exercise": ["torso_rotation", "flank_stretch", "hiding_face", "hiding_face", "flank_stretch",
                                      "x"],
                         "error_type_raw": ["Error2", "Error1", "Error2", None, None, None],
                         "error_status": ["verified", "verified", "verified", "not_applicable", "disagreement",
                                          "not_available"],
                         "correct": [0.0, 0.0, 0.0, 1.0, 0.0, 1.0]})


def test_table_groups_codes_and_left_out_reps():
    k = TB.prepare(keraal_rows())
    assert k.group.tolist() == ["1A", "2A", "3", "3", "1A"]
    assert k.decoded.tolist() == [True, True, False, False, True]        # hiding face is never decoded
    e, f = TB.error_table(keraal_rows()), TB.four_class_table(keraal_rows())
    assert e.code.tolist() == ["Error2", "Error1", "Error2"]                # disagreement left out
    assert f.code4.tolist() == ["Error2", "Error1", "Error2", "correct"]


def toy(n_people=6, per=12, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n_people):
        for i in range(per):
            code = TB.CODES[i % 3]
            rows.append({"sample_id": f"p{p}_{i}", "rec_id": f"r{p}_{i}", "subject": f"p{p}", "split": "train",
                         "exercise": TB.EXERCISES[i % 2], "group": "3", "decoded": False, "duration_s": 2.0,
                         "code": code, "x1": TB.CODES.index(code) + rng.normal(0, 0.1), "x2": rng.normal()})
    return pd.DataFrame(rows)


def test_lopo_keeps_people_apart():
    t = toy()
    seen = []

    def fp(train, val):
        assert not set(train.subject) & set(val.subject)
        seen.append(val.subject.iloc[0])
        return np.full((len(val), 3), 1 / 3)
    oof = L.cross_validate(t, fp, TB.CODES, "code")
    assert sorted(seen) == sorted(t.subject.unique()) and len(oof) == len(t)


def test_macro_f1_uses_the_codes_present():
    assert L.macro_f1(["Error2", "Error2"], ["Error2", "Error1"]) == 2 / 3      # Error2 only: P 1, R 0.5
    assert np.isclose(L.macro_f1(["Error1", "Error2"], ["Error1", "Error2"]), 1.0)


def test_ladder_rule_and_per_exercise_models():
    t = toy()
    cols = ["x1", "x2"]
    mode = L.cross_validate(t, K.per_exercise_fp("mode", {}, cols), TB.CODES, "code")
    good = L.cross_validate(t, K.per_exercise_fp("logistic", {"C": 1.0}, cols), TB.CODES, "code")
    assert L.exercise_f1(good, TB.CODES)["mean"] > 0.9
    assert L.beats(good, mode, TB.CODES)[0] and not L.beats(mode, good, TB.CODES)[0]


def test_aligned_proba_fills_a_missing_code():
    class Fake:
        def predict_proba(self, x):
            return np.tile([0.25, 0.75], (len(x), 1))
    p = L.aligned_proba(Fake(), np.zeros((2, 1)), TB.CODES, ["Error1", "Error3"])
    assert np.allclose(p, [[0.25, 0, 0.75]] * 2)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
