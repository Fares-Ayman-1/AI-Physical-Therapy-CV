"""Phase 9, part 2 (MODEL F1, MOVEMENT PHASES): rest / going / hold / returning for every frame.

    python -m models.phases.phases

Guide: docs/models/06_phases_and_timing.md, F1. No dataset labels phases, so the labels come from rules on the
exercise's main angle (models/phases/labels.py). The networks (models/phases/framenets.py) look only at past
frames, so they can run live, and are trained with strong noise so that they stay stable where the rules
flicker.

Reps: every rep of the 6 app exercises of the training people (both camera views; the test people wait for
phase 10). Person-grouped 5 folds; in each, one training fold holds the early-stopping people.

Two tests on the validation people:
  clean  the rep as recorded; the rule labels are the reference (the rules themselves score 100 % here)
  noisy  the same rep with phone-like noise (4 degrees on every angle in every frame, 10 % of the frames lost);
         the reference stays the rule labels of the CLEAN rep. The rules are run on the noisy angle (F1-0).
The honest test, the 50 hand-labelled reps of the guide, needs the team's labels (see the report).

Ladder (noisy test, frame accuracy; a step is kept with a higher mean that wins in at least 4 of 5 folds):
  F1-0 the rules on the noisy angle   F1-1 causal TCN   F1-2 one-direction GRU

Writes models/reports/phase9_phases.md, the experiment-log rows F1-*, and the chosen network trained on all
training people in models/artifacts/phases/ (not in git).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import zlib

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score

from models.common import cv, explog
from models.common import data as D
from models.common.report import md_table, write
from models.deep import sequences as SQ

from . import framenets as FN
from . import labels as LB

OUT = D.ARTIFACTS / "phases"
APP = list(D.APP_EXERCISES)
SEED = 20261128
ARCHS = {"F1-1": ("tcn", "F1-1 causal TCN"), "F1-2": ("gru", "F1-2 one-direction GRU")}


# ---------------------------------------------------------------- data
def build() -> tuple[pd.DataFrame, list[dict]]:
    r = D.recognition_table()
    r = r[(r.split == "train") & r.family.isin(APP)].reset_index(drop=True)
    seqs = SQ.load(set(r.rec_id), sorted(r.dataset.unique()))
    items, keep = [], []
    for i, row in enumerate(r.itertuples()):
        x = seqs[row.rec_id]
        lab, c = LB.labels_for(x, row.family)
        if lab is None:
            continue
        keep.append(i)
        items.append({"rec_id": row.rec_id, "x": x, "y": lab, "channel": c, "family": row.family,
                      "fold": int(row.fold), "cond": np.eye(len(APP), dtype=np.float32)[APP.index(row.family)]})
    rows = r.iloc[keep].reset_index(drop=True)
    return r.assign(labelled=r.index.isin(keep)), rows, items


def noisy_copy(it: dict) -> np.ndarray:
    return FN.phone_noise(it["x"], np.random.default_rng([SEED, zlib.crc32(it["rec_id"].encode())]))


# ---------------------------------------------------------------- measuring
def measure(true: list[np.ndarray], pred: list[np.ndarray]) -> dict:
    t, p = np.concatenate(true), np.concatenate(pred)
    errs = np.array([[abs(a - b) for a, b in zip(LB.borders(ti), LB.borders(pi), strict=True)]
                     for ti, pi in zip(true, pred, strict=True)], dtype=np.float64) / LB.FPS * 1000
    ch = np.array([LB.changes(pi) for pi in pred])
    ch_true = np.array([LB.changes(ti) for ti in true])
    return {"accuracy": float((t == p).mean()),
            "macro_f1": float(f1_score(t, p, labels=range(4), average="macro", zero_division=0)),
            "start_ms": float(np.nanmedian(errs[:, 0])), "peak_ms": float(np.nanmedian(errs[:, 1])),
            "end_ms": float(np.nanmedian(errs[:, 2])), "changes": float(ch.mean()),
            "clean_share": float((ch <= ch_true).mean())}


def rules_on(x_noisy: np.ndarray, channel: int) -> np.ndarray:
    lab = LB.rule_labels(x_noisy[:, channel])
    return lab if lab is not None else np.zeros(len(x_noisy), dtype=np.int64)


def run(items: list[dict], log: list) -> pd.DataFrame:
    """One row per (fold, method, test) with the measures, plus the per-rep predictions for the report."""
    rows, preds = [], {}
    for k in range(cv.N_FOLDS):
        t0 = time.time()
        inner = (k + 1) % cv.N_FOLDS
        fit = [it for it in items if it["fold"] not in (k, inner)]
        es = [it for it in items if it["fold"] == inner]
        val = [it for it in items if it["fold"] == k]
        noisy = [noisy_copy(it) for it in val]
        true = [it["y"] for it in val]
        rule = [rules_on(xn, it["channel"]) for xn, it in zip(noisy, val, strict=True)]
        rows.append({"fold": k, "step": "F1-0", "test": "noisy"} | measure(true, rule))
        rows.append({"fold": k, "step": "F1-0", "test": "clean"} | measure(true, true))
        rows.append({"fold": k, "step": "rule labels", "test": "clean"} | {"changes": float(np.mean(
            [LB.changes(y) for y in true]))})
        preds[("F1-0", k)] = rule
        for step, (arch, _) in ARCHS.items():
            model, scaler, hist = FN.train(arch, "multiclass", 4, fit, es, seed=0)
            log.append({"fold": k, "model": arch, **hist})
            for test, xs in (("clean", [it["x"] for it in val]), ("noisy", noisy)):
                p = [q.argmax(axis=1) for q in FN.predict(model, scaler, xs, [it["cond"] for it in val], "multiclass")]
                rows.append({"fold": k, "step": step, "test": test} | measure(true, p))
                if test == "noisy":
                    preds[(step, k)] = p
            del model
            torch.cuda.empty_cache()
        print(f"  fold {k} done in {(time.time() - t0) / 60:.1f} min", flush=True)
    return pd.DataFrame(rows), preds


def per_family(items, preds, step) -> pd.DataFrame:
    out = []
    for fam in APP:
        true, pred = [], []
        for k in range(cv.N_FOLDS):
            val = [it for it in items if it["fold"] == k]
            for it, p in zip(val, preds[(step, k)], strict=True):
                if it["family"] == fam:
                    true.append(it["y"])
                    pred.append(p)
        if true:
            m = measure(true, pred)
            out.append({"exercise": fam, "reps": len(true), "accuracy": round(m["accuracy"], 3),
                        "macro F1": round(m["macro_f1"], 3), "start (ms)": round(m["start_ms"]),
                        "peak (ms)": round(m["peak_ms"]), "end (ms)": round(m["end_ms"]),
                        "changes per rep": round(m["changes"], 2)})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- report
NAMES = {"F1-0": "F1-0 the rules", "F1-1": "F1-1 causal TCN", "F1-2": "F1-2 one-direction GRU"}


def text(v: pd.Series, d: int = 3) -> str:
    return f"{v.mean():.{d}f} ± {v.std(ddof=0):.{d}f}"


def summary(res: pd.DataFrame, test: str) -> pd.DataFrame:
    out = []
    for step in ("F1-0", "F1-1", "F1-2"):
        g = res[(res.step == step) & (res.test == test)]
        out.append({"step": NAMES[step], "frame accuracy": text(g.accuracy), "macro F1": text(g.macro_f1),
                    "start (ms, median)": f"{g.start_ms.mean():.0f}", "peak (ms)": f"{g.peak_ms.mean():.0f}",
                    "end (ms)": f"{g.end_ms.mean():.0f}", "changes per rep": f"{g.changes.mean():.2f}",
                    "reps with no extra changes": f"{g.clean_share.mean():.0%}"})
    return pd.DataFrame(out)


def label_counts(table: pd.DataFrame, items: list[dict]) -> pd.DataFrame:
    y = pd.DataFrame([{"family": it["family"], **{p: float((it["y"] == i).mean()) for i, p in enumerate(LB.PHASES)},
                       "changes": LB.changes(it["y"])} for it in items])
    g = y.groupby("family").mean().round(2)
    n = table.groupby("family").agg(reps=("rec_id", "size"), labelled=("labelled", "sum"))
    return n.join(g).reset_index().rename(columns={"family": "exercise", "changes": "changes per rep"})


def report(table, items, res, preds, ladder_rows, best, log, saved, seconds):
    ref = res[res.step == "rule labels"].changes.mean()
    md = ["# Phase 9, part 2 (MODEL F1, MOVEMENT PHASES) report", "",
          f"Made by `python -m models.phases.phases` in {seconds / 60:.0f} minutes.", "",
          "Every frame of a rep gets one of 4 phases: rest, going (towards the peak), hold, returning. No dataset "
          "labels phases, so the labels are made by rules on the exercise's main angle (`models/phases/labels.py`: "
          f"knee, hip, shoulder or elbow as in the app's rules; the side that moves more; smoothed over {LB.SMOOTH} "
          f"frames; rest / hold = within {LB.NEAR:.0%} of the start / peak and slower than {LB.SLOW} x the range per "
          f"second). Reps whose main angle moves less than {LB.MIN_RANGE:.0f} degrees get no labels.", "",
          md_table(label_counts(table, items)), "",
          "Share of frames per phase, and how often the phase changes per rep in the rule labels "
          "(rest-going-hold-returning-rest = 4).", "",
          "## The tests", "",
          "Person-grouped 5 folds of the training people; one training fold holds the early-stopping people. "
          "Both networks look only at past frames (they could run live); they are trained on the rule labels with "
          "strong noise (0-6 degrees on the angles, lost frames, a hidden angle, tempo 0.8-1.2x).", "",
          "- **clean**: the rep as recorded, against the rule labels (the rules score 100 % by definition).",
          f"- **noisy**: the same rep with phone-like noise ({FN.TEST_NOISE_DEG:.0f} degrees on every angle in every "
          f"frame, {FN.TEST_DROP:.0%} of the frames lost, speeds computed again), still against the rule labels of "
          "the clean rep. The rules are run on the noisy angle.", "",
          "The networks were trained with the same kind of noise, so the noisy test favours them; the 50 "
          "hand-labelled reps (below) are the honest test.", "",
          "Borders: when the movement starts, when the peak is reached and when the movement ends, as the median "
          f"error in milliseconds. The rule labels change phase {ref:.2f} times per rep on average.", "",
          "## Noisy test (the ladder)", "", md_table(summary(res, "noisy")), "",
          md_table(pd.DataFrame(ladder_rows)), "",
          f"**Chosen: {NAMES[best]}.**", "",
          "## Clean test", "", md_table(summary(res, "clean")), "",
          "The networks do not see the future, the rules do (they know where the peak of the whole rep is), so on "
          "clean reps the networks cannot match the rule labels exactly.", "",
          f"## Per exercise ({NAMES[best]}, noisy test)", "", md_table(per_family(items, preds, best)), "",
          "## Training", "", md_table(pd.DataFrame(log)), "",
          "## What this means", "",
          "- The comparison favours the rules: they read the whole finished rep (they know where its peak is), the "
          "networks see only past frames, as a live engine must. A rule that also decides without the future was "
          "not built, so this phase does not say whether a network beats a live rule.",
          "- With noise, the networks change phase about as often as the rules (see the table), so the strong "
          "training noise did not make them steadier on these reps.",
          "- For finished reps (the session report, tempo per phase) the rules are free and the best here. A live "
          "per-frame phase is not ready; the hand-labelled reps and the team's phone videos decide it.", "",
          "## What is saved", "",
          (f"{NAMES[best]} trained on all training people (early stopping on fold 0) in "
           "`models/artifacts/phases/model_f1.pt` (not in git)." if saved else
           "Nothing: the rules stay the phase labeller."), "",
          "## Not done here", "",
          "- **The 50 hand-labelled reps** (guide 06, F1): someone of the team marks the 3 borders of 50 reps by "
          "hand; then frame accuracy and border errors are measured against those labels, for the rules and the "
          "networks. This is the honest test and needs the team's time.",
          "- Phone videos of the team (noisy data that is really noisy): phase 10.",
          "- A stream that is not cut into reps (the live engine): the networks were trained on cut reps.", ""]
    write("phase9_phases", md)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    explog.drop_steps(("F1-",))
    table, rows, items = build()
    print(f"data ready in {time.time() - t0:.0f} s: {len(items)} of {len(table)} reps labelled", flush=True)
    log = []
    res, preds = run(items, log)
    noisy = res[res.test == "noisy"]
    folds = {s: noisy[noisy.step == s].set_index("fold").accuracy for s in ("F1-0", "F1-1", "F1-2")}
    best = "F1-0"
    ladder_rows = [{"step": NAMES["F1-0"], "noisy frame accuracy": text(folds["F1-0"]), "verdict": "the baseline"}]
    for step in ("F1-0", "F1-1", "F1-2"):
        g = noisy[noisy.step == step]
        verdict = "the baseline"
        if step != "F1-0":
            ok, why = cv.beats_on(folds[step], folds[best])
            verdict = ("kept" if ok else "not kept") + f" vs {best}: {why}"
            ladder_rows.append({"step": NAMES[step], "noisy frame accuracy": text(folds[step]), "verdict": verdict})
            if ok:
                best = step
        explog.log_run(NAMES[step], data=f"{len(items)} reps of the 6 app exercises (training people), rule labels",
                       inputs="the main angle" if step == "F1-0" else "32 frame channels + exercise, past frames only",
                       settings=json.dumps({} if step == "F1-0" else {"arch": ARCHS[step][0]}),
                       cv_score=f"noisy frame accuracy {text(g.accuracy)}",
                       per_dataset=f"macro F1 {text(g.macro_f1)}; changes per rep {g.changes.mean():.2f}",
                       notes=verdict)
    print(f"chosen: {NAMES[best]}", flush=True)
    saved = False
    if best != "F1-0":
        fit = [it for it in items if it["fold"] != 0]
        es = [it for it in items if it["fold"] == 0]
        model, scaler, hist = FN.train(ARCHS[best][0], "multiclass", 4, fit, es, seed=0)
        OUT.mkdir(parents=True, exist_ok=True)
        torch.save({"arch": ARCHS[best][0], "state": model.state_dict(), "mean": scaler.mean, "std": scaler.std,
                    "exercises": APP, "phases": LB.PHASES, "history": hist}, OUT / "model_f1.pt")
        saved = True
    report(table, items, res, preds, ladder_rows, best, log, saved, time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.1f} min; report: {D.REPORTS / 'phase9_phases.md'}")


if __name__ == "__main__":
    main()
