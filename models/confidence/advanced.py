"""Phase 9, part 1 (MODEL E, ADVANCED): movement confidence from the frame sequences.

    python -m models.confidence.advanced

Guide: docs/models/05_movement_confidence.md, steps 3 and 4 (models/confidence/sequence.py). The same data,
tests, folds and ladder rule as phase 5 (models/confidence/simple.py), so the numbers compare directly:

  E-1b  phase 5's chosen detector (Mahalanobis + residual on the summaries), measured again: the step to beat
  E-3a  sequence autoencoder (one network for the 6 exercises), score = rebuild error
  E-3b  E-3a + E-1b: the two scores, each divided by its median on the training people's normal reps, added
  E-4a  distance in model A's learned space: Mahalanobis + residual on the embeddings of model A's 1D-CNN
        (10 / 15 / 20 components; the best represents the step)
  E-4b  E-4a + E-1b, added like E-3b

A step is kept only if its mean ROC-AUC of the three tests is higher and it wins in at least 4 of the 5 folds.
Then the confidence mapping and the session tests of phase 5 for the chosen step. The test people are not
touched (phase 10).

Writes models/reports/phase9_confidence_advanced.md, the experiment-log rows E-3*, E-4* and E-6, and (if a new
step is chosen) the chosen model in models/artifacts/confidence_advanced/ (not in git).
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import joblib
import numpy as np
import pandas as pd
import torch

from models.common import cv, explog
from models.common import data as D
from models.common.report import md_table, write
from models.deep import sequences as SQ
from models.quality.deep import SETUP as A_SETUP

from . import detectors as DT
from . import failures as F
from . import sequence as SE
from . import simple as SM

OUT = D.ARTIFACTS / "confidence_advanced"
APP = SM.APP
PHASE5 = D.ARTIFACTS / "confidence" / "final.json"
EMBED_K = (10, 15, 20)


# ---------------------------------------------------------------- data
def build() -> dict:
    data = SM.build()
    for name in ("normal", "incorrect", "others", "kimore"):
        data[name] = data[name].assign(key=data[name].rec_id)
    f = data["failures"]
    base = data["normal"][data["normal"].measured].drop_duplicates("rec_id").set_index("rec_id")
    f = f.assign(key=f.rec_id + "|" + f.failure, cam=base.loc[f.rec_id, "cam"].to_numpy(),
                 measured=True, is_mirror=False, duration_s=f.duration_s.astype(float), fold=f.fold.astype(float))
    data["failures"] = f
    q = D.quality_table()
    data["labelled"] = q[q.split == "train"].reset_index(drop=True).assign(key=lambda t: t.rec_id)
    ids = set().union(*(set(data[n].rec_id) for n in ("normal", "incorrect", "others", "kimore", "labelled")))
    datasets = sorted(set().union(*(set(data[n].dataset) for n in ("normal", "others", "labelled"))))
    seqs = SQ.load(ids, datasets)
    broken = F.load_sequences(data["normal"][data["normal"].measured])
    diffs = [float(np.nanmax(np.abs(broken[f"{r}|none"] - seqs[r]))) if broken[f"{r}|none"].shape == seqs[r].shape
             else np.inf for r in sorted({k.split("|")[0] for k in broken})]
    data["none_check"] = {"reps": len(diffs), "max_abs_diff": float(np.max(diffs)),
                          "same_shape": int(np.isfinite(diffs).sum())}
    seqs.update({k: v for k, v in broken.items() if not k.endswith("|none")})
    data["seqs"] = seqs
    return data


def as_rows(t: pd.DataFrame, family: str | None = None) -> pd.DataFrame:
    """Rows the sequence models read: rec_id = the sequence key; family = the planned exercise when given."""
    out = t.assign(rec_id=t.key)
    if family is not None:
        out = out.assign(family=family)
    return out.assign(incorrect=0.0) if "incorrect" not in out else out.assign(incorrect=out.incorrect.fillna(0))


# ---------------------------------------------------------------- the scorers of one fold
class SummaryScorer:
    """E-1b: one detector per exercise on the summaries (phase 5)."""

    def __init__(self, params: dict):
        self.params = params

    def fit(self, data: dict, k) -> SummaryScorer:
        cols, normal = data["cols"], data["normal"]
        self.cols, self.dets, self.med = cols, {}, {}
        for fam in APP:
            train = training_normal(normal, k, fam)
            X = train[cols].to_numpy(dtype=np.float64)
            self.dets[fam] = DT.make("mahalanobis", **self.params).fit(X)
            self.med[fam] = float(np.median(self.dets[fam].score(X)))
        return self

    def score(self, rows: pd.DataFrame, fam: str) -> np.ndarray:
        return self.dets[fam].score(rows[self.cols].to_numpy(dtype=np.float64))


class AEStep:
    """E-3a: one autoencoder for the 6 exercises."""

    def fit(self, data: dict, k) -> AEStep:
        normal = data["normal"]
        train = pd.concat([training_normal(normal, k, fam) for fam in APP])
        self.ae = SE.AEScorer().fit(as_rows(train), data["seqs"])
        self.med = {fam: float(np.median(self.ae.score(as_rows(training_normal(normal, k, fam))))) for fam in APP}
        return self

    def score(self, rows: pd.DataFrame, fam: str) -> np.ndarray:
        return self.ae.score(as_rows(rows, fam))


class EmbedStep:
    """E-4a: Mahalanobis + residual on model A's embeddings, one detector per exercise."""

    def __init__(self, n_components: int, embedder=None):
        self.n_components, self.embedder = n_components, embedder

    def fit(self, data: dict, k) -> EmbedStep:
        if self.embedder is None:
            lab = data["labelled"]
            train = lab if k == "all" else lab[lab.fold != k]
            self.embedder = SE.Embedder(A_SETUP).fit(as_rows(train), data["seqs"])
        self.cache: dict[str, np.ndarray] = {}
        normal = data["normal"]
        self.dets, self.med = {}, {}
        for fam in APP:
            Z = self.embed(training_normal(normal, k, fam))
            self.dets[fam] = DT.make("mahalanobis", k=self.n_components, residual=True).fit(Z)
            self.med[fam] = float(np.median(self.dets[fam].score(Z)))
        return self

    def embed(self, rows: pd.DataFrame) -> np.ndarray:
        todo = [key for key in dict.fromkeys(rows.key) if key not in self.cache]
        if todo:
            sub = rows.drop_duplicates("key").set_index("key").loc[todo].reset_index()
            for key, z in zip(todo, self.embedder.embed(as_rows(sub)), strict=True):
                self.cache[key] = z
        return np.stack([self.cache[key] for key in rows.key])

    def score(self, rows: pd.DataFrame, fam: str) -> np.ndarray:
        return self.dets[fam].score(self.embed(rows))


