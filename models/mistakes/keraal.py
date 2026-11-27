"""Phase 8: model C1, KERAAL's error types (a research experiment, docs/models/03_mistake_types.md, C1).

    python -m models.mistakes.keraal                (a few minutes; the CNN uses the GPU when there is one)

Steps (one model per exercise unless said otherwise; target Error1 / Error2 / Error3 of an incorrect rep):
  C1-0   the most common code of the exercise                     the number to beat
  C1-1   logistic regression on the summary features (C from a small grid)
  C1-2   LightGBM, small (leaves 7-15, 5-20 reps per leaf; small grid)
  C1-3   1D-CNN on the frame features, one model for the 3 exercises with the exercise as input
  C1-4   the 4-class version (correct, Error1-3): can one model do A and C together on KERAAL?

Leave-one-person-out over the training people (models/mistakes/lopo.py); macro F1 over the 3 codes per
exercise, the out-of-fold predictions of all people pooled (chance about 0.33). The ladder rule is in
lopo.beats. Results per KERAAL group: 1A/2A (codes decoded) and 3 (codes not documented). The test people are
kept for the final test (phase 10). Models trained on KERAAL inherit its licence (CC BY-NC-SA, non-commercial).

Output:
  models/reports/phase8_mistakes_keraal.md
  models/experiment_log.csv                 rows C1-0 ... C1-4
  models/artifacts/mistakes/                the grids' scores, out-of-fold predictions, the chosen model
"""
from __future__ import annotations

import itertools
import json
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from models.common import data as D
from models.common import explog
from models.common import tabular as T
from models.common.prep import sample_weights
from models.common.report import md_table, write
from models.mistakes import cnn
from models.mistakes import lopo as L
from models.mistakes import table as TB

OUT = D.ARTIFACTS / "mistakes"
DATA_TEXT = "KERAAL incorrect reps with a verified error code, training people (one view per rep)"
GRID = {
    "logistic": [{"C": c} for c in (0.003, 0.01, 0.03, 0.1, 0.3, 1.0)],
    "lgbm": [{"num_leaves": nl, "min_child_samples": mc, "n_estimators": ne, "learning_rate": 0.05,
              "colsample_bytree": 0.5, "subsample": 0.8, "reg_lambda": 1.0}
             for nl, mc, ne in itertools.product((7, 15), (5, 10, 20), (100, 300))],
}
# The signals each decoded meaning needs (data_pipeline.labels.KERAAL_ERRORS), to compare with SHAP
EXPECTED = {
    ("torso_rotation", "Error1"): ("shoulder_left", "shoulder_right", "elbow_left", "elbow_right"),
    ("torso_rotation", "Error2"): ("shoulder_width", "shoulder_line_tilt"),
    ("torso_rotation", "Error3"): ("trunk_lean", "trunk_tilt", "hip_"),
    ("flank_stretch", "Error1"): ("shoulder_left", "shoulder_right", "elbow_left", "elbow_right"),
    ("flank_stretch", "Error2"): ("trunk_lean", "trunk_tilt", "shoulder_line_tilt"),
    ("flank_stretch", "Error3"): ("trunk_lean", "trunk_tilt", "hip_"),
}


# ---------------------------------------------------------------- models
def per_exercise_fp(kind: str, params: dict, cols: list[str], classes=TB.CODES, target: str = "code"):
    """One model per exercise; kind "mode" = the exercise's most common code in the training rows."""
    def fp(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
        out = np.zeros((len(val), len(classes)))
        for ex in val.exercise.unique():
            tr = train[train.exercise == ex]
            sel = (val.exercise == ex).to_numpy()
            if kind == "mode":
                out[sel, list(classes).index(tr[target].value_counts().idxmax())] = 1.0
                continue
            m = fit_one(kind, params, cols, tr, target)
            out[sel] = L.aligned_proba(m, val.loc[sel, cols], classes, m.classes_)
        return out
    return fp


def fit_one(kind: str, params: dict, cols: list[str], rows: pd.DataFrame, target: str):
    m = T.make_model(kind, params, cols)
    return m.fit(rows[cols], rows[target], clf__sample_weight=sample_weights(rows, target))


def grid_search(step: str, kind: str, t: pd.DataFrame, cols: list[str], classes=TB.CODES, target: str = "code"):
    """Every setting of the grid with leave-one-person-out; the best mean macro F1 is taken. The settings are
    chosen on the same people they are measured on, so the chosen number is slightly optimistic."""
    rows, best = [], None
    for params in GRID[kind]:
        oof = L.cross_validate(t, per_exercise_fp(kind, params, cols, classes, target), classes, target)
        f1 = L.exercise_f1(oof, classes)
        rows.append({**params, **{f"f1_{k}": round(v, 4) for k, v in f1.items()}})
        if best is None or f1["mean"] > best[1]["mean"]:
            best = (params, f1, oof)
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / f"grid_{step.split()[0]}.csv", index=False)
    params, _, oof = best
    return {"step": step, "kind": kind, "params": params, "oof": oof, "grid": len(rows), "cols": cols}


