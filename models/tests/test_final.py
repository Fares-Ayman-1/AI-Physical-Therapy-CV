"""
Tests for phase 10: the person bootstrap and the report helpers.

    python -m pytest models/tests        (or)        python models/tests/test_final.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.final import test as T  # noqa: E402


def people(n_people=6, per=20, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"subject": np.repeat([f"p{i}" for i in range(n_people)], per),
                         "x": rng.normal(size=n_people * per)})


def test_boot_needs_two_people():
    lo, hi = T.boot(people(n_people=1), lambda d: d.x.mean())
    assert np.isnan(lo) and np.isnan(hi)
    assert T.with_ci(people(n_people=1), lambda d: d.x.mean()).endswith("(1 person)")


def test_boot_resamples_people_not_rows():
    d = people()
    d["x"] = d.subject.str[1:].astype(float)          # every row of a person has the same value
    lo, hi = T.boot(d, lambda z: z.x.mean())
    assert 0 <= lo <= d.x.mean() <= hi <= 5
    assert hi - lo > 0.5                              # 6 people: a wide interval, not a row-level one


def test_first_reads_the_number_before_the_interval():
    assert T.first("0.758 [0.637, 0.819]") == 0.758
    assert T.first("1.000 (1 person)") == 1.0


def test_e_auc_direction():
    assert T.auc(np.array([0.1, 0.2]), np.array([0.8, 0.9])) == 1.0
    assert np.isnan(T.auc(np.array([]), np.array([1.0])))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
