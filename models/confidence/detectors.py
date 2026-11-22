"""The "how unusual is this rep?" scores of model E (guide 05 §5, steps 1-2). Higher score = less normal.

Every detector is fitted on the NORMAL reps of one exercise only (verified correct reps), and keeps its fitted
numbers as plain arrays, so the export (models/export) can rebuild it as an ONNX graph.

  fill + scale   missing value -> the training median (0 when a column is never known); then (x - mean) / sd
                 (sd 1 where a column never varies)
  mahalanobis    the first k principal components; Ledoit-Wolf shrunk covariance; squared distance to the mean
                 normal rep. With residual=True also the part of the rep that the k components cannot describe
                 (squared reconstruction error), each part divided by its median on the training reps
  iforest        Isolation Forest, 300 trees, 256 reps per tree (on the filled numbers)
  knn            mean distance to the k nearest normal training reps (on the scaled numbers)
"""
from __future__ import annotations

import warnings

import numpy as np
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import IsolationForest

SEED = 20261113
TREES = 300
MAX_SAMPLES = 256


class Detector:
    kind = ""

    def fit_fill(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        with warnings.catch_warnings():                       # a column that is never known: filled with 0 below
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(X, axis=0)
        self.fill = np.where(np.isfinite(med), med, 0.0)
        F = self.filled(X)
        self.mean = F.mean(axis=0)
        sd = F.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        return F

    def filled(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        return np.where(np.isnan(X), self.fill, X)

    def scaled(self, X: np.ndarray) -> np.ndarray:
        return (self.filled(X) - self.mean) / self.sd

    def fit(self, X):
        raise NotImplementedError

    def score(self, X) -> np.ndarray:
        raise NotImplementedError


class Mahalanobis(Detector):
    kind = "mahalanobis"

    def __init__(self, k: int = 15, residual: bool = False):
        self.k, self.residual = k, residual

    def fit(self, X):
        self.fit_fill(X)
        Z = self.scaled(X)
        k = int(min(self.k, len(Z) - 1, Z.shape[1]))
        _, _, vt = np.linalg.svd(Z - Z.mean(axis=0), full_matrices=False)   # Z is centred already (scaled)
        self.components = vt[:k]                                              # [k, d]
        Y = Z @ self.components.T
        lw = LedoitWolf().fit(Y)
        self.location, self.precision = lw.location_, lw.precision_
        t2, q = self.parts(X)
        self.t2_scale = float(np.median(t2)) or 1.0
        self.q_scale = float(np.median(q)) or 1.0
        return self

    def parts(self, X) -> tuple[np.ndarray, np.ndarray]:
        Z = self.scaled(X)
        Y = Z @ self.components.T
        d = Y - self.location
        t2 = np.einsum("ij,jk,ik->i", d, self.precision, d)
        q = ((Z - Y @ self.components) ** 2).sum(axis=1)
        return t2, q

    def score(self, X):
        t2, q = self.parts(X)
        if not self.residual:
            return t2
        return t2 / self.t2_scale + q / self.q_scale


class IForest(Detector):
    kind = "iforest"

    def fit(self, X):
        F = self.fit_fill(X)
        self.model = IsolationForest(n_estimators=TREES, max_samples=min(MAX_SAMPLES, len(F)),
                                     random_state=SEED, n_jobs=6).fit(F)
        return self

    def score(self, X):
        return -self.model.score_samples(self.filled(X))


class KNN(Detector):
    kind = "knn"

    def __init__(self, k: int = 5):
        self.k = k

    def fit(self, X):
        self.fit_fill(X)
        self.points = self.scaled(X)
        return self

    def distances(self, X) -> np.ndarray:
        Z = self.scaled(X)
        d2 = (Z ** 2).sum(1)[:, None] + (self.points ** 2).sum(1)[None, :] - 2 * Z @ self.points.T
        return np.sqrt(np.maximum(d2, 0.0))

    def score(self, X):
        k = min(self.k, len(self.points))
        return np.sort(self.distances(X), axis=1)[:, :k].mean(axis=1)


def make(kind: str, **params) -> Detector:
    return {"mahalanobis": Mahalanobis, "iforest": IForest, "knn": KNN}[kind](**params)


# ---------------------------------------------------------------- score -> confidence (guide 05 §5 step 5)
def confidence(scores: np.ndarray, held_out_normal: np.ndarray) -> np.ndarray:
    """The share of held-out NORMAL reps that look less normal (a higher score) than this rep: a rep more typical
    than 90 % of normal reps gets 0.9, a rep less typical than all of them gets 0."""
    ref = np.sort(np.asarray(held_out_normal, dtype=np.float64))
    s = np.asarray(scores, dtype=np.float64)
    return (len(ref) - np.searchsorted(ref, s, side="right")) / len(ref)


def stretch(conf: np.ndarray, at: float = 0.05, to: float = 0.2) -> np.ndarray:
    """The other confidence mapping (guide 05 §7.2): the `at` share of least-normal normal reps get <= `to`
    instead of the `to` share; above that point the scale is stretched linearly to 1."""
    c = np.asarray(conf, dtype=np.float64)
    if at == to:
        return c.copy()
    return np.where(c <= at, c / at * to, to + (c - at) / (1 - at) * (1 - to))   # c = at gives exactly `to`
