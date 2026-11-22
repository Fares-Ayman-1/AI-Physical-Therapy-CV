"""Preparing the summary features for the classic models, and the training weights.

Everything here is fitted inside fit_predict on the training rows of a fold only (sklearn Pipelines).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .data import CAMERA, FAMILIES

CATEGORIES = {"family": list(FAMILIES), "cam": sorted(set(CAMERA.values()))}


def preprocessor(cols: list[str], *, linear: bool) -> ColumnTransformer:
    """linear=True: median imputation + "was missing" columns + scaling (logistic regression).
    linear=False: numbers passed as they are, missing values kept (the tree models handle them)."""
    cat = [c for c in cols if c in CATEGORIES]
    num = [c for c in cols if c not in CATEGORIES]
    onehot = OneHotEncoder(categories=[CATEGORIES[c] for c in cat], handle_unknown="ignore", sparse_output=False)
    if linear:
        numeric = Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)),
                            ("scale", StandardScaler())])
    else:
        numeric = "passthrough"
    return ColumnTransformer([("num", numeric, num), ("cat", onehot, cat)], verbose_feature_names_out=False)


def sample_weights(train: pd.DataFrame, target: str | None = None) -> np.ndarray:
    """Every repetition counts once, however many camera views it has (3D datasets have two rows per rep,
    the video datasets one); with a target, both classes get the same total weight ("balanced").
    Mirror copies are their own repetitions (a deliberate augmentation). The mean weight is 1."""
    w = 1.0 / train.groupby("sample_id")["sample_id"].transform("size").to_numpy(dtype=float)
    if target is not None:
        y = train[target].to_numpy()
        classes = np.unique(y)
        grand = w.sum()
        total = {c: w[y == c].sum() for c in classes}               # measured before any class is rescaled
        for c in classes:
            w[y == c] *= grand / (total[c] * len(classes))
    return w / w.mean()
