"""Ensembles, calibration and decision thresholds on out-of-fold predictions (guide 01 and 02, step 5).

Everything is CROSS-FITTED: for the predictions of fold k, the calibration map or the thresholds are fitted on
the other 4 folds' out-of-fold predictions only, so the numbers they produce are still measured on people
the fitting never saw. The final map / thresholds for the app are then fitted on all out-of-fold predictions.

  binary (model A)      isotonic or sigmoid (Platt) calibration; one decision threshold per app exercise
  multiclass (model B)  temperature scaling
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

EPS = 1e-6


# ---------------------------------------------------------------- ensembles
def blend(parts: list[pd.DataFrame], weights: list[float], classes=None) -> pd.DataFrame:
    """Weighted average of out-of-fold predictions of the same rows (binary column p, or p_<class>)."""
    base = parts[0]
    for p in parts[1:]:
        if not p.index.sort_values().equals(base.index.sort_values()):
            raise ValueError("the out-of-fold predictions do not cover the same rows")
    cols = ["p"] if not classes else [f"p_{c}" for c in classes]
    out = base.copy()
    out[cols] = sum(w * p.loc[base.index, cols].to_numpy() for p, w in zip(parts, weights, strict=True)) / sum(weights)
    return out


# ---------------------------------------------------------------- binary calibration
def _logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


class BinaryCalibrator:
    def __init__(self, method: str):
        self.method = method

    def fit(self, p, y):
        if self.method == "isotonic":
            self.m = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(p, y)
        else:
            self.m = LogisticRegression(C=1e6).fit(_logit(p)[:, None], y)
        return self

    def __call__(self, p):
        if self.method == "isotonic":
            return self.m.predict(p)
        return self.m.predict_proba(_logit(p)[:, None])[:, 1]


def cross_fit_binary(oof: pd.DataFrame, method: str) -> pd.DataFrame:
    """Calibrated p, and t_base: where the model's own cut (0.5 before calibration) lands after calibration."""
    out = oof.copy()
    for k in oof.fold.unique():
        other, mine = oof[oof.fold != k], oof.fold == k
        cal = BinaryCalibrator(method).fit(other.p.to_numpy(), other.y.astype(int))
        out.loc[mine, "p"] = cal(oof.p[mine].to_numpy())
        out.loc[mine, "t_base"] = float(cal(np.array([0.5]))[0])
    return out


def ece_binary(y, p, bins: int = 10) -> float:
    """Expected calibration error: how far "70 % sure" is from being right 70 % of the time, averaged."""
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    return float(sum(abs(y[idx == b].mean() - p[idx == b].mean()) * (idx == b).mean() for b in range(bins)
                     if (idx == b).any()))


# ---------------------------------------------------------------- thresholds per exercise
GRID = np.round(np.arange(0.10, 0.91, 0.01), 2)


def best_threshold(y, p, grid=GRID) -> float:
    y, p = np.asarray(y, dtype=int), np.asarray(p, dtype=float)
    if y.sum() == 0:
        return 0.5
    f1 = [2 * ((p >= t) & (y == 1)).sum() / max((p >= t).sum() + y.sum(), 1) for t in grid]
    return float(grid[int(np.argmax(f1))])


def thresholds(oof: pd.DataFrame, by: str = "family") -> dict:
    return {g: best_threshold(q.y, q.p) for g, q in oof.groupby(by)}


def cross_fit_thresholds(oof: pd.DataFrame, by: str = "family") -> pd.DataFrame:
    """oof with a column `t`: the threshold chosen on the OTHER folds for the row's group."""
    out = oof.copy()
    out["t"] = 0.5
    for k in oof.fold.unique():
        th = thresholds(oof[oof.fold != k], by)
        mine = oof.fold == k
        out.loc[mine, "t"] = oof.loc[mine, by].map(th).fillna(0.5)
    return out


def fold_f1(oof: pd.DataFrame) -> pd.Series:
    """F1 of 'incorrect' per fold, deciding with each row's threshold t."""
    def f1(q):
        pred, y = q.p >= q.t, q.y == 1
        tp = int((pred & y).sum())
        return 2 * tp / max(int(pred.sum()) + int(y.sum()), 1)
    return oof.groupby("fold")[["p", "t", "y"]].apply(f1)


