"""Model C1's table: KERAAL reps with a verified error code (docs/models/03_mistake_types.md, C1).

    t = error_table()          # incorrect reps, target `code` = Error1 / Error2 / Error3
    t4 = four_class_table()    # the same + the correct reps, target `code4` = correct / Error1-3

Every KERAAL rep has one camera view, so one row per rep. `group` is the KERAAL group from the recording id:
1A (patients) and 2A (healthy), annotated by two doctors, where Error1-3 of torso rotation and flank stretch
are decoded (data_pipeline.labels.KERAAL_ERRORS); 3 (healthy volunteers making the errors on purpose), where
the same code names are not documented. Reps on which the annotators disagree are left out (error_status
"disagreement").
"""
from __future__ import annotations

import pandas as pd

from models.common import data as D

CODES = ("Error1", "Error2", "Error3")
FOUR = ("correct", *CODES)
EXERCISES = ("flank_stretch", "hiding_face", "torso_rotation")
SHORT = {"flank_stretch": "ELK", "hiding_face": "CTK", "torso_rotation": "RTK"}
DECODED = {"1A", "2A"}                       # groups whose codes are explained (not hiding face: CTK is never decoded)
INPUTS_EXTRA = ("n_frames", "duration_s")


def keraal_group(rec_id: pd.Series) -> pd.Series:
    """keraal/G1A-RTK-R1-Brest-022 -> 1A; keraal/G3-CTK-P1T1-... -> 3"""
    return rec_id.str.split("/").str[1].str.split("-").str[0].str[1:]


def prepare(t: pd.DataFrame) -> pd.DataFrame:
    """KERAAL rows of the model A table with `group`, `decoded`, `code` and `code4` added."""
    k = t[t.dataset == "keraal"].copy()
    k["group"] = keraal_group(k.rec_id)
    k["decoded"] = k.group.isin(DECODED) & (k.exercise != "hiding_face")
    k["code"] = k.error_type_raw.where(k.error_status == "verified")
    k["code4"] = k.code.where(k.code.notna(), k.correct.map({1.0: "correct"}))
    bad = set(k.code.dropna()) - set(CODES)
    if bad:
        raise AssertionError(f"unknown KERAAL error codes: {sorted(bad)}")
    return k.reset_index(drop=True)


def error_table(t: pd.DataFrame | None = None) -> pd.DataFrame:
    k = prepare(D.quality_table() if t is None else t)
    return k[k.code.notna()].reset_index(drop=True)


def four_class_table(t: pd.DataFrame | None = None) -> pd.DataFrame:
    k = prepare(D.quality_table() if t is None else t)
    ok = k.code.notna() | ((k.correct == 1) & (k.error_status == "not_applicable"))
    return k[ok].reset_index(drop=True)


def input_columns(t: pd.DataFrame) -> list[str]:
    cols = D.summary_columns(t) + list(INPUTS_EXTRA)
    D.check_inputs(cols)
    return cols


def counts(t: pd.DataFrame, target: str = "code") -> pd.DataFrame:
    """Reps per exercise, split and code (to compare with the guide's table)."""
    return (t.groupby(["exercise", "split", target]).size().unstack(fill_value=0)
            .reindex(columns=[c for c in FOUR if c in set(t[target])]))
