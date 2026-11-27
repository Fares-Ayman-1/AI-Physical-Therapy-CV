"""D2: a data-based check of the app's session-score formula on KIMORE squatting sets
(docs/models/04_clinical_score.md, "D2").

The app (prototype/pt_demo/session.py, frontend/src/live/engine/session.ts):

    score = 100 x (0.35 x range-of-motion achievement + 0.35 x share of correct reps
                   + 0.15 x tempo consistency + 0.15 x stability)

The four parts per set, as the app computes them, from the reps' summaries (side view, left side first):
  rom_achievement  mean over reps of min(1, rom / target_rom); rom = knee angle at the rep's start minus its
                   smallest angle; target_rom = rest 170 deg - target 100 deg (the squat in library.py)
  correct_ratio    share of reps model A calls correct (its chosen cut, probability of incorrect < 0.5)
  tempo            1 - (standard deviation / mean) of the rep durations, clipped to 0..1 (1 with one rep)
  stability        share of reps without the trunk-lean rule (trunk tilt above 50 deg)

Then: how well the formula orders the sets like KIMORE's clinicians (Spearman rho with TS), and weights fitted
to TS (non-negative, summing to 1), cross-validated on the 5 person-grouped folds. The test sets are left for
the final test (phase 10).
"""
from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import nnls
from scipy.stats import spearmanr

from models.common import cv
from models.common import data as D

APP_WEIGHTS = {"rom_achievement": 0.35, "correct_ratio": 0.35, "tempo": 0.15, "stability": 0.15}
PARTS = tuple(APP_WEIGHTS)
REST_ANGLE, TARGET_ANGLE = 170.0, 100.0          # backend/app/seed/library.py, squat
TRUNK_LEAN_MAX = 50.0                            # the squat's trunk_lean rule (metric trunk_tilt)
INCORRECT_CUT = 0.5                              # model A's chosen cut on its own probability (phase 4)


def first_present(reps: pd.DataFrame, names: list[str]) -> pd.Series:
    """The first column that has a value, row by row (the left side is the one a left-side camera sees)."""
    out = reps[names[0]].copy()
    for n in names[1:]:
        out = out.fillna(reps[n])
    return out


def rep_parts(reps: pd.DataFrame) -> pd.DataFrame:
    """Per rep: the app's range of motion, rom achievement and trunk-lean rule, from the rep summaries."""
    start = first_present(reps, ["knee_left__start", "knee_right__start"])
    low = first_present(reps, ["knee_left__min", "knee_right__min"])
    tilt = first_present(reps, ["trunk_tilt_left__max", "trunk_tilt_right__max", "trunk_tilt_mid__max"])
    rom = (start - low).clip(lower=0)
    return pd.DataFrame({"set_id": reps.set_id, "rom": rom,
                         "rom_achievement": np.minimum(1.0, rom / (REST_ANGLE - TARGET_ANGLE)),
                         "lean_hit": tilt > TRUNK_LEAN_MAX, "duration_s": reps.duration_s}, index=reps.index)


def tempo(durations: pd.Series) -> float:
    d = durations.to_numpy(dtype=float)
    if len(d) < 2:
        return 1.0
    return float(np.clip(1 - d.std() / d.mean(), 0, 1))           # numpy std (ddof 0), as the app


def set_parts(reps: pd.DataFrame, p_incorrect: pd.Series) -> pd.DataFrame:
    """One row per set: the four parts and the app's score."""
    r = rep_parts(reps)
    r["correct"] = (p_incorrect.reindex(r.index) < INCORRECT_CUT).astype(float)
    g = r.groupby("set_id", sort=True)
    out = pd.DataFrame({"rom_achievement": g.rom_achievement.mean(), "correct_ratio": g.correct.mean(),
                        "tempo": g.duration_s.apply(tempo), "stability": 1 - g.lean_hit.mean(),
                        "n_reps": g.size(), "rom_mean": g.rom.mean()})
    out["app_score"] = formula(out, APP_WEIGHTS)
    return out


def formula(parts: pd.DataFrame, weights: dict) -> pd.Series:
    return 100 * sum(w * parts[k] for k, w in weights.items())


def fit_weights(parts: pd.DataFrame, y: pd.Series) -> dict:
    """Non-negative weights summing to 1 that best fit y up to a straight line (y ~ a + b x score):
    non-negative least squares on centred data (the free intercept), then scaled to sum to 1."""
    x = parts[list(PARTS)].to_numpy(dtype=float)
    yy = y.to_numpy(dtype=float)
    c, _ = nnls(x - x.mean(axis=0), yy - yy.mean())
    if c.sum() <= 0:
        return {k: 1 / len(PARTS) for k in PARTS}
    return {k: float(v / c.sum()) for k, v in zip(PARTS, c, strict=True)}


def rho(a, b) -> float:
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if len(a) < 3 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return np.nan
    return float(spearmanr(a, b).statistic)


def model_a_probability(reps: pd.DataFrame) -> pd.Series:
    """Model A (phase 2 choice) on KIMORE squat reps. Model A never saw KIMORE (no rep labels there)."""
    a = joblib.load(D.ARTIFACTS / "quality_classic" / "model_a_classic.joblib")
    x = reps.copy()
    x["family"], x["cam"] = "squat", "side"
    pipe = a["per_exercise"].get("squat", a["shared"])
    return pd.Series(pipe.predict_proba(x[a["cols"]])[:, 1], index=reps.index)


def check(t: pd.DataFrame, reps: pd.DataFrame, p_incorrect: pd.Series | None = None) -> dict:
    """t: the set table (training sets only are used); reps: its reps. Returns the tables for the report."""
    sq = t[(t.exercise == "squatting") & (t.split == "train")].set_index("set_id")
    r = reps[reps.set_id.isin(sq.index)]
    p = model_a_probability(r) if p_incorrect is None else p_incorrect
    parts = set_parts(r, p).join(sq[["score", "group", "fold", "subject"]])
    out = {"parts": parts, "n_sets": len(parts), "n_people": parts.subject.nunique()}
    out["rho_parts"] = {k: rho(parts[k], parts.score) for k in (*PARTS, "app_score")}

    # weights fitted on 4 folds, judged on the 5th (both weight sets on the same held-out sets)
    rows, held = [], []
    for k in range(cv.N_FOLDS):
        tr, va = parts[parts.fold != k], parts[parts.fold == k]
        if len(va) < 3:
            continue
        w = fit_weights(tr, tr.score)
        fitted = formula(va, w)
        rows.append({"fold": k, "sets": len(va), "app weights rho": rho(va.app_score, va.score),
                     "fitted weights rho": rho(fitted, va.score), **{f"w_{n}": round(v, 3) for n, v in w.items()}})
        held.append(pd.DataFrame({"fitted": fitted, "app": va.app_score, "score": va.score}))
    out["folds"] = pd.DataFrame(rows)
    pooled = pd.concat(held)
    out["pooled"] = {"app": rho(pooled.app, pooled.score), "fitted": rho(pooled.fitted, pooled.score)}
    out["weights_all"] = fit_weights(parts, parts.score)
    out["groups"] = (parts.groupby("group")[["app_score", "score", *PARTS]].mean().round(3)
                     .rename(columns={"score": "TS"}).assign(sets=parts.groupby("group").size()))
    return out