class Sum:
    """Two fitted scorers added, each divided by its median on the training people's normal reps."""

    def __init__(self, a, b):
        self.a, self.b = a, b

    def score(self, rows: pd.DataFrame, fam: str) -> np.ndarray:
        return self.a.score(rows, fam) / self.a.med[fam] + self.b.score(rows, fam) / self.b.med[fam]


def training_normal(normal: pd.DataFrame, k, fam: str) -> pd.DataFrame:
    keep = (normal.family == fam) & SM.in_view(normal, fam)
    return normal[keep if k == "all" else keep & (normal.fold != k)]


# ---------------------------------------------------------------- one step over the 5 folds
def validation_parts(data: dict, k: int, fam: str):
    """(rows, test, detail) of fold k for the planned exercise `fam`, as in simple.run_step."""
    normal = data["normal"]
    nv = normal[(normal.fold == k) & (normal.family == fam) & normal.measured]
    if not len(nv):
        return []
    parts = [(nv, "normal", "normal")]
    inc = data["incorrect"]
    iv = inc[(inc.fold == k) & (inc.family == fam) & inc.measured]
    if len(iv):
        parts.append((iv, "incorrect", "incorrect"))
    o = data["others"]
    ov = o[(o.fold == k) & (o.family != fam) & SM.in_view(o, fam) & ~o.is_mirror]
    parts.append((ov, "other", ov.dataset + "/" + ov.exercise))
    fv = data["failures"][data["failures"].rec_id.isin(set(nv.rec_id))]
    parts.append((fv, "failure", fv.failure))
    if fam == "squat":
        kv = data["kimore"][data["kimore"].fold == k]
        parts.append((kv, "kimore", SM.kimore_group(kv.subject)))
    return parts


