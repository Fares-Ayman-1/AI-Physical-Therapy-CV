"""The classic models on summary features, their search spaces and the Optuna tuning: shared by model A
(rep quality, binary) and model B (exercise recognition, 7 classes).

    tune(kind, table, make_fp, score, n_trials, label, out)

make_fp(params) returns a fit_predict(train, val) for models.common.cv; score(val, prediction) returns the
number to maximise. A trial is evaluated fold by fold and stopped early (pruned) when its running mean is
below the median of earlier trials at the same fold. Every trial is saved to <out>/trials_<label>_<kind>.csv;
with reuse=True the best finished trial of that file is taken instead of tuning again.
"""
from __future__ import annotations

import time
from typing import Callable

import numpy as np
import optuna
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from . import cv
from .prep import preprocessor

SEED = 20261112
N_JOBS = 6                       # measured: 6 threads is the fastest on the team laptop (12 is slower)
RF_TREES = 300                   # measured: a 500-tree forest using half the features takes ~7 min per 5 folds
NAMES = {"logistic": "logistic regression", "rf": "random forest", "lgbm": "LightGBM", "xgb": "XGBoost"}


def make_model(kind: str, params: dict, cols: list[str]) -> Pipeline:
    p = dict(params)
    if kind == "logistic":
        clf = LogisticRegression(C=p["C"], max_iter=5000)
    elif kind == "rf":
        mf = p["max_features"]
        clf = RandomForestClassifier(n_estimators=p.get("n_estimators", RF_TREES), max_depth=p["max_depth"],
                                     min_samples_leaf=p["min_samples_leaf"],
                                     max_features=mf if mf == "sqrt" else float(mf),
                                     n_jobs=N_JOBS, random_state=SEED)
    elif kind == "lgbm":
        clf = LGBMClassifier(n_estimators=p["n_estimators"], learning_rate=p["learning_rate"],
                             num_leaves=p["num_leaves"], min_child_samples=p["min_child_samples"],
                             colsample_bytree=p["colsample_bytree"], subsample=p["subsample"], subsample_freq=1,
                             reg_lambda=p["reg_lambda"], n_jobs=N_JOBS, random_state=SEED, verbose=-1,
                             deterministic=True, force_col_wise=True)   # same numbers on every run (from phase 4)
    elif kind == "xgb":
        clf = XGBClassifier(n_estimators=p["n_estimators"], learning_rate=p["learning_rate"],
                            max_depth=p["max_depth"], subsample=p["subsample"],
                            colsample_bytree=p["colsample_bytree"], min_child_weight=p["min_child_weight"],
                            reg_lambda=p["reg_lambda"], tree_method="hist", n_jobs=N_JOBS, random_state=SEED)
    else:
        raise ValueError(kind)
    return Pipeline([("prep", preprocessor(cols, linear=kind == "logistic")), ("clf", clf)])


# ---------------------------------------------------------------- search spaces (guide 01 and 02, steps 1-2)
def space(kind: str, trial: optuna.Trial, n_max: int = 1500) -> dict:
    if kind == "logistic":
        return {"C": trial.suggest_float("C", 1e-3, 100, log=True)}
    if kind == "rf":
        return {"max_depth": trial.suggest_categorical("max_depth", [5, 8, 12, 16, 24, None]),
                "min_samples_leaf": trial.suggest_int("min_samples_leaf", 1, 20),
                "max_features": trial.suggest_categorical("max_features", ["sqrt", "0.1", "0.2", "0.35"])}
    if kind == "lgbm":
        return {"num_leaves": trial.suggest_int("num_leaves", 7, 63),
                "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
                "n_estimators": trial.suggest_int("n_estimators", 100, n_max, step=50),
                "min_child_samples": trial.suggest_int("min_child_samples", 10, 100),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
                "subsample": trial.suggest_float("subsample", 0.6, 1.0),
                "reg_lambda": trial.suggest_float("reg_lambda", 0.0, 10.0)}
    if kind == "xgb":
        return {"max_depth": trial.suggest_int("max_depth", 3, 8),
                "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
                "n_estimators": trial.suggest_int("n_estimators", 100, n_max, step=50),
                "subsample": trial.suggest_float("subsample", 0.6, 1.0),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
                "min_child_weight": trial.suggest_float("min_child_weight", 1.0, 10.0),
                "reg_lambda": trial.suggest_float("reg_lambda", 0.0, 10.0)}
    raise ValueError(kind)


