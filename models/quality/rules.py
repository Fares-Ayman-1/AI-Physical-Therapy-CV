"""Step 0: the app's own mistake rules, applied to the datasets' repetitions.

A rep is "incorrect" for the rules when any of its exercise's checks fires (backend/app/seed/library.py,
logic in frontend/src/live/engine/rules.ts and prototype/pt_demo/rules.py). Everything is computed from the
per-rep summary features, which use the app's angle formulas:

  rom                 the peak of the measured angle misses the target by more than the tolerance
                      (increase: max < target - tol; decrease: min > target + tol)
  too_fast            the repetition is shorter than min_seconds
  trunk_tilt          the trunk tilt of the working side goes above the threshold
  trunk_tilt_change   the trunk tilt moves more than the threshold away from its value at the start
  upper_arm_drift     the shoulder angle moves more than the threshold away from its value at the start

Not computable: shoulder_shrug (needs the ear point, which the 13-joint data does not have).
The working side is the side the exercise names (IRDS left/right) or else the side whose measured angle
was visible longer, like the app's side picker. A check whose numbers are missing (the angle was never
reliable) does not fire, as in the app.

Approximations, written in the report: the app times a rep from its counter's thresholds, here the cut
rep's duration is used; the app's baseline is the frame where the counter starts the rep, here the first
frame of the cut rep.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Taken from backend/app/seed/library.py (rules version 2 for knee extension); models/tests/test_quality.py
# checks that these numbers stay equal to the library.
RULES = {
    "knee_extension": {"joint": "knee", "direction": "increase", "target": 170, "tol": 10,
                       "checks": [("rom", None), ("too_fast", 1.5)]},
    "squat": {"joint": "knee", "direction": "decrease", "target": 100, "tol": 10,
              "checks": [("rom", None), ("trunk_tilt", 50), ("too_fast", 1.5)]},
    "sit_to_stand": {"joint": "hip", "direction": "increase", "target": None, "tol": 10,
                     "checks": [("too_fast", 1.5)]},                   # no target angle in the library: no rom
    "shoulder_abduction": {"joint": "shoulder", "direction": "increase", "target": 150, "tol": 10,
                           "checks": [("rom", None), ("trunk_tilt_change", 10), ("too_fast", 1.5)]},
    "elbow_flexion": {"joint": "elbow", "direction": "decrease", "target": 50, "tol": 10,
                      "checks": [("rom", None), ("upper_arm_drift", 25), ("trunk_tilt_change", 10),
                                 ("too_fast", 1.5)]},
}
NOT_COMPUTABLE = {"shoulder_abduction": ["shoulder_shrug (no ear point in the data)"]}


def working_side(t: pd.DataFrame, joint: str) -> pd.Series:
    left = t[f"{joint}_left__reliable_share"].fillna(0)
    right = t[f"{joint}_right__reliable_share"].fillna(0)
    best = pd.Series(np.where(right > left, "right", "left"), index=t.index)
    named = t["side"].where(t["side"].isin(["left", "right"])) if "side" in t else None
    return best if named is None else named.fillna(best)


def _pick(t: pd.DataFrame, side: pd.Series, name: str, stat: str) -> pd.Series:
    return pd.Series(np.where(side == "right", t[f"{name}_right__{stat}"], t[f"{name}_left__{stat}"]), index=t.index)


def _change(t, side, name) -> pd.Series:
    start = _pick(t, side, name, "start")
    return np.maximum((_pick(t, side, name, "max") - start).abs(), (_pick(t, side, name, "min") - start).abs())


def checks(t: pd.DataFrame, family: str) -> pd.DataFrame:
    """One boolean column per check of the family's rules (True = the check fires)."""
    r = RULES[family]
    side = working_side(t, r["joint"])
    out = pd.DataFrame(index=t.index)
    for kind, value in r["checks"]:
        if kind == "rom":
            if r["direction"] == "increase":
                peak = _pick(t, side, r["joint"], "max")
                fired = peak < r["target"] - r["tol"]
            else:
                peak = _pick(t, side, r["joint"], "min")
                fired = peak > r["target"] + r["tol"]
        elif kind == "too_fast":
            fired = t["duration_s"] < value
        elif kind == "trunk_tilt":
            fired = _pick(t, side, "trunk_tilt", "max") > value
        elif kind == "trunk_tilt_change":
            fired = _change(t, side, "trunk_tilt") > value
        elif kind == "upper_arm_drift":
            fired = _change(t, side, "shoulder") > value
        else:
            raise ValueError(kind)
        out[kind] = fired.fillna(False).astype(bool)                  # NaN compares False: missing never fires
    return out


def predict(t: pd.DataFrame) -> pd.Series:
    """1.0 where any rule of the rep's exercise fires, 0.0 otherwise; NaN for exercises without rules."""
    p = pd.Series(np.nan, index=t.index)
    for family in RULES:
        rows = t.index[t.family == family]
        if len(rows):
            p[rows] = checks(t.loc[rows], family).any(axis=1).astype(float)
    return p


def firing_rates(t: pd.DataFrame) -> pd.DataFrame:
    """How often every check fires on correct and on incorrect reps (measured rows)."""
    rows = []
    for family in RULES:
        q = t[(t.family == family) & t.measured]
        if q.empty:
            continue
        c = checks(q, family)
        for kind in c.columns:
            rows.append({"exercise": family, "check": kind,
                         "fires on correct reps": f"{c.loc[q.incorrect == 0, kind].mean():.0%}",
                         "fires on incorrect reps": f"{c.loc[q.incorrect == 1, kind].mean():.0%}"})
    return pd.DataFrame(rows)
