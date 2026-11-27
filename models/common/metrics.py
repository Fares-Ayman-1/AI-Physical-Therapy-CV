"""Metrics in one place, so every model is measured the same way.

Model A (binary): the positive class is INCORRECT (the class we want to find). Model B (multi-class):
macro F1 over the classes. Model D (regression): mean absolute error in score points, lower is better.
A metric that cannot be computed for a group (for example ROC-AUC when the group has only correct reps) is
NaN, never a made-up number.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import average_precision_score, balanced_accuracy_score, confusion_matrix, f1_score, roc_auc_score

BINARY = ("f1", "precision", "recall", "pr_auc", "roc_auc", "bal_acc", "accuracy", "brier")
MULTI = ("macro_f1", "accuracy", "bal_acc")
REGRESSION = ("mae", "rmse", "spearman")


def binary(y, p, threshold: float = 0.5) -> dict:
    """y: 1 = incorrect (positive), 0 = correct. p: predicted probability of incorrect."""
    y = np.asarray(y, dtype=int)
    p = np.asarray(p, dtype=float)
    pred = (p >= threshold).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    both = len(np.unique(y)) == 2
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "n": len(y), "positives": int(y.sum()),
        "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0,
        "precision": precision, "recall": recall,
        "pr_auc": average_precision_score(y, p) if both else np.nan,
        "roc_auc": roc_auc_score(y, p) if both else np.nan,
        "bal_acc": balanced_accuracy_score(y, pred) if both else np.nan,
        "accuracy": float((pred == y).mean()) if len(y) else np.nan,
        "brier": float(np.mean((p - y) ** 2)) if len(y) else np.nan,
    }


def multiclass(y, proba: np.ndarray, classes) -> dict:
    """y: class names; proba: [n, len(classes)] probabilities in the order of `classes`."""
    classes = list(classes)
    y = np.asarray(y)
    pred = np.asarray(classes)[np.asarray(proba).argmax(axis=1)]
    present = [c for c in classes if (y == c).any()]                  # classes absent from y do not count
    per_class = f1_score(y, pred, labels=classes, average=None, zero_division=0)
    out = {"n": len(y),
           "macro_f1": f1_score(y, pred, labels=present, average="macro", zero_division=0) if present else np.nan,
           "accuracy": float((pred == y).mean()) if len(y) else np.nan,
           "bal_acc": balanced_accuracy_score(y, pred) if len(present) > 1 else np.nan}
    out.update({f"f1_{c}": (v if c in present else np.nan) for c, v in zip(classes, per_class, strict=True)})
    return out


def regression(y, p) -> dict:
    """y: the true score, p: the predicted score. Spearman rho is NaN below 3 values or for a constant."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    err = p - y
    rho = np.nan
    if len(y) >= 3 and np.ptp(y) > 0 and np.ptp(p) > 0:
        rho = float(spearmanr(y, p).statistic)
    return {"n": len(y),
            "mae": float(np.abs(err).mean()) if len(y) else np.nan,
            "rmse": float(np.sqrt((err ** 2).mean())) if len(y) else np.nan,
            "spearman": rho}


def confusion(y, proba: np.ndarray, classes) -> pd.DataFrame:
    classes = list(classes)
    pred = np.asarray(classes)[np.asarray(proba).argmax(axis=1)]
    m = confusion_matrix(y, pred, labels=classes)
    return pd.DataFrame(m, index=pd.Index(classes, name="true"), columns=pd.Index(classes, name="predicted"))


def mean_sd(values) -> str:
    v = pd.Series(values, dtype=float).dropna()
    if v.empty:
        return "-"
    return f"{v.mean():.3f} ± {v.std(ddof=1):.3f}" if len(v) > 1 else f"{v.mean():.3f}"
