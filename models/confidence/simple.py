"""Phase 5, part 1 (MODEL E, SIMPLE): movement confidence per rep for the abnormal-movement alert.

    python -m models.confidence.simple

Guide: docs/models/05_movement_confidence.md (steps 1, 2 and 5; the autoencoder and the learned-space distance
are phase 9). One detector per app exercise, fitted on NORMAL reps only (verified correct reps of the training
people, plus KIMORE's healthy-expert squats), on the 184 summary numbers and the duration.

The ladder's number is the mean ROC-AUC of three tests, per fold (person-grouped, the split's folds):
  normal reps vs incorrect reps of the same exercise
  normal reps vs reps of other exercises (filmed from the planned exercise's camera view; look-alikes left out)
  normal reps vs tracking failures (models/confidence/failures.py)
each test's ROC-AUC computed per exercise and averaged. A step counts as better only with a higher mean that
wins in at least 4 of the 5 folds.

Confidence of a rep = the share of HELD-OUT normal reps of its exercise that look less normal (cross-fitted:
for fold k, the normal reps of the other folds, scored by their own fold's detector). The session tests apply
the app's rule (backend/app/seed/library.py: alert when >= 50 % of a session's reps have confidence <= 0.2) to
sessions of 10 reps of one person. The test people are not touched (phase 10).

Writes models/reports/phase5_confidence_simple.md, the experiment-log rows E-*, and the chosen detectors with
their confidence tables in models/artifacts/confidence/ (not in git).
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from models.common import cv, explog
from models.common import data as D
from models.common.report import md_table, write

from . import detectors as DT
from . import failures as F

OUT = D.ARTIFACTS / "confidence"
FIGURES = D.REPORTS / "figures"
APP = list(D.APP_EXERCISES)
MAIN_TESTS = ("incorrect", "other", "failure")
TEST_NAMES = {"incorrect": "vs incorrect reps", "other": "vs other exercises", "failure": "vs tracking failures"}
SESSION = 10                     # reps per session in the session tests (guide 05 §7)
MIN_SESSION = 5                  # a person's last, shorter chunk counts when it has at least this many reps
ALERT_CONF = 0.2                 # the app's rule: max_model_confidence
ALERT_SHARE = 0.5                # ... and min_share_of_reps
MAX_FALSE_ALARMS = 0.05          # aim (guide 05 §8)
MIN_DETECTION = 0.90
KIMORE_GROUPS = {"E": "healthy, expert", "NE": "healthy, not expert", "P": "Parkinson's", "S": "stroke",
                 "B": "back pain"}

STRETCH_POINTS = (0.20, 0.10, 0.05, 0.03, 0.02, 0.01)   # share of normal reps put at confidence <= 0.2
MAHALANOBIS_K = (10, 15, 20)
KNN_K = (5, 10)


# ---------------------------------------------------------------- data
def kimore_group(subject: pd.Series) -> pd.Series:
    """kimore_E_ID1 -> E (the KIMORE group is the first part of its person id)."""
    return subject.str.split("_").str[1]


def in_view(t: pd.DataFrame, family: str) -> pd.Series:
    """Rows filmed the way the app films `family` (video datasets have one camera). Mirror copies stay in."""
    want = D.APP_VIEW[family]
    view_ok = (t.view == "front") if want == "front" else t.view.str.startswith("side")
    return t.dataset.isin(D.VIDEO_DATASETS) | view_ok


def columns(t: pd.DataFrame) -> list[str]:
    cols = D.summary_columns(t) + ["duration_s"]
    D.check_inputs(cols)
    return cols


def build() -> dict:
    """The training people's reps: normal (the detectors learn these), incorrect, everything else, KIMORE
    squats by group, and the tracking failures made from the measured normal reps."""
    q, r = D.quality_table(), D.recognition_table()
    q, r = q[q.split == "train"], r[r.split == "train"]
    r = r.assign(kgroup=np.where(r.dataset == "kimore", kimore_group(r.subject), ""))
    expert_squats = r[(r.dataset == "kimore") & (r.family == "squat") & (r.kgroup == "E")]
    normal = pd.concat([q[(q.correct == 1) & q.family.isin(APP)], expert_squats.drop(columns="kgroup")],
                       ignore_index=True)
    incorrect = q[(q.correct == 0) & q.family.isin(APP)].reset_index(drop=True)
    others = r[~r.lookalike].reset_index(drop=True)
    kimore = r[(r.dataset == "kimore") & (r.family == "squat") & r.measured].reset_index(drop=True)
    measured_normal = normal[normal.measured]
    fails = F.load(measured_normal)
    base = measured_normal.drop_duplicates("rec_id").set_index("rec_id")
    fails = fails[fails.failure != "none"].copy()
    keep = ["sample_id", "dataset", "subject", "family", "fold", "duration_s"]
    fails[keep] = base.loc[fails.rec_id, keep].to_numpy()
    return {"normal": normal, "incorrect": incorrect, "others": others, "kimore": kimore, "failures": fails,
            "cols": columns(q)}


# ---------------------------------------------------------------- one step over the 5 folds
def scored(part: pd.DataFrame, det, cols, fold: int, family: str, test: str, detail) -> pd.DataFrame:
    out = part[["rec_id", "sample_id", "dataset", "subject"]].copy()
    out["fold"], out["family"], out["test"] = fold, family, test
    out["detail"] = detail if isinstance(detail, str) else detail.to_numpy()
    out["score"] = det.score(part[cols].to_numpy(dtype=np.float64))
    return out


def run_step(step: dict, data: dict) -> pd.DataFrame:
    """Every validation rep's score: one row per (fold, exercise, test, rep)."""
    cols, normal = data["cols"], data["normal"]
    parts = []
    for k in range(cv.N_FOLDS):
        for fam in APP:
            train = normal[(normal.family == fam) & (normal.fold != k) & in_view(normal, fam)]
            det = DT.make(step["kind"], **step["params"]).fit(train[cols].to_numpy(dtype=np.float64))
            nv = normal[(normal.fold == k) & (normal.family == fam) & normal.measured]
            if not len(nv):
                continue
            parts.append(scored(nv, det, cols, k, fam, "normal", "normal"))
            inc = data["incorrect"]
            iv = inc[(inc.fold == k) & (inc.family == fam) & inc.measured]
            if len(iv):
                parts.append(scored(iv, det, cols, k, fam, "incorrect", "incorrect"))
            o = data["others"]
            ov = o[(o.fold == k) & (o.family != fam) & in_view(o, fam) & ~o.is_mirror]
            parts.append(scored(ov, det, cols, k, fam, "other", ov.dataset + "/" + ov.exercise))
            fv = data["failures"][data["failures"].rec_id.isin(set(nv.rec_id))]
            parts.append(scored(fv, det, cols, k, fam, "failure", fv.failure))
            if fam == "squat":
                kv = data["kimore"][data["kimore"].fold == k]
                parts.append(scored(kv, det, cols, k, fam, "kimore", kimore_group(kv.subject)))
    return pd.concat(parts, ignore_index=True)


