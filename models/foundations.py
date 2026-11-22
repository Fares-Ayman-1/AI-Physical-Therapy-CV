"""Phase 1 (FOUNDATIONS): check the training tables, the folds and the metrics, and measure the dummy
baselines every model has to beat.

    python -m models.foundations

Output:
  models/reports/phase1_foundations.md      the checks and tables below
  models/experiment_log.csv                 rows A-0a, A-0b, B-0a
  models/artifacts/oof/                     out-of-fold predictions of the baselines

Checks (any failure stops the run with exit code 1):
  - every repetition has exactly one `measured` row; ExeCheck mirror copies have none
  - every mirror copy has its original, in the same split and fold
  - training people have a fold 0-4, test people none; no person is in train and validation of a fold
  - the model inputs pass the allow-list; the target is only 0 / 1
  - the camera views agree with the app's exercise library (backend/app/seed/library.py)
  - look-alike exercises are never put into an app-exercise class
"""
from __future__ import annotations

import argparse
import re
import sys

import numpy as np
import pandas as pd

from .common import cv, explog
from .common import data as D
from .common.report import md_table, write


# ---------------------------------------------------------------- checks
def library_views(path=D.ROOT / "backend" / "app" / "seed" / "library.py") -> dict:
    """The app's camera view per exercise, read from the exercise library (family names)."""
    if not path.exists():
        return {}
    pairs = re.findall(r'"code":\s*"(\w+)",\s*"camera_view":\s*"(\w+)"', path.read_text(encoding="utf-8"))
    return {D.LIBRARY_CODE.get(code, code): view for code, view in pairs}


def check_table(t: pd.DataFrame, name: str) -> list[str]:
    problems = []
    per_sample = t.groupby("sample_id").agg(measured=("measured", "sum"), mirror=("is_mirror", "first"))
    wrong = per_sample[(~per_sample.mirror) & (per_sample.measured != 1)]
    if len(wrong):
        problems.append(f"{name}: {len(wrong)} repetitions without exactly one measured row, e.g. {wrong.index[0]}")
    if (per_sample[per_sample.mirror].measured > 0).any():
        problems.append(f"{name}: a mirror copy is measured")
    m = t[t.is_mirror].drop_duplicates("sample_id")
    where = t.drop_duplicates("sample_id").set_index("sample_id")[["split", "fold"]]
    orig = m.sample_id.map(D.mirror_original)
    missing = ~orig.isin(where.index)
    if missing.any():
        problems.append(f"{name}: {int(missing.sum())} mirror copies without their original")
    ok = orig[~missing]
    if len(ok):
        a = where.loc[ok.to_numpy()].reset_index(drop=True)
        b = m.loc[ok.index, ["split", "fold"]].reset_index(drop=True)
        if not (a.split.eq(b.split) & (a.fold.eq(b.fold) | (a.fold.isna() & b.fold.isna()))).all():
            problems.append(f"{name}: a mirror copy is in another split or fold than its original")
    train, test = t[t.split == "train"], t[t.split == "test"]
    if not train.fold.isin(range(cv.N_FOLDS)).all():
        problems.append(f"{name}: a training row without a fold 0-{cv.N_FOLDS - 1}")
    if test.fold.notna().any():
        problems.append(f"{name}: a test row with a fold")
    try:
        cv.folds(t)
    except AssertionError as e:
        problems.append(f"{name}: {e}")
    try:
        cols = D.input_columns(t)
        if len(D.summary_columns(t)) != 184:
            problems.append(f"{name}: {len(D.summary_columns(t))} summary features, expected 184")
        if len(cols) != 184 + len(D.NUMERIC_EXTRA) + len(D.CATEGORICAL):
            problems.append(f"{name}: unexpected number of inputs ({len(cols)})")
    except ValueError as e:
        problems.append(f"{name}: {e}")
    if t[t.lookalike].family.isin(D.APP_EXERCISES).any():
        problems.append(f"{name}: a look-alike exercise was put into an app-exercise class")
    if "incorrect" in t and not t.incorrect.dropna().isin([0, 1]).all():   # unlabelled reps have none
        problems.append(f"{name}: target values other than 0 / 1")
    return problems


def check_library() -> list[str]:
    lib = library_views()
    if not lib:
        return []                                   # backend not present: nothing to compare
    want = {k: v for k, v in D.APP_VIEW.items() if k != "other"}
    return [] if lib == want else [f"camera views differ from the app's library: library {lib}, models {want}"]


# ---------------------------------------------------------------- tables for the report
def _uniq(t: pd.DataFrame) -> pd.DataFrame:
    return t.drop_duplicates("sample_id")


