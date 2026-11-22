"""The training tables with the columns every model needs.

Added to the pipeline's tables (data_pipeline.split.training_table):
  family      the app exercise the rep belongs to (6 app exercises + "other"); the same names in every dataset
  lookalike   exercises that look almost like an app exercise but are not it (left out of model B)
  cam         the camera view as the app knows it: front / side / unknown
  is_mirror   ExeCheck left/right mirror copy ("m" prefix): trained on, never measured
  measured    the ONE row per repetition that counts when measuring: the camera view the app uses for
              that exercise (3D datasets have a front and a side view of every rep), never a mirror copy
  incorrect   model A's target: 1 = incorrect rep, 0 = correct (rep_labelled only)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models"
REPORTS = MODELS / "reports"
ARTIFACTS = MODELS / "artifacts"

FAMILIES = ("squat", "sit_to_stand", "shoulder_abduction", "shoulder_flexion", "elbow_flexion",
            "knee_extension", "other")
APP_EXERCISES = FAMILIES[:-1]

# The camera view the app uses for each exercise: `camera_view` in backend/app/seed/library.py (the app's
# forward_arm_raise is shoulder_flexion here). Exercises the app does not have are measured from the front.
APP_VIEW = {"squat": "side", "sit_to_stand": "front", "shoulder_abduction": "front", "shoulder_flexion": "side",
            "elbow_flexion": "side", "knee_extension": "side", "other": "front"}
LIBRARY_CODE = {"forward_arm_raise": "shoulder_flexion"}        # library.py code -> family, where they differ

# The pipeline's `movement` column already joins squat, shoulder abduction, shoulder flexion and elbow
# flexion across datasets. The other two app exercises come from one dataset each.
EXTRA_FAMILY = {("uiprmd", "sit_to_stand"): "sit_to_stand",
                ("execheck", "leg_extension"): "knee_extension"}   # stand-in for the app's seated version

# Almost an app exercise, but not it: in "other" they would teach model B to split near-identical
# movements, in a class they would be wrong. Model B leaves them out and checks them afterwards.
LOOK_ALIKES = {("irds", "shoulder_forward_elevation"), ("uiprmd", "standing_shoulder_scaption"),
               ("kimore", "lifting_of_the_arms"), ("execheck", "side_step_squat")}

VIDEO_DATASETS = {"keraal", "mobiphysio"}                         # one real camera view per rep
CAMERA = {"front": "front", "side_left": "side", "side_right": "side",
          "camera_front": "front",                                # MobiPhysio phones film from the front
          "camera": "unknown"}                                    # KERAAL: camera position not documented

NUMERIC_EXTRA = ("n_frames", "duration_s")
CATEGORICAL = ("family", "cam")


# ---------------------------------------------------------------- loading
def _training_table(kind: str) -> pd.DataFrame:
    from data_pipeline.split import training_table  # imported late: tests can run without data
    return training_table(kind)


def quality_table() -> pd.DataFrame:
    """Model A: every labelled rep (one row per rep and camera view) with the added columns."""
    return add_columns(_training_table("rep_labelled"))


def recognition_table() -> pd.DataFrame:
    """Model B: every usable rep, labelled or not, with the added columns; the class is `family`.
    Look-alike rows stay in the table (flagged) for the look-alike check; models drop them."""
    return add_columns(_training_table("rep_unlabelled"))


# ---------------------------------------------------------------- added columns
def family_of(dataset: pd.Series, exercise: pd.Series, movement: pd.Series) -> pd.Series:
    extra = pd.Series([EXTRA_FAMILY.get(p) for p in zip(dataset, exercise, strict=True)],
                      index=dataset.index, dtype=object)
    fam = movement.where(movement.isin(APP_EXERCISES)).astype(object)
    return fam.fillna(extra).fillna("other")


def is_mirror(dataset: pd.Series, sample_id: pd.Series) -> pd.Series:
    name = sample_id.str.split("/", n=1).str[1].fillna("")
    return (dataset == "execheck") & name.str.startswith("m")


def mirror_original(sample_id: str) -> str:
    """execheck/m0-squat-...#r01 -> execheck/0-squat-...#r01"""
    ds, name = sample_id.split("/", 1)
    return f"{ds}/{name[1:]}"


def measured_rows(t: pd.DataFrame) -> pd.Series:
    want = t.family.map(APP_VIEW)
    view_ok = np.where(want == "front", t.view == "front", t.view.str.startswith("side"))
    return pd.Series((t.dataset.isin(VIDEO_DATASETS) | view_ok) & ~t.is_mirror, index=t.index)


def add_columns(t: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    unknown = set(t.view) - set(CAMERA)
    if unknown:
        raise ValueError(f"unknown camera views: {sorted(unknown)}")
    t["family"] = family_of(t.dataset, t.exercise, t.movement)
    t["lookalike"] = [p in LOOK_ALIKES for p in zip(t.dataset, t.exercise, strict=True)]
    t["cam"] = t.view.map(CAMERA)
    t["is_mirror"] = is_mirror(t.dataset, t.sample_id)
    t["measured"] = measured_rows(t)
    if "correct" in t:
        t["incorrect"] = (1 - t.correct).astype("Int64")
    return t


# ---------------------------------------------------------------- model inputs
def summary_columns(t: pd.DataFrame) -> list[str]:
    """The 184 per-rep summary features (names like knee_left__range)."""
    return [c for c in t.columns if "__" in c]


def input_columns(t: pd.DataFrame, categorical: tuple[str, ...] = CATEGORICAL) -> list[str]:
    cols = summary_columns(t) + list(NUMERIC_EXTRA) + list(categorical)
    check_inputs(cols)
    return cols


# Never inputs: they name the dataset or person, leak the answer, or do not exist in the app.
FORBIDDEN = {"dataset", "subject", "set_id", "sample_id", "rec_id", "exercise", "movement", "view", "views",
             "view_type", "side", "split", "fold", "rep_index", "reps_in_set", "start_s", "end_s", "unit",
             "label_scope", "usable", "set_usable", "cut_reliability", "rep_flags", "view_matches_app",
             "app_camera_view", "evaluation", "lookalike", "is_mirror", "measured", "incorrect", "correct"}


def check_inputs(cols) -> None:
    """Raise if a model input is not an allowed feature (an allow-list, so new columns are refused too)."""
    bad = [c for c in cols
           if c in FORBIDDEN
           or c.startswith(("correct", "annotator_", "error_", "body_part_", "rep_score", "use_"))
           or c.endswith("_status")
           or not ("__" in c or c in NUMERIC_EXTRA or c in CATEGORICAL)]
    if bad:
        raise ValueError(f"not allowed as model inputs: {bad}")