# ---------------------------------------------------------------- tables for the report
def by_exercise_group(oof: pd.DataFrame, classes=TB.CODES) -> pd.DataFrame:
    o = oof.assign(part=oof.exercise + " / " + oof.group.map(lambda g: "group 3" if g == "3" else "groups 1A/2A"))
    s = L.scores(o, classes, by="part")
    return s[s.part != "mean"].round(3)


def per_person(oof: pd.DataFrame, classes=TB.CODES) -> pd.DataFrame:
    pred = L.predicted(oof, classes)
    o = oof.assign(right=pred == oof.y.to_numpy())
    return (o.groupby(["subject", "group"]).agg(reps=("right", "size"), accuracy=("right", "mean"))
            .reset_index().sort_values("reps", ascending=False).round(3))


def confusions(oof: pd.DataFrame, classes=TB.CODES) -> dict:
    pred = L.predicted(oof, classes)
    out = {}
    for ex, idx in oof.groupby("exercise").indices.items():
        out[ex] = pd.crosstab(pd.Series(oof.y.to_numpy()[idx], name="true"), pd.Series(pred[idx], name="predicted"))
    return out


def group3_table(steps: list[dict]) -> pd.DataFrame:
    """Every step on group 3 only, where all 3 codes occur in every exercise: the real three-way task."""
    rows = []
    for s in steps:
        o = s["oof"][s["oof"].group == "3"]
        f = L.exercise_f1(o, TB.CODES)
        rows.append({"step": s["step"], "group 3 macro F1 (mean of 3)": round(f["mean"], 3),
                     **{TB.SHORT[e]: round(f[e], 3) for e in TB.EXERCISES}, "reps": len(o)})
    return pd.DataFrame(rows)


def predicted_by_group(oof: pd.DataFrame, classes=TB.CODES) -> pd.DataFrame:
    """Share of each predicted code per exercise and group: a model that gives one code to everyone of a group
    has learnt the group, not the mistake."""
    o = oof.assign(predicted=L.predicted(oof, classes),
                   part=oof.group.map(lambda g: "3" if g == "3" else "1A/2A"))
    out = pd.crosstab([o.exercise, o.part], o.predicted, normalize="index").round(2)
    out["reps"] = o.groupby(["exercise", "part"]).size()
    return out.reset_index().rename(columns={"part": "group"}).rename_axis(None, axis=1)


def code_table(t: pd.DataFrame) -> pd.DataFrame:
    """Codes per exercise and group (training people)."""
    g = t.assign(grp=t.group.map(lambda x: "3" if x == "3" else "1A/2A"))
    return (g.groupby(["exercise", "grp", "code"]).size().unstack(fill_value=0).reindex(columns=list(TB.CODES),
            fill_value=0).rename_axis(None, axis=1).reset_index().rename(columns={"grp": "group"}))


def shap_codes(t: pd.DataFrame, params: dict, cols: list[str], n: int = 5) -> pd.DataFrame:
    """LightGBM per exercise fitted on all training reps: the top features of every code (mean |SHAP|), and how
    many of them are signals the decoded meaning needs."""
    rows = []
    for ex in TB.EXERCISES:
        tr = t[t.exercise == ex]
        m = fit_one("lgbm", params, cols, tr, "code")
        x = m.named_steps["prep"].transform(tr[cols])
        names = list(m.named_steps["prep"].get_feature_names_out())
        contrib = m.named_steps["clf"].booster_.predict(x, pred_contrib=True)
        k = len(m.classes_)
        contrib = contrib.reshape(len(tr), k, len(names) + 1)[:, :, :-1]
        for j, code in enumerate(m.classes_):
            imp = pd.Series(np.abs(contrib[:, j]).mean(axis=0), index=names).sort_values(ascending=False).head(n)
            want = EXPECTED.get((ex, code))
            hits = sum(any(f.startswith(w) for w in want) for f in imp.index) if want else None
            rows.append({"exercise": ex, "code": code, "top features": ", ".join(imp.index),
                         "of the top 5 fit the decoded meaning": "not decoded" if want is None else f"{hits} / {n}"})
    return pd.DataFrame(rows)


