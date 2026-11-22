"""Phase 2: model A (rep quality), the classic ladder.

    python -m models.quality.classic                  (about 1.5 hours on a laptop CPU)
    python -m models.quality.classic --trials-scale 0.1   (a quick run with few tuning trials)

Steps (docs/models/01_rep_quality.md):
  A-0   the app's rules (models/quality/rules.py), on the exercises that have rules
  A-1   logistic regression on the summary features
  A-2a  random forest
  A-2b  LightGBM
  A-2c  XGBoost
  A-2d  one model per app exercise (best tree kind), against the shared model, exercise by exercise
  A-2e  the chosen shared model without the body-shape features (shoulder and hip width)

Every model is tuned with Optuna on the 5 person-grouped folds; the main metric is the F1 of "incorrect"
on one row per repetition (the app's camera view). A step is kept only if it beats the step below it
(models.common.cv.beats). Inputs: the 184 summary features, n_frames, duration_s, the exercise family and
the camera view. Every repetition weighs the same whatever its number of views, and both classes weigh the
same (models.common.prep.sample_weights).

Output:
  models/reports/phase2_quality_classic.md (+ figures/phase2_*.png)
  models/experiment_log.csv                  rows A-0 ... A-2e
  models/artifacts/quality_classic/          tuning trials, the chosen models fitted on all training people
  models/artifacts/oof/                      out-of-fold predictions of every step
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from models.common import cv, explog
from models.common import data as D
from models.common import metrics as M
from models.common import tabular as T
from models.common.prep import sample_weights
from models.common.report import md_table, write
from models.common.tabular import NAMES, SEED, START, make_model  # noqa: F401 - START is used by the tests
from models.quality import rules as R

METRIC = "f1"
TRIALS = {"logistic": 11, "rf": 12, "lgbm": 40, "xgb": 25, "per_exercise": 15}
PER_EXERCISE = ("squat", "shoulder_abduction", "shoulder_flexion", "elbow_flexion")
BODY_SHAPE_PREFIX = ("shoulder_width__", "hip_width__")
BODY_SHAPE_MAX_DROP = 0.01      # keep the model without body shape if F1 drops by less than this
OUT = D.ARTIFACTS / "quality_classic"
FIGURES = D.REPORTS / "figures"
TARGET = "incorrect"


# ---------------------------------------------------------------- models (shared code: models/common/tabular.py)
def fit(kind: str, params: dict, cols: list[str], train: pd.DataFrame) -> Pipeline:
    D.check_inputs(cols)
    model = make_model(kind, params, cols)
    model.fit(train[cols], train[TARGET].astype(int).to_numpy(), clf__sample_weight=sample_weights(train, TARGET))
    return model


def fit_predict(kind: str, params: dict, cols: list[str]):
    def fp(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
        return fit(kind, params, cols, train).predict_proba(val[cols])[:, 1]
    return fp


REUSE = {"on": False}            # --reuse-tuning: take the settings from saved trials instead of tuning again


def tune(kind: str, t: pd.DataFrame, cols: list[str], n_trials: int, label: str) -> tuple[dict, pd.DataFrame]:
    return T.tune(kind, t, lambda params: fit_predict(kind, params, cols),
                  lambda val, p: M.binary(val[TARGET], p)[METRIC], n_trials, label, OUT,
                  reuse=REUSE["on"], metric=METRIC)


def run_step(step: str, kind: str, t: pd.DataFrame, cols: list[str], n_trials: int):
    params, trials = tune(kind, t, cols, n_trials, step.split()[0])
    res = cv.cross_validate(t, fit_predict(kind, params, cols), task="binary", target=TARGET, name=step)
    cv.save_oof(res)
    return {"step": step, "kind": kind, "params": params, "cols": cols, "result": res,
            "trials": len(trials), "pruned": int((trials.state == "PRUNED").sum())}


# ---------------------------------------------------------------- per exercise
def per_exercise(t: pd.DataFrame, kind: str, cols: list[str], shared: cv.CVResult, n_trials: int):
    rows, winners, parts = [], {}, []
    for fam in PER_EXERCISE:
        sub = t[t.family == fam]
        s = run_step(f"A-2d-{fam} per-exercise {NAMES[kind]}", kind, sub, cols, n_trials)
        own, shared_scores = s["result"].score(METRIC), shared.score(METRIC, f"family={fam}")
        ok, why = cv.beats_on(own, shared_scores)
        winners[fam] = s if ok else None
        if ok:
            parts.append(s["result"].oof)
        rows.append({"exercise": fam, "shared model": M.mean_sd(shared_scores), "own model": M.mean_sd(own),
                     "kept": "own model" if ok else "shared model", "why": why})
    keep = shared.oof[~shared.oof.family.isin([f for f, w in winners.items() if w])]
    combined = cv.from_oof("A-2d shared + per-exercise", "binary", pd.concat([keep, *parts]))
    return pd.DataFrame(rows), winners, combined


# ---------------------------------------------------------------- explanation and errors
def shap_table(model: Pipeline, t: pd.DataFrame, cols: list[str], kind: str, top: int = 20) -> pd.DataFrame:
    import shap
    rows = t[(t.split == "train") & t.measured]
    rows = rows.sample(min(len(rows), 500 if kind == "rf" else 2500), random_state=SEED)   # forests are slow
    X = model.named_steps["prep"].transform(rows[cols])
    names = model.named_steps["prep"].get_feature_names_out()
    if kind == "logistic":
        values = X * model.named_steps["clf"].coef_[0]
    else:
        sv = shap.TreeExplainer(model.named_steps["clf"]).shap_values(X)
        values = sv[1] if isinstance(sv, list) else (sv[..., 1] if np.ndim(sv) == 3 else sv)
    imp = pd.Series(np.abs(values).mean(axis=0), index=names).sort_values(ascending=False)
    return (imp.head(top).rename("mean abs SHAP").rename_axis("feature").reset_index()
            .assign(**{"share of total": lambda d: (d["mean abs SHAP"] / imp.sum()).map("{:.1%}".format)}))


def shap_figure(tab: pd.DataFrame, path, kind: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 6))
    d = tab.iloc[::-1]
    ax.barh(d.feature, d["mean abs SHAP"], color="#2F5E9E")
    unit = "the probability" if kind == "rf" else "the log-odds"         # forests explain probabilities
    ax.set_xlabel(f"mean |SHAP value| (effect on {unit} of 'incorrect')")
    ax.set_title("Model A: the 20 most important inputs")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def confident_mistakes(res: cv.CVResult, t: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    o = res.oof.copy()
    o["wrong by"] = np.where(o.y == 1, 1 - o.p, o.p)
    o = o[(o.p >= 0.5) != (o.y == 1)].sort_values("wrong by", ascending=False).head(n)
    extra = t.loc[o.index, ["rep_flags", "cut_reliability"]]
    return pd.DataFrame({"sample": o.sample_id.str.split("/").str[1], "dataset": o.dataset,
                         "exercise": o.exercise, "label": np.where(o.y == 1, "incorrect", "correct"),
                         "P(incorrect)": o.p.round(3), "rep flags": extra.rep_flags.fillna(""),
                         "cut": extra.cut_reliability})


def per_group(res: cv.CVResult, by: str, metrics=("f1", "precision", "recall", "pr_auc", "bal_acc")) -> pd.DataFrame:
    out = None
    for m in metrics:
        s = res.summary(m, by=by)
        out = s if out is None else out.merge(s.drop(columns="n"), on="group")
    return out


def by_camera(res: cv.CVResult) -> pd.DataFrame:
    rows = []
    for cam, o in res.oof.groupby("cam"):
        m = M.binary(o.y, o.p)
        rows.append({"camera": cam, "n": len(o), "F1": f"{m['f1']:.3f}", "PR-AUC": f"{m['pr_auc']:.3f}",
                     "balanced accuracy": f"{m['bal_acc']:.3f}"})
    return pd.DataFrame(rows)


def confusion_by_dataset(res: cv.CVResult) -> pd.DataFrame:
    rows = []
    for d, o in res.oof.groupby("dataset"):
        pred = o.p >= 0.5
        rows.append({"dataset": d, "correct -> correct": int(((o.y == 0) & ~pred).sum()),
                     "correct -> incorrect": int(((o.y == 0) & pred).sum()),
                     "incorrect -> correct": int(((o.y == 1) & ~pred).sum()),
                     "incorrect -> incorrect": int(((o.y == 1) & pred).sum())})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- the run
def log(step: dict, data: str, notes: str = "") -> None:
    res = step["result"]
    inputs = step.get("inputs", "184 summaries + n_frames, duration_s + family, cam")
    explog.log_run(step["step"], data=data, inputs=inputs,
                   settings=json.dumps(step.get("params", {}), default=str),
                   cv_score=f"F1 {M.mean_sd(res.score('f1'))}; PR-AUC {M.mean_sd(res.score('pr_auc'))}; "
                            f"bal. acc. {M.mean_sd(res.score('bal_acc'))}",
                   per_dataset=explog.per_dataset_text(res, "f1"), notes=notes)


def ladder_row(step: dict, verdict: str) -> dict:
    r = step["result"]
    return {"step": step["step"], "F1": M.mean_sd(r.score("f1")), "precision": M.mean_sd(r.score("precision")),
            "recall": M.mean_sd(r.score("recall")), "PR-AUC": M.mean_sd(r.score("pr_auc")),
            "balanced accuracy": M.mean_sd(r.score("bal_acc")), "verdict": verdict}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trials-scale", type=float, default=1.0, help="multiply every number of tuning trials")
    ap.add_argument("--reuse-tuning", action="store_true",
                    help="take each step's settings from its saved trials (models/artifacts/quality_classic/)")
    args = ap.parse_args()
    REUSE["on"] = args.reuse_tuning
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    n = {k: max(1, round(v * args.trials_scale)) for k, v in TRIALS.items()}
    t0 = time.time()
    explog.drop_steps(("A-0 app rules", "A-1", "A-2"))               # this phase's rows are written fresh
    a = D.quality_table()
    cols = D.input_columns(a)
    data = "rep_labelled, all datasets; trained on all views, measured on the app view"

    # A-0 the app's rules, on the exercises that have rules
    ruled = a[a.family.isin(R.RULES)]
    rules = {"step": "A-0 app rules", "kind": "rules", "params": {}, "result": cv.cross_validate(
        ruled, lambda train, val: R.predict(val).to_numpy(), task="binary", target=TARGET, name="A-0 app rules"),
        "inputs": "the app's thresholds (library.py)"}
    cv.save_oof(rules["result"])
    log(rules, "rep_labelled, exercises with app rules",
        "baseline to beat on its exercises; shoulder shrug not computable")
    print("A-0 rules done", flush=True)

    # A-0b always incorrect (from phase 1) is the floor of the whole ladder
    floor = {"step": "A-0b always incorrect", "result": cv.cross_validate(
        a, lambda train, val: np.ones(len(val)), task="binary", target=TARGET, name="A-0b always incorrect")}

    steps, verdicts, best = [], {}, floor
    for step, kind in (("A-1 logistic regression", "logistic"), ("A-2a random forest", "rf"),
                       ("A-2b LightGBM", "lgbm"), ("A-2c XGBoost", "xgb")):
        print(f"{step} ...", flush=True)
        s = run_step(step, kind, a, cols, n[kind])
        # Against the floor (always "incorrect") only the overall rule applies: on KERAAL, two thirds of the reps
        # are incorrect, so a model that learned nothing scores a high F1 there. After that, the full rule
        # (XGBoost must beat LightGBM if LightGBM was kept).
        margin = np.inf if best is floor else 0.03
        ok, why = cv.beats(s["result"], best["result"], METRIC, margin=margin)
        verdicts[step] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
        log(s, data, verdicts[step] + f"; {s['trials']} trials ({s['pruned']} pruned)")
        steps.append(s)
        if ok:
            best = s
    if "kind" not in best:                       # nothing beat the floor: carry on with the best-scoring model
        best = max(steps, key=lambda s: s["result"].mean(METRIC))
    print(f"best shared model: {best['step']}", flush=True)
    kind = best["kind"]

    # A-2e the best shared model without body-shape features: decides the inputs of everything after it
    no_body = [c for c in cols if not c.startswith(BODY_SHAPE_PREFIX)]
    nb = {"step": "A-2e without body shape", "kind": kind, "params": best["params"], "cols": no_body,
          "inputs": "as the best model, without shoulder_width__* and hip_width__*"}
    nb["result"] = cv.cross_validate(a, fit_predict(kind, best["params"], no_body), task="binary", target=TARGET,
                                     name=nb["step"])
    cv.save_oof(nb["result"])
    drop = best["result"].mean(METRIC) - nb["result"].mean(METRIC)
    keep_no_body = drop < BODY_SHAPE_MAX_DROP
    log(nb, data, f"F1 change {-drop:+.3f}; " + ("kept (body proportions describe the person, not the movement)"
                                                 if keep_no_body else "not kept: the drop is too large"))
    final_cols = no_body if keep_no_body else cols
    shared = nb if keep_no_body else best
    print(f"body-shape features: {'dropped' if keep_no_body else 'kept'} (F1 change {-drop:+.3f})", flush=True)

    # A-2d one model per exercise, against the shared model on that exercise
    pe_table, winners, combined = per_exercise(a, kind, final_cols, shared["result"], n["per_exercise"])
    for fam, w in winners.items():
        if w:
            log(w, f"rep_labelled, {fam} only", "kept: beats the shared model on this exercise")
    combined_step = {"step": "A-2d shared + per-exercise", "result": combined}
    cv.save_oof(combined)

    # the chosen models, fitted on all training people (never the test people)
    train = a[a.split == "train"]
    final = {"kind": kind, "params": best["params"], "cols": final_cols,
             "shared": fit(kind, best["params"], final_cols, train), "per_exercise": {}}
    for fam, w in winners.items():
        if w:
            final["per_exercise"][fam] = fit(kind, w["params"], final_cols, train[train.family == fam])
    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump(final, OUT / "model_a_classic.joblib")
    (OUT / "params.json").write_text(json.dumps({"kind": kind, "shared": best["params"],
                                                 "per_exercise": {f: w["params"] for f, w in winners.items() if w},
                                                 "inputs": final_cols}, indent=1, default=str), encoding="utf-8")

    # report
    shap_tab = shap_table(final["shared"], a, final_cols, kind)
    shap_figure(shap_tab, FIGURES / "phase2_shap.png", kind)
    report(a, rules, floor, steps, verdicts, best, pe_table, combined_step, nb, drop, keep_no_body, shap_tab,
           time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.0f} min; report: {D.REPORTS / 'phase2_quality_classic.md'}")


def rules_vs_models(rules: dict, best: dict, combined: dict) -> pd.DataFrame:
    rows = []
    folds = rules["result"].per_fold
    for fam in R.RULES:
        g = f"family={fam}"
        rows.append({"exercise": fam, "reps": int(folds.loc[folds.group == g, "n"].sum()),
                     "app rules F1": M.mean_sd(rules["result"].score("f1", g)),
                     f"{best['step']} F1": M.mean_sd(best["result"].score("f1", g)),
                     "chosen (shared + per-exercise) F1": M.mean_sd(combined["result"].score("f1", g)),
                     "app rules bal. acc.": M.mean_sd(rules["result"].score("bal_acc", g)),
                     "chosen bal. acc.": M.mean_sd(combined["result"].score("bal_acc", g))})
    return pd.DataFrame(rows)


def report(a, rules, floor, steps, verdicts, best, pe_table, combined, nb, drop, keep_no_body, shap_tab, seconds):
    ladder = pd.DataFrame([ladder_row(floor, "floor (phase 1)")] +
                          [ladder_row(s, verdicts[s["step"]]) for s in steps] +
                          [ladder_row(nb, f"{'kept' if keep_no_body else 'not kept'} (F1 change {-drop:+.3f})"),
                           ladder_row(combined, "**chosen**: the shared model + the exercises' own models that won")])
    chosen = combined["result"]
    body_share = shap_tab[shap_tab.feature.str.startswith(BODY_SHAPE_PREFIX)]
    params = pd.DataFrame([{"step": s["step"], "settings": json.dumps(s["params"], default=str)} for s in steps])
    md = ["# Phase 2 (MODEL A, CLASSIC LADDER) report", "",
          f"Made by `python -m models.quality.classic` in {seconds / 60:.0f} minutes.", "",
          "Model A looks at one finished repetition and gives the probability that it is **incorrect**. All "
          "numbers are means ± standard deviations over the 5 person-grouped folds (people never seen in "
          "training), one row per repetition (the app's camera view). The test people are not used yet.", "",
          "## The ladder", "", md_table(ladder), "",
          f"**Best shared model: {best['step']}.** A step is kept only if its mean F1 is higher, it wins in at "
          "least 4 of 5 folds and it is not more than 0.03 worse on any dataset. Two exceptions to the "
          "per-dataset part:", "",
          "- against the floor: two thirds of KERAAL's repetitions are incorrect, so answering *incorrect* "
          "every time scores a high F1 there without learning anything;",
          f"- a dataset on which both models are at chance (pooled ROC-AUC below {cv.CHANCE_AUC}) is not judged: "
          "neither model learned anything there to lose, and its differences are noise. This was agreed on "
          "12 Nov 2026 after KERAAL (two or three people per fold) vetoed LightGBM, which was better on every "
          "other dataset; the strict rule had kept the random forest (F1 0.713).", "",
          "**KERAAL is the weak spot:** see its balanced accuracy below. Its three exercises are not in the app, "
          "its camera position is not documented, and its folds hold very few people (one person holds most of "
          "fold 1).", "",
          "The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final "
          "test on the test people (phase 10) gives the honest number.", "",
          "## Per dataset (chosen model)", "", md_table(per_group(chosen, "dataset")), "",
          "## Per app exercise (chosen model)", "", md_table(per_group(chosen, "family")), "",
          "## Against the app's rules", "",
          "The app judges a repetition with hand-written checks (`backend/app/seed/library.py`). Here they are "
          "applied to the same repetitions: a repetition is incorrect for the rules when any check fires.", "",
          md_table(rules_vs_models(rules, best, combined)), "",
          "How often each rule fires:", "", md_table(R.firing_rates(a[a.split == "train"])), "",
          "- The shoulder-shrug check cannot be computed (the data has no ear point).",
          "- Approximations: the rep duration is the cut repetition's length, and the rules' starting values "
          "are the first frame of the cut repetition (the app uses its rep counter's thresholds).",
          "- `knee_extension` is ExeCheck's standing leg extension, a stand-in: the knee is straight in correct "
          "and incorrect repetitions alike, so the app's range rule never fires. `sit_to_stand` has no target "
          "angle in the library, so only the speed rule exists.", "",
          "## One shared model or one model per exercise", "", md_table(pe_table), "",
          "An exercise gets its own model only if that model beats the shared model on that exercise (higher "
          "mean, better in at least 4 of 5 folds).", "",
          "## Body-shape features", "",
          f"Without `shoulder_width__*` and `hip_width__*` the F1 changes by {-drop:+.3f}. "
          + (f"Kept without them: a drop below {BODY_SHAPE_MAX_DROP} is worth it, because body proportions "
             "describe the person and the dataset more than the movement." if keep_no_body else
             f"Kept with them: the drop is {BODY_SHAPE_MAX_DROP} or more."), "",
          f"In the SHAP ranking below, {len(body_share)} of the top 20 inputs are body-shape features.", "",
          "## What the model looks at (SHAP, chosen shared model)", "",
          "![SHAP](figures/phase2_shap.png)", "", md_table(shap_tab), "",
          "## Errors", "", "### By camera view", "", md_table(by_camera(chosen)), "",
          "### Confusion per dataset (threshold 0.5)", "", md_table(confusion_by_dataset(chosen)), "",
          "### The most confident wrong answers", "", md_table(confident_mistakes(chosen, a)), "",
          "## Settings", "", md_table(params), "",
          "Saved in `models/artifacts/quality_classic/` (not in git): the tuning trials, `params.json`, and "
          "the chosen models fitted on all training people (`model_a_classic.joblib`). Out-of-fold predictions "
          "of every step are in `models/artifacts/oof/` for the ensemble and calibration of phase 4.", ""]
    write("phase2_quality_classic", md)


if __name__ == "__main__":
    main()
