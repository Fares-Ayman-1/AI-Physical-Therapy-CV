"""Phase 3: model B (exercise recognition), the classic ladder.

    python -m models.recognition.classic                   (about 1.5-2 hours on a laptop CPU)
    python -m models.recognition.classic --trials-scale 0.1   (a quick run with few tuning trials)
    python -m models.recognition.classic --reuse-tuning       (settings from the saved trials)

Model B looks at the last 2 seconds of movement (a 60-frame window, models/recognition/windows.py) and gives
a probability for each of 7 classes: the 6 app exercises and "other". The app uses it to warn "this does not
look like the planned exercise". Inputs: the 184 summary numbers of the window. Not the camera view: the
model has to work from either view, so it trains on both.

Steps (docs/models/02_exercise_recognition.md):
  B-0a  always the most common class (phase 1)
  B-0b  the angle rule, as the app would use it: "the planned exercise's main angle moves more than 30°"
  B-1   logistic regression (multinomial)
  B-2a  random forest
  B-2b  LightGBM
  B-2c  XGBoost
  B-2d  the dataset-shortcut check: can the same inputs tell which dataset a window comes from?
  B-2e  the chosen model without the inputs that give the dataset away most
Main metric: macro F1 over the 7 classes, one row per repetition (its centred window, the app's camera view).
Training uses every window (centre + 2 random) of every view; each repetition weighs the same and every
class weighs the same. Look-alike exercises (models.common.data.LOOK_ALIKES) are left out of training and
checked afterwards.

Output:
  models/reports/phase3_recognition_classic.md
  models/experiment_log.csv                     rows B-0b ... B-2e
  models/artifacts/recognition/                 windows, tuning trials, the chosen model (all training people)
  models/artifacts/oof/                         out-of-fold predictions
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import joblib
import numpy as np
import pandas as pd

from models.common import cv, explog
from models.common import data as D
from models.common import metrics as M
from models.common import tabular as T
from models.common.prep import sample_weights
from models.common.report import md_table, write
from models.recognition import windows as W

METRIC = "macro_f1"
CLASSES = list(D.FAMILIES)
TRIALS = {"logistic": 8, "rf": 8, "lgbm": 20, "xgb": 8}
N_MAX = {"lgbm": 800, "xgb": 600}          # measured: a 7-class fit is ~7x the work of model A's binary one
SHORTCUT_TOP = 10                           # inputs that give the dataset away most, tried without in B-2e
# Dropping the fingerprint inputs may cost at most SHORTCUT_MAX_DROP macro F1 and must lower the within-exercise
# dataset predictors by SHORTCUT_MIN_GAIN (agreed 2026-11-13: dropping inputs that remove no fingerprint gains nothing).
SHORTCUT_MAX_DROP = 0.01
SHORTCUT_MIN_GAIN = 0.05
MAIN_ANGLE = {"squat": "knee", "sit_to_stand": "hip", "shoulder_abduction": "shoulder",
              "shoulder_flexion": "shoulder", "elbow_flexion": "elbow", "knee_extension": "knee"}
RULE_MIN_RANGE = 30.0
OUT = D.ARTIFACTS / "recognition"
REUSE = {"on": False}


# ---------------------------------------------------------------- models on windows
class WindowModel:
    """A fitted classic model with the classes it saw (a fold can miss a class) and its inputs."""

    def __init__(self, model, seen: list[str], cols: list[str]):
        self.model, self.seen, self.cols = model, seen, cols

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        p = np.zeros((len(X), len(CLASSES)))
        p[:, [CLASSES.index(c) for c in self.seen]] = self.model.predict_proba(X[self.cols])
        return p


def train_windows(rows: pd.DataFrame, windows: pd.DataFrame) -> pd.DataFrame:
    return windows.merge(rows[["rec_id", "sample_id", "family"]], on="rec_id", how="inner")


def centre_windows(rows: pd.DataFrame, windows: pd.DataFrame) -> pd.DataFrame:
    c = windows[windows.window == "centre"].set_index("rec_id")
    return c.loc[rows.rec_id.to_numpy()]


def fit(kind: str, params: dict, cols: list[str], rows: pd.DataFrame, windows: pd.DataFrame) -> WindowModel:
    D.check_inputs(cols)
    w = train_windows(rows, windows)
    seen = [c for c in CLASSES if (w.family == c).any()]
    y = w.family.map({c: i for i, c in enumerate(seen)}).to_numpy()
    model = T.make_model(kind, params, cols)
    model.fit(w[cols], y, clf__sample_weight=sample_weights(w, "family"))   # each rep and each class weigh the same
    return WindowModel(model, seen, cols)


def fit_predict(kind: str, params: dict, cols: list[str], windows: pd.DataFrame):
    def fp(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
        return fit(kind, params, cols, train, windows).predict_proba(centre_windows(val, windows))
    return fp


def tune(kind: str, t: pd.DataFrame, cols: list[str], windows: pd.DataFrame, n_trials: int, label: str):
    return T.tune(kind, t, lambda params: fit_predict(kind, params, cols, windows),
                  lambda val, p: M.multiclass(val.family, p, CLASSES)[METRIC], n_trials, label, OUT,
                  reuse=REUSE["on"], n_max=N_MAX.get(kind, 1500), metric=METRIC)


def run_step(step: str, kind: str, t, cols, windows, n_trials: int) -> dict:
    params, trials = tune(kind, t, cols, windows, n_trials, step.split()[0])
    res = cv.cross_validate(t, fit_predict(kind, params, cols, windows), task="multiclass", target="family",
                            name=step, classes=CLASSES, groups=("dataset",))
    cv.save_oof(res)
    return {"step": step, "kind": kind, "params": params, "cols": cols, "result": res,
            "trials": len(trials), "pruned": int((trials.state == "PRUNED").sum())}


# ---------------------------------------------------------------- B-0b the angle rule (verification)
def main_angle_range(rows: pd.DataFrame, windows: pd.DataFrame, family: str) -> pd.Series:
    c = centre_windows(rows, windows)
    j = MAIN_ANGLE[family]
    return pd.Series(np.fmax(c[f"{j}_left__range"].to_numpy(), c[f"{j}_right__range"].to_numpy()), index=rows.index)


def verification(oof: pd.DataFrame, rows: pd.DataFrame, windows: pd.DataFrame) -> pd.DataFrame:
    """For every planned app exercise: how often the check says "yes, that is it" when the patient does it
    (should be ~100 %) and when the patient does something else (should be ~0 %), rule against model."""
    rows = rows.loc[oof.index]
    pred = np.asarray(CLASSES)[oof[[f"p_{c}" for c in CLASSES]].to_numpy().argmax(axis=1)]
    out = []
    for fam in D.APP_EXERCISES:
        rule_ok = main_angle_range(rows, windows, fam) > RULE_MIN_RANGE
        model_ok = pd.Series(pred == fam, index=oof.index)
        mine = oof.y == fam
        out.append({"planned exercise": fam, "reps of it": int(mine.sum()),
                    "rule: accepts it": f"{rule_ok[mine].mean():.0%}",
                    "rule: accepts something else": f"{rule_ok[~mine].mean():.0%}",
                    "model: accepts it": f"{model_ok[mine].mean():.0%}",
                    "model: accepts something else": f"{model_ok[~mine].mean():.0%}"})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- B-2d the dataset shortcut
def shortcut_check(t: pd.DataFrame, cols: list[str], windows: pd.DataFrame, family: str | None = None) -> dict | None:
    """Train a model to predict the DATASET from the same window inputs, with the same person-grouped folds.

    family=None: all classes, as the guide asks. That number mixes two things, because each dataset also has
    its own exercises (the movement itself gives the dataset away).
    family="squat" etc.: only reps of one exercise that several datasets share. There the movement is the
    same, so whatever tells the datasets apart is a recording fingerprint (camera, sensor, people, protocol)."""
    if family is not None:
        t = t[t.family == family]
    datasets = sorted(t[t.split == "train"].dataset.unique())     # MobiPhysio has test people only
    if len(datasets) < 2:
        return None
    params = dict(T.START["lgbm"], n_estimators=300)

    def fit_ds(rows):
        w = train_windows(rows.assign(family=rows.dataset), windows)   # the window code, with the dataset as class
        seen = [d for d in datasets if (w.family == d).any()]
        model = T.make_model("lgbm", params, cols)
        model.fit(w[cols], w.family.map({d: i for i, d in enumerate(seen)}),
                  clf__sample_weight=sample_weights(w, "family"))
        return model, seen

    def fp(train, val):
        model, seen = fit_ds(train)
        p = np.zeros((len(val), len(datasets)))
        p[:, [datasets.index(d) for d in seen]] = model.predict_proba(centre_windows(val, windows)[cols])
        return p

    res = cv.cross_validate(t.assign(ds_target=t.dataset), fp, task="multiclass", target="ds_target",
                            name=f"dataset predictor {family or 'all'}", classes=datasets, groups=())
    model, _ = fit_ds(t[t.split == "train"])
    gain = pd.Series(model.named_steps["clf"].booster_.feature_importance("gain"),
                     index=model.named_steps["prep"].get_feature_names_out()).sort_values(ascending=False)
    return {"result": res, "datasets": datasets, "gain_share": gain / gain.sum()}


def fingerprints(within: dict) -> list[str]:
    """The inputs that tell datasets apart most WITHIN the same exercise (gain shares added over exercises)."""
    total = pd.concat([s["gain_share"] for s in within.values()]).groupby(level=0).sum()
    return list(total.sort_values(ascending=False).index[:SHORTCUT_TOP])


def within_table(within: dict, within_without: dict) -> pd.DataFrame:
    rows = []
    for fam, s in within.items():
        rows.append({"exercise": fam, "datasets": ", ".join(s["datasets"]),
                     "chance": f"{1 / len(s['datasets']):.2f}",
                     "dataset predictor (balanced accuracy)": M.mean_sd(s["result"].score("bal_acc")),
                     f"without the top {SHORTCUT_TOP}": M.mean_sd(within_without[fam]["result"].score("bal_acc")),
                     "its top 3 inputs": ", ".join(s["gain_share"].sort_values(ascending=False).index[:3])})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- look-alikes and both views
def extra_pass(b: pd.DataFrame, kind: str, params: dict, cols: list[str], windows: pd.DataFrame) -> pd.DataFrame:
    """Fold by fold, the chosen model also predicts (a) the look-alike reps of the fold's people and (b) every
    view of the fold's (non-mirror) reps, for the look-alike check and the accuracy by camera view."""
    t = b[~b.lookalike]
    parts = []
    for f in cv.folds(t):
        model = fit(kind, params, cols, t.loc[f.train], windows)
        people = set(t.loc[f.val, "subject"])
        rows = b[(b.split == "train") & b.subject.isin(people) & ~b.is_mirror]
        p = model.predict_proba(centre_windows(rows, windows))
        parts.append(rows[["sample_id", "dataset", "exercise", "family", "lookalike", "view", "cam"]]
                     .assign(pred=np.asarray(CLASSES)[p.argmax(axis=1)]))
    return pd.concat(parts)