def score_fold(scorers: dict, data: dict, k: int) -> dict[str, pd.DataFrame]:
    """{step: scored rows of fold k} for several scorers of the same fold (same rows, same order)."""
    out = {name: [] for name in scorers}
    for fam in APP:
        for part, test, detail in validation_parts(data, k, fam):
            base = part[["rec_id", "sample_id", "dataset", "subject"]].copy()
            base["fold"], base["family"], base["test"] = k, fam, test
            base["detail"] = detail if isinstance(detail, str) else detail.to_numpy()
            for name, sc in scorers.items():
                out[name].append(base.assign(score=sc.score(part, fam)))
    return {name: pd.concat(v, ignore_index=True) for name, v in out.items()}


def run_all(data: dict, e1b_params: dict, log: list) -> dict[str, pd.DataFrame]:
    """Every step's scores, fold by fold (the networks of a fold are trained once and shared by the steps)."""
    names = ["E-1b", "E-3a", "E-3b"] + [f"E-4a k{n}" for n in EMBED_K] + [f"E-4b k{n}" for n in EMBED_K]
    scores = {n: [] for n in names}
    for k in range(cv.N_FOLDS):
        t = time.time()
        e1b = SummaryScorer(e1b_params).fit(data, k)
        ae = AEStep().fit(data, k)
        log.append({"fold": k, "model": "autoencoder", **{f"seed {i}": h["best_epoch"]
                                                           for i, h in enumerate(ae.ae.history)}})
        emb = {}
        for n in EMBED_K:
            emb[n] = EmbedStep(n, emb[EMBED_K[0]].embedder if emb else None).fit(data, k)
        log.append({"fold": k, "model": "model A 1D-CNN", **{f"seed {i}": h["best_epoch"]
                                                              for i, h in enumerate(emb[EMBED_K[0]].embedder.history)}})
        scorers = {"E-1b": e1b, "E-3a": ae, "E-3b": Sum(ae, e1b)}
        for n in EMBED_K:
            scorers[f"E-4a k{n}"] = emb[n]
            scorers[f"E-4b k{n}"] = Sum(emb[n], e1b)
        for name, s in score_fold(scorers, data, k).items():
            scores[name].append(s)
        print(f"  fold {k} done in {(time.time() - t) / 60:.1f} min", flush=True)
        del ae, emb
        torch.cuda.empty_cache()
    return {n: pd.concat(v, ignore_index=True) for n, v in scores.items()}


# ---------------------------------------------------------------- steps and the ladder
STEP_NAMES = {"E-1b": "E-1b Mahalanobis + residual on the summaries (phase 5's choice)",
              "E-3a": "E-3a sequence autoencoder", "E-3b": "E-3b autoencoder + E-1b",
              "E-4a": "E-4a distance in model A's learned space", "E-4b": "E-4b model A's space + E-1b"}


def evaluated(name: str, s: pd.DataFrame, params: dict) -> dict:
    table = SM.auc_table(s, by_detail=True)
    return {"step": name, "scores": s, "table": table, "folds": SM.fold_scores(table), "params": params}


def log_step(st: dict, notes: str) -> None:
    means = SM.test_means(st["table"])
    explog.log_run(st["step"], data="normal = verified correct reps + KIMORE expert squats (training people)",
                   inputs=st["inputs"], settings=json.dumps(st["params"]),
                   cv_score=f"mean ROC-AUC (3 tests) {SM.cv_text(st['folds'])}",
                   per_dataset="; ".join(f"{SM.TEST_NAMES[t]} {SM.cv_text(means[t])}" for t in SM.MAIN_TESTS),
                   notes=notes)


INPUTS = {"E-1b": "184 summaries + duration", "E-3a": "32 frame channels, 64 frames",
          "E-3b": "E-3a + E-1b scores", "E-4a": "model A 1D-CNN embedding (256)", "E-4b": "E-4a + E-1b scores"}


