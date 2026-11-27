"""Model D's table: one row per scored KIMORE set, with features made from the set's reps
(docs/models/04_clinical_score.md, section 5).

    t, reps = set_table()

  t      one row per scored set that has at least one usable rep: the scores (TS = `score`, PO, CF), the
         person's group, split and fold, and the set features
  reps   the reps behind those rows (one camera view per exercise), for the multiple-instance model

One camera view per exercise: side_left for squatting (the app films squats from the side), front for the
others. Set features (`set_features`): for every rep feature its mean, standard deviation, minimum and
maximum over the set's reps, plus the number of reps, the mean rep duration and how consistent the moving
joint's range of motion is (standard deviation / mean). COMPACT_COLUMNS is the short list for the simple
models (guide: 30-60 columns); FULL is every aggregate.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from models.common import data as D

VIEW = {"squatting": "side_left"}                          # all other KIMORE exercises: front
EXERCISES = ("lifting_of_the_arms", "lateral_tilt_of_the_trunk", "trunk_rotation", "squatting")
# The signal that moves in each exercise (seen from the exercise's camera). Trunk rotation seen from the
# front shows as the shoulders getting narrower and wider again.
MOVING = {"lifting_of_the_arms": ("shoulder_left", "shoulder_right"),
          "lateral_tilt_of_the_trunk": ("trunk_lean",),
          "trunk_rotation": ("shoulder_width",),
          "squatting": ("knee_left", "knee_right")}
GROUPS = {"E": "healthy expert", "NE": "healthy non-expert", "B": "back pain", "P": "Parkinson's", "S": "stroke"}
HEALTHY = ("E", "NE")
STATS = ("mean", "std", "min", "max")

# The short list: the angles and trunk signals that matter clinically (range of motion, speed, steadiness)
SIGNALS = ("shoulder_left", "shoulder_right", "elbow_left", "elbow_right", "hip_left", "hip_right", "knee_left",
           "knee_right", "trunk_tilt_mid", "trunk_lean", "shoulder_line_tilt", "shoulder_width")
COMPACT_REP = ("range", "speed_p95", "std")
EXTRA = ("n_reps", "duration_mean", "duration_cv", "moving_range_mean", "moving_range_cv")
COMPACT_COLUMNS = tuple([f"{s}__{k}__mean" for s in SIGNALS for k in COMPACT_REP]
                        + [f"{s}__range__std" for s in SIGNALS] + list(EXTRA))
TARGETS = ("score", "score_po", "score_cf")


def person_group(subject: pd.Series) -> pd.Series:
    """kimore_NE_ID3 -> NE"""
    return subject.str.extract(r"^kimore_([A-Z]+)_ID", expand=False)


def moving_range(reps: pd.DataFrame) -> pd.Series:
    """Range of motion of the exercise's moving signal, per rep (the mean of the sides that were measured)."""
    out = pd.Series(np.nan, index=reps.index)
    for ex, signals in MOVING.items():
        sel = reps.exercise == ex
        if sel.any():
            out[sel] = reps.loc[sel, [f"{s}__range" for s in signals]].mean(axis=1, skipna=True)
    return out


def set_features(reps: pd.DataFrame) -> pd.DataFrame:
    """One row per set_id: mean / std / min / max of every rep feature, plus the EXTRA columns. A set with one
    rep has std NaN (not 0: there is no spread to measure)."""
    cols = D.summary_columns(reps)
    g = reps.groupby("set_id", sort=True)
    parts = []
    for stat in STATS:
        a = g[cols].agg(stat) if stat != "std" else g[cols].std(ddof=1)
        a.columns = [f"{c}__{stat}" for c in cols]
        parts.append(a)
    mr = moving_range(reps).groupby(reps.set_id)
    dur = g.duration_s
    extra = pd.DataFrame({"n_reps": g.size(),
                          "duration_mean": dur.mean(),
                          "duration_cv": dur.std(ddof=1) / dur.mean(),
                          "moving_range_mean": mr.mean(),
                          "moving_range_cv": mr.std(ddof=1) / mr.mean().abs()})
    out = pd.concat(parts + [extra], axis=1)
    return out.replace([np.inf, -np.inf], np.nan)


def full_columns(t: pd.DataFrame) -> list[str]:
    return [c for c in t.columns if c.endswith(tuple(f"__{s}" for s in STATS))] + list(EXTRA)


def set_reps(reps: pd.DataFrame) -> pd.DataFrame:
    """The KIMORE reps of the exercise's camera view, in rep order."""
    k = reps[(reps.dataset == "kimore") & reps.exercise.isin(EXERCISES)]
    k = k[k.view == k.exercise.map(lambda e: VIEW.get(e, "front"))]
    return k.sort_values(["set_id", "rep_index"])


def build(scores: pd.DataFrame, reps: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """scores: the pipeline's set_score table; reps: model B's table (all usable reps)."""
    s = scores[(scores.dataset == "kimore") & scores.use_set_score & (scores.score_status == "verified")]
    r = set_reps(reps)
    r = r[r.set_id.isin(s.set_id)]
    people = r.groupby("set_id").subject.nunique()
    if (people > 1).any():
        raise AssertionError(f"sets with reps of two people: {list(people[people > 1].index)[:5]}")
    feats = set_features(r)
    keep = ["set_id", "dataset", "subject", "exercise", "split", "fold", *TARGETS]
    t = s[keep].merge(feats, left_on="set_id", right_index=True, how="inner")
    if (t.subject.to_numpy() != r.groupby("set_id").subject.first().reindex(t.set_id).to_numpy()).any():
        raise AssertionError("a set's reps belong to another person than the set")
    t["group"] = person_group(t.subject)
    t["healthy"] = t.group.isin(HEALTHY)
    t["family"] = t.exercise                         # cv keeps this column in the out-of-fold predictions
    t["measured"] = True                             # one row per set: every row is measured
    t = t.reset_index(drop=True)
    return t, r


def set_table() -> tuple[pd.DataFrame, pd.DataFrame]:
    from data_pipeline.split import training_table  # imported late: tests run without data
    return build(training_table("set_score"), D.recognition_table())


def counts(t: pd.DataFrame) -> pd.DataFrame:
    """Sets per exercise and split (to compare with the guide's section 3)."""
    return t.groupby(["exercise", "split"]).size().unstack(fill_value=0).reindex(list(EXERCISES))