def overview(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, t in (("rep_labelled (model A)", a), ("rep_unlabelled (model B)", b)):
        rows.append({"Table": name, "Rows (rep x view)": len(t), "Repetitions": t.sample_id.nunique(),
                     "Measured rows": int(t.measured.sum()), "Mirror copies": int(_uniq(t).is_mirror.sum()),
                     "People": t.subject.nunique()})
    return pd.DataFrame(rows)


def quality_counts(a: pd.DataFrame, by: str) -> pd.DataFrame:
    """Correct / incorrect repetitions (mirror copies included, like the guide) and people per group."""
    u = _uniq(a)
    rows = []
    for g, q in u.groupby(by):
        row = {by: g}
        for sp in ("train", "test"):
            s = q[q.split == sp]
            row[f"{sp}: correct / incorrect"] = f"{int((s.incorrect == 0).sum())} / {int((s.incorrect == 1).sum())}"
            row[f"{sp} people"] = s.subject.nunique()
        rows.append(row)
    out = pd.DataFrame(rows)
    if by == "family":
        out = out.set_index(by).reindex(D.FAMILIES).reset_index()
    return out


def recognition_counts(b: pd.DataFrame) -> pd.DataFrame:
    u = _uniq(b)
    rows = []
    for fam in D.FAMILIES:
        q = u[(u.family == fam) & ~u.lookalike]
        rows.append({"class": fam, "train": int((q.split == "train").sum()),
                     "test (internal)": int(((q.split == "test") & (q.dataset != "mobiphysio")).sum()),
                     "MobiPhysio (external)": int((q.dataset == "mobiphysio").sum()),
                     "datasets": ", ".join(sorted(q.dataset.unique()))})
    q = u[u.lookalike]
    rows.append({"class": "(look-alikes, left out)", "train": int((q.split == "train").sum()),
                 "test (internal)": int((q.split == "test").sum()), "MobiPhysio (external)": 0,
                 "datasets": ", ".join(sorted(q.dataset.unique()))})
    return pd.DataFrame(rows)


def fold_counts(t: pd.DataFrame) -> pd.DataFrame:
    """Measured validation repetitions per fold and dataset (people in brackets)."""
    rows = []
    for d, q in t[(t.split == "train") & t.measured].groupby("dataset"):
        row = {"dataset": d}
        for k in range(cv.N_FOLDS):
            s = q[q.fold == k]
            row[f"fold {k}"] = f"{len(s)} ({s.subject.nunique()})"
        rows.append(row)
    return pd.DataFrame(rows)


def missing_values(a: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    cols = D.summary_columns(a)
    m = a[a.split == "train"]
    by_ds = (m[cols].isna().mean(axis=1).groupby(m.dataset).mean() * 100).round(1)
    top = (m[cols].isna().mean() * 100).sort_values(ascending=False).head(8).round(1)
    return (by_ds.rename("mean % of summary values missing").reset_index(),
            top.rename("% missing (training rows)").rename_axis("feature").reset_index())


# ---------------------------------------------------------------- dummy baselines
def constant(value: float):
    return lambda train, val: np.full(len(val), value, dtype=float)


def most_common_class(classes):
    def fit_predict(train, val):
        top = train.family.value_counts().idxmax()
        p = np.zeros((len(val), len(classes)))
        p[:, classes.index(top)] = 1.0
        return p
    return fit_predict


def baseline_table(results: list, metrics: list[str], by: str) -> pd.DataFrame:
    out = None
    for r, metric in zip(results, metrics, strict=True):
        s = r.summary(metric, by=by).rename(columns={metric: f"{r.name}: {metric}"})
        out = s if out is None else out.merge(s.drop(columns="n"), on="group", how="outer")
    return out


def run_baselines(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    res = {}
    res["A-0a"] = cv.cross_validate(a, constant(0.0), task="binary", target="incorrect", name="A-0a always correct")
    res["A-0b"] = cv.cross_validate(a, constant(1.0), task="binary", target="incorrect", name="A-0b always incorrect")
    classes = list(D.FAMILIES)
    bb = b[~b.lookalike]
    res["B-0a"] = cv.cross_validate(bb, most_common_class(classes), task="multiclass", target="family",
                                    name="B-0a most common class", classes=classes, groups=("dataset",))
    for r in res.values():
        cv.save_oof(r)
    a_data = "rep_labelled, all datasets; trained on all views, measured on the app view"
    explog.log_run("A-0a always correct", data=a_data, inputs="none", settings="P(incorrect) = 0",
                   cv_score=f"F1 {cv.M.mean_sd(res['A-0a'].score('f1'))}",
                   per_dataset=explog.per_dataset_text(res["A-0a"], "f1"),
                   notes=f"dummy baseline: F1 must be 0 - proves the metric is not fooled by the "
                         f"{(a[a.measured].incorrect == 0).mean():.0%} correct measured reps")
    explog.log_run("A-0b always incorrect", data=a_data, inputs="none", settings="P(incorrect) = 1",
                   cv_score=f"F1 {cv.M.mean_sd(res['A-0b'].score('f1'))}",
                   per_dataset=explog.per_dataset_text(res["A-0b"], "f1"),
                   notes="dummy baseline: the F1 a model gets for free; every real model must beat it clearly")
    explog.log_run("B-0a most common class", data="rep_unlabelled without look-alikes; measured on the app view",
                   inputs="none", settings="always the most common training class",
                   cv_score=f"macro F1 {cv.M.mean_sd(res['B-0a'].score('macro_f1'))}",
                   per_dataset=explog.per_dataset_text(res["B-0a"], "macro_f1"),
                   notes="dummy baseline for exercise recognition (7 classes)")
    return res


# ---------------------------------------------------------------- report
def report(a, b, problems, res) -> str:
    miss_ds, miss_top = missing_values(a)
    lib = library_views()
    views = pd.DataFrame([{"exercise": f, "app camera view": D.APP_VIEW[f], "library.py": lib.get(f, "-")}
                          for f in D.FAMILIES])
    a_ds = baseline_table([res["A-0a"], res["A-0b"]], ["f1", "f1"], "dataset")
    a_fam = baseline_table([res["A-0b"]], ["f1"], "family")
    b_ds = baseline_table([res["B-0a"]], ["macro_f1"], "dataset")
    md = ["# Phase 1 (FOUNDATIONS) report", "", "Made by `python -m models.foundations`.", "",
          "## Checks", "",
          "**All checks passed.**" if not problems else "**Problems:**\n\n" + "\n".join(f"- {p}" for p in problems), "",
          "- every repetition has exactly one measured row (the app's camera view); mirror copies have none",
          "- every ExeCheck mirror copy has its original in the same split and fold",
          "- training people have a fold 0-4, test people none; no person is in train and validation of a fold",
          "- model inputs pass the allow-list (184 summary features + `n_frames`, `duration_s` + `family`, `cam`)",
          "- camera views agree with the app's exercise library; look-alikes are never in an app-exercise class", "",
          "## The tables", "", md_table(overview(a, b)), "",
          "- **Rows** are one repetition seen from one camera view: the 3D datasets have a front and a side view "
          "of every repetition, the video datasets one real view.",
          "- **Measured rows**: the one row per repetition that counts when measuring (the camera view the app "
          "uses for that exercise; front for exercises the app does not have). Training uses all rows.", "",
          "### Camera view per exercise", "", md_table(views), "",
          "The pipeline's `app_camera_view` column is empty for shoulder flexion, sit-to-stand and knee "
          "extension, so these views come from the app's library (`backend/app/seed/library.py`).", "",
          "## Model A data: correct / incorrect repetitions", "",
          "Mirror copies included (ExeCheck: half of its repetitions).", "",
          "### Per dataset", "", md_table(quality_counts(a, "dataset")), "",
          "### Per app exercise", "", md_table(quality_counts(a, "family")), "",
          "`sit_to_stand` comes only from UI-PRMD and `knee_extension` only from ExeCheck leg extension (a "
          "stand-in for the app's seated exercise).", "",
          "## Model B data: exercise classes", "", md_table(recognition_counts(b)), "",
          "Look-alikes (IRDS shoulder forward elevation, UI-PRMD shoulder scaption, KIMORE lifting of the arms, "
          "ExeCheck side-step squat) are left out of training and checked separately.", "",
          "## Folds", "",
          "Measured validation repetitions per fold (people in brackets), model A table:", "",
          md_table(fold_counts(a)), "",
          "KERAAL's folds are very uneven (one person holds most of a fold): read KERAAL fold scores with care.", "",
          "## Missing values", "",
          "A summary value is missing when its angle was never reliable in the repetition (the limb was not "
          "visible enough). Tree models handle them; other models need imputation inside each fold.", "",
          md_table(miss_ds), "", md_table(miss_top), "",
          "## Dummy baselines", "",
          "Measured with the same 5 person-grouped folds every model will use (mean ± sd over the folds).", "",
          "### Model A (positive class = incorrect)", "", md_table(a_ds), "",
          "- **always correct** gets F1 0: the metric cannot be fooled by predicting the common class.",
          "- **always incorrect** gets the F1 any model gets for free. It is high where most repetitions are "
          "incorrect (KERAAL). A real model has to beat it clearly, and balanced accuracy and PR-AUC are "
          "reported next to F1.", "",
          "F1 of *always incorrect* per app exercise:", "", md_table(a_fam), "",
          "### Model B (7 classes)", "", md_table(b_ds), "",
          "The most common class is `other`, so its macro F1 is only that class's F1 divided by 7. Per dataset, "
          "macro F1 counts only the classes that dataset has: KERAAL has only `other`, so always answering "
          "`other` is perfect there - per-dataset numbers of model B must be read with the class table above.", ""]
    return write("phase1_foundations", md)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")          # the ± sign on a Windows console
    a, b = D.quality_table(), D.recognition_table()
    problems = check_table(a, "rep_labelled") + check_table(b, "rep_unlabelled") + check_library()
    res = run_baselines(a, b)
    print(overview(a, b).to_string(index=False))
    for key, metric in (("A-0a", "f1"), ("A-0b", "f1"), ("B-0a", "macro_f1")):
        print(f"{res[key].name}: {metric} {cv.M.mean_sd(res[key].score(metric))}")
    print("checks:", "all passed" if not problems else problems)
    print("report:", report(a, b, problems, res))
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
