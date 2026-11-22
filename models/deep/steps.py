"""One deep step of a ladder: tune with Optuna (one seed per trial), then the 5 folds with 3 seeds averaged.

Search spaces (docs/models/01_rep_quality.md, step 3): TCN channels 32-128, kernel 3-7; GRU hidden 32-128;
both dropout 0.1-0.4, learning rate 3e-4 to 3e-3, weight decay 1e-4 to 1e-2.
"""
from __future__ import annotations

import json

import optuna
import pandas as pd

from models.common import cv
from models.common import tabular as T
from models.deep import train as TR

SEEDS = (0, 1, 2)
START = {"tcn": {"channels": 64, "kernel": 5, "dropout": 0.2, "lr": 1e-3, "weight_decay": 1e-3},
         "gru": {"hidden": 64, "dropout": 0.2, "lr": 1e-3, "weight_decay": 1e-3}}
NAMES = {"tcn": "1D-CNN (TCN)", "gru": "bidirectional GRU"}


def median_epoch(history: list):
    return int(sorted(h["best_epoch"] for h in history)[len(history) // 2]) if history else "-"


def space(arch: str, trial: optuna.Trial) -> dict:
    common = {"dropout": trial.suggest_float("dropout", 0.1, 0.4),
              "lr": trial.suggest_float("lr", 3e-4, 3e-3, log=True),
              "weight_decay": trial.suggest_float("weight_decay", 1e-4, 1e-2, log=True)}
    if arch == "tcn":
        return {"channels": trial.suggest_categorical("channels", [32, 64, 128]),
                "kernel": trial.suggest_categorical("kernel", [3, 5, 7]), **common}
    return {"hidden": trial.suggest_categorical("hidden", [32, 64, 128]), **common}


def run(step: str, arch: str, t, setup: TR.Setup, seqs: dict, n_trials: int, out, score, metric: str, *,
        task: str, classes=None, groups=("dataset", "family"), reuse: bool = False) -> dict:
    """With reuse=True, the saved tuning AND the saved 3-seed out-of-fold predictions of this step are taken, so
    the steps after it (ensemble, calibration, thresholds) can be run again in minutes."""
    label = step.split()[0]
    params, trials = T.tune(arch, t, lambda p: TR.fit_predict(arch, p, setup, seqs, seeds=(0,)), score, n_trials,
                            label, out, reuse=reuse, metric=metric, space_fn=lambda tr: space(arch, tr),
                            start=START[arch])
    hist_path = out / f"history_{label}_{arch}.json"
    oof_path = cv.ARTIFACTS / "oof" / f"{cv.slug(step)}.pkl"
    if reuse and oof_path.exists():
        # runs before 2026-11-13 saved no history: their predictions came from the same saved tuning
        saved = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else {"params": params,
                                                                                               "history": []}
        if saved.get("params") == params:
            print(f"  {label}: out-of-fold predictions reused", flush=True)
            res = cv.from_oof(step, task, pd.read_pickle(oof_path), classes, groups)
            return {"step": step, "kind": arch, "params": params, "result": res, "trials": len(trials),
                    "pruned": int((trials.state == "PRUNED").sum()), "history": saved["history"]}
    history: list = []
    res = cv.cross_validate(t, TR.fit_predict(arch, params, setup, seqs, seeds=SEEDS, log=history), task=task,
                            target=setup.target, name=step, classes=classes, groups=groups)
    cv.save_oof(res)
    hist_path.write_text(json.dumps({"params": params, "history": history}, default=str), encoding="utf-8")
    return {"step": step, "kind": arch, "params": params, "result": res, "trials": len(trials),
            "pruned": int((trials.state == "PRUNED").sum()), "history": history}
