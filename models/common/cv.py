"""Person-grouped cross-validation: the one way every model is trained and measured.

    result = cross_validate(table, fit_predict, task="binary", name="A-1 logistic")

fit_predict(train, val) gets two DataFrames and returns predictions for `val`:
  task "binary"     a 1-D array: probability of the positive class (model A: incorrect)
  task "multiclass" a 2-D array [len(val), len(classes)] of class probabilities
  task "regression" a 1-D array: the predicted number (model D: the clinical score)

The rules it enforces:
  - folds come from the split (by person, seed 20261017); a person is never in train and validation
  - train = training people of the other 4 folds, ALL their rows (both views, mirror copies)
  - validation = the fold's `measured` rows only: one row per repetition, never a mirror copy
  - the test people are not touched here; `test_rows` is for the one final test
Everything fitted on numbers (scaling, imputation, thresholds) must be fitted inside fit_predict, on
`train` only.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

from . import metrics as M
from .data import ARTIFACTS

N_FOLDS = 5
KEEP = ("sample_id", "rec_id", "dataset", "subject", "family", "exercise", "cam", "fold", "group")


@dataclass
class Fold:
    k: int
    train: pd.Index
    val: pd.Index


def folds(t: pd.DataFrame, n_folds: int = N_FOLDS) -> list[Fold]:
    pool = t[t.split == "train"]
    out = []
    for k in range(n_folds):
        tr = pool.index[pool.fold != k]
        va = pool.index[(pool.fold == k) & pool.measured]
        shared = set(t.loc[tr, "subject"]) & set(t.loc[va, "subject"])
        if shared:
            raise AssertionError(f"fold {k}: people in train and validation: {sorted(shared)[:5]}")
        out.append(Fold(k, tr, va))
    return out


def test_rows(t: pd.DataFrame) -> pd.Index:
    """The final test rows (test people, measured rows). Use ONCE, at the very end."""
    return t.index[(t.split == "test") & t.measured]


@dataclass
class CVResult:
    name: str
    task: str
    oof: pd.DataFrame                                  # one row per measured validation rep
    per_fold: pd.DataFrame                             # one row per fold x group, one column per metric
    classes: list = field(default_factory=list)

    def score(self, metric: str, group: str = "all") -> pd.Series:
        """The metric per fold, for the group "all", a dataset ("dataset=irds") or a family."""
        f = self.per_fold[self.per_fold.group == group]
        return f.set_index("fold")[metric]

    def mean(self, metric: str, group: str = "all") -> float:
        return float(self.score(metric, group).mean())

    def summary(self, metric: str, by: str = "dataset") -> pd.DataFrame:
        """mean ± sd over the folds of every group of one kind (dataset or family) and of all rows."""
        rows = []
        for g in ["all"] + sorted(x for x in self.per_fold.group.unique() if x.startswith(f"{by}=")):
            s = self.score(metric, g)
            n = int(self.per_fold.loc[self.per_fold.group == g, "n"].sum())
            rows.append({"group": g.split("=", 1)[-1], "n": n, metric: M.mean_sd(s)})
        return pd.DataFrame(rows)


def _scores(task: str, y, p, classes) -> dict:
    if task == "regression":
        return M.regression(y, p)
    return M.binary(y, p) if task == "binary" else M.multiclass(y, p, classes)


def cross_validate(t: pd.DataFrame, fit_predict: Callable, *, task: str, target: str, name: str,
                   classes=None, groups=("dataset", "family")) -> CVResult:
    if task not in ("binary", "multiclass", "regression"):
        raise ValueError(task)
    classes = list(classes or [])
    parts = []
    for f in folds(t):
        if len(f.val) == 0:                                  # a small subset can have no one in a fold
            continue
        train, val = t.loc[f.train], t.loc[f.val]
        p = np.asarray(fit_predict(train, val), dtype=float)
        expected = (len(val), len(classes)) if task == "multiclass" else (len(val),)
        if p.shape != expected:
            raise ValueError(f"fit_predict returned shape {p.shape}, expected {expected}")
        o = val[[c for c in KEEP if c in val]].copy()
        o["y"] = val[target].to_numpy()
        if task == "multiclass":
            o[[f"p_{c}" for c in classes]] = p
        else:
            o["p"] = p
        parts.append(o)
    return from_oof(name, task, pd.concat(parts), classes, groups)


def from_oof(name: str, task: str, oof: pd.DataFrame, classes=None, groups=("dataset", "family")) -> CVResult:
    """Scores per fold and group from out-of-fold predictions (also for predictions put together from
    several models, for example a shared model and per-exercise models)."""
    classes = list(classes or [])
    rows = []
    for k, o in oof.groupby("fold"):
        p = o[[f"p_{c}" for c in classes]].to_numpy() if task == "multiclass" else o.p.to_numpy()
        rows.append({"fold": int(k), "group": "all", **_scores(task, o.y, p, classes)})
        for g in groups:
            for value, idx in o.groupby(g).groups.items():
                sel = o.index.get_indexer(idx)
                rows.append({"fold": int(k), "group": f"{g}={value}", **_scores(task, o.y.iloc[sel], p[sel], classes)})
    return CVResult(name, task, oof, pd.DataFrame(rows), classes)


def slug(name: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in name.lower()).strip("_")


def save_oof(result: CVResult) -> str:
    """Keep the out-of-fold predictions (models/artifacts/oof/) for ensembles and calibration later."""
    folder = ARTIFACTS / "oof"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{slug(result.name)}.pkl"
    result.oof.to_pickle(path)
    return str(path)


def beats_on(new: pd.Series, old: pd.Series, higher_is_better: bool = True) -> tuple[bool, str]:
    """The ladder rule on two series of fold scores (for one group, e.g. one exercise): a better mean and
    better in at least 4 of 5 folds (80 % of the folds both have). For an error (MAE) lower is better."""
    both = pd.concat([new, old], axis=1, keys=["new", "old"]).dropna()
    if both.empty:
        return False, "no common folds"
    sign = 1 if higher_is_better else -1
    wins = int((sign * both.new > sign * both.old).sum())
    need = int(np.ceil(0.8 * len(both)))
    ok = sign * both.new.mean() > sign * both.old.mean() and wins >= need
    return ok, f"mean {both.new.mean():.3f} vs {both.old.mean():.3f}, wins {wins}/{len(both)} folds"


CHANCE_AUC = 0.55


def pooled_auc(result: CVResult, dataset: str) -> float:
    """ROC-AUC of a binary result on one dataset, all folds pooled (NaN when it cannot be computed)."""
    o = result.oof
    if result.task != "binary" or o.empty or "dataset" not in o:
        return np.nan
    o = o[o.dataset == dataset]
    return M.binary(o.y, o.p)["roc_auc"] if len(o) else np.nan


def beats(new: CVResult, old: CVResult, metric: str, margin: float = 0.03,
          chance_auc: float | None = CHANCE_AUC, higher_is_better: bool = True) -> tuple[bool, str]:
    """The ladder rule: a new step counts as better only if its mean is higher, it wins in at least 4 of
    the 5 folds, and it is not worse by more than `margin` on any dataset. With higher_is_better=False
    (an error such as MAE) "better" means lower and `margin` is in the metric's own units.

    A dataset on which BOTH models are at chance (pooled ROC-AUC below `chance_auc`) is left out of the
    per-dataset part: neither model has learned anything there to lose, and its score differences are noise
    (agreed with the team on 2026-11-12, after KERAAL vetoed a model that was better everywhere else)."""
    a, b = new.score(metric), old.score(metric)
    sign = 1 if higher_is_better else -1
    wins = int((sign * a > sign * b).sum())
    worse, skipped = [], []
    for g in sorted(x for x in new.per_fold.group.unique() if x.startswith("dataset=")):
        if g in set(old.per_fold.group):
            ds = g.split("=", 1)[1]
            if chance_auc is not None:
                auc_new, auc_old = pooled_auc(new, ds), pooled_auc(old, ds)
                if auc_new < chance_auc and auc_old < chance_auc:
                    skipped.append(f"{ds} (both at chance: ROC-AUC {auc_new:.2f} / {auc_old:.2f})")
                    continue
            d = new.mean(metric, g) - old.mean(metric, g)
            if sign * d < -margin:
                worse.append(f"{ds} {d:+.3f}")
    ok = sign * a.mean() > sign * b.mean() and wins >= 4 and not worse
    why = f"mean {a.mean():.3f} vs {b.mean():.3f}, wins {wins}/{len(a)} folds"
    if worse:
        why += f", worse on {', '.join(worse)}"
    if skipped:
        why += f"; not judged on {', '.join(skipped)}"
    return ok, why