def model_a_auc(t4: pd.DataFrame) -> dict:
    """Model A's chosen model (A-2d, phase 2) on the same KERAAL training reps: pooled ROC-AUC per exercise of its
    5-fold out-of-fold predictions (other folds than here, so context only)."""
    path = D.ARTIFACTS / "oof" / "a_2d_shared___per_exercise.pkl"
    if not path.exists():
        return {}
    a = pd.read_pickle(path)
    a = a[a.dataset == "keraal"].merge(t4[["rec_id", "exercise"]], on=["rec_id", "exercise"])
    return {ex: float(roc_auc_score(x.y, x.p)) for ex, x in a.groupby("exercise") if x.y.nunique() == 2}


def four_class_check(s4: dict, best3: dict) -> dict:
    o = s4["oof"]
    f4 = L.scores(o, TB.FOUR)
    inc = o[o.y != "correct"]
    codes_only = inc[["subject", "exercise", "group", "decoded", "y"] + [f"p_{c}" for c in TB.CODES]]
    f_codes = L.exercise_f1(codes_only, TB.CODES)
    f_best = L.exercise_f1(best3["oof"].loc[best3["oof"].rec_id.isin(inc.rec_id)], TB.CODES)
    auc = {ex: float(roc_auc_score(x.y != "correct", 1 - x.p_correct)) for ex, x in o.groupby("exercise")}
    return {"f4": f4, "codes": f_codes, "best3": f_best, "auc": auc}


def text(oof: pd.DataFrame, classes=TB.CODES) -> str:
    f = L.exercise_f1(oof, classes)
    return f"macro F1 {f['mean']:.3f} (" + ", ".join(f"{TB.SHORT[e]} {f[e]:.3f}" for e in TB.EXERCISES) + ")"


def group_text(oof: pd.DataFrame, classes=TB.CODES) -> str:
    pred = L.predicted(oof, classes)
    g3 = (oof.group == "3").to_numpy()
    f3 = np.mean([L.macro_f1(oof.y[g3 & (oof.exercise == e).to_numpy()], pred[g3 & (oof.exercise == e).to_numpy()])
                  for e in TB.EXERCISES])
    acc = float((pred[~g3] == oof.y.to_numpy()[~g3]).mean())
    return f"group 3 macro F1 {f3:.3f}; groups 1A/2A accuracy {acc:.3f} ({int((~g3).sum())} reps)"


