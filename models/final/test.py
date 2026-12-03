"""Phase 10: the ONE test of the final models on the test people, the external checks on MobiPhysio, and the
leave-one-dataset-out check of model A.

    python -m models.final.test                  predict once, save the predictions, write the report and cards
    python -m models.final.test --report-only    the report and cards again from the saved predictions

The test people (`split == "test"`, chosen in data_pipeline phase 7) were never used for any choice. The final
models are loaded as their phases saved them (models/final/load.py); nothing is trained or changed here, and no
choice is made from these numbers (guide 00 §4.2: once the test set is seen, changing the model spends it).
Measured rows: one camera view per sample (the app's view), ExeCheck originals only (`measured`). 95 %
intervals: 1000 bootstraps of the test people (people drawn again with replacement); a group with one person
has no interval.

The leave-one-dataset-out check (guide 01 §8.2) uses the TRAINING people only: model A's settings are trained
on every dataset but one and measured on the left-out dataset's squats or shoulder abductions.

Writes models/reports/phase10_final.md, the model cards in models/cards/, the predictions in
models/artifacts/final/ (not in git) and the experiment-log rows T-*.
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from models.common import data as D
from models.common import explog
from models.common import metrics as M
from models.common.report import md_table, write

from . import load as LD

OUT = D.ARTIFACTS / "final"
PRED = OUT / "predictions.pkl"
APP = list(D.APP_EXERCISES)
N_BOOT = 1000
SEED = 20261128
F1_TARGET_A, F1_TARGET_B = 0.85, 0.90


# ---------------------------------------------------------------- intervals
def boot(df: pd.DataFrame, fn, n: int = N_BOOT, seed: int = SEED) -> tuple[float, float]:
    """95 % interval of fn(df) over bootstraps of the people in df (NaN when there are fewer than 2)."""
    people = df.subject.unique()
    if len(people) < 2:
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    idx = {p: np.flatnonzero(df.subject.to_numpy() == p) for p in people}
    vals = []
    for _ in range(n):
        take = np.concatenate([idx[p] for p in rng.choice(people, len(people), replace=True)])
        v = fn(df.iloc[take])
        if np.isfinite(v):
            vals.append(v)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (np.nan, np.nan)


def with_ci(df: pd.DataFrame, fn, d: int = 3) -> str:
    v = fn(df)
    lo, hi = boot(df, fn)
    if not np.isfinite(v):
        return "-"
    return f"{v:.{d}f}" + (f" [{lo:.{d}f}, {hi:.{d}f}]" if np.isfinite(lo) else " (1 person)")


# ---------------------------------------------------------------- predicting (once)
def test_rows():
    q, r = D.quality_table(), D.recognition_table()
    return q, r


def predict_all() -> dict:
    """Every final model on the test people and MobiPhysio. The only place the test people are predicted."""
    t0 = time.time()
    q, r = test_rows()
    out = {}

    # A: labelled test reps (lab datasets) + MobiPhysio abduction reps (no labels: the external rank check)
    a, cal = LD.load_a()
    qa = q[(q.split == "test") & q.measured].copy()
    out["a"] = qa.join(LD.predict_a(a, cal, qa))
    mob = r[(r.dataset == "mobiphysio") & r.measured].copy()
    out["a_mobi"] = mob.join(LD.predict_a(a, cal, mob))
    print(f"A done ({time.time() - t0:.0f} s)", flush=True)

    # B: test reps without look-alikes, lab datasets and MobiPhysio
    b = LD.load_b()
    rb = r[(r.split == "test") & r.measured & ~r.lookalike].reset_index(drop=True)
    pb = LD.predict_b(b, rb)
    out["b"] = rb
    out["b_p"] = pb
    print(f"B done ({time.time() - t0:.0f} s)", flush=True)

    # C1: KERAAL test reps with a verified code
    from models.mistakes import table as TB
    c = LD.load_c1()
    tc = TB.error_table()
    tc = tc[tc.split == "test"].reset_index(drop=True)
    out["c1"] = tc
    out["c1_p"] = LD.predict_c1(c, tc, TB.CODES)
    train_c = TB.error_table()
    train_c = train_c[train_c.split == "train"]
    out["c1_mode"] = train_c.groupby("exercise").code.agg(lambda s: s.value_counts().idxmax()).to_dict()
    print(f"C1 done ({time.time() - t0:.0f} s)", flush=True)

    # D: the 53 test sets, the D-0b baseline, MobiPhysio abduction sets, D2 on the test squat sets
    from models.clinical import score_check as SC
    from models.clinical import sets as S
    d = LD.load_d()
    t_all, reps = S.set_table()
    td = t_all[t_all.split == "test"].copy()
    td["pred"] = LD.predict_d(d, td)
    train_d = t_all[t_all.split == "train"]
    td["base"] = td.exercise.map(train_d.groupby("exercise").score.mean())
    out["d"] = td
    from data_pipeline.split import training_table
    sc = training_table("set_score")
    ms = sc[(sc.dataset == "mobiphysio") & (sc.exercise == "abduction") & sc.use_set_score
            & (sc.score_status == "verified")]
    mr = mob[mob.exercise == "abduction"].assign(exercise="lifting_of_the_arms")
    mf = S.set_features(mr)
    mf = mf.join(ms.set_index("set_id")[["score"]], how="inner").assign(exercise="lifting_of_the_arms")
    mf["pred"] = LD.predict_d(d, mf)
    mf["subject"] = mr.groupby("set_id").subject.first().reindex(mf.index)
    out["d_mobi"] = mf
    d2_train = SC.check(t_all, reps)
    sq = td[td.exercise == "squatting"].set_index("set_id")
    rr = reps[reps.set_id.isin(sq.index)]
    parts = SC.set_parts(rr, SC.model_a_probability(rr)).join(sq[["score", "group", "subject"]])
    parts["fitted_score"] = SC.formula(parts, d2_train["weights_all"])
    out["d2"] = {"parts": parts, "weights": d2_train["weights_all"], "app_weights": SC.APP_WEIGHTS}
    print(f"D done ({time.time() - t0:.0f} s)", flush=True)

    out["e"] = predict_e(q, r, mob)
    print(f"E done ({time.time() - t0:.0f} s)", flush=True)
    out["seconds"] = time.time() - t0
    out["made"] = time.strftime("%Y-%m-%d %H:%M")
    return out


def predict_e(q: pd.DataFrame, r: pd.DataFrame, mob: pd.DataFrame) -> pd.DataFrame:
    """Model E (chosen E-4b and the app's E-1b) on the test people's reps, as in phases 5 and 9."""
    from models.confidence import simple as SM
    e5, e9 = LD.load_e()
    qt, rt = q[q.split == "test"], r[r.split == "test"]
    rt = rt.assign(kgroup=np.where(rt.dataset == "kimore", SM.kimore_group(rt.subject), ""))
    lab = rt[rt.dataset != "mobiphysio"]
    expert = lab[(lab.dataset == "kimore") & (lab.family == "squat") & (lab.kgroup == "E")].drop(columns="kgroup")
    normal = pd.concat([qt[(qt.correct == 1) & qt.family.isin(APP)], expert], ignore_index=True)
    incorrect = qt[(qt.correct == 0) & qt.family.isin(APP)]
    others = lab[~lab.lookalike]
    kimore = lab[(lab.dataset == "kimore") & (lab.family == "squat") & lab.measured]
    nm = normal[normal.measured]
    broken, broken_seqs = LD.broken_reps(nm)
    broken = broken[broken.failure != "none"]
    base = nm.drop_duplicates("rec_id").set_index("rec_id")
    keep = ["sample_id", "dataset", "subject", "family", "duration_s", "cam", "n_frames"]
    for c in keep:
        broken[c] = base.loc[broken.rec_id, c].to_numpy()
    broken["duration_s"] = broken.duration_s.astype(float)
    mob_ab = mob[mob.exercise == "abduction"]

    ids = set(normal.rec_id) | set(incorrect.rec_id) | set(others.rec_id) | set(kimore.rec_id) | set(mob_ab.rec_id)
    seqs = LD.frame_sequences(ids, sorted({*normal.dataset, *others.dataset, "mobiphysio"}))
    seqs.update({k: v for k, v in broken_seqs.items() if not k.endswith("|none")})

    parts = []
    for fam in APP:
        nv = nm[nm.family == fam]
        if not len(nv):
            continue
        sets = [(nv, "normal", "normal"), (incorrect[(incorrect.family == fam) & incorrect.measured], "incorrect",
                                           "incorrect")]
        ov = others[(others.family != fam) & SM.in_view(others, fam) & ~others.is_mirror]
        sets.append((ov, "other", (ov.dataset + "/" + ov.exercise).to_numpy()))
        fv = broken[broken.rec_id.isin(set(nv.rec_id))]
        sets.append((fv, "failure", fv.failure.to_numpy()))
        if fam == "squat":
            sets.append((kimore, "kimore", SM.kimore_group(kimore.subject).to_numpy()))
        if fam == "shoulder_abduction":
            sets.append((mob_ab, "mobiphysio", "mobiphysio abduction"))
        for rows, test, detail in sets:
            if not len(rows):
                continue
            keys = (rows.rec_id + "|" + rows.failure) if test == "failure" else rows.rec_id
            emb_rows = rows.assign(rec_id=keys.to_numpy(), family=fam)
            Z = LD.embed(e9, seqs, emb_rows)
            sc = LD.scores_e(e5, e9, rows, fam, Z)
            conf = LD.confidence_e(e5, e9, fam, sc)
            parts.append(pd.DataFrame({"rec_id": rows.rec_id.to_numpy(), "sample_id": rows.sample_id.to_numpy(),
                                       "dataset": rows.dataset.to_numpy(), "subject": rows.subject.to_numpy(),
                                       "family": fam, "test": test, "detail": detail,
                                       "score_app": sc["app"], "score": sc["chosen"],
                                       "conf_app": conf["app"], "conf": conf["chosen"]}))
    return pd.concat(parts, ignore_index=True)


# ---------------------------------------------------------------- A
def a_metrics(df: pd.DataFrame) -> dict:
    th = df.threshold.unique()
    if len(th) != 1:
        raise ValueError("model A's thresholds differ between exercises: score per exercise")
    return M.binary(df.incorrect.astype(int), df.p, float(th[0]))


def a_table(df: pd.DataFrame, by: str, groups) -> pd.DataFrame:
    rows = []
    for g in groups:
        x = df[df[by] == g] if g != "all" else df
        if not len(x):
            continue
        m = a_metrics(x)
        rows.append({by: g, "reps": m["n"], "incorrect": m["positives"], "people": x.subject.nunique(),
                     "F1 (incorrect) [95 %]": with_ci(x, lambda z: a_metrics(z)["f1"]),
                     "precision": round(m["precision"], 3), "recall": round(m["recall"], 3),
                     "PR-AUC": round(m["pr_auc"], 3), "ROC-AUC": round(m["roc_auc"], 3),
                     "balanced accuracy": round(m["bal_acc"], 3), "Brier": round(m["brier"], 3)})
    return pd.DataFrame(rows)


def a_cv(cal) -> pd.DataFrame:
    """5-fold numbers of the same model (phase 2 out-of-fold, phase 4 calibration and threshold), for context.
    The calibration was fitted on these same predictions, so they are slightly optimistic."""
    o = pd.read_pickle(D.ARTIFACTS / "oof" / "a_2d_shared___per_exercise.pkl")
    p = cal["calibrator"](o.p.to_numpy())
    t = o.family.map(cal["thresholds"]).to_numpy()
    rows = []
    for fam in APP + ["all"]:
        sel = (o.family == fam).to_numpy() if fam != "all" else np.ones(len(o), bool)
        m = M.binary(o.y[sel].astype(int), p[sel], float(t[sel][0]))
        rows.append({"family": fam, "F1 (5 folds, pooled)": round(m["f1"], 3)})
    return pd.DataFrame(rows)


def mobi_rank_a(am: pd.DataFrame, scores: pd.DataFrame) -> dict:
    ab = am[am.exercise == "abduction"].assign(quality=lambda x: 100 * (1 - x.p))
    per = ab.groupby("set_id").agg(quality=("quality", "mean"), reps=("quality", "size"),
                                   share_incorrect=("incorrect_pred", "mean"))
    per = per.join(scores.set_index("set_id")[["score"]], how="inner")
    from models.clinical.score_check import rho
    return {"sets": len(per), "rho": rho(per.quality, per.score), "rho_share": rho(-per.share_incorrect, per.score),
            "reps": int(per.reps.sum()), "mean_share_incorrect": float(ab.incorrect_pred.mean())}


# ---------------------------------------------------------------- B
def b_metrics(y, p) -> dict:
    return M.multiclass(y, p, LD.B_CLASSES)


def b_section(rb: pd.DataFrame, pb: dict) -> dict:
    lab = (rb.dataset != "mobiphysio").to_numpy()
    lab_rows = rb[lab].reset_index(drop=True)
    out = {"rows": lab_rows}
    for name in ("chosen", "app", "b2", "b4c"):
        p = pb[name][lab]
        lab_rows[f"pred_{name}"] = np.asarray(LD.B_CLASSES)[p.argmax(1)]
    lab_rows["y"] = lab_rows.family
    summary = []
    for name, label in (("chosen", "B-5a ensemble (chosen, phase 6)"), ("app", "B-2b LightGBM (the app's model)"),
                        ("b4c", "B-4c ST-GCN + pre-training alone")):
        m = b_metrics(lab_rows.y, pb[name][lab])
        def macro(z, name=name):
            return float(M.multiclass(z.y, np.eye(7)[z[f"pred_{name}"].map(LD.B_CLASSES.index).to_numpy()],
                                      LD.B_CLASSES)["macro_f1"])
        def acc(z, name=name):
            return float((z.y == z[f"pred_{name}"]).mean())
        summary.append({"model": label, "reps": m["n"], "macro F1 [95 %]": with_ci(lab_rows, macro),
                        "accuracy [95 %]": with_ci(lab_rows, acc), "balanced accuracy": round(m["bal_acc"], 3)})
    out["summary"] = pd.DataFrame(summary)
    pc = pb["chosen"][lab]
    m = b_metrics(lab_rows.y, pc)
    out["per_class"] = pd.DataFrame([{"class": c, "reps": int((lab_rows.y == c).sum()),
                                      "F1 (chosen)": round(m[f"f1_{c}"], 3),
                                      "F1 (app)": round(b_metrics(lab_rows.y, pb["app"][lab])[f"f1_{c}"], 3)}
                                     for c in LD.B_CLASSES])
    out["per_dataset"] = pd.DataFrame([{"dataset": ds, "reps": int(s.sum()), "people": lab_rows[s].subject.nunique(),
                                        "macro F1 (chosen)": round(b_metrics(lab_rows.y[s], pc[s])["macro_f1"], 3),
                                        "accuracy (chosen)": round(b_metrics(lab_rows.y[s], pc[s])["accuracy"], 3),
                                        "macro F1 (app)": round(b_metrics(lab_rows.y[s], pb["app"][lab][s])["macro_f1"],
                                                                3)}
                                       for ds in sorted(lab_rows.dataset.unique())
                                       for s in [(lab_rows.dataset == ds).to_numpy()]])
    out["confusion"] = M.confusion(lab_rows.y, pc, LD.B_CLASSES)
    mob = ~lab
    mrows = rb[mob].reset_index(drop=True)
    mob_out = []
    for name in ("chosen", "app"):
        pred = np.asarray(LD.B_CLASSES)[pb[name][mob].argmax(1)]
        ab = (mrows.family == "shoulder_abduction").to_numpy()
        mob_out.append({"model": name, "abduction reps": int(ab.sum()),
                        "recognised as shoulder abduction": f"{(pred[ab] == 'shoulder_abduction').mean():.1%}",
                        "other exercises' reps": int((~ab).sum()),
                        "recognised as other": f"{(pred[~ab] == 'other').mean():.1%}",
                        "abduction reps called": ", ".join(f"{k} {v}" for k, v in
                                                           pd.Series(pred[ab]).value_counts().items())})
    out["mobi"] = pd.DataFrame(mob_out)
    o = pd.read_pickle(D.ARTIFACTS / "oof" / "b_5a_ensemble__phase_6__b_2b___b_4c.pkl")
    p = o[[f"p_{c}" for c in LD.B_CLASSES]].to_numpy()
    out["cv"] = b_metrics(o.y, p)
    return out


# ---------------------------------------------------------------- C1
def c1_section(tc: pd.DataFrame, p: np.ndarray, mode: dict) -> dict:
    from models.mistakes import lopo as L
    from models.mistakes import table as TB
    oof = tc[["sample_id", "rec_id", "subject", "exercise", "group"]].copy()
    oof["y"] = tc.code.to_numpy()
    oof[[f"p_{c}" for c in TB.CODES]] = p
    base = oof.copy()
    base[[f"p_{c}" for c in TB.CODES]] = np.stack([np.eye(3)[TB.CODES.index(mode[e])] for e in oof.exercise])
    sc, sb = L.scores(oof, TB.CODES), L.scores(base, TB.CODES)
    tab = sc[["exercise", "reps", "codes", "macro_f1", "accuracy"]].merge(
        sb[["exercise", "macro_f1"]].rename(columns={"macro_f1": "macro F1, most common training code"}),
        on="exercise").round(3)
    people = tc.groupby("subject").size().rename("reps").reset_index()
    codes = tc.groupby(["exercise", "code"]).size().unstack(fill_value=0).reset_index()
    pred = L.predicted(oof, TB.CODES)
    conf = pd.crosstab(pd.Series(oof.y.to_numpy(), name="true"), pd.Series(pred, name="predicted"))
    return {"table": tab, "people": people, "codes": codes, "confusion": conf, "groups": tc.group.value_counts()}


# ---------------------------------------------------------------- D
def d_metrics(df: pd.DataFrame, col: str = "pred") -> dict:
    return M.regression(df.score, df[col])


def d_section(td: pd.DataFrame, mf: pd.DataFrame, d2: dict) -> dict:
    from models.clinical.score_check import rho
    from models.clinical.sets import GROUPS, HEALTHY
    rows = []
    for ex in ["all"] + sorted(td.exercise.unique()):
        x = td if ex == "all" else td[td.exercise == ex]
        m, mb = d_metrics(x), d_metrics(x, "base")
        rows.append({"exercise": ex, "sets": m["n"], "people": x.subject.nunique(),
                     "MAE [95 %]": with_ci(x, lambda z: d_metrics(z)["mae"], 2),
                     "MAE of D-0b (mean per exercise)": round(mb["mae"], 2),
                     "Spearman rho [95 %]": with_ci(x, lambda z: d_metrics(z)["spearman"])})
    groups = []
    for g, x in td.groupby("group"):
        m = d_metrics(x)
        groups.append({"group": f"{g} ({GROUPS[g]})", "sets": m["n"], "people": x.subject.nunique(),
                       "MAE": round(m["mae"], 2), "mean TS": round(x.score.mean(), 1),
                       "mean predicted TS": round(x.pred.mean(), 1)})
    healthy = td.group.isin(HEALTHY)
    inside = {"healthy": rho(td[healthy].pred, td[healthy].score),
              "patients": rho(td[~healthy].pred, td[~healthy].score)}
    auc = float(roc_auc_score(healthy.astype(int), td.pred)) if healthy.nunique() == 2 else np.nan
    o = pd.read_pickle(D.ARTIFACTS / "oof" / "d_2a_lightgbm.pkl")
    cv = M.regression(o.y, o.p)
    parts = d2["parts"]
    d2_out = {"sets": len(parts), "people": parts.subject.nunique(), "app": rho(parts.app_score, parts.score),
              "fitted": rho(parts.fitted_score, parts.score), "weights": d2["weights"]}
    mobi = {"sets": len(mf), "rho": rho(mf.pred, mf.score), "mean_pred": float(mf.pred.mean()),
            "mean_score": float(mf.score.mean())}
    return {"table": pd.DataFrame(rows), "groups": pd.DataFrame(groups), "inside": inside, "auc": auc, "cv": cv,
            "d2": d2_out, "mobi": mobi}


# ---------------------------------------------------------------- E
def auc(n: np.ndarray, u: np.ndarray) -> float:
    if not len(n) or not len(u):
        return np.nan
    return float(roc_auc_score(np.r_[np.zeros(len(n)), np.ones(len(u))], np.r_[n, u]))


def e_section(s: pd.DataFrame) -> dict:
    from models.confidence import simple as SM
    tests = ("incorrect", "other", "failure")
    rows = []
    for fam in APP:
        g = s[s.family == fam]
        row = {"exercise": fam, "normal reps": int((g.test == "normal").sum())}
        for col, name in (("score", "chosen"), ("score_app", "app")):
            vals = [auc(g[g.test == "normal"][col].to_numpy(), g[g.test == t][col].to_numpy()) for t in tests]
            for t, v in zip(tests, vals, strict=True):
                row[f"{t} ({name})"] = round(v, 3)
            row[f"mean ({name})"] = round(float(np.nanmean(vals)), 3)
        rows.append(row)
    per = pd.DataFrame(rows)
    overall = {name: {t: float(per[f"{t} ({name})"].mean()) for t in tests}
               | {"mean": float(per[f"mean ({name})"].mean())}
               for name in ("chosen", "app")}
    sess = {}
    for col, name in (("conf", "chosen"), ("conf_app", "app")):
        keys = ["family", "subject"]
        sess[name] = {t: SM.sessions(s[s.test == t], s[col], keys + ([] if t in ("normal", "incorrect", "mobiphysio")
                                                                      else ["detail"]))
                      for t in ("normal", "incorrect", "other", "failure", "mobiphysio")}
    kim = s[s.test == "kimore"]
    kim_tab = (kim.groupby("detail").agg(people=("subject", "nunique"), reps=("conf", "size"),
                                         median_confidence=("conf", "median"),
                                         share_at_or_below_0_2=("conf", lambda c: (c <= SM.ALERT_CONF).mean()))
               .reset_index().rename(columns={"detail": "KIMORE group"}).round(3)) if len(kim) else pd.DataFrame()
    return {"per": per, "overall": overall, "sessions": sess, "kimore": kim_tab}


def rate(df: pd.DataFrame) -> str:
    return f"{df.fires.mean():.1%} of {len(df)}" if len(df) else "-"


# ---------------------------------------------------------------- leave one dataset out (training people)
def lodo() -> pd.DataFrame:
    from models.quality import classic as QC
    a, _ = LD.load_a()
    params = json.loads((D.ARTIFACTS / "quality_classic" / "params.json").read_text(encoding="utf-8"))
    q = D.quality_table()
    q = q[q.split == "train"]
    o = pd.read_pickle(D.ARTIFACTS / "oof" / "a_2d_shared___per_exercise.pkl").set_index("sample_id")
    rows = []
    for fam in ("squat", "shoulder_abduction"):
        for ds in sorted(q[q.family == fam].dataset.unique()):
            train = q[q.dataset != ds]
            val = q[(q.dataset == ds) & (q.family == fam) & q.measured]
            model = QC.fit(a["kind"], params["shared"], a["cols"], train)
            p = model.predict_proba(val[a["cols"]])[:, 1]
            m = M.binary(val.incorrect.astype(int), p, 0.5)
            ov = o.reindex(val.sample_id)
            mo = M.binary(ov.y.astype(int), ov.p, 0.5)
            rows.append({"exercise": fam, "left-out dataset": ds, "reps": m["n"], "incorrect": m["positives"],
                         "F1 left out": round(m["f1"], 3), "ROC-AUC left out": round(m["roc_auc"], 3),
                         "F1 5 folds": round(mo["f1"], 3), "ROC-AUC 5 folds": round(mo["roc_auc"], 3),
                         "other datasets with this exercise": ", ".join(sorted(set(q[q.family == fam].dataset)
                                                                               - {ds}))})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- report
def first(cell) -> float:
    """The number before the interval in a "0.758 [0.637, 0.819]" cell."""
    return float(str(cell).split()[0])


def summary(res: dict) -> list[str]:
    a, b, c, d, e = res["a"], res["b"], res["c1"], res["d"], res["e"]
    fam = a["by_family"].set_index("family")
    app = fam.loc[[f for f in APP if f in fam.index]]
    met = [f for f in app.index if first(app.loc[f, "F1 (incorrect) [95 %]"]) >= F1_TARGET_A]
    cv_all = float(a["cv"].set_index("family").loc["all", "F1 (5 folds, pooled)"])
    bs = b["summary"].iloc[0]
    mob_b = b["mobi"].set_index("model").loc["chosen", "recognised as shoulder abduction"]
    dt = d["table"].set_index("exercise").loc["all"]
    gain = 1 - first(dt["MAE [95 %]"]) / dt["MAE of D-0b (mean per exercise)"]
    cmean = c["table"].set_index("exercise").loc["mean"]
    sa, sp = e["sessions"]["chosen"], e["sessions"]["app"]
    lo = res["lodo"]
    return ["## Summary", "",
            f"- **A, rep quality:** F1 of the incorrect class {fam.loc['all', 'F1 (incorrect) [95 %]']} over all "
            f"test reps (5 folds: {cv_all:.3f}), so the test agrees with the folds. The target of {F1_TARGET_A} per "
            f"app exercise is met for {', '.join(met) if met else 'none'}"
            + (f" ({int(app.loc[met[0], 'reps'])} reps, {int(app.loc[met[0], 'people'])} person)"
               if len(met) == 1 else "")
            + "; not met for the others. Left out of training, a dataset's squats get ROC-AUC "
            f"{lo[lo.exercise == 'squat']['ROC-AUC left out'].min():.2f}-"
            f"{lo[lo.exercise == 'squat']['ROC-AUC left out'].max():.2f}: the model depends on the dataset. "
            f"MobiPhysio rank check: rho {a['mobi']['rho']:.2f}.",
            f"- **B, exercise recognition:** macro F1 {bs['macro F1 [95 %]']}, accuracy {bs['accuracy [95 %]']} "
            f"(target {F1_TARGET_B}: met on the lab test people; the app's model "
            f"{b['summary'].iloc[1]['macro F1 [95 %]']}). "
            f"On MobiPhysio's phone videos only {mob_b} of the abduction reps are recognised (aim 85 %).",
            f"- **C1, KERAAL error types (research):** mean macro F1 {cmean.macro_f1:.2f} against "
            f"{cmean['macro F1, most common training code']:.2f} for the most common training code, on mainly one "
            "person.",
            f"- **D, clinical score:** MAE {dt['MAE [95 %]']} TS points, {gain:.0%} below the mean per exercise "
            f"(aim 20 %); Spearman rho {dt['Spearman rho [95 %]']} (0.6 would be good). Weak on squatting; "
            f"MobiPhysio rho {d['mobi']['rho']:.2f}. D2: the app's formula orders the test squat sets with rho "
            f"{d['d2']['app']:.2f}, the fitted weights with {d['d2']['fitted']:.2f}.",
            f"- **E, movement confidence:** mean ROC-AUC {e['overall']['chosen']['mean']:.3f} (app's model "
            f"{e['overall']['app']['mean']:.3f}). False alarms {rate(sa['normal'])} sessions (app "
            f"{rate(sp['normal'])}; aim under 5 %, very few sessions); the alert fires on {rate(sa['mobiphysio'])} "
            "MobiPhysio abduction sessions, so on phone video it would fire far too often.",
            "", "No model was changed after these numbers were seen."]


def report(pred: dict, res: dict, seconds: float) -> list[str]:
    a, b, c, d, e, lo = res["a"], res["b"], res["c1"], res["d"], res["e"], res["lodo"]
    app_a = a["by_family"][a["by_family"].family.isin(APP)]
    met = [r.family for r in app_a.itertuples() if float(str(r[5]).split()[0]) >= F1_TARGET_A]
    sa, sc_ = e["sessions"]["chosen"], e["sessions"]["app"]
    md = ["# Phase 10 (FINAL RESULTS) report", "",
          f"Made by `python -m models.final.test`; the test people were predicted once on {pred['made']} "
          f"(in {pred['seconds']:.0f} s); this report took {seconds / 60:.0f} minutes.", "",
          "**The test people were never used for a choice.** Every model below is the one its phase saved "
          "(`models/final/load.py`); nothing was trained or changed for this test, and no choice is made from these "
          "numbers. Measured: one camera view per sample (the app's view), ExeCheck originals only. Intervals: 95 %, "
          f"{N_BOOT} bootstraps of the test people; a group with one person has none. The 5-fold numbers (training "
          "people) are given for comparison.", "",
          "Test people: UI-PRMD 2, IRDS 5, KERAAL 3 (mainly one person), ExeCheck 1, KIMORE 15; MobiPhysio's 43 "
          "people were never trained on (the external test).", "",
          *summary(res), "",
          "## Model A, rep quality (correct / incorrect)", "",
          "Phase 2's LightGBM with phase 4's calibration and threshold (the model the app runs). Target: F1 of the "
          f"incorrect class at least {F1_TARGET_A} per app exercise.", "",
          md_table(a["by_family"]), "", md_table(a["by_dataset"]), "",
          "5-fold numbers of the same model (training people):", "", md_table(a["cv"]), "",
          (f"Target met for: {', '.join(met)}." if met else "Target met for no app exercise.")
          + f" KERAAL's test reps are mainly one person ({a['keraal_top'][1]} of {a['keraal_top'][2]} are "
          f"{a['keraal_top'][0]}); ExeCheck has 1 test person.", "",
          "**External (MobiPhysio, phone video, no rep labels):** mean quality per set against the physiotherapists' "
          f"score over {a['mobi']['sets']} abduction sets ({a['mobi']['reps']} reps): Spearman rho "
          f"{a['mobi']['rho']:.2f} (share of reps called correct: rho {a['mobi']['rho_share']:.2f}). Model A calls "
          f"{a['mobi']['mean_share_incorrect']:.0%} of these reps incorrect.", "",
          "### Leave one dataset out (training people only)", "",
          "Model A's settings trained on every dataset but one, measured on the left-out dataset (threshold 0.5, "
          "before calibration). If the left-out numbers are much lower than the 5-fold numbers on the same reps, the "
          "model learnt the dataset more than the movement.", "", md_table(lo), "",
          "## Model B, exercise recognition", "",
          f"Target: accuracy and macro F1 at least {F1_TARGET_B} on the test people (look-alike exercises left out, "
          "as in training).", "", md_table(b["summary"]), "",
          f"5-fold (training people), B-5a: macro F1 {b['cv']['macro_f1']:.3f}, accuracy "
          f"{b['cv']['accuracy']:.3f}.", "",
          md_table(b["per_class"]), "", md_table(b["per_dataset"]), "",
          "Confusion (chosen model; rows = true class):", "", md_table(b["confusion"].reset_index()), "",
          "**External (MobiPhysio):** abduction reps should be recognised as shoulder abduction (aim at least 85 %), "
          "the other exercises as other.", "", md_table(b["mobi"]), "",
          "## Model C1, KERAAL error types (research)", "",
          "Phase 8's logistic regression (one per exercise) on the KERAAL test people's reps with a verified code; "
          "the comparison is the most common code of the exercise in the training people. KERAAL's test people are "
          "mainly one person.", "", md_table(c["table"]), "",
          md_table(c["codes"]), "", md_table(c["people"]), "",
          "Confusion (rows = true code):", "", md_table(c["confusion"].reset_index()), "",
          "## Model D, KIMORE clinical score (TS, 10-50)", "",
          "Phase 7's LightGBM on the set features; D-0b = the training mean of the exercise.", "",
          md_table(d["table"]), "", md_table(d["groups"]), "",
          f"5-fold (training people): MAE {d['cv']['mae']:.2f}, Spearman rho {d['cv']['spearman']:.2f}. Inside the "
          f"groups (test sets): healthy rho {d['inside']['healthy']:.2f}, patients rho {d['inside']['patients']:.2f}; "
          f"healthy vs patients from the predicted TS: ROC-AUC {d['auc']:.2f}.", "",
          "**External (MobiPhysio):** the model with the \"lifting of the arms\" exercise on "
          f"{d['mobi']['sets']} MobiPhysio abduction sets: Spearman rho {d['mobi']['rho']:.2f} against the "
          f"physiotherapists' score (mean predicted TS {d['mobi']['mean_pred']:.1f}, mean score "
          f"{d['mobi']['mean_score']:.1f}). Another exercise, another scale and phone video: a weak check.", "",
          f"**D2, the app's session-score formula on the {d['d2']['sets']} test squat sets** "
          f"({d['d2']['people']} people): Spearman rho with TS {d['d2']['app']:.2f} with the app's weights "
          f"(0.35 / 0.35 / 0.15 / 0.15), {d['d2']['fitted']:.2f} with the weights fitted on the training sets "
          f"({', '.join(f'{k} {v:.2f}' for k, v in d['d2']['weights'].items())}).", "",
          "## Model E, movement confidence", "",
          "Phase 9's choice E-4b (model A's 1D-CNN space + phase 5's detector) and the app's model (phase 5, E-1b), "
          "on the test people's normal reps against their incorrect reps, other exercises and tracking failures "
          "(made from the test people's normal reps as in phase 5). ROC-AUC per exercise:", "",
          md_table(e["per"]), "",
          "Mean of the exercises: chosen " + ", ".join(f"{k} {v:.3f}" for k, v in e["overall"]["chosen"].items())
          + "; app " + ", ".join(f"{k} {v:.3f}" for k, v in e["overall"]["app"].items()) + ".", "",
          "The alert (at least half of a 10-rep session at confidence 0.2 or less), sessions of one person:", "",
          md_table(pd.DataFrame([{"sessions of": n, "chosen E-4b": rate(sa[t]), "app E-1b": rate(sc_[t]), "aim": aim}
                                 for n, t, aim in (("normal reps (false alarms)", "normal", "< 5%"),
                                                   ("incorrect reps", "incorrect", "report"),
                                                   ("another exercise", "other", ">= 90%"),
                                                   ("tracking failures", "failure", ">= 90%"),
                                                   ("MobiPhysio abduction (external)", "mobiphysio",
                                                    "almost never"))])), "",
          "KIMORE test squats by group (chosen):", "", md_table(e["kimore"]), "",
          "## What the test does not cover", "",
          "- The team's own phone videos (the guide's planned external test for A, B, C2 and E): cancelled on "
          "3 December 2026, so MobiPhysio is the only phone-video check.",
          "- Model C2 (the app's mistake codes) was cancelled with those recordings; model F's networks were not "
          "chosen (phase 9), so F has no test here.",
          "- Times per rep in the browser: measured in phase 5 for the exported models only.", ""]
    return md


def cards_and_log(pred: dict, res: dict) -> None:
    from . import cards
    cards.write_all(pred, res)
    a, b, c, d, e = res["a"], res["b"], res["c1"], res["d"], res["e"]
    all_a = a["by_family"][a["by_family"].family == "all"].iloc[0]
    explog.drop_steps(("T-",))
    explog.log_run("T-A final test", data="test people, measured rows", inputs="model A as exported",
                   settings="phase 2 LightGBM + phase 4 calibration", cv_score=f"F1 {all_a['F1 (incorrect) [95 %]']}",
                   per_dataset="; ".join(f"{r.dataset} {r[5]}" for r in a["by_dataset"].itertuples()),
                   notes=f"MobiPhysio rank rho {a['mobi']['rho']:.2f}")
    s = b["summary"].iloc[0]
    explog.log_run("T-B final test", data="test people without look-alikes", inputs="B-5a ensemble",
                   settings="phase 6", cv_score=f"macro F1 {s['macro F1 [95 %]']}", per_dataset=b["mobi"].iloc[0][
                       "recognised as shoulder abduction"] + " of MobiPhysio abduction reps recognised",
                   notes="app model: " + b["summary"].iloc[1]["macro F1 [95 %]"])
    m = c["table"]
    explog.log_run("T-C1 final test", data="KERAAL test people, verified codes", inputs="C1-1 logistic regression",
                   settings="phase 8", cv_score=f"macro F1 {m[m.exercise == 'mean'].macro_f1.iloc[0]:.3f}",
                   per_dataset="mainly one person", notes="research")
    t = d["table"].iloc[0]
    explog.log_run("T-D final test", data="53 KIMORE test sets", inputs="D-2a LightGBM", settings="phase 7",
                   cv_score=f"MAE {t['MAE [95 %]']}", per_dataset=f"rho {t['Spearman rho [95 %]']}",
                   notes=f"MobiPhysio rho {d['mobi']['rho']:.2f}; D2 app rho {d['d2']['app']:.2f}")
    explog.log_run("T-E final test", data="test people", inputs="E-4b (chosen) and E-1b (app)", settings="phase 9",
                   cv_score=f"mean ROC-AUC {e['overall']['chosen']['mean']:.3f}",
                   per_dataset=f"app E-1b {e['overall']['app']['mean']:.3f}",
                   notes=f"false alarms {rate(e['sessions']['chosen']['normal'])}")


def results(pred: dict) -> dict:
    a, cal = LD.load_a()
    fam_groups = APP + ["other", "all"]
    res = {"a": {"by_family": a_table(pred["a"], "family", fam_groups),
                 "by_dataset": a_table(pred["a"], "dataset", sorted(pred["a"].dataset.unique()) + ["all"]),
                 "cv": a_cv(cal)}}
    from data_pipeline.split import training_table
    sc = training_table("set_score")
    res["a"]["mobi"] = mobi_rank_a(pred["a_mobi"], sc[sc.dataset == "mobiphysio"])
    k = pred["a"][pred["a"].dataset == "keraal"].subject.value_counts()
    res["a"]["keraal_top"] = (k.index[0], int(k.iloc[0]), int(k.sum()))
    res["b"] = b_section(pred["b"], pred["b_p"])
    res["c1"] = c1_section(pred["c1"], pred["c1_p"], pred["c1_mode"])
    res["d"] = d_section(pred["d"], pred["d_mobi"], pred["d2"])
    res["e"] = e_section(pred["e"])
    res["lodo"] = lodo()
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report-only", action="store_true")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    if args.report_only or PRED.exists():
        if not PRED.exists():
            raise SystemExit("no saved predictions: run without --report-only first")
        print(f"using the saved predictions in {PRED} (the test people are not predicted again)", flush=True)
        pred = pd.read_pickle(PRED)
    else:
        pred = predict_all()
        OUT.mkdir(parents=True, exist_ok=True)
        pd.to_pickle(pred, PRED)
    res = results(pred)
    write("phase10_final", report(pred, res, time.time() - t0))
    cards_and_log(pred, res)
    print(f"done in {(time.time() - t0) / 60:.1f} min; report: {D.REPORTS / 'phase10_final.md'}")


if __name__ == "__main__":
    main()