START = {   # the middle of every range: the first trial, so tuning never starts worse than a sensible default
    "logistic": {"C": 1.0},
    "rf": {"max_depth": None, "min_samples_leaf": 5, "max_features": "sqrt"},
    "lgbm": {"num_leaves": 31, "learning_rate": 0.03, "n_estimators": 600, "min_child_samples": 40,
             "colsample_bytree": 0.75, "subsample": 0.8, "reg_lambda": 1.0},
    "xgb": {"max_depth": 5, "learning_rate": 0.03, "n_estimators": 600, "subsample": 0.8,
            "colsample_bytree": 0.75, "min_child_weight": 3.0, "reg_lambda": 1.0},
}
INT_KEYS = {"num_leaves", "n_estimators", "min_child_samples", "max_depth", "min_samples_leaf"}


def best_from_trials(trials: pd.DataFrame, kind: str, start: dict | None = None) -> dict:
    """The settings of the best FINISHED trial (a pruned trial's value is only a partial mean)."""
    start = start or START[kind]
    done = trials[trials.state == "COMPLETE"]
    row = done.loc[done.value.astype(float).idxmax()]
    out = {}
    for key, default in start.items():
        v = row[f"params_{key}"]
        if pd.isna(v):
            out[key] = None
        elif key in INT_KEYS or (isinstance(default, int) and not isinstance(default, bool)):
            out[key] = int(float(v))
        elif key == "max_features" or isinstance(default, str):
            out[key] = str(v)
        else:
            out[key] = float(v)
    return out


def saved_trials(out, label: str, kind: str):
    for name in (f"trials_{label}_{kind}.csv", f"trials_{label}.csv"):
        if (out / name).exists():
            return pd.read_csv(out / name)
    return None


def tune(kind: str, t: pd.DataFrame, make_fp: Callable, score: Callable, n_trials: int, label: str, out, *,
         reuse: bool = False, n_max: int = 1500, metric: str = "score", space_fn: Callable | None = None,
         start: dict | None = None) -> tuple[dict, pd.DataFrame]:
    """space_fn(trial) and start replace the classic search space (used by the deep models)."""
    start = dict(start or START[kind])
    if reuse:
        trials = saved_trials(out, label, kind)
        if trials is not None and f"params_{next(iter(start))}" in trials:
            done = trials[trials.state == "COMPLETE"]
            print(f"  {label}: settings reused from {len(trials)} saved trials, best {metric} "
                  f"{done.value.max():.3f}", flush=True)
            return best_from_trials(trials, kind, start), trials
    folds = [f for f in cv.folds(t) if len(f.val)]

    def objective(trial):
        params = space_fn(trial) if space_fn else space(kind, trial, n_max)
        scores = []
        for i, f in enumerate(folds):
            val = t.loc[f.val]
            scores.append(score(val, make_fp(params)(t.loc[f.train], val)))
            trial.report(float(np.mean(scores)), i)
            if trial.should_prune():
                raise optuna.TrialPruned()
        return float(np.mean(scores))

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=SEED),
                                pruner=optuna.pruners.MedianPruner(n_startup_trials=5, n_warmup_steps=1))
    if "n_estimators" in start:
        start["n_estimators"] = min(start["n_estimators"], n_max)
    study.enqueue_trial(start)
    t0 = time.time()

    def progress(study, trial):
        value = "pruned" if trial.value is None else f"{trial.value:.3f}"
        print(f"    {label} trial {trial.number + 1}/{n_trials}: {value} ({time.time() - t0:.0f} s)", flush=True)

    study.optimize(objective, n_trials=max(n_trials, 1), callbacks=[progress])
    trials = study.trials_dataframe()
    out.mkdir(parents=True, exist_ok=True)
    trials.to_csv(out / f"trials_{label}_{kind}.csv", index=False)
    print(f"  {label}: {len(trials)} trials in {time.time() - t0:.0f} s, best {metric} {study.best_value:.3f}",
          flush=True)
    return dict(study.best_params), trials