def choose_thresholds(cal: pd.DataFrame, base_t: float, by: str = "family"):
    """An exercise gets its own threshold only if, cross-fitted, it beats the model's own cut (t_base: the
    uncalibrated 0.5, which the class-balanced training already puts in a good place) on that exercise: higher
    mean F1 and better in at least 80 % of the folds. Thresholds chosen on few people often do not carry over.

    Returns the thresholds for the app, the cross-fitted predictions with the threshold each row gets (t), and
    one table row per group."""
    from .cv import beats_on  # imported here: cv does not depend on this module
    crossed = cross_fit_thresholds(cal, by)
    base = cal.assign(t=cal.t_base)
    own_all = thresholds(cal, by)
    final, rows = {}, []
    t = base.t.copy()
    for g, q in cal.groupby(by):
        f_own, f_base = fold_f1(crossed.loc[q.index]), fold_f1(base.loc[q.index])
        ok, why = beats_on(f_own, f_base)
        final[g] = own_all[g] if ok else round(base_t, 4)
        if ok:
            t[q.index] = crossed.t[q.index]
        rows.append({by: g, "own threshold (all folds)": own_all[g], "used for the app": final[g],
                     "F1 at the model's cut": f"{f_base.mean():.3f} ± {f_base.std():.3f}",
                     "F1 at its own threshold": f"{f_own.mean():.3f} ± {f_own.std():.3f}",
                     "decision": ("own threshold: " if ok else "model's cut: ") + why})
    return final, cal.assign(t=t), rows


def as_half(oof: pd.DataFrame) -> pd.DataFrame:
    """Remap p so that the row's threshold t sits at 0.5 (the ranking within a group stays the same), so the
    usual metrics at 0.5 give the results at the chosen thresholds."""
    out = oof.copy()
    p, t = oof.p.to_numpy(), oof.t.to_numpy()
    out["p"] = np.where(p < t, 0.5 * p / t, 0.5 + 0.5 * (p - t) / (1 - t))
    return out


# ---------------------------------------------------------------- multiclass: temperature scaling
def _nll(P, y_idx, T):
    logp = np.log(np.clip(P, EPS, 1))
    z = logp / T
    z -= z.max(axis=1, keepdims=True)
    q = np.exp(z) / np.exp(z).sum(axis=1, keepdims=True)
    return float(-np.log(np.clip(q[np.arange(len(y_idx)), y_idx], EPS, 1)).mean())


def fit_temperature(P, y_idx) -> float:
    r = minimize_scalar(lambda lt: _nll(P, y_idx, np.exp(lt)), bounds=(np.log(0.05), np.log(20)), method="bounded")
    return float(np.exp(r.x))


def apply_temperature(P, T) -> np.ndarray:
    z = np.log(np.clip(P, EPS, 1)) / T
    z -= z.max(axis=1, keepdims=True)
    return np.exp(z) / np.exp(z).sum(axis=1, keepdims=True)


def cross_fit_temperature(oof: pd.DataFrame, classes) -> pd.DataFrame:
    cols = [f"p_{c}" for c in classes]
    idx = {c: i for i, c in enumerate(classes)}
    out = oof.copy()
    for k in oof.fold.unique():
        other, mine = oof[oof.fold != k], oof.fold == k
        T = fit_temperature(other[cols].to_numpy(), other.y.map(idx).to_numpy())
        out.loc[mine, cols] = apply_temperature(oof.loc[mine, cols].to_numpy(), T)
    return out


def nll_multi(oof: pd.DataFrame, classes) -> float:
    cols = [f"p_{c}" for c in classes]
    P = np.clip(oof[cols].to_numpy(), EPS, 1)
    y = oof.y.map({c: i for i, c in enumerate(classes)}).to_numpy()
    return float(-np.log(P[np.arange(len(y)), y]).mean())


def ece_multi(oof: pd.DataFrame, classes, bins: int = 10) -> float:
    """ECE of the top class: its probability against how often it is right."""
    cols = [f"p_{c}" for c in classes]
    P = oof[cols].to_numpy()
    right = (np.asarray(classes)[P.argmax(axis=1)] == oof.y.to_numpy()).astype(float)
    return ece_binary(right, P.max(axis=1), bins)
