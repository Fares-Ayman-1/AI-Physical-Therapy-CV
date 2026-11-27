"""Phase 9, part 3 (MODEL F2, MISTAKE TIMING, research): when does the mistake happen inside a KERAAL rep?

    python -m models.phases.timing

Guide: docs/models/06_phases_and_timing.md, F2. KERAAL's groups 1A and 2A give the start and end (seconds) of the
error in a rep (`error_spans_raw`). Frames inside a span are 1, the rest 0; correct reps of the same people are
all 0. Reps on which the two annotators disagree about the code still have a span; they are used too. Only the
training people (phase 10 keeps the test people).

Leave-one-person-out (the people of 1A/2A in the training split). Steps:
  F2-0a  the whole rep is the mistake (a rep known to be incorrect)
  F2-0b  the average span of the exercise: the mean start and end, as shares of the rep, of the other people's
         incorrect reps
  F2-1   the causal TCN of F1 (models/phases/framenets.py) with 1 output per frame, the exercise as input;
         early stopping on 20 % of the training reps (stratified by having a span); 3 seeds averaged
The app's rules cannot be the baseline here (guide 06: "for app codes only"; KERAAL's codes are not app codes).

Measured on the incorrect reps: frame F1 (all frames pooled), the overlap of the predicted and true mistake
frames (intersection over union, mean per rep), and the error of the start time; on the correct reps, how often
F2-1 marks at least 0.5 s as a mistake. A research result (77 reps with timing in all of KERAAL).

Writes models/reports/phase9_timing.md and the experiment-log rows F2-*. Nothing is saved for the app.
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np
import pandas as pd
import torch
from sklearn.model_selection import train_test_split

from models.common import explog
from models.common import data as D
from models.common.report import md_table, write
from models.deep import sequences as SQ
from models.mistakes import table as TB

from . import framenets as FN

FPS = 30
EXERCISES = list(TB.EXERCISES)
SEEDS = (0, 1, 2)
ES_SHARE = 0.2
THRESHOLD = 0.5
MIN_ALARM_S = 0.5
NAMES = {"F2-0a": "F2-0a whole rep", "F2-0b": "F2-0b average span of the exercise", "F2-1": "F2-1 causal TCN"}


# ---------------------------------------------------------------- data
def spans_of(raw) -> list | None:
    return json.loads(raw) if isinstance(raw, str) else None


def frame_labels(spans: list, n: int) -> np.ndarray:
    t = np.arange(n) / FPS
    y = np.zeros(n)
    for a, b in spans:
        y[(t >= a) & (t <= b)] = 1.0
    return y


def build() -> tuple[pd.DataFrame, list[dict]]:
    k = TB.prepare(D.quality_table())
    k = k[(k.split == "train") & k.group.isin(TB.DECODED)].copy()
    k["spans"] = k.error_spans_raw.map(spans_of)
    incorrect = k.spans.map(lambda s: bool(s)) & (k.correct == 0)
    correct = (k.correct == 1) & (k.error_status == "not_applicable")
    k = k[incorrect | correct].reset_index(drop=True)
    k["has_span"] = k.correct == 0
    seqs = SQ.load(set(k.rec_id), ["keraal"])
    items = []
    for row in k.itertuples():
        x = seqs[row.rec_id]
        spans = row.spans if row.has_span else []
        items.append({"rec_id": row.rec_id, "subject": row.subject, "exercise": row.exercise, "x": x,
                      "y": frame_labels(spans, len(x)), "spans": spans, "has_span": bool(row.has_span),
                      "cond": np.eye(len(EXERCISES), dtype=np.float32)[EXERCISES.index(row.exercise)]})
    return k, items


# ---------------------------------------------------------------- steps
def average_span(train: list[dict], it: dict) -> np.ndarray:
    same = [t for t in train if t["has_span"] and t["exercise"] == it["exercise"]] or [t for t in train
                                                                                      if t["has_span"]]
    starts = [min(a for a, _ in t["spans"]) / (len(t["x"]) / FPS) for t in same]
    ends = [max(b for _, b in t["spans"]) / (len(t["x"]) / FPS) for t in same]
    n = len(it["x"])
    f = np.arange(n) / n
    return ((f >= np.mean(starts)) & (f <= np.mean(ends))).astype(float)


def tcn_fit_predict(train: list[dict], val: list[dict], log: list) -> list[np.ndarray]:
    fit, es = train_test_split(train, test_size=ES_SHARE, stratify=[t["has_span"] for t in train], random_state=0)
    out = []
    for seed in SEEDS:
        model, scaler, hist = FN.train("tcn", "binary", 1, fit, es, seed=seed, max_epochs=80, patience=10)
        log.append(hist)
        out.append(FN.predict(model, scaler, [v["x"] for v in val], [v["cond"] for v in val], "binary"))
        del model
        torch.cuda.empty_cache()
    return [np.mean([o[i] for o in out], axis=0) for i in range(len(val))]


def run(items: list[dict], log: list) -> dict[str, list]:
    """Per step: one probability (or 0/1) series per item, from leave-one-person-out."""
    pred = {s: [None] * len(items) for s in NAMES}
    people = sorted({it["subject"] for it in items})
    for p in people:
        t0 = time.time()
        idx = [i for i, it in enumerate(items) if it["subject"] == p]
        train = [it for it in items if it["subject"] != p]
        val = [items[i] for i in idx]
        tcn = tcn_fit_predict(train, val, log)
        for j, i in enumerate(idx):
            pred["F2-0a"][i] = np.ones(len(items[i]["x"]))
            pred["F2-0b"][i] = average_span(train, items[i])
            pred["F2-1"][i] = tcn[j]
        print(f"  {p} ({len(idx)} reps) done in {(time.time() - t0) / 60:.1f} min", flush=True)
    return pred


# ---------------------------------------------------------------- measuring
def iou(t: np.ndarray, p: np.ndarray) -> float:
    union = np.logical_or(t, p).sum()
    return float(np.logical_and(t, p).sum() / union) if union else 1.0


def start_error(t: np.ndarray, p: np.ndarray) -> float:
    a, b = np.flatnonzero(t), np.flatnonzero(p)
    return abs(a[0] - b[0]) / FPS if len(a) and len(b) else np.nan


def frame_f1(t: np.ndarray, p: np.ndarray) -> float:
    tp = np.logical_and(t, p).sum()
    return float(2 * tp / (t.sum() + p.sum())) if (t.sum() + p.sum()) else np.nan


def measures(items: list[dict], preds: list[np.ndarray], sel=None) -> dict:
    sel = sel or (lambda it: True)
    inc = [(it["y"] > 0, p >= THRESHOLD) for it, p in zip(items, preds, strict=True) if it["has_span"] and sel(it)]
    cor = [p >= THRESHOLD for it, p in zip(items, preds, strict=True) if not it["has_span"] and sel(it)]
    if not inc:
        return {}
    t_all, p_all = np.concatenate([a for a, _ in inc]), np.concatenate([b for _, b in inc])
    return {"incorrect reps": len(inc), "frame F1": frame_f1(t_all, p_all),
            "IoU (mean per rep)": float(np.mean([iou(a, b) for a, b in inc])),
            "start error (s, median)": float(np.nanmedian([start_error(a, b) for a, b in inc])),
            "reps with no mistake found": float(np.mean([not b.any() for _, b in inc])),
            "correct reps": len(cor),
            "correct reps marked >= 0.5 s": float(np.mean([b.sum() / FPS >= MIN_ALARM_S for b in cor])) if cor
            else np.nan}


def table(items, pred) -> pd.DataFrame:
    rows = []
    for s in NAMES:
        m = measures(items, pred[s])
        if s != "F2-1":
            m["correct reps marked >= 0.5 s"] = np.nan          # the baselines assume an incorrect rep
        rows.append({"step": NAMES[s]} | m)
    return pd.DataFrame(rows).round(3)


def by(items, pred, key: str) -> pd.DataFrame:
    rows = []
    for v in sorted({it[key] for it in items if it["has_span"]}):
        for s in NAMES:
            m = measures(items, pred[s], lambda it, v=v: it[key] == v)
            rows.append({key: v, "step": s, "incorrect reps": m["incorrect reps"],
                         "IoU": round(m["IoU (mean per rep)"], 3), "frame F1": round(m["frame F1"], 3),
                         "start error (s)": round(m["start error (s, median)"], 2)})
    return pd.DataFrame(rows)


def per_person_wins(items, pred) -> str:
    wins, people = 0, sorted({it["subject"] for it in items if it["has_span"]})
    best_base = max(("F2-0a", "F2-0b"), key=lambda s: measures(items, pred[s])["IoU (mean per rep)"])
    for p in people:
        a = measures(items, pred["F2-1"], lambda it, p=p: it["subject"] == p)["IoU (mean per rep)"]
        b = measures(items, pred[best_base], lambda it, p=p: it["subject"] == p)["IoU (mean per rep)"]
        wins += a > b
    return best_base, wins, len(people)


# ---------------------------------------------------------------- report
def report(k, items, pred, log, seconds):
    best_base, wins, n_people = per_person_wins(items, pred)
    tab = table(items, pred)
    spans = [b - a for it in items for a, b in it["spans"]]
    dur = [len(it["x"]) / FPS for it in items if it["has_span"]]
    counts = (k.groupby(["group", "exercise", "has_span"]).size().unstack(fill_value=0)
              .rename(columns={False: "correct reps", True: "incorrect reps with a span"}).reset_index())
    md = ["# Phase 9, part 3 (MODEL F2, MISTAKE TIMING, research) report", "",
          f"Made by `python -m models.phases.timing` in {seconds / 60:.0f} minutes.", "",
          "When does the mistake happen inside a rep? KERAAL's doctors marked the start and end of the error in the "
          "reps of groups 1A and 2A. Frames inside a span are \"mistake\", the rest not; the correct reps of the "
          "same people have no mistake frames. Training people only (the test people wait for phase 10).", "",
          md_table(counts), "",
          f"{sum(it['has_span'] for it in items)} incorrect reps from "
          f"{len({it['subject'] for it in items if it['has_span']})} people (reps of {np.median(dur):.0f} s median); "
          f"a span lasts {np.median(spans):.1f} s median ({np.min(spans):.1f}-{np.max(spans):.1f} s); "
          f"{sum(len(it['spans']) > 1 for it in items)} reps have more than one span. Reps on which the annotators "
          "disagree about the code are included (their span is given).", "",
          "## The steps", "",
          "- **F2-0a**: the whole rep is the mistake.",
          "- **F2-0b**: the average span of the exercise (the mean start and end, as shares of the rep, of the other "
          "people's incorrect reps).",
          "- **F2-1**: F1's causal TCN with one output per frame (it sees only the past 2 s), the exercise as input, "
          f"the same strong training noise; {len(SEEDS)} seeds averaged; a frame is a mistake when the probability "
          f"is at least {THRESHOLD}.", "",
          "The baselines need to know that the rep is incorrect; F2-1 does not (its rate on correct reps is "
          "shown). The app's rules cannot be the baseline: KERAAL's error codes are not app codes.", "",
          "## Results (leave-one-person-out, pooled)", "", md_table(tab), "",
          f"F2-1 has a higher overlap than {NAMES[best_base]} (the better baseline) for {wins} of the {n_people} "
          "people with spans.", "",
          "## Per exercise", "", md_table(by(items, pred, "exercise")), "",
          "## Per person", "", md_table(by(items, pred, "subject")), "",
          "## Training", "",
          f"{len(log)} networks (people x seeds); best epochs {min(h['best_epoch'] for h in log)}-"
          f"{max(h['best_epoch'] for h in log)} (median {int(np.median([h['best_epoch'] for h in log]))}).", "",
          "## What this means", "",
          f"- F2-1 overlaps the true span by {tab.iloc[2]['IoU (mean per rep)']:.2f} on average against "
          f"{tab.iloc[1]['IoU (mean per rep)']:.2f} for the average span of the exercise, and marks at least "
          f"{MIN_ALARM_S} s as a mistake in {tab.iloc[2]['correct reps marked >= 0.5 s']:.0%} of the correct reps: "
          "it has not learnt when the mistake happens. (With balanced class weights a probability of 0.5 is not a "
          "50 % chance; a threshold chosen on these same people would only be tuned on them.)",
          "- A research result, as the guide expects: with this few reps and people, the numbers mostly show how "
          "far the method is from being usable.",
          "- The timing model for the app is step 2 of the guide: model C2's network with a per-frame head, "
          "fine-tuned on the team's own reps with marked mistakes (about 100 for testing).", "",
          "## Not done here", "",
          "- F2-2 (needs the team's recordings, model C2).",
          "- The test people: phase 10.", ""]
    write("phase9_timing", md)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    explog.drop_steps(("F2-",))
    k, items = build()
    print(f"data ready in {time.time() - t0:.0f} s: {len(items)} reps, "
          f"{sum(it['has_span'] for it in items)} with a span", flush=True)
    log = []
    pred = run(items, log)
    tab = table(items, pred)
    for row in tab.to_dict("records"):
        step = next(s for s, n in NAMES.items() if n == row["step"])
        explog.log_run(row["step"], data="KERAAL 1A/2A training people: incorrect reps with spans + correct reps",
                       inputs="32 frame channels + exercise" if step == "F2-1" else "the rep's length",
                       settings=json.dumps({"threshold": THRESHOLD, "seeds": list(SEEDS)} if step == "F2-1" else {}),
                       cv_score=f"IoU {row['IoU (mean per rep)']:.3f}, frame F1 {row['frame F1']:.3f}",
                       per_dataset=f"start error {row['start error (s, median)']:.2f} s",
                       notes="leave-one-person-out; research")
    report(k, items, pred, log, time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.1f} min; report: {D.REPORTS / 'phase9_timing.md'}")


if __name__ == "__main__":
    main()
