"""Phase 7: model D, KIMORE's clinical score (D1), and a check of the app's session-score formula (D2).

    python -m models.clinical.score                    (about 10 minutes on a laptop)
    python -m models.clinical.score --trials-scale 0.2  (a quick run)
    python -m models.clinical.score --reuse-tuning      (take the saved tuning, report again)

Steps (docs/models/04_clinical_score.md):
  D-0a  predict the training mean                         the numbers to beat
  D-0b  the training mean of the set's exercise
  D-1   ridge regression on the compact set features (53 columns)
  D-2a  LightGBM regression on the compact set features (L2 or Huber loss)
  D-2b  D-2a's settings, PO and CF predicted separately and added (TS = PO + CF)
  D-2c  LightGBM on every set feature (741 columns)
  D-3   multiple-instance model: rep encoder + attention over the set's reps (models/clinical/mil.py)
  (D-4, a sequence model on whole set recordings, is not done in this phase)

One row per scored KIMORE set (models/clinical/sets.py); 5 person-grouped folds of the training people; the
main metric is the MAE of TS in TS points (lower is better). A step is kept only if it beats the best step so
far by the ladder rule (lower mean MAE and lower in at least 4 of 5 folds). The test sets and the MobiPhysio
rank check are for the final test (phase 10).

Output:
  models/reports/phase7_clinical.md (+ figures/phase7_*.png)
  models/experiment_log.csv           rows D-0a ... D-3 and D2
  models/artifacts/clinical/          tuning trials, the chosen model fitted on all training people
  models/artifacts/oof/               out-of-fold predictions of every step
"""
from __future__ import annotations

import argparse
import json
import time

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from models.clinical import mil
from models.clinical import score_check as C
from models.clinical import sets as S
from models.common import cv, explog
from models.common import data as D
from models.common import metrics as M
from models.common import tabular as T
from models.common.report import md_table, write

METRIC = "mae"
TASK = "regression"
TARGET = "score"
GROUPS = ("exercise", "group")
TRIALS = {"ridge": 20, "lgbm": 60, "lgbm_full": 40, "mil": 20}
OUT = D.ARTIFACTS / "clinical"
FIGURES = D.REPORTS / "figures"
SEED = T.SEED
AIM = 0.20                       # the guide's aim: MAE at least 20 % below the mean per exercise (D-0b)
HUBER_DELTA = 5.0                # TS points: errors above it count linearly
DATA_TEXT = "KIMORE scored sets with usable reps (one view per exercise); 4 exercises; 63 training people"


# ---------------------------------------------------------------- models
def prep(cols: list[str], *, linear: bool) -> ColumnTransformer:
    num = [c for c in cols if c != "exercise"]
    onehot = OneHotEncoder(categories=[list(S.EXERCISES)], handle_unknown="ignore", sparse_output=False)
    numeric = (Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)),
                         ("scale", StandardScaler())]) if linear else "passthrough")
    return ColumnTransformer([("num", numeric, num), ("cat", onehot, ["exercise"])], verbose_feature_names_out=False)


def make(kind: str, params: dict, cols: list[str]) -> Pipeline:
    if kind == "ridge":
        reg = Ridge(alpha=params["alpha"])
    else:
        reg = LGBMRegressor(objective=params["objective"], alpha=HUBER_DELTA, n_estimators=params["n_estimators"],
                            learning_rate=params["learning_rate"], num_leaves=params["num_leaves"],
                            min_child_samples=params["min_child_samples"], colsample_bytree=params["colsample_bytree"],
                            subsample=params["subsample"], subsample_freq=1, reg_lambda=params["reg_lambda"],
                            n_jobs=T.N_JOBS, random_state=SEED, verbose=-1, deterministic=True, force_col_wise=True)
    return Pipeline([("prep", prep(cols, linear=kind == "ridge")), ("reg", reg)])