def ladder(all_scores: dict, e1b_params: dict):
    st = {"E-1b": evaluated(STEP_NAMES["E-1b"], all_scores["E-1b"], e1b_params),
          "E-3a": evaluated(STEP_NAMES["E-3a"], all_scores["E-3a"], SE.AE_PARAMS | {"bottleneck": SE.BOTTLENECK}),
          "E-3b": evaluated(STEP_NAMES["E-3b"], all_scores["E-3b"], {"added": ["E-3a", "E-1b"]})}
    tried = {}
    for g in ("E-4a", "E-4b"):
        variants = [evaluated(f"{STEP_NAMES[g]}, {n} components", all_scores[f"{g} k{n}"], {"k": n, "residual": True})
                    for n in EMBED_K]
        tried[g] = variants
        st[g] = max(variants, key=lambda v: v["folds"].mean())
    for g, s in st.items():
        s["inputs"] = INPUTS[g]
    best, rows = st["E-1b"], [SM.summary_row(st["E-1b"], "the step to beat")]
    for g in ("E-3a", "E-3b", "E-4a", "E-4b"):
        s = st[g]
        ok, why = cv.beats_on(s["folds"], best["folds"])
        verdict = ("kept" if ok else "not kept") + f" vs {best['step'].split(' ')[0]}: {why}"
        rows.append(SM.summary_row(s, verdict))
        extra = "; ".join(f"{v['step']} {v['folds'].mean():.3f}" for v in tried.get(g, []))
        log_step(s, verdict + (f"; {extra}" if extra else ""))
        print(f"  {s['step']}: {verdict}", flush=True)
        if ok:
            best = s
    return st, tried, rows, best


# ---------------------------------------------------------------- mapping, sessions, saving
def mapping_for(s: pd.DataFrame):
    plain = SM.cross_fitted_confidence(s)
    conf = {at: pd.Series(DT.stretch(plain.to_numpy(), at, SM.ALERT_CONF), index=s.index) for at in SM.STRETCH_POINTS}
    tests = {m: SM.session_tests(s, c) for m, c in conf.items()}
    ok = [at for at in SM.STRETCH_POINTS if tests[at]["normal"].fires.mean() < SM.MAX_FALSE_ALARMS]
    return plain, conf, tests, (max(ok) if ok else min(SM.STRETCH_POINTS)), bool(ok)