def lookalike_table(extra: pd.DataFrame) -> pd.DataFrame:
    e = extra[extra.lookalike]
    e = e[e.view == "front"]                                     # one view per rep (all look-alikes are 3D data)
    tab = pd.crosstab(e.dataset + " " + e.exercise, e.pred, normalize="index").reindex(columns=CLASSES, fill_value=0)
    return (tab * 100).round(0).astype(int).astype(str).add(" %").rename_axis("look-alike exercise").reset_index()


def by_view_table(extra: pd.DataFrame) -> pd.DataFrame:
    e = extra[~extra.lookalike & (extra.family != "other")]
    rows = []
    for (fam, cam), q in e.groupby(["family", "cam"]):
        rows.append({"exercise": fam, "camera view": cam, "reps": len(q),
                     "recognised": f"{(q.pred == fam).mean():.0%}"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- report helpers
def confusion_table(res: cv.CVResult) -> pd.DataFrame:
    o = res.oof
    m = M.confusion(o.y, o[[f"p_{c}" for c in CLASSES]].to_numpy(), CLASSES)
    pct = (m.div(m.sum(axis=1), axis=0) * 100).round(0).astype(int).astype(str) + " %"
    return pct.reset_index().rename(columns={"true": "true \\ predicted"})


def other_by_dataset(res: cv.CVResult) -> pd.DataFrame:
    """Where the 'other' reps of each dataset go: the dataset shortcut shows up here."""
    o = res.oof[res.oof.y == "other"]
    pred = pd.Series(np.asarray(CLASSES)[o[[f"p_{c}" for c in CLASSES]].to_numpy().argmax(axis=1)], index=o.index)
    tab = pd.crosstab(o.dataset, pred, normalize="index").reindex(columns=CLASSES, fill_value=0)
    return (tab * 100).round(0).astype(int).astype(str).add(" %").reset_index()


def per_class(res: cv.CVResult) -> pd.DataFrame:
    return pd.DataFrame([{"class": c, "F1": M.mean_sd(res.score(f"f1_{c}"))} for c in CLASSES])


def ladder_row(step: dict, verdict: str) -> dict:
    r = step["result"]
    return {"step": step["step"], "macro F1": M.mean_sd(r.score("macro_f1")),
            "accuracy": M.mean_sd(r.score("accuracy")), "balanced accuracy": M.mean_sd(r.score("bal_acc")),
            "verdict": verdict}


def importance_table(model: WindowModel, top: int = 20) -> pd.DataFrame:
    clf = model.model.named_steps["clf"]
    names = model.model.named_steps["prep"].get_feature_names_out()
    if hasattr(clf, "booster_"):
        imp = clf.booster_.feature_importance("gain")
    elif hasattr(clf, "feature_importances_"):
        imp = clf.feature_importances_
    else:
        imp = np.abs(clf.coef_).sum(axis=0)
    s = pd.Series(imp, index=names).sort_values(ascending=False)
    return (s / s.sum()).head(top).map("{:.1%}".format).rename("share of importance").rename_axis("input").reset_index()


def log(step: dict, data: str, notes: str = "", inputs: str = "184 window summaries (2 s, centre + 2 random)"):
    r = step["result"]
    explog.log_run(step["step"], data=data, inputs=inputs, settings=json.dumps(step.get("params", {}), default=str),
                   cv_score=f"macro F1 {M.mean_sd(r.score('macro_f1'))}; accuracy {M.mean_sd(r.score('accuracy'))}",
                   per_dataset=explog.per_dataset_text(r, "macro_f1"), notes=notes)


# ---------------------------------------------------------------- the run
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trials-scale", type=float, default=1.0, help="multiply every number of tuning trials")
    ap.add_argument("--reuse-tuning", action="store_true", help="take each step's settings from its saved trials")
    args = ap.parse_args()
    REUSE["on"] = args.reuse_tuning
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    n = {k: max(1, round(v * args.trials_scale)) for k, v in TRIALS.items()}
    t0 = time.time()
    explog.drop_steps(("B-0b", "B-1", "B-2"))
    b = D.recognition_table()
    t = b[~b.lookalike]
    windows = W.load(b)
    cols = [c for c in windows.columns if "__" in c]
    data = "rep_unlabelled without look-alikes; 2 s windows; measured on the centred window of the app view"
    print(f"windows ready ({len(windows)}) in {time.time() - t0:.0f} s", flush=True)

    floor = {"step": "B-0a most common class", "result": cv.cross_validate(
        t, lambda train, val: np.tile(np.eye(len(CLASSES))[CLASSES.index(train.family.value_counts().idxmax())],
                                      (len(val), 1)),
        task="multiclass", target="family", name="B-0a most common class", classes=CLASSES, groups=("dataset",))}

    steps, verdicts, best = [], {}, floor
    for step, kind in (("B-1 logistic regression", "logistic"), ("B-2a random forest", "rf"),
                       ("B-2b LightGBM", "lgbm"), ("B-2c XGBoost", "xgb")):
        print(f"{step} ...", flush=True)
        s = run_step(step, kind, t, cols, windows, n[kind])
        ok, why = cv.beats(s["result"], best["result"], METRIC, margin=np.inf if best is floor else 0.03)
        verdicts[step] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
        log(s, data, verdicts[step] + f"; {s['trials']} trials ({s['pruned']} pruned)")
        steps.append(s)
        if ok:
            best = s
    if "kind" not in best:
        best = max(steps, key=lambda s: s["result"].mean(METRIC))
    kind = best["kind"]
    print(f"best model: {best['step']}", flush=True)

    # B-0b the angle rule, on the same validation reps as the chosen model
    verify = verification(best["result"].oof, t, windows)
    explog.log_run("B-0b angle rule (verification)", data=data, inputs="range of the planned exercise's main angle",
                   settings=f"accept when the range is above {RULE_MIN_RANGE:.0f} degrees", cv_score="see report",
                   per_dataset="", notes="baseline for the app's 'not the planned exercise' warning")

    # B-2d / B-2e the dataset shortcut
    print("shortcut check ...", flush=True)
    sc = shortcut_check(t, cols, windows)
    within = {f: s for f in D.APP_EXERCISES if (s := shortcut_check(t, cols, windows, f)) is not None}
    top = fingerprints(within)
    no_fp = [c for c in cols if c not in top]
    nf = {"step": "B-2e without dataset fingerprints", "kind": kind, "params": best["params"], "cols": no_fp}
    nf["result"] = cv.cross_validate(t, fit_predict(kind, best["params"], no_fp, windows), task="multiclass",
                                     target="family", name=nf["step"], classes=CLASSES, groups=("dataset",))
    cv.save_oof(nf["result"])
    within_without = {f: shortcut_check(t, no_fp, windows, f) for f in within}
    drop = best["result"].mean(METRIC) - nf["result"].mean(METRIC)
    fp_gain = float(np.mean([within[f]["result"].mean("bal_acc") - within_without[f]["result"].mean("bal_acc")
                             for f in within]))
    keep_without = drop < SHORTCUT_MAX_DROP and fp_gain >= SHORTCUT_MIN_GAIN
    wt = within_table(within, within_without)
    explog.log_run("B-2d dataset predictor", data=data, inputs="the same window summaries",
                   settings="LightGBM, default settings, 300 trees",
                   cv_score=f"balanced accuracy {M.mean_sd(sc['result'].score('bal_acc'))} (all classes)",
                   per_dataset="; ".join(f"within {e} {v}" for e, v in
                                         zip(wt.exercise, wt["dataset predictor (balanced accuracy)"], strict=True)),
                   notes="within one exercise only recording fingerprints can tell datasets apart")
    why_not = ("the drop is too large" if drop >= SHORTCUT_MAX_DROP else
               f"the dataset predictors only fall by {fp_gain:.3f}: the fingerprints stay")
    log(nf, data, f"macro F1 change {-drop:+.3f}; dataset predictors {-fp_gain:+.3f}; "
        + ("kept" if keep_without else f"not kept: {why_not}"),
        inputs=f"as the best model, without the {SHORTCUT_TOP} inputs that tell datasets apart within an exercise")
    final_cols = no_fp if keep_without else cols
    chosen = nf if keep_without else best
    print(f"dataset fingerprints: {'dropped' if keep_without else 'kept'} (macro F1 change {-drop:+.3f})", flush=True)

    # look-alikes and accuracy by camera view (one more pass over the folds)
    print("look-alike check ...", flush=True)
    extra = extra_pass(b, kind, best["params"], final_cols, windows)

    # the chosen model, fitted on all training people (never the test people)
    train = t[t.split == "train"]
    final = fit(kind, best["params"], final_cols, train, windows)
    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": final, "classes": CLASSES, "window": W.WINDOW, "inputs": final_cols},
                OUT / "model_b_classic.joblib")
    (OUT / "params.json").write_text(json.dumps({"kind": kind, "params": best["params"], "classes": CLASSES,
                                                 "window_frames": W.WINDOW, "inputs": final_cols}, indent=1,
                                                default=str), encoding="utf-8")
    report(floor, steps, verdicts, best, chosen, nf, drop, keep_without, sc, top, within, wt, verify, extra,
           importance_table(final), time.time() - t0, fp_gain)
    print(f"done in {(time.time() - t0) / 60:.0f} min; report: {D.REPORTS / 'phase3_recognition_classic.md'}")


def report(floor, steps, verdicts, best, chosen, nf, drop, keep_without, sc, top, within, wt, verify, extra, imp,
           seconds, fp_gain):
    res = chosen["result"]
    nf_verdict = (f"{'kept' if keep_without else 'not kept'} (macro F1 change {-drop:+.3f}, "
                  f"dataset predictors {-fp_gain:+.3f})")
    ladder = pd.DataFrame([ladder_row(floor, "floor (phase 1)")]
                          + [ladder_row(s, verdicts[s["step"]]) for s in steps] + [ladder_row(nf, nf_verdict)])
    per_ds = res.summary("macro_f1", by="dataset").merge(res.summary("accuracy", by="dataset").drop(columns="n"),
                                                         on="group")
    settings = pd.DataFrame([{"step": s["step"], "settings": json.dumps(s["params"], default=str)} for s in steps])
    md = ["# Phase 3 (MODEL B, CLASSIC LADDER) report", "",
          f"Made by `python -m models.recognition.classic` in {seconds / 60:.0f} minutes.", "",
          "Model B looks at the last **2 seconds** of movement (a 60-frame window) and says which exercise it is: "
          "one of the 6 app exercises or `other`. The app uses it for the warning \"this does not look like the "
          "planned exercise\". Numbers are means ± standard deviations over the 5 person-grouped folds, one "
          "centred window per repetition (the app's camera view). Training uses 3 windows per repetition (centre "
          "+ 2 random) from both camera views. The test people are not used yet.", "",
          "## The ladder", "", md_table(ladder), "",
          f"**Chosen: {chosen['step']}.** A step is kept only if its mean macro F1 is higher, it wins in at least "
          "4 of 5 folds and it is not more than 0.03 worse on any dataset (datasets where both models are at "
          "chance are not judged).", "",
          "The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test "
          "(phase 10) and the external test on MobiPhysio phone videos give the honest numbers.", "",
          "## Per class", "", md_table(per_class(res)), "",
          "## Per dataset", "", md_table(per_ds), "",
          "Per dataset, macro F1 counts only the classes that dataset has (KERAAL has only `other`).", "",
          "## Confusion (share of each true class)", "", md_table(confusion_table(res)), "",
          "## The app's warning: rule against model", "",
          f"The simplest check the app could make: \"the planned exercise's main angle moves more than "
          f"{RULE_MIN_RANGE:.0f}°\". The model's check: the planned exercise is the class it finds most likely.", "",
          md_table(verify), "",
          "*Accepts something else* is how often the warning would stay silent although the patient does another "
          "movement: lower is better.", "",
          "## The dataset shortcut", "",
          "Elbow flexion exists only in IRDS, knee extension only in ExeCheck and sit-to-stand only in UI-PRMD, so "
          "a model could learn *which dataset* instead of *which movement*. Second models were trained to predict "
          "the dataset from the same inputs (same folds, LightGBM, 300 trees).", "",
          f"- **All classes together**: balanced accuracy {M.mean_sd(sc['result'].score('bal_acc'))} (chance "
          f"{1 / len(sc['result'].classes):.2f}). This mixes two things: each dataset also has its own exercises, so "
          "the movement itself gives the dataset away.",
          "- **Within one exercise** that several datasets share, the movement is the same, so whatever tells the "
          "datasets apart is a recording fingerprint (sensor, camera, protocol, people):", "",
          md_table(wt), "",
          f"The {len(top)} inputs that tell datasets apart most within an exercise (gain shares added over the "
          f"exercises): {', '.join(f'`{c}`' for c in top)}.", "",
          f"The recognition model without them: macro F1 change {-drop:+.3f}; the within-exercise dataset "
          f"predictors change by {-fp_gain:+.3f} on average.", "",
          f"Rule (agreed on 13 Nov 2026): the inputs are dropped only if that costs less than {SHORTCUT_MAX_DROP} "
          f"macro F1 **and** lowers the dataset predictors by at least {SHORTCUT_MIN_GAIN}; dropping inputs that "
          "remove no fingerprint costs accuracy and gains nothing. -> "
          + ("**dropped**." if keep_without else "**kept**: "
             + ("the drop is too large." if drop >= SHORTCUT_MAX_DROP else
                "the fingerprints stay without them, so dropping them buys nothing.")), "",
          "If the within-exercise predictors stay far above chance without these inputs, the fingerprints are spread "
          "over many inputs and cannot be removed by dropping a few: then the external test on phone videos "
          "(MobiPhysio, phase 10) is the real check.", "",
          "Where the `other` repetitions of each dataset go (a dataset shortcut would send one dataset's `other` "
          "to the class only that dataset has):", "", md_table(other_by_dataset(res)), "",
          "## Look-alike exercises", "",
          "Left out of training on purpose; here is what the model calls them (people of the validation folds):", "",
          md_table(lookalike_table(extra)), "",
          "## Accuracy by camera view", "",
          "Every view of the validation people's repetitions (the model never sees the view as an input):", "",
          md_table(by_view_table(extra)), "",
          "## What the model looks at", "", md_table(imp), "",
          "## Settings", "", md_table(settings), "",
          "Saved in `models/artifacts/recognition/` (not in git): the windows, the tuning trials, `params.json` "
          "and the chosen model fitted on all training people (`model_b_classic.joblib`).", ""]
    write("phase3_recognition_classic", md)


if __name__ == "__main__":
    main()