def auc(normal: np.ndarray, unusual: np.ndarray) -> float:
    if not len(normal) or not len(unusual):
        return np.nan
    y = np.r_[np.zeros(len(normal)), np.ones(len(unusual))]
    return float(roc_auc_score(y, np.r_[normal, unusual]))


def auc_table(s: pd.DataFrame, by_detail: bool = False) -> pd.DataFrame:
    """ROC-AUC normal vs each test, per fold and exercise (and per detail, e.g. the failure kind)."""
    rows = []
    for (k, fam), g in s.groupby(["fold", "family"]):
        nrm = g.score[g.test == "normal"].to_numpy()
        for test, h in g[g.test != "normal"].groupby("test"):
            rows.append({"fold": k, "family": fam, "test": test, "detail": "all", "auc": auc(nrm, h.score.to_numpy())})
            if by_detail:
                for d, hd in h.groupby("detail"):
                    rows.append({"fold": k, "family": fam, "test": test, "detail": d,
                                 "auc": auc(nrm, hd.score.to_numpy())})
    return pd.DataFrame(rows)


def fold_scores(table: pd.DataFrame) -> pd.Series:
    """The ladder's number per fold: the mean of the three tests, each averaged over the exercises."""
    t = table[(table.detail == "all") & table.test.isin(MAIN_TESTS)]
    return t.groupby(["fold", "test"]).auc.mean().groupby("fold").mean()


def test_means(table: pd.DataFrame) -> dict:
    t = table[table.detail == "all"]
    per = t.groupby(["fold", "test"]).auc.mean().unstack()
    return {test: per[test] for test in per.columns}


# ---------------------------------------------------------------- confidence and sessions
def cross_fitted_confidence(s: pd.DataFrame) -> pd.Series:
    """For fold k: the share of the OTHER folds' normal reps of the exercise that look less normal."""
    conf = pd.Series(np.nan, index=s.index)
    for (k, fam), g in s.groupby(["fold", "family"]):
        ref = s.score[(s.test == "normal") & (s.family == fam) & (s.fold != k)].to_numpy()
        conf[g.index] = DT.confidence(g.score.to_numpy(), ref)
    return conf