# ---------------------------------------------------------------- main
def main() -> None:
    t0 = time.time()
    explog.drop_steps(("C1-",))
    t_all = TB.error_table()
    t = t_all[t_all.split == "train"].copy()
    cols = TB.input_columns(t)
    print(f"{len(t)} training reps, {t.subject.nunique()} people; {len(cols)} inputs", flush=True)

    steps, verdicts = [], {}
    base = {"step": "C1-0 most common code", "kind": "mode", "params": {},
            "oof": L.cross_validate(t, per_exercise_fp("mode", {}, cols), TB.CODES, "code")}
    best = base

    def log(s: dict, inputs: str, notes: str) -> None:
        explog.log_run(s["step"], data=DATA_TEXT, inputs=inputs, settings=json.dumps(s.get("params", {})),
                       cv_score=text(s["oof"]), per_dataset=group_text(s["oof"]), notes=notes)

    log(base, "none", "number to beat; leave-one-person-out, pooled")

    def judge(s: dict, inputs: str, extra: str = "") -> None:
        nonlocal best
        ok, why = L.beats(s["oof"], best["oof"], TB.CODES)
        verdicts[s["step"]] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
        log(s, inputs, verdicts[s["step"]] + extra)
        print(f"  {s['step']}: {text(s['oof'])} -> {verdicts[s['step']]}", flush=True)
        steps.append(s)
        if ok:
            best = s

    inputs = f"{len(cols) - 2} summary features + n_frames, duration"
    print("C1-1 logistic regression ...", flush=True)
    s1 = grid_search("C1-1 logistic regression", "logistic", t, cols)
    judge(s1, inputs, f"; one model per exercise; C from {s1['grid']} values")
    print("C1-2 LightGBM ...", flush=True)
    s2 = grid_search("C1-2 LightGBM", "lgbm", t, cols)
    judge(s2, inputs, f"; one model per exercise; {s2['grid']} settings")
    print("C1-3 1D-CNN ...", flush=True)
    seqs = cnn.load_sequences(t)
    hist: list = []
    s3 = {"step": "C1-3 1D-CNN", "kind": "cnn", "params": cnn.PARAMS,
          "oof": L.cross_validate(t, cnn.fit_predict(seqs, log=hist), TB.CODES, "code")}
    judge(s3, "32 frame channels + duration + exercise", f"; one model for the 3 exercises; {len(cnn.SEEDS)} seeds")
    chosen = best

    print("C1-4 four classes ...", flush=True)
    t4_all = TB.four_class_table()
    t4 = t4_all[t4_all.split == "train"].copy()
    four = [grid_search(f"C1-4{x} four classes, {T.NAMES[k]}", k, t4, cols, TB.FOUR, "code4")
            for x, k in (("a", "logistic"), ("b", "lgbm"))]
    s4 = max(four, key=lambda s: L.exercise_f1(s["oof"], TB.FOUR)["mean"])
    for s in four:
        explog.log_run(s["step"], data="KERAAL correct + incorrect reps (verified), training people",
                       inputs=inputs, settings=json.dumps(s["params"]), cv_score=text(s["oof"], TB.FOUR),
                       per_dataset=group_text(s["oof"], TB.FOUR),
                       notes="4 classes (correct, Error1-3); research comparison, not in the ladder")
    check4 = four_class_check(s4, chosen)
    a_auc = model_a_auc(t4)

    # the chosen step fitted on all training people (tabular steps; never the test people)
    OUT.mkdir(parents=True, exist_ok=True)
    final = {"step": chosen["step"], "kind": chosen["kind"], "params": chosen["params"], "cols": cols,
             "licence": "CC BY-NC-SA (trained on KERAAL)"}
    if chosen["kind"] in ("logistic", "lgbm"):
        final["models"] = {ex: fit_one(chosen["kind"], chosen["params"], cols, t[t.exercise == ex], "code")
                           for ex in TB.EXERCISES}
        joblib.dump(final, OUT / "model_c1.joblib")
    (OUT / "final.json").write_text(json.dumps({k: v for k, v in final.items() if k not in ("models", "cols")},
                                               indent=1), encoding="utf-8")
    for s in [base] + steps + four:
        s["oof"].to_pickle(OUT / f"oof_{s['step'].split()[0]}.pkl")

    shap = shap_codes(t, s2["params"], cols)
    report(t_all, t, t4, cols, [base] + steps, verdicts, chosen, s4, four, check4, a_auc, shap, hist,
           time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.1f} min", flush=True)