def space(kind: str, trial) -> dict:
    if kind == "ridge":
        return {"alpha": trial.suggest_float("alpha", 0.1, 1000, log=True)}
    if kind == "mil":
        return {"hidden": trial.suggest_categorical("hidden", [32, 64]),
                "dropout": trial.suggest_float("dropout", 0.2, 0.4),
                "lr": 1e-3, "weight_decay": trial.suggest_float("weight_decay", 1e-4, 1e-1, log=True),
                "rep_drop": trial.suggest_float("rep_drop", 0.0, 0.3)}
    return {"objective": trial.suggest_categorical("objective", ["regression", "huber"]),
            "num_leaves": trial.suggest_int("num_leaves", 4, 15),
            "min_child_samples": trial.suggest_int("min_child_samples", 5, 20),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.05, log=True),
            "n_estimators": trial.suggest_int("n_estimators", 100, 1000, step=50),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.3, 1.0),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "reg_lambda": trial.suggest_float("reg_lambda", 0.0, 10.0)}


START = {"ridge": {"alpha": 10.0},
         "lgbm": {"objective": "regression", "num_leaves": 7, "min_child_samples": 10, "learning_rate": 0.02,
                  "n_estimators": 400, "colsample_bytree": 0.6, "subsample": 0.8, "reg_lambda": 1.0},
         "mil": {"hidden": 32, "dropout": 0.3, "weight_decay": 1e-2, "rep_drop": 0.15}}
FIXED = {"mil": {"lr": 1e-3}}


