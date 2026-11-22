"""The experiment log: models/experiment_log.csv, one row per model step.

Running a step again replaces its row (same `model_step`), so the log always shows the latest run of
every step instead of piling up copies.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd

from .data import MODELS

LOG = MODELS / "experiment_log.csv"
COLUMNS = ["date", "model_step", "data", "inputs", "settings", "cv_score_mean_sd", "per_dataset", "notes"]


def read_log(path=LOG) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame(columns=COLUMNS)
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def log_run(model_step: str, *, data: str, inputs: str, settings: str, cv_score: str, per_dataset: str,
            notes: str = "", date: str | None = None, path=LOG) -> pd.DataFrame:
    row = {"date": date or dt.date.today().isoformat(), "model_step": model_step, "data": data,
           "inputs": inputs, "settings": settings, "cv_score_mean_sd": cv_score, "per_dataset": per_dataset,
           "notes": notes}
    log = read_log(path)
    log = log[log.model_step != model_step]
    log = pd.concat([log, pd.DataFrame([row])], ignore_index=True)[COLUMNS]
    log.to_csv(path, index=False, lineterminator="\n")
    return log


def drop_steps(prefixes: tuple[str, ...], path=LOG) -> None:
    """Remove a phase's rows before it runs again, so steps that no longer happen do not linger."""
    log = read_log(path)
    if len(log):
        log[~log.model_step.str.startswith(prefixes)][COLUMNS].to_csv(path, index=False, lineterminator="\n")


def per_dataset_text(result, metric: str) -> str:
    s = result.summary(metric, by="dataset")
    return "; ".join(f"{g} {v}" for g, v in zip(s.group, s[metric], strict=True) if g != "all")