def save_final(best: dict, key: str, data: dict, e1b_params: dict, mapping: float) -> dict | None:
    """Fit the chosen step on all training people (only when it is a new step) and save it."""
    if key == "E-1b":
        return None
    OUT.mkdir(parents=True, exist_ok=True)
    s = best["scores"]
    held = {fam: np.sort(s.score[(s.test == "normal") & (s.family == fam)].to_numpy()) for fam in APP}
    e1b = SummaryScorer(e1b_params).fit(data, "all")
    saved = {"step": best["step"], "params": best["params"], "mapping": {"kind": "stretch", "at": mapping,
                                                                          "to": SM.ALERT_CONF},
             "held_out_normal": held, "e1b": e1b if key in ("E-3b", "E-4b") else None}
    if key in ("E-3a", "E-3b"):
        ae = AEStep().fit(data, "all")
        saved["autoencoder"] = {"states": [m.state_dict() for m in ae.ae.models], "scaler": ae.ae.prep.scaler,
                                "median": ae.med}
    else:
        emb = EmbedStep(best["params"]["k"]).fit(data, "all")
        saved["embedding"] = {"states": [m.state_dict() for m in emb.embedder.models],
                              "scaler": emb.embedder.prep.scaler, "detectors": emb.dets, "median": emb.med}
    joblib.dump(saved, OUT / "model_e_advanced.joblib")
    info = {"step": best["step"], "params": best["params"], "mapping": saved["mapping"],
            "held_out_normal_reps": {f: len(v) for f, v in held.items()}}
    (OUT / "final.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


# ---------------------------------------------------------------- report
def compare_tests(st: dict) -> pd.DataFrame:
    rows = []
    for g, s in st.items():
        t = s["table"][s["table"].detail == "all"]
        row = {"step": g}
        for fam in APP:
            v = t[t.family == fam].groupby(["fold", "test"]).auc.mean().groupby("fold").mean()
            row[fam] = f"{v.mean():.3f}"
        rows.append(row)
    return pd.DataFrame(rows)


def failures_by_step(st: dict) -> pd.DataFrame:
    rows = []
    for g, s in st.items():
        t = s["table"][(s["table"].test == "failure") & (s["table"].detail != "all")]
        per = t.groupby(["fold", "detail"]).auc.mean().unstack()
        rows.append({"step": g} | {k: f"{per[k].mean():.3f}" for k in F.KINDS})
    return pd.DataFrame(rows)


def report(data, st, tried, rows, best, key, plain, conf, tests, mapping, aim_met, train_log, saved, seconds):
    s = best["scores"]
    chk = data["none_check"]
    maps = pd.DataFrame([{"normal reps at confidence <= 0.2": f"{m:.0%}",
                          "normal sessions (false alarms)": SM.rate(t["normal"]), "incorrect": SM.rate(t["incorrect"]),
                          "another exercise": SM.rate(t["other"]), "tracking failures": SM.rate(t["failure"])}
                         for m, t in tests.items()])
    variants = pd.DataFrame([{"step": v["step"], "mean ROC-AUC (3 tests)": SM.cv_text(v["folds"])}
                             for g in ("E-4a", "E-4b") for v in tried[g]])
    md = ["# Phase 9, part 1 (MODEL E, MOVEMENT CONFIDENCE, ADVANCED) report", "",
          f"Made by `python -m models.confidence.advanced` in {seconds / 60:.0f} minutes.", "",
          "The sequence steps of the guide (05 §5, steps 3 and 4) on the same data, tests and folds as phase 5 "
          "(`models/reports/phase5_confidence_simple.md`): normal reps = verified correct reps of the training people "
          "plus KIMORE's healthy-expert squats; three tests (incorrect reps of the same exercise, other exercises, "
          "tracking failures); ROC-AUC per exercise, averaged; the ladder's number is the mean of the three tests. "
          "A step is kept only with a higher mean that wins in at least 4 of the 5 folds. The test people wait for "
          "phase 10.", "",
          "## The steps", "",
          "- **E-1b** is phase 5's chosen detector, measured again here (the step to beat).",
          "- **E-3a, sequence autoencoder**: one network for the 6 exercises, the exercise as an input of the "
          "encoder and the decoder. The whole rep resampled to 64 frames (the 32 frame channels) is squeezed "
          f"through {SE.BOTTLENECK} numbers and rebuilt; trained on normal reps only, as a denoising autoencoder "
          f"(input noise {SE.AE_NOISE} on the scaled values, tempo +-10 %, uneven speed, 5 % crop; no hidden joints). "
          "Score = the rebuild error of the reliable angle and speed values, the 8 trunk channels and the 8 "
          "\"was missing\" masks. 3 seeds averaged; early stopping on the normal reps of one training fold.",
          "- **E-4a, model A's learned space**: phase 4's chosen 1D-CNN for model A (128 channels), trained per "
          "fold on the training people's labelled reps (correct and incorrect, as in phase 4); a rep's embedding = "
          "the average and maximum over time of its last block (256 numbers); then the Mahalanobis + residual "
          "detector of step 1 per exercise on the normal reps' embeddings. Model A has seen the incorrect reps of "
          "the training people, so its space knows what \"incorrect\" looks like; the validation people are never "
          "seen.",
          "- **E-3b / E-4b**: the sequence score + E-1b, each divided by its median on the training people's normal "
          "reps of the exercise.", "",
          f"Check of the broken-rep sequences: the unbroken copies of {chk['reps']} reps, made from the joints again, "
          f"have the same length as the pipeline's sequences for {chk['same_shape']} of them; largest difference "
          f"{chk['max_abs_diff']:.2g}.", "",
          "Settings tried for E-4 (the best one represents the step; chosen on the same folds, so slightly "
          "optimistic):", "", md_table(variants), "",
          "## The ladder", "", md_table(pd.DataFrame(rows)), "",
          f"**Chosen: {best['step']}.**", "",
          "## Mean ROC-AUC of the three tests per exercise", "", md_table(compare_tests(st)), "",
          "## Per kind of tracking failure (ROC-AUC, mean of the exercises)", "", md_table(failures_by_step(st)), "",
          "## Per exercise (chosen)", "", md_table(SM.per_exercise(best["table"])), "",
          "## The alert on sessions (chosen step)", "",
          f"As in phase 5: alert when at least {SM.ALERT_SHARE:.0%} of a {SM.SESSION}-rep session have a confidence "
          f"of {SM.ALERT_CONF} or less; the mapping puts the given share of normal reps at 0.2 or less.", "",
          md_table(maps), "",
          f"**Mapping: {mapping:.0%} of normal reps at 0.2 or less** "
          + (f"(the largest share that keeps false alarms under {SM.MAX_FALSE_ALARMS:.0%})." if aim_met else
             f"(no mapping keeps false alarms under {SM.MAX_FALSE_ALARMS:.0%}; the strictest one is used)."), "",
          md_table(SM.session_table(tests[mapping])), "",
          "## Does one dataset always look unusual? (normal reps, plain percentile confidence)", "",
          md_table(SM.normal_by_dataset(s, plain)), "",
          "## Real patients (KIMORE squats)", "", md_table(SM.kimore_table(s, conf[mapping])), "",
          "## Training", "", md_table(pd.DataFrame(train_log)), "",
          "Best epochs per fold and seed (autoencoder: at most "
          f"{SE.AE_EPOCHS} epochs, patience {SE.AE_PATIENCE}).", "",
          "## What is saved", ""]
    if saved:
        md += ["The chosen step fitted on all training people, with its held-out normal scores (the confidence "
               "table), in `models/artifacts/confidence_advanced/model_e_advanced.joblib` (not in git). It is not "
               "exported to ONNX yet: the app still runs phase 5's model E (bundle models-2026-11-13).", ""]
    else:
        md += ["Nothing new: phase 5's detector stays the chosen model E (`models/artifacts/confidence/`).", ""]
    md += ["## What it would cost in the app", "",
           "The guide expects step 4 to cost nothing extra when model A runs anyway. Here it does cost: the app's "
           "model A is the LightGBM model (phase 2, chosen again in phase 6), not the 1D-CNN, so E-4 needs the "
           "1D-CNN (about 289,000 numbers) and the frame sequence of every rep in the browser, on top of the "
           "summaries that E-1b reads. E-3 needs the autoencoder instead. Whether that is worth it is a phase 11 "
           "decision; phase 5's detector keeps running until then.", "",
           "## Not done here", "",
           "- The final test on the test people and the team's own phone videos: phase 10.",
           "- ONNX export of a sequence step and its time per rep in the browser: only if it is chosen, in phase 11.",
           "- Model B's learned space (an exercise-recognition embedding) was not tried; model A's is the guide's "
           "step 4.", ""]
    write("phase9_confidence_advanced", md)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    explog.drop_steps(("E-3", "E-4", "E-6"))
    e1b_params = json.loads(PHASE5.read_text(encoding="utf-8"))["params"]
    data = build()
    print(f"data ready in {time.time() - t0:.0f} s: {len(data['normal'])} normal rows, {len(data['failures'])} broken "
          f"reps, {len(data['seqs'])} sequences; check {data['none_check']}", flush=True)
    train_log = []
    all_scores = run_all(data, e1b_params, train_log)
    st, tried, rows, best = ladder(all_scores, e1b_params)
    key = next(g for g, s in st.items() if s is best)
    print(f"chosen: {best['step']}", flush=True)
    plain, conf, tests, mapping, aim_met = mapping_for(best["scores"])
    t = tests[mapping]
    explog.log_run("E-6 confidence mapping (phase 9)", data=f"cross-fitted confidence of {key}", inputs="score",
                   settings=f"{mapping:.0%} of normal reps at confidence <= {SM.ALERT_CONF}",
                   cv_score=f"false alarms {SM.rate(t['normal'])} sessions",
                   per_dataset=f"fires on failures {SM.rate(t['failure'])}; on other exercises {SM.rate(t['other'])}",
                   notes=f"app rule: >= {SM.ALERT_SHARE:.0%} of {SM.SESSION}-rep sessions at confidence <= "
                         f"{SM.ALERT_CONF}")
    saved = save_final(best, key, data, e1b_params, mapping)
    report(data, st, tried, rows, best, key, plain, conf, tests, mapping, aim_met, train_log, saved, time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.1f} min; report: {D.REPORTS / 'phase9_confidence_advanced.md'}")


if __name__ == "__main__":
    main()