def report(t_all, t, t4, cols, steps, verdicts, chosen, s4, four, check4, a_auc, shap, hist, seconds) -> None:
    def ladder_row(s):
        f = L.exercise_f1(s["oof"], TB.CODES)
        return {"step": s["step"], "macro F1 (mean of 3)": round(f["mean"], 3),
                **{TB.SHORT[e]: round(f[e], 3) for e in TB.EXERCISES}, "groups": group_text(s["oof"]),
                "verdict": verdicts.get(s["step"], "the number to beat")}

    ladder = pd.DataFrame([ladder_row(s) for s in steps])
    counts = TB.counts(t_all).rename_axis(None, axis=1).reset_index()
    guide = {("flank_stretch", "train"): 79, ("flank_stretch", "test"): 52, ("hiding_face", "train"): 71,
             ("hiding_face", "test"): 46, ("torso_rotation", "train"): 56, ("torso_rotation", "test"): 43}
    same = all(int(t_all[(t_all.exercise == e) & (t_all.split == s)].shape[0]) == n for (e, s), n in guide.items())
    people = t.groupby(["subject", "group"]).size().rename("error reps").reset_index().sort_values(
        "error reps", ascending=False)
    res = chosen["oof"]
    f4 = check4["f4"]
    four_rows = pd.DataFrame([{"model": s["step"],
                               "4-class macro F1": round(L.exercise_f1(s["oof"], TB.FOUR)["mean"], 3),
                               "settings": json.dumps(s["params"])} for s in four])
    f4_ex = f4.set_index("exercise").macro_f1
    compare = pd.DataFrame([{"exercise": e, "4 classes: macro F1": round(float(f4_ex[e]), 3),
                             "4 classes: the codes of incorrect reps": round(check4["codes"][e], 3),
                             f"{chosen['step']}: the same reps": round(check4["best3"][e], 3),
                             "4 classes: ROC-AUC incorrect vs correct": round(check4["auc"][e], 3),
                             "model A (A-2d, 5 folds): ROC-AUC": round(a_auc[e], 3) if e in a_auc else "-"}
                            for e in TB.EXERCISES])
    epochs = [h["best_epoch"] for h in hist]
    g3 = group3_table(steps)
    g3_best = g3.loc[g3["group 3 macro F1 (mean of 3)"].idxmax()]
    lines = [
        "# Phase 8 (MODEL C1, KERAAL ERROR TYPES) report",
        "",
        f"Made by `python -m models.mistakes.keraal` in {seconds / 60:.1f} minutes.",
        "",
        "Model C says *what* is wrong with a rep. No public dataset labels the app's mistake codes, so C1 is a "
        "research experiment on KERAAL's own error codes (Error1-3 of three exercises that are not app "
        "exercises). It tells us how far mistake types can be learnt from summary features and frame features "
        "with this little data; **it is not a model for the app** (C2, on the team's own recordings, is). Models "
        "trained on KERAAL inherit its non-commercial licence (CC BY-NC-SA).",
        "",
        "## Data",
        "",
        md_table(counts),
        "",
        f"The guide's counts (train / test per exercise): {'the same' if same else 'DIFFERENT'}. Reps on which the "
        "two annotators disagree on the error are left out (17).",
        "",
        "### Who has the error reps (training people)",
        "",
        md_table(people),
        "",
        f"Only **{t.subject.nunique()} of the 13 training people** have labelled error reps, and one person "
        f"(G3_P1) has {int(people['error reps'].max())} of the {len(t)}. Leave-one-person-out therefore has "
        f"{t.subject.nunique()} folds; when G3_P1 is left out, the models learn from the other "
        f"{len(t) - int(people['error reps'].max())} reps only.",
        "",
        "### Which codes each group has (training people)",
        "",
        md_table(code_table(t)),
        "",
        "**This is the main limit of C1.** The codes are decoded only for groups 1A/2A (torso rotation and flank "
        "stretch), but there almost every error rep of an exercise has the same code (flank stretch: all "
        "Error2; torso rotation: mostly Error2). So the decoded reps cannot test whether a model tells the "
        "codes apart; they only test whether it gives the one common code. The three-way task lives in group 3, "
        "whose codes are not documented (same names, maybe other meanings). Hiding face is never decoded. "
        "Groups 2A and 3 may contain the same people under other ids (the dataset cannot tell).",
        "",
        "## The ladder (leave-one-person-out, pooled)",
        "",
        f"Inputs: {len(cols) - 2} summary features + the number of frames and the duration (the allow-list); the "
        "CNN reads the 32 frame channels. Every code weighs the same in training. Chance macro F1 is about 0.33.",
        "",
        md_table(ladder),
        "",
        "Ladder rule (lopo.beats): higher mean macro F1 over the 3 exercises, higher on at least 2 of 3 "
        "exercises, and at least as good in 80 % of person bootstraps.",
        "",
        f"**Best: {chosen['step']}.**",
        "",
        "### Per exercise and group",
        "",
        md_table(by_exercise_group(res)),
        "",
        "Macro F1 is over the codes that occur in that part; in groups 1A/2A that is often one code, so read the "
        "accuracy there.",
        "",
        "### Group 3 only (all 3 codes in every exercise)",
        "",
        md_table(g3),
        "",
        f"On the real three-way task the ranking is different: **{g3_best['step']}** is best on group 3 "
        f"({g3_best['group 3 macro F1 (mean of 3)']:.3f}; chance about 0.33), while {chosen['step']} has "
        f"{float(g3.set_index('step').loc[chosen['step'], 'group 3 macro F1 (mean of 3)']):.3f}. The pooled "
        "score adds groups 1A/2A, where a model wins by giving the group's one common code.",
        "",
        f"### Is it the mistake or the group? (share of each predicted code, {chosen['step']})",
        "",
        md_table(predicted_by_group(res)),
        "",
        "In flank stretch every 1A/2A error rep is Error2 and the patients move differently from the group 3 "
        "volunteers, so \"looks like a patient\" is enough to predict Error2 there. If the share of Error2 is "
        "high for 1A/2A and low for group 3 Error2 reps, the model has partly learnt the group (a shortcut), "
        "not the mistake.",
        "",
        "### Per left-out person",
        "",
        md_table(per_person(res)),
        "",
        "### Confusion per exercise",
        "",
    ]
    for ex, cm in confusions(res).items():
        lines += [f"**{ex}**", "", md_table(cm, index=True), ""]
    lines += [
        f"### What LightGBM looks at (SHAP, C1-2's settings, fitted per exercise on all {len(t)} training reps)",
        "",
        md_table(shap),
        "",
        "The decoded meanings would need: torso rotation Error1 arm height (shoulder angles), Error2 trunk turn "
        "(seen from the camera as the shoulder width or shoulder-line tilt), Error3 sideways lean (trunk lean / "
        "tilt, hips); flank stretch Error1 the other arm (shoulder / elbow), Error2 no lean, Error3 too much lean "
        "(trunk lean / tilt, hips). The fitted models learn mostly from group 3, where the codes are not "
        "documented, so a match or mismatch here does not prove what the codes mean.",
        "",
        "## Four classes: can one model do A and C together on KERAAL?",
        "",
        f"Correct reps (verified) added: {int((t4.code4 == 'correct').sum())} training reps of "
        f"{t4.subject.nunique()} people; leave-one-person-out over those people. Chance 4-class macro F1 is "
        "about 0.25.",
        "",
        md_table(four_rows),
        "",
        md_table(compare),
        "",
        "The codes of incorrect reps from the 4-class model (argmax over Error1-3) against the chosen 3-class step "
        "on the same reps show whether adding the correct reps helps or hurts the codes. Model A's ROC-AUC comes "
        "from its own 5 folds (other people per fold), so it is context, not a head-to-head comparison.",
        "",
        "## Training",
        "",
        f"Logistic regression: C from {GRID['logistic'][0]['C']} to {GRID['logistic'][-1]['C']} "
        f"({len(GRID['logistic'])} values); LightGBM: {len(GRID['lgbm'])} settings (leaves 7 / 15, 5 / 10 / 20 reps "
        "per leaf, 100 / 300 trees, learning rate 0.05, half the features per tree). The best setting of each grid "
        "is chosen on the same leave-one-person-out it is measured on: those numbers are slightly optimistic. "
        f"1D-CNN: the phase 4 TCN with 32 channels ({json.dumps(cnn.PARAMS)}), {len(cnn.SEEDS)} seeds averaged, "
        "early stopping on 20 % of the training reps"
        + (f"; best epochs {int(np.min(epochs))}-{int(np.max(epochs))} (median {int(np.median(epochs))})."
           if epochs else "."),
        "",
        "## What this means",
        "",
        f"- Mistake types can be learnt a little from KERAAL: {chosen['step']} reaches macro F1 "
        f"{L.exercise_f1(res, TB.CODES)['mean']:.2f} against {L.exercise_f1(steps[0]['oof'], TB.CODES)['mean']:.2f} "
        f"for the most common code, but on group 3 alone the best step reaches only "
        f"{g3_best['group 3 macro F1 (mean of 3)']:.2f} (chance about 0.33). The steps are within noise of each "
        "other (the person bootstraps), with 8 people of whom one has 60 % of the reps.",
        "- Where the codes are decoded (1A/2A), each exercise has almost one code, so C1 cannot show that a "
        "model recognises a decoded mistake; where all codes occur (group 3), their meaning is not documented.",
        f"- One model for correct + the 3 codes does not replace model A here: correct vs incorrect ROC-AUC "
        f"{min(check4['auc'].values()):.2f}-{max(check4['auc'].values()):.2f} per exercise.",
        "- So C1 is a research result: it shows the method (leave-one-person-out, per-group reading, the shortcut "
        "check) that C2 will use on the team's own recordings, where every rep has a known code and every person "
        "makes every mistake.",
        "",
        "## Not done in this phase",
        "",
        "- The test people (99 error reps of 2 people, mostly G3_P2): once, in the final test (phase 10).",
        "- C2 (the app's mistake codes) needs the team's own recordings; nothing of C1 goes into the app.",
        "",
        f"Saved: `mistakes/final.json` ({chosen['step']})"
        + (", `mistakes/model_c1.joblib` (fitted per exercise on all training reps)"
           if chosen["kind"] in ("logistic", "lgbm") else "")
        + ", the grids' scores and the out-of-fold predictions.",
    ]
    print(f"report: {write('phase8_mistakes_keraal', lines)}", flush=True)


if __name__ == "__main__":
    main()