def sessions(s: pd.DataFrame, conf: pd.Series, keys: list[str]) -> pd.DataFrame:
    """One row per session: a person's reps in rep order, in chunks of SESSION (a last chunk of at least
    MIN_SESSION reps counts too), and whether the app's rule fires."""
    rows = []
    for key, g in s.assign(conf=conf).groupby(keys):
        g = g.sort_values("rec_id")
        for a in range(0, len(g), SESSION):
            chunk = g.iloc[a:a + SESSION]
            if len(chunk) < MIN_SESSION:
                continue
            low = float((chunk.conf <= ALERT_CONF).mean())
            rows.append(dict(zip(keys, key if isinstance(key, tuple) else (key,), strict=True))
                        | {"reps": len(chunk), "low_share": low, "fires": low >= ALERT_SHARE})
    return pd.DataFrame(rows)


def session_tests(s: pd.DataFrame, conf: pd.Series) -> dict:
    keys = ["fold", "family", "subject"]
    out = {"normal": sessions(s[s.test == "normal"], conf, keys)}
    out["failure"] = sessions(s[s.test == "failure"], conf, keys + ["detail"])
    out["other"] = sessions(s[s.test == "other"], conf, keys + ["detail"])
    out["incorrect"] = sessions(s[s.test == "incorrect"], conf, keys)
    return out


def rate(df: pd.DataFrame) -> str:
    return f"{df.fires.mean():.1%} of {len(df)}" if len(df) else "-"


# ---------------------------------------------------------------- the ladder
def steps_to_try() -> list[dict]:
    return ([{"step": f"E-1a Mahalanobis, {k} components", "group": "E-1a", "kind": "mahalanobis",
              "params": {"k": k}} for k in MAHALANOBIS_K]
            + [{"step": f"E-1b Mahalanobis + residual, {k} components", "group": "E-1b", "kind": "mahalanobis",
                "params": {"k": k, "residual": True}} for k in MAHALANOBIS_K]
            + [{"step": "E-2a Isolation Forest", "group": "E-2a", "kind": "iforest", "params": {}}]
            + [{"step": f"E-2b k-NN distance, k = {k}", "group": "E-2b", "kind": "knn", "params": {"k": k}}
               for k in KNN_K])


def summary_row(s: dict, verdict: str) -> dict:
    means = test_means(s["table"])
    row = {"step": s["step"], "mean ROC-AUC (3 tests)": cv_text(s["folds"])}
    row.update({TEST_NAMES[t]: cv_text(means[t]) for t in MAIN_TESTS})
    row["verdict"] = verdict
    return row


def cv_text(v: pd.Series) -> str:
    from models.common.metrics import mean_sd
    return mean_sd(v)


def log(s: dict, notes: str) -> None:
    means = test_means(s["table"])
    explog.log_run(s["step"], data="normal = verified correct reps + KIMORE expert squats (training people)",
                   inputs="184 summaries + duration, one detector per app exercise",
                   settings=json.dumps(s["params"]),
                   cv_score=f"mean ROC-AUC (3 tests) {cv_text(s['folds'])}",
                   per_dataset="; ".join(f"{TEST_NAMES[t]} {cv_text(means[t])}" for t in MAIN_TESTS),
                   notes=notes)