def tabular_fp(kind: str, params: dict, cols: list[str], target: str = TARGET):
    def fp(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
        return make(kind, params, cols).fit(train[cols], train[target]).predict(val[cols])
    return fp


def parts_fp(params: dict, cols: list[str]):
    """D-2b: PO and CF predicted separately, TS = PO + CF."""
    po, cf = tabular_fp("lgbm", params, cols, "score_po"), tabular_fp("lgbm", params, cols, "score_cf")
    return lambda train, val: po(train, val) + cf(train, val)


def mean_fp(by_exercise: bool):
    def fp(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
        if not by_exercise:
            return np.full(len(val), train[TARGET].mean())
        means = train.groupby("exercise")[TARGET].mean()
        return val.exercise.map(means).fillna(train[TARGET].mean()).to_numpy()
    return fp


def neg_mae(val: pd.DataFrame, p) -> float:
    return -float(np.abs(np.asarray(p) - val[TARGET].to_numpy()).mean())


# ---------------------------------------------------------------- steps
def run_cv(step: str, t: pd.DataFrame, fp) -> cv.CVResult:
    res = cv.cross_validate(t, fp, task=TASK, target=TARGET, name=step, groups=GROUPS)
    cv.save_oof(res)
    return res


def tuned(step: str, kind: str, t: pd.DataFrame, cols: list[str], n_trials: int, reuse: bool, reps=None) -> dict:
    label = step.split()[0]
    start = START["lgbm" if kind == "lgbm_full" else kind]
    if kind == "mil":
        make_fp = lambda p: mil.fit_predict({**p, **FIXED["mil"]}, reps, seeds=(0,))  # noqa: E731
    else:
        make_fp = lambda p: tabular_fp("lgbm" if kind == "lgbm_full" else kind, p, cols)  # noqa: E731
    params, trials = T.tune(kind, t, make_fp, neg_mae, n_trials, label, OUT, reuse=reuse, metric="-MAE",
                            space_fn=lambda tr: space("lgbm" if kind == "lgbm_full" else kind, tr), start=start)
    params = {**{k: params.get(k, v) for k, v in start.items()}, **FIXED.get(kind, {})}
    for k in ("num_leaves", "min_child_samples", "n_estimators", "hidden"):
        if k in params:
            params[k] = int(params[k])
    history: list = []
    if kind == "mil":
        res = run_cv(step, t, mil.fit_predict(params, reps, seeds=mil.SEEDS, log=history))
    else:
        res = run_cv(step, t, tabular_fp("lgbm" if kind == "lgbm_full" else kind, params, cols))
    return {"step": step, "kind": kind, "params": params, "cols": cols, "result": res, "trials": len(trials),
            "history": history}


def text(res: cv.CVResult) -> str:
    return f"MAE {M.mean_sd(res.score('mae'))}; Spearman {M.mean_sd(res.score('spearman'))}"


def per_exercise_text(res: cv.CVResult) -> str:
    s = res.summary("mae", by="exercise")
    return "; ".join(f"{g} {v}" for g, v in zip(s.group, s.mae, strict=True) if g != "all")


def log(s: dict, inputs: str, notes: str) -> None:
    explog.log_run(s["step"], data=DATA_TEXT, inputs=inputs, settings=json.dumps(s.get("params", {}), default=str),
                   cv_score=text(s["result"]), per_dataset=per_exercise_text(s["result"]), notes=notes)


# ---------------------------------------------------------------- checks on the chosen model's predictions
def inside_groups(oof: pd.DataFrame) -> pd.DataFrame:
    """Spearman rho inside the healthy people and inside the patients (pooled over the folds), overall and per
    exercise: does the model still order sets when everyone has a similar condition?"""
    rows = []
    for name, sel in (("all", oof.index == oof.index), ("healthy (E + NE)", oof.group.isin(S.HEALTHY)),
                      ("patients (B + P + S)", ~oof.group.isin(S.HEALTHY))):
        o = oof[sel]
        row = {"people": name, "sets": len(o), "all exercises": C.rho(o.p, o.y)}
        for ex in S.EXERCISES:
            e = o[o.exercise == ex]
            row[ex] = C.rho(e.p, e.y)
        rows.append(row)
    return pd.DataFrame(rows).round(3)


def group_auc(oof: pd.DataFrame) -> float:
    """How well the predicted TS separates healthy people from patients (report only, not the goal)."""
    return float(roc_auc_score(oof.group.isin(S.HEALTHY), oof.p))


def per_group(res: cv.CVResult) -> pd.DataFrame:
    o = res.oof
    rows = []
    for key, name in (("exercise", "exercise"), ("group", "group")):
        for g, x in o.groupby(key):
            label = S.GROUPS.get(g, g) if key == "group" else g
            rows.append({"kind": name, "group": label, "sets": len(x), "MAE": round(float(np.abs(x.p - x.y).mean()), 2),
                         "mean TS": round(float(x.y.mean()), 1), "mean predicted": round(float(x.p.mean()), 1),
                         "Spearman": round(C.rho(x.p, x.y), 3)})
    return pd.DataFrame(rows)


def worst(res: cv.CVResult, t: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    o = res.oof.join(t[["set_id", "n_reps", "moving_range_mean"]])
    o["error"] = o.p - o.y
    o = o.reindex(o.error.abs().sort_values(ascending=False).index).head(n)
    return pd.DataFrame({"set": o.set_id, "exercise": o.exercise, "group": o.group.map(S.GROUPS), "reps": o.n_reps,
                         "TS": o.y.round(1), "predicted": o.p.round(1), "error": o.error.round(1),
                         "moving range": o.moving_range_mean.round(2)})


def shap_top(pipe: Pipeline, t: pd.DataFrame, cols: list[str], n: int = 15) -> pd.DataFrame:
    x = pipe.named_steps["prep"].transform(t[cols])
    names = pipe.named_steps["prep"].get_feature_names_out()
    contrib = pipe.named_steps["reg"].booster_.predict(x, pred_contrib=True)[:, :-1]
    imp = pd.Series(np.abs(contrib).mean(axis=0), index=names).sort_values(ascending=False).head(n)
    return pd.DataFrame({"feature": imp.index, "mean |SHAP| (TS points)": imp.to_numpy().round(3)})


def scatter(res: cv.CVResult, path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    o = res.oof
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for ax, key, names in ((axes[0], "group", S.GROUPS), (axes[1], "exercise", {e: e for e in S.EXERCISES})):
        for g, name in names.items():
            x = o[o[key] == g]
            ax.scatter(x.y, x.p, s=16, alpha=0.75, label=name.replace("_", " "))
        ax.plot([10, 50], [10, 50], color="0.5", lw=1, ls="--")
        ax.set_xlabel("true TS (clinicians)")
        ax.set_ylabel("predicted TS")
        ax.set_title(f"{res.name}, by {key}")
        ax.legend(fontsize=7)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trials-scale", type=float, default=1.0)
    ap.add_argument("--reuse-tuning", action="store_true")
    args = ap.parse_args()
    trials = {k: max(1, round(v * args.trials_scale)) for k, v in TRIALS.items()}
    t0 = time.time()
    explog.drop_steps(("D-",))

    t_all, reps = S.set_table()
    t = t_all[t_all.split == "train"].copy()
    counts = S.counts(t_all)
    compact, full = list(S.COMPACT_COLUMNS) + ["exercise"], S.full_columns(t_all) + ["exercise"]
    D.check_inputs([c for c in compact + full if c not in ("exercise", *S.EXTRA)])    # set aggregates of rep features
    print(f"{len(t)} training sets, {t.subject.nunique()} people; {len(compact)} / {len(full)} inputs", flush=True)

    steps, verdicts = [], {}
    base_a = {"step": "D-0a training mean", "result": run_cv("D-0a training mean", t, mean_fp(False))}
    base_b = {"step": "D-0b mean per exercise", "result": run_cv("D-0b mean per exercise", t, mean_fp(True))}
    log(base_a, "none", "number to beat")
    log(base_b, "the exercise", "number to beat (the guide's step 0)")
    best = base_b

    def judge(s: dict, inputs: str, extra: str = "") -> None:
        nonlocal best
        ok, why = cv.beats(s["result"], best["result"], METRIC, higher_is_better=False)
        verdicts[s["step"]] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
        log(s, inputs, verdicts[s["step"]] + extra)
        print(f"  {s['step']}: {text(s['result'])} -> {verdicts[s['step']]}", flush=True)
        steps.append(s)
        if ok:
            best = s

    print("D-1 ridge ...", flush=True)
    compact_text = f"{len(compact) - 1} compact set features + exercise"
    judge(tuned("D-1 ridge", "ridge", t, compact, trials["ridge"], args.reuse_tuning), compact_text)
    print("D-2a LightGBM ...", flush=True)
    s2a = tuned("D-2a LightGBM", "lgbm", t, compact, trials["lgbm"], args.reuse_tuning)
    judge(s2a, compact_text, f"; {s2a['trials']} trials")
    s2b = {"step": "D-2b LightGBM, PO + CF", "kind": "lgbm_parts", "params": s2a["params"], "cols": compact,
           "result": run_cv("D-2b LightGBM, PO + CF", t, parts_fp(s2a["params"], compact))}
    judge(s2b, compact_text, "; D-2a's settings, two models (PO, CF) added")
    print("D-2c LightGBM, every set feature ...", flush=True)
    s2c = tuned("D-2c LightGBM, every set feature", "lgbm_full", t, full, trials["lgbm_full"], args.reuse_tuning)
    judge(s2c, f"{len(full) - 1} set features + exercise", f"; {s2c['trials']} trials")
    print("D-3 multiple-instance model ...", flush=True)
    s3 = tuned("D-3 multiple-instance", "mil", t, compact, trials["mil"], args.reuse_tuning, reps=reps)
    judge(s3, "the reps' 184 summaries + duration, the exercise", f"; {s3['trials']} trials; 3 seeds averaged")

    chosen = best
    res = chosen["result"]
    gain = 1 - res.mean("mae") / base_b["result"].mean("mae")
    print(f"chosen: {chosen['step']} (MAE {res.mean('mae'):.2f}, {gain:.0%} below D-0b)", flush=True)

    # the chosen model, fitted on all training people (never the test people)
    OUT.mkdir(parents=True, exist_ok=True)
    final = {"step": chosen["step"], "kind": chosen.get("kind", "mean"), "params": chosen.get("params", {}),
             "cols": chosen.get("cols", ["exercise"])}
    if chosen.get("kind") in ("ridge", "lgbm", "lgbm_full"):
        final["model"] = make("lgbm" if chosen["kind"] == "lgbm_full" else chosen["kind"], chosen["params"],
                              chosen["cols"]).fit(t[chosen["cols"]], t[TARGET])
    elif chosen.get("kind") == "lgbm_parts":
        final["model"] = {p: make("lgbm", chosen["params"], chosen["cols"]).fit(t[chosen["cols"]], t[p])
                          for p in ("score_po", "score_cf")}
    elif chosen.get("kind") == "mil":
        final["model"] = mil.fit({**chosen["params"]}, t, reps)
    else:
        final["model"] = t.groupby("exercise")[TARGET].mean().to_dict()
    joblib.dump(final, OUT / "model_d.joblib")
    (OUT / "final.json").write_text(json.dumps({k: v for k, v in final.items() if k != "model"}, indent=1, default=str),
                                    encoding="utf-8")

    # SHAP of the best LightGBM step (whether chosen or not): what drives the prediction
    lgbm_steps = [s for s in steps if s.get("kind") in ("lgbm", "lgbm_full")]
    shap_step = min(lgbm_steps, key=lambda s: s["result"].mean("mae"))
    shap_pipe = make("lgbm", shap_step["params"], shap_step["cols"]).fit(t[shap_step["cols"]], t[TARGET])
    shap_tab = shap_top(shap_pipe, t, shap_step["cols"])

    # D2
    print("D2 the app's score formula ...", flush=True)
    d2 = C.check(t_all, reps)
    explog.log_run("D2 app score formula vs TS", data="KIMORE squatting training sets", inputs="the formula's 4 parts",
                   settings=json.dumps(C.APP_WEIGHTS),
                   cv_score=f"Spearman rho app weights {d2['pooled']['app']:.3f}, "
                            f"fitted weights {d2['pooled']['fitted']:.3f} (held-out folds pooled)",
                   per_dataset="", notes="fitted weights on all training sets: " + json.dumps(
                       {k: round(v, 3) for k, v in d2["weights_all"].items()}))

    scatter(res, FIGURES / "phase7_predicted_vs_true.png")
    report(t_all, t, counts, [base_a, base_b] + steps, verdicts, chosen, base_b, gain, shap_step, shap_tab, d2,
           len(compact) - 1, len(full) - 1, time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.0f} min", flush=True)


def report(t_all, t, counts, steps, verdicts, chosen, base, gain, shap_step, shap_tab, d2, n_compact, n_full,
           seconds) -> None:
    res = chosen["result"]
    ladder = pd.DataFrame([{"step": s["step"], "MAE (TS points)": M.mean_sd(s["result"].score("mae")),
                            "RMSE": M.mean_sd(s["result"].score("rmse")),
                            "Spearman": M.mean_sd(s["result"].score("spearman")),
                            "verdict": verdicts.get(s["step"], "the number to beat" if s["step"].startswith("D-0b")
                                                    else "reference")} for s in steps])
    settings = pd.DataFrame([{"step": s["step"], "settings": json.dumps(s.get("params", {}), default=str),
                              "trials": s.get("trials", "-")} for s in steps if s.get("params")])
    groups = pd.DataFrame([{"group": f"{S.GROUPS[g]} ({g})", "people": int(x.subject.nunique()), "sets": len(x),
                            "mean TS": round(float(x.score.mean()), 1)} for g, x in t.groupby("group")])
    oof = res.oof
    aim_ok = gain >= AIM
    same_counts = (int(counts["train"].sum()), int(counts["test"].sum())) == (248, 53)
    lines = [
        "# Phase 7 (MODEL D, CLINICAL SCORE, AND THE APP'S SCORE FORMULA) report",
        "",
        f"Made by `python -m models.clinical.score` in {seconds / 60:.0f} minutes.",
        "",
        "KIMORE is the only dataset where clinicians scored every set: the total score TS (10-50) = PO (0-15) + "
        "CF (7-35). Model D1 predicts TS from the set's reps; D2 checks the app's session-score formula against it. "
        "One row per set (never per rep: the score belongs to the set); one camera view per exercise (side for "
        "squatting, front for the others). Every number is measured on 5 person-grouped folds of the training "
        "people; the 53 test sets are kept for the final test (phase 10).",
        "",
        "## Data",
        "",
        md_table(counts.rename_axis(None).reset_index().rename(columns={"index": "exercise"})),
        "",
        f"The guide's counts (section 3): 248 training and 53 test sets with usable reps — "
        f"{'the same' if same_counts else 'DIFFERENT'}. "
        "The 76 pelvis-rotation sets (rep cuts uncertain) and 1 lateral-tilt set have no usable reps and are not "
        "used. No set has reps of two people (checked).",
        "",
        md_table(groups),
        "",
        f"Set features: for every rep feature its mean, sd, minimum and maximum over the set's reps, plus the number "
        f"of reps, the mean rep duration, the duration's variation (sd / mean) and the moving joint's range of "
        f"motion and its consistency (sd / mean). The compact list ({n_compact} columns: range, 95th-percentile "
        f"speed and sd of 12 angle and trunk signals, the spread of their ranges, and the 5 extras) is for the "
        f"simple models; D-2c uses all {n_full}. The exercise is an input; one shared model for the 4 exercises.",
        "",
        "## The ladder (D1)",
        "",
        md_table(ladder),
        "",
        f"**Chosen: {chosen['step']}.** MAE {res.mean('mae'):.2f} TS points vs {base['result'].mean('mae'):.2f} for "
        f"the mean per exercise: {gain:.0%} lower — the guide's aim (at least {AIM:.0%} lower) is "
        f"{'met' if aim_ok else 'NOT met'}. Spearman rho (mean of the folds) {res.mean('spearman'):.3f}.",
        "",
        "## The chosen model, per exercise and per group",
        "",
        md_table(per_group(res)),
        "",
        "### Inside the groups (Spearman rho, folds pooled)",
        "",
        "TS is strongly tied to the person's group. A model that only recognised \"this moves like a stroke "
        "patient\" would order the groups but not the sets inside a group.",
        "",
        md_table(inside_groups(oof)),
        "",
        f"Group sanity check (report only, not the goal): the predicted TS separates healthy people from patients "
        f"with ROC-AUC {group_auc(oof):.3f}.",
        "",
        "![predicted vs true](figures/phase7_predicted_vs_true.png)",
        "",
        "### The biggest errors",
        "",
        md_table(worst(res, t)),
        "",
        f"### What drives the prediction (SHAP, {shap_step['step']} fitted on all training sets)",
        "",
        md_table(shap_tab),
        "",
        "## Training",
        "",
        md_table(settings),
        "",
        "## D2: the app's session-score formula on KIMORE squatting sets",
        "",
        "score = 100 x (0.35 x range-of-motion achievement + 0.35 x share of correct reps + 0.15 x tempo "
        "consistency + 0.15 x stability), computed per set as the app does (knee range of motion against the "
        "squat's target 100 deg, model A's verdict per rep, rep durations, the trunk-lean rule at 50 deg). "
        f"{d2['n_sets']} training sets of {d2['n_people']} people.",
        "",
        "| part | Spearman rho with TS |",
        "|---|---|",
        *[f"| {k} | {v:.3f} |" for k, v in d2["rho_parts"].items()],
        "",
        "Weights fitted to TS (non-negative, summing to 1) on 4 folds and judged on the 5th:",
        "",
        md_table(d2["folds"].round(3)),
        "",
        f"Held-out folds pooled: Spearman rho {d2['pooled']['app']:.3f} with the app's weights, "
        f"{d2['pooled']['fitted']:.3f} with fitted weights. Weights fitted on all {d2['n_sets']} training sets: "
        + ", ".join(f"{k} {v:.2f}" for k, v in d2["weights_all"].items()) + ".",
        "",
        "Means per group (app score 0-100, TS 10-50, the parts 0-1):",
        "",
        md_table(d2["groups"].rename(index=S.GROUPS).reset_index()),
        "",
        "Caveats: KIMORE's squat is not the app's mini squat (the app's target angle may not suit it); model A was "
        "never checked on KIMORE (it has no rep labels), so the share of correct reps is model A's opinion; "
        "about 60 sets is little, and one fold of 12 sets moves rho a lot. **Both weight sets go to the "
        "physiotherapist; the app's weights change only with their OK.**",
        "",
        "## Not done in this phase",
        "",
        "- D-4 (a sequence model on whole set recordings, which could also use the pelvis-rotation sets).",
        "- The final test on the 53 test sets, the MobiPhysio rank check and the model card: phase 10.",
        "- Using D1 in the app needs a new session field and the physiotherapist's OK; KIMORE's exercises are not "
        "the app's, so a score for the app's exercises needs more data. A score that partly reflects the "
        "diagnosis group must not be shown to patients as \"your quality\".",
        "",
        f"Saved: `clinical/model_d.joblib` ({chosen['step']}, fitted on all {len(t)} training sets) and `final.json`. "
        "The settings were tuned on the same 5 folds, so these numbers are slightly optimistic.",
    ]
    print(f"report: {write('phase7_clinical', lines)}", flush=True)


if __name__ == "__main__":
    main()
