"""Leave-one-person-out for model C1 (the guide: the 5 folds are too uneven for KERAAL's few people).

    oof = cross_validate(t, fit_predict, classes, target)

Every training person is left out once; fit_predict(train, val) returns class probabilities [len(val), K] in
the order of `classes`. Per person there are 2 to 125 reps, so scores per left-out person mean little: every
score here is computed on the out-of-fold predictions of all people pooled.

The ladder rule of this phase (`beats`): a new step is kept only if its macro F1, averaged over the 3
exercises, is higher; it is higher on at least 2 of the 3 exercises; and it is at least as good in 80 % of
person bootstraps (the people are drawn again with replacement, both steps scored on the same draw). The
bootstrap stands in for "better in 4 of 5 folds".
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

KEEP = ("sample_id", "rec_id", "subject", "exercise", "group", "decoded", "duration_s")
N_BOOT = 1000
BOOT_SHARE = 0.8
SEED = 20261127


def cross_validate(t: pd.DataFrame, fit_predict: Callable, classes, target: str) -> pd.DataFrame:
    pool = t[t.split == "train"]
    parts = []
    for person in sorted(pool.subject.unique()):
        train, val = pool[pool.subject != person], pool[pool.subject == person]
        p = np.asarray(fit_predict(train, val), dtype=float)
        if p.shape != (len(val), len(classes)):
            raise ValueError(f"fit_predict returned {p.shape}, expected {(len(val), len(classes))}")
        o = val[[c for c in KEEP if c in val]].copy()
        o["y"] = val[target].to_numpy()
        o[[f"p_{c}" for c in classes]] = p
        parts.append(o)
    return pd.concat(parts)


def predicted(oof: pd.DataFrame, classes) -> np.ndarray:
    return np.asarray(classes)[oof[[f"p_{c}" for c in classes]].to_numpy().argmax(axis=1)]


def macro_f1(y, pred, labels=None) -> float:
    """Macro F1 over the codes that occur in y (an absent code would count as 0 and only measure its absence)."""
    y = np.asarray(y)
    labels = sorted(set(y)) if labels is None else list(labels)
    return float(f1_score(y, pred, labels=labels, average="macro", zero_division=0)) if len(y) else np.nan


def scores(oof: pd.DataFrame, classes, by: str = "exercise") -> pd.DataFrame:
    """Pooled macro F1 and accuracy per value of `by`, and their mean over those values."""
    pred = predicted(oof, classes)
    rows = []
    for g, idx in oof.groupby(by).indices.items():
        y = oof.y.to_numpy()[idx]
        rows.append({by: g, "reps": len(idx), "codes": len(set(y)), "macro_f1": macro_f1(y, pred[idx]),
                     "accuracy": float(accuracy_score(y, pred[idx]))})
    out = pd.DataFrame(rows)
    mean = {by: "mean", "reps": int(out.reps.sum()), "codes": np.nan, "macro_f1": float(out.macro_f1.mean()),
            "accuracy": float(out.accuracy.mean())}
    return pd.concat([out, pd.DataFrame([mean])], ignore_index=True)


def exercise_f1(oof: pd.DataFrame, classes) -> pd.Series:
    s = scores(oof, classes)
    return s.set_index("exercise").macro_f1


def bootstrap_share(new: pd.DataFrame, old: pd.DataFrame, classes, n: int = N_BOOT, seed: int = SEED) -> float:
    """Share of person bootstraps in which `new` has at least the mean macro F1 of `old`."""
    rng = np.random.default_rng(seed)
    people = np.array(sorted(new.subject.unique()))
    pn, po = predicted(new, classes), predicted(old.loc[new.index], classes)
    by_person = {p: np.flatnonzero(new.subject.to_numpy() == p) for p in people}
    y, ex = new.y.to_numpy(), new.exercise.to_numpy()
    wins = 0
    for _ in range(n):
        idx = np.concatenate([by_person[p] for p in rng.choice(people, len(people), replace=True)])
        a = [macro_f1(y[idx][ex[idx] == e], pn[idx][ex[idx] == e]) for e in np.unique(ex[idx])]
        b = [macro_f1(y[idx][ex[idx] == e], po[idx][ex[idx] == e]) for e in np.unique(ex[idx])]
        wins += np.nanmean(a) >= np.nanmean(b)
    return wins / n


def beats(new: pd.DataFrame, old: pd.DataFrame, classes) -> tuple[bool, str]:
    a, b = exercise_f1(new, classes), exercise_f1(old, classes)
    ex_a, ex_b = a.drop("mean"), b.drop("mean")
    wins = int((ex_a > ex_b).sum())
    share = bootstrap_share(new, old, classes)
    ok = a["mean"] > b["mean"] and wins >= 2 and share >= BOOT_SHARE
    return ok, (f"macro F1 {a['mean']:.3f} vs {b['mean']:.3f}, higher on {wins}/3 exercises, "
                f"at least as good in {share:.0%} of person bootstraps")


def aligned_proba(model, x, classes, fitted_classes) -> np.ndarray:
    """predict_proba in the order of `classes`; a code missing from the training rows gets probability 0."""
    p = model.predict_proba(x)
    out = np.zeros((len(x), len(classes)))
    for j, c in enumerate(fitted_classes):
        out[:, list(classes).index(c)] = p[:, j]
    return out