# ---------------------------------------------------------------- final detectors
def fit_final(step: dict, data: dict, s: pd.DataFrame, at: float) -> dict:
    mapping = {"kind": "stretch", "at": at, "to": ALERT_CONF}
    cols, normal = data["cols"], data["normal"]
    dets, held = {}, {}
    for fam in APP:
        train = normal[(normal.family == fam) & in_view(normal, fam)]
        dets[fam] = DT.make(step["kind"], **step["params"]).fit(train[cols].to_numpy(dtype=np.float64))
        held[fam] = np.sort(s.score[(s.test == "normal") & (s.family == fam)].to_numpy())
    final = {"step": step["step"], "kind": step["kind"], "params": step["params"], "cols": cols,
             "detectors": dets, "held_out_normal": held, "mapping": mapping,
             "alert": {"max_model_confidence": ALERT_CONF, "min_share_of_reps": ALERT_SHARE},
             "trained_on": {f: int(((normal.family == f) & in_view(normal, f)).sum()) for f in APP}}
    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump(final, OUT / "model_e.joblib")
    info = {k: v for k, v in final.items() if k not in ("detectors", "held_out_normal", "cols")}
    info["held_out_normal_reps"] = {f: len(v) for f, v in held.items()}
    (OUT / "final.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return final


# ---------------------------------------------------------------- report
def per_exercise(table: pd.DataFrame) -> pd.DataFrame:
    t = table[table.detail == "all"]
    rows = []
    for fam in APP:
        row = {"exercise": fam}
        for test in MAIN_TESTS:
            v = t[(t.family == fam) & (t.test == test)].auc
            row[TEST_NAMES[test]] = cv_text(v)
        rows.append(row)
    return pd.DataFrame(rows)


def per_failure(table: pd.DataFrame) -> pd.DataFrame:
    t = table[(table.test == "failure") & (table.detail != "all")]
    per = t.groupby(["fold", "detail"]).auc.mean().unstack()
    return pd.DataFrame([{"tracking failure": k, "ROC-AUC (mean of exercises)": cv_text(per[k])} for k in F.KINDS])


def normal_by_dataset(s: pd.DataFrame, conf: pd.Series) -> pd.DataFrame:
    n = s.test == "normal"
    g = s[n].assign(conf=conf[n]).groupby(["family", "dataset"])
    out = g.agg(reps=("conf", "size"), median_confidence=("conf", "median"),
                share_at_or_below_0_2=("conf", lambda c: (c <= ALERT_CONF).mean())).reset_index()
    return out.round(3)


def kimore_table(s: pd.DataFrame, conf: pd.Series) -> pd.DataFrame:
    k = s.test == "kimore"
    g = s[k].assign(conf=conf[k]).groupby("detail")
    out = g.agg(people=("subject", "nunique"), reps=("conf", "size"), median_confidence=("conf", "median"),
                share_at_or_below_0_2=("conf", lambda c: (c <= ALERT_CONF).mean())).reset_index()
    out.insert(1, "group", out.detail.map(KIMORE_GROUPS))
    return out.rename(columns={"detail": "KIMORE group"}).round(3)


def session_table(tests: dict) -> pd.DataFrame:
    rows = [{"sessions of": "normal reps (false alarms)", "fires": rate(tests["normal"]),
             "aim": f"< {MAX_FALSE_ALARMS:.0%}"},
            {"sessions of": "incorrect reps", "fires": rate(tests["incorrect"]), "aim": "report"},
            {"sessions of": "another exercise", "fires": rate(tests["other"]), "aim": f">= {MIN_DETECTION:.0%}"},
            {"sessions of": "tracking failures (all kinds)", "fires": rate(tests["failure"]),
             "aim": f">= {MIN_DETECTION:.0%}"}]
    for kind in F.KINDS:
        f = tests["failure"]
        rows.append({"sessions of": f"  {kind}", "fires": rate(f[f.detail == kind]), "aim": ""})
    return pd.DataFrame(rows)


def figure(s: pd.DataFrame, conf: pd.Series, path) -> None:
    groups = [("normal", s.test == "normal"), ("incorrect", s.test == "incorrect"),
              ("other exercise", s.test == "other")] + [(k, (s.test == "failure") & (s.detail == k)) for k in F.KINDS]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.boxplot([conf[m].to_numpy() for _, m in groups], showfliers=False)
    ax.set_xticks(range(1, len(groups) + 1), [g for g, _ in groups], rotation=20)
    ax.axhline(ALERT_CONF, color="tab:red", lw=1, ls="--")
    ax.set_ylabel("confidence (cross-fitted)")
    ax.set_title("Model E: confidence of validation reps (dashed: the alert's 0.2)")
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def report(data, tried, ladder_rows, best, s, plain, conf_by_mapping, tests_by_mapping, mapping, aim_met, final,
           seconds):
    normal = data["normal"]
    counts = pd.DataFrame([{"exercise": f,
                            "normal reps (measured)": int(((normal.family == f) & normal.measured).sum()),
                            "normal training rows (app view, with mirror copies)": final["trained_on"][f],
                            "people": normal[normal.family == f].subject.nunique()} for f in APP])
    conf = conf_by_mapping[mapping]
    variants = pd.DataFrame([{"step": t["step"], "mean ROC-AUC (3 tests)": cv_text(t["folds"])} for t in tried])
    maps = pd.DataFrame([{"normal reps at confidence <= 0.2": f"{m:.0%}" + (" (plain percentile)" if m == ALERT_CONF
                                                                             else ""),
                          "normal sessions (false alarms)": rate(t["normal"]), "incorrect": rate(t["incorrect"]),
                          "another exercise": rate(t["other"]), "tracking failures": rate(t["failure"])}
                         for m, t in tests_by_mapping.items()])
    md = ["# Phase 5, part 1 (MODEL E, MOVEMENT CONFIDENCE, SIMPLE) report", "",
          f"Made by `python -m models.confidence.simple` in {seconds / 60:.0f} minutes.", "",
          "Model E gives every finished rep a confidence from 0 to 1: how much it looks like a normal, good rep of "
          "the planned exercise. It learns from normal reps only (verified correct reps, plus KIMORE's "
          "healthy-expert squats) and never sees an unusual rep while training. One detector per app exercise, on "
          "the 184 summary numbers and the duration of the rep, fitted on the camera view the app uses for that "
          "exercise. Only the training people are used; the test people wait for phase 10.", "",
          md_table(counts), "",
          "Knee extension has very few normal reps (one ExeCheck stand-in exercise, 6 people), so its numbers are "
          "the noisiest.", "",
          "## The tests", "",
          "Every number is measured on the validation people of each of the 5 folds. Three kinds of unusual reps:", "",
          "- **incorrect reps** of the same exercise (labelled by the datasets);",
          "- **other exercises**: every rep of a different exercise, seen from the planned exercise's camera view "
          "(look-alike exercises are left out, as in model B);",
          f"- **tracking failures**: the validation people's normal reps broken on purpose, in {len(F.KINDS)} ways "
          f"(`models/confidence/failures.py`): jitter of {F.JITTER} torso lengths in every frame, the most-moving "
          "joint frozen, left and right swapped for the middle of the rep, one joint jumping away for 5-15 frames, "
          "and the legs missing. The broken reps go through the pipeline's own feature code; the unbroken copies "
          "reproduce the pipeline's summaries exactly.", "",
          "Each test's ROC-AUC is computed per exercise and averaged; the ladder's number is the mean of the three "
          "tests. A step is kept only if it has a higher mean and wins in at least 4 of the 5 folds.", "",
          "## The ladder", "",
          "Settings tried inside a step (the best one represents the step):", "", md_table(variants), "",
          md_table(pd.DataFrame(ladder_rows)), "",
          f"**Chosen: {best['step']}.**", "",
          "## Per exercise (chosen)", "", md_table(per_exercise(best["table"])), "",
          "## Per kind of tracking failure (chosen)", "", md_table(per_failure(best["table"])), "",
          "## From score to confidence", "",
          "Confidence = the share of held-out normal reps of the exercise that look less normal than the rep. Here it "
          "is cross-fitted: a validation rep of fold k is compared with the normal reps of the other 4 folds, each "
          "scored by its own fold's detector, so no rep is compared with itself. By construction about 20 % of normal "
          "reps get a confidence of 0.2 or less.", "",
          "![confidence](figures/phase5_confidence.png)", "",
          "## The alert on sessions", "",
          f"The app's rule: alert when at least {ALERT_SHARE:.0%} of a session's reps have a confidence of "
          f"{ALERT_CONF} or less. Sessions here = one person's reps of one exercise in chunks of {SESSION} (a last "
          f"chunk of at least {MIN_SESSION} counts too). The reps of one person are alike, so a person whose normal "
          "style is unusual gets many low reps in one session: the plain percentile mapping fires far more often than "
          "independent reps would. Guide 05 §7.2: change the mapping, not the physiotherapist's rule. The mapping "
          "below puts only the given share of normal reps at a confidence of 0.2 or less (below that point the scale "
          "is linear, above it stretched linearly to 1; the order of the reps never changes):", "",
          md_table(maps), "",
          f"**Chosen: {mapping:.0%} of normal reps at 0.2 or less** "
          + (f"(the largest share that keeps false alarms under {MAX_FALSE_ALARMS:.0%})." if aim_met else
             f"(no mapping tried keeps false alarms under {MAX_FALSE_ALARMS:.0%}; the strictest one is used)."),
          "Each step down trades false alarms for missed failures; the physiotherapist should see this table.", "",
          "With the chosen mapping:", "", md_table(session_table(tests_by_mapping[mapping])), "",
          "## Does one dataset always look unusual? (normal reps, plain percentile confidence)", "",
          "If the model had learned a dataset's recording style, that dataset's normal reps would get a confidence of "
          "0.2 or less much more often than the expected 20 %.", "",
          md_table(normal_by_dataset(s, plain)), "",
          "## Real patients (KIMORE squats)", "",
          "KIMORE's squats of every group, scored by the squat detector (the expert group's reps are also normal "
          "training reps of the other folds). Patients are expected to look less normal; that is why the alert needs "
          f"half a session and a therapist reads it. Chosen mapping: about {mapping:.0%} of normal reps are "
          "expected at 0.2 or less.", "", md_table(kimore_table(s, conf)), "",
          "## What is saved", "",
          "The chosen detectors, fitted on all training people, and each exercise's table of held-out normal scores "
          "(the confidence mapping) in `models/artifacts/confidence/model_e.joblib` (not in git). The held-out scores "
          "come from the fold detectors (each fitted on 4 of the 5 folds); the final detector is fitted on all 5, so "
          "its scores can be slightly lower (more normal) for the same rep. The ONNX export is part 2 of this phase "
          "(`models/reports/phase5_export.md`).", "",
          "## Not done here", "",
          "- Step 3 (sequence autoencoder) and step 4 (distance in model A's learned space): phase 9.",
          "- The final test on the test people and the team's own videos: phase 10.",
          "- Light noise / time-warp augmentation of the normal reps (guide 05 §6): the summary-feature detectors "
          "here are fitted on the reps as they are.",
          "- The app has no per-rep confidence field yet (guide 08 §4, item 3): the alert stays off until "
          "phase 11.", ""]
    write("phase5_confidence_simple", md)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    explog.drop_steps(("E-",))
    data = build()
    print(f"data ready in {time.time() - t0:.0f} s: {len(data['normal'])} normal rows, "
          f"{len(data['failures'])} broken reps", flush=True)

    tried = []
    for step in steps_to_try():
        print(f"{step['step']} ...", flush=True)
        s = run_step(step, data)
        table = auc_table(s, by_detail=True)
        tried.append(step | {"scores": s, "table": table, "folds": fold_scores(table)})
        print(f"  mean ROC-AUC {tried[-1]['folds'].mean():.3f}", flush=True)

    # the best setting of each step represents it; then the ladder in order
    reps = {}
    for t in tried:
        if t["group"] not in reps or t["folds"].mean() > reps[t["group"]]["folds"].mean():
            reps[t["group"]] = t
    order = [reps[g] for g in ("E-1a", "E-1b", "E-2a", "E-2b")]
    best, rows = order[0], [summary_row(order[0], "the first step")]
    log(order[0], "the first step; " + "; ".join(f"{t['step']} {t['folds'].mean():.3f}" for t in tried
                                                  if t["group"] == "E-1a"))
    for s in order[1:]:
        ok, why = cv.beats_on(s["folds"], best["folds"])
        verdict = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
        rows.append(summary_row(s, verdict))
        log(s, verdict)
        print(f"  {s['step']}: {verdict}", flush=True)
        if ok:
            best = s
    print(f"chosen: {best['step']}", flush=True)

    s = best["scores"]
    plain = cross_fitted_confidence(s)
    conf_by_mapping = {at: pd.Series(DT.stretch(plain.to_numpy(), at, ALERT_CONF), index=s.index)
                       for at in STRETCH_POINTS}
    tests_by_mapping = {m: session_tests(s, c) for m, c in conf_by_mapping.items()}
    ok = [at for at in STRETCH_POINTS if tests_by_mapping[at]["normal"].fires.mean() < MAX_FALSE_ALARMS]
    mapping = max(ok) if ok else min(STRETCH_POINTS)
    tests = tests_by_mapping[mapping]
    explog.log_run("E-5 confidence mapping", data="cross-fitted confidence of the chosen detector",
                   inputs="score", settings=f"{mapping:.0%} of normal reps at confidence <= {ALERT_CONF}",
                   cv_score=f"false alarms {rate(tests['normal'])} sessions",
                   per_dataset=f"fires on failures {rate(tests['failure'])}; on other exercises {rate(tests['other'])}",
                   notes=f"app rule: >= {ALERT_SHARE:.0%} of {SESSION}-rep sessions at confidence <= {ALERT_CONF}")
    figure(s, conf_by_mapping[mapping], FIGURES / "phase5_confidence.png")
    final = fit_final(best, data, s, mapping)
    report(data, tried, rows, best, s, plain, conf_by_mapping, tests_by_mapping, mapping, bool(ok), final,
           time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.1f} min; report: {D.REPORTS / 'phase5_confidence_simple.md'}")


if __name__ == "__main__":
    main()
