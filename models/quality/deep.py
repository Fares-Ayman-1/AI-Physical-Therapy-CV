"""Phase 4 (model A): deep models on the frame sequences, the ensemble with the classic model, calibration and
one decision threshold per app exercise.

    python -m models.quality.deep                  (tuning on the GPU if there is one)
    python -m models.quality.deep --trials-scale 0.1 / --reuse-tuning

Steps (docs/models/01_rep_quality.md, steps 3 and 5):
  A-3a  1D-CNN (TCN) on the whole repetition resampled to 64 frames x 32 channels, + duration, exercise, camera
  A-3b  bidirectional GRU with attention, same inputs
        each tuned with Optuna (one seed per trial), then the 5 folds with 3 seeds averaged
  A-5a  ensemble: the phase 2 model (A-2d) and the best deep model, probabilities averaged
  A-5b  calibration of the chosen probabilities: isotonic or sigmoid, cross-fitted (Brier score, ECE)
  A-5c  one decision threshold per app exercise, cross-fitted (F1 at 0.5 against F1 at the thresholds)
The deep models are compared with the phase 2 model by the ladder rule (models.common.cv.beats).

Output: models/reports/phase4_quality_deep.md (+ figures), rows A-3a ... A-5c in models/experiment_log.csv,
models/artifacts/quality_deep/ (tuning trials, the chosen deep model on all training people, calibration map
and thresholds).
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

from models.common import calibrate as K
from models.common import cv, explog
from models.common import data as D
from models.common import metrics as M
from models.common.report import md_table, write
from models.deep import augment as AUG
from models.deep import nets
from models.deep import sequences as S
from models.deep import steps as ST
from models.deep import train as TR

METRIC = "f1"
TRIALS = {"tcn": 15, "gru": 12}
OUT = D.ARTIFACTS / "quality_deep"
FIGURES = D.REPORTS / "figures"
PHASE2_OOF = D.ARTIFACTS / "oof" / "a_2d_shared___per_exercise.pkl"
SETUP = TR.Setup(task="binary", mode="whole", target="incorrect",
                 categorical={"family": list(D.FAMILIES), "cam": ["front", "side", "unknown"]}, use_duration=True,
                 aug=AUG.AugConfig(crop=0.10, tempo=0.10, jitter=0.3, noise=0.05, hide_p=0.3, mirror_p=0.0))
REUSE = {"on": False}


def score(val, p):
    return M.binary(val.incorrect, p)[METRIC]


def log_step(s: dict, notes: str, inputs="64 frames x 32 channels + duration, exercise, camera"):
    r = s["result"]
    explog.log_run(s["step"], data="rep_labelled, all datasets; trained on all views, measured on the app view",
                   inputs=inputs, settings=json.dumps(s.get("params", {}), default=str),
                   cv_score=f"F1 {M.mean_sd(r.score('f1'))}; PR-AUC {M.mean_sd(r.score('pr_auc'))}; "
                            f"bal. acc. {M.mean_sd(r.score('bal_acc'))}",
                   per_dataset=explog.per_dataset_text(r, "f1"), notes=notes)


def ladder_row(name: str, r: cv.CVResult, verdict: str) -> dict:
    return {"step": name, "F1": M.mean_sd(r.score("f1")), "precision": M.mean_sd(r.score("precision")),
            "recall": M.mean_sd(r.score("recall")), "PR-AUC": M.mean_sd(r.score("pr_auc")),
            "balanced accuracy": M.mean_sd(r.score("bal_acc")), "Brier": M.mean_sd(r.score("brier")),
            "verdict": verdict}


def per_group(res: cv.CVResult, by: str) -> pd.DataFrame:
    out = None
    for m in ("f1", "precision", "recall", "pr_auc", "bal_acc"):
        s = res.summary(m, by=by)
        out = s if out is None else out.merge(s.drop(columns="n"), on="group")
    return out


def calibration_figure(raw: pd.DataFrame, cal: pd.DataFrame, path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(5, 5))
    bins = np.linspace(0, 1, 11)
    for o, name, colour in ((raw, "before", "#E9A25A"), (cal, "after", "#2F5E9E")):
        idx = np.clip(np.digitize(o.p, bins[1:-1]), 0, 9)
        xs = [o.p[idx == b].mean() for b in range(10) if (idx == b).any()]
        ys = [o.y[idx == b].mean() for b in range(10) if (idx == b).any()]
        ax.plot(xs, ys, "o-", color=colour, label=f"{name} calibration")
    ax.plot([0, 1], [0, 1], "--", color="#888888", label="perfect")
    ax.set_xlabel("predicted P(incorrect)")
    ax.set_ylabel("share really incorrect")
    ax.set_title("Model A: calibration (out-of-fold)")
    ax.legend()
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def threshold_step(cal: pd.DataFrame, calibrator) -> tuple[dict, pd.DataFrame, cv.CVResult]:
    """A-5c: per exercise, its own threshold only where it beats the model's own cut (cross-fitted)."""
    base_t = float(calibrator(np.array([0.5]))[0])
    th, chosen, rows = K.choose_thresholds(cal, base_t)
    order = {f: i for i, f in enumerate(D.FAMILIES)}
    table = pd.DataFrame(sorted(rows, key=lambda r: order[r["family"]])).rename(columns={"family": "exercise"})
    return th, table, cv.from_oof("A-5c thresholds", "binary", K.as_half(chosen))


def save_final(arch: str, params: dict, a: pd.DataFrame, seqs: dict, calibrator, th: dict, use_deep: bool) -> dict:
    """The deep model fitted on all training people (3 seeds; fold 0 holds the early-stopping people)."""
    OUT.mkdir(parents=True, exist_ok=True)
    info = {"arch": arch, "params": params, "seeds": list(ST.SEEDS), "in_ensemble": use_deep}
    prep, models, hist = TR.fit_models(arch, params, SETUP, seqs, a[a.split == "train"], ST.SEEDS)
    torch.save({"arch": arch, "params": params, "states": [m.state_dict() for m in models],
                "scaler_mean": prep.scaler.mean, "scaler_std": prep.scaler.std, "duration": prep.dur,
                "categorical": SETUP.categorical, "frames": AUG.OUT_A, "channels": S.N_CHANNELS},
               OUT / "model_a_deep.pt")
    joblib.dump({"calibrator": calibrator, "thresholds": th}, OUT / "calibration.joblib")
    info.update({"parameters": nets.n_parameters(models[0]), "best_epochs": [h["best_epoch"] for h in hist],
                 "thresholds": th})
    (OUT / "final.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trials-scale", type=float, default=1.0)
    ap.add_argument("--reuse-tuning", action="store_true")
    args = ap.parse_args()
    REUSE["on"] = args.reuse_tuning
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    n = {k: max(1, round(v * args.trials_scale)) for k, v in TRIALS.items()}
    t0 = time.time()
    explog.drop_steps(("A-3", "A-5"))
    a = D.quality_table()
    seqs = S.load(set(a.rec_id), sorted(a.dataset.unique()))
    print(f"device: {TR.device()}; {len(seqs)} sequences ready in {time.time() - t0:.0f} s", flush=True)

    phase2 = {"step": "A-2d phase 2 (LightGBM + per-exercise)", "result": cv.from_oof(
        "A-2d phase 2", "binary", pd.read_pickle(PHASE2_OOF))}
    steps, verdicts, best = [], {}, phase2
    for step, arch in (("A-3a 1D-CNN (TCN)", "tcn"), ("A-3b bidirectional GRU", "gru")):
        print(f"{step} ...", flush=True)
        s = ST.run(step, arch, a, SETUP, seqs, n[arch], OUT, score, METRIC, task="binary", reuse=REUSE["on"])
        ok, why = cv.beats(s["result"], best["result"], METRIC)
        verdicts[step] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
        log_step(s, verdicts[step] + f"; {s['trials']} trials ({s['pruned']} pruned); 3 seeds averaged")
        steps.append(s)
        if ok:
            best = s
        print(f"  {verdicts[step]}", flush=True)
    deep = max(steps, key=lambda s: s["result"].mean(METRIC))

    # A-5a ensemble of the phase 2 model and the best deep model
    ens_oof = K.blend([phase2["result"].oof, deep["result"].oof], [1, 1])
    ens = {"step": "A-5a ensemble (phase 2 + " + ST.NAMES[deep["kind"]] + ")",
           "result": cv.from_oof("A-5a ensemble", "binary", ens_oof)}
    ok, why = cv.beats(ens["result"], best["result"], METRIC)
    verdicts[ens["step"]] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
    log_step(ens, verdicts[ens["step"]], inputs="average of the two models' probabilities")
    cv.save_oof(ens["result"])
    if ok:
        best = ens
    print(f"chosen before calibration: {best['step']}", flush=True)

    # A-5b calibration (cross-fitted), A-5c thresholds per exercise (cross-fitted)
    raw = best["result"].oof
    cal_rows, cals = [], {}
    for method in ("isotonic", "sigmoid"):
        c = K.cross_fit_binary(raw, method)
        cals[method] = c
        cal_rows.append({"probabilities": method, "Brier": f"{np.mean((c.p - c.y) ** 2):.4f}",
                         "ECE": f"{K.ece_binary(c.y, c.p):.4f}"})
    cal_rows.insert(0, {"probabilities": "not calibrated", "Brier": f"{np.mean((raw.p - raw.y) ** 2):.4f}",
                        "ECE": f"{K.ece_binary(raw.y, raw.p):.4f}"})
    method = min(cals, key=lambda m: np.mean((cals[m].p - cals[m].y) ** 2))
    cal = cals[method]
    calibrator = K.BinaryCalibrator(method).fit(raw.p.to_numpy(), raw.y.astype(int))
    th, th_table, at_t = threshold_step(cal, calibrator)
    explog.log_run("A-5b calibration", data="out-of-fold predictions of the chosen model", inputs="P(incorrect)",
                   settings=method,
                   cv_score=f"Brier {np.mean((cal.p - cal.y) ** 2):.4f}; ECE {K.ece_binary(cal.y, cal.p):.4f}",
                   per_dataset="", notes="cross-fitted: each fold calibrated on the other folds")
    explog.log_run("A-5c thresholds per exercise", data="calibrated out-of-fold predictions", inputs="P(incorrect)",
                   settings=json.dumps(th), cv_score=f"F1 {M.mean_sd(at_t.score('f1'))}",
                   per_dataset=explog.per_dataset_text(at_t, "f1"),
                   notes="own threshold only where it beats the model's cut, cross-fitted")
    calibration_figure(raw, cal, FIGURES / "phase4_quality_calibration.png")

    final = save_final(deep["kind"], deep["params"], a, seqs, calibrator, th, best is ens)
    report(phase2, steps, verdicts, ens, best, cal_rows, method, th_table, at_t, final, deep, time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.0f} min; report: {D.REPORTS / 'phase4_quality_deep.md'}")


def report(phase2, steps, verdicts, ens, best, cal_rows, method, th_table, at_t, final, deep, seconds):
    ladder = pd.DataFrame([ladder_row(phase2["step"], phase2["result"], "the model to beat (phase 2)")]
                          + [ladder_row(s["step"], s["result"], verdicts[s["step"]]) for s in steps]
                          + [ladder_row(ens["step"], ens["result"], verdicts[ens["step"]])])
    training = pd.DataFrame([{"model": s["step"], "settings": json.dumps(s["params"], default=str),
                              "best epoch (median of folds x seeds)": ST.median_epoch(s["history"]),
                              "trials": f"{s['trials']} ({s['pruned']} pruned)"} for s in steps])
    md = ["# Phase 4 (MODEL A, DEEP MODELS, ENSEMBLE, CALIBRATION) report", "",
          f"Made by `python -m models.quality.deep` in {seconds / 60:.0f} minutes on {TR.device()}.", "",
          "The deep models read the whole repetition resampled to 64 frames: 8 joint angles, 8 trunk and body-line "
          "values, the 8 angle speeds and 8 \"angle not visible\" masks, plus the duration, the exercise and the "
          "camera view. They train on 3 of the 4 training folds and stop early on the 4th (other people); every "
          "number below is measured on the 5th, as before, with the 3 seeds' probabilities averaged.", "",
          "## The ladder", "", md_table(ladder), "",
          f"**Chosen: {best['step']}.**", "",
          "## Per dataset (chosen model, threshold 0.5)", "", md_table(per_group(best["result"], "dataset")), "",
          "## Per app exercise (chosen model, threshold 0.5)", "", md_table(per_group(best["result"], "family")), "",
          "## Calibration", "",
          "The quality score shown to a therapist is 100 x (1 - P(incorrect)), so P must mean what it says. Each "
          "fold's probabilities were calibrated on the other folds:", "", md_table(pd.DataFrame(cal_rows)), "",
          f"**Chosen: {method}** (lowest Brier score).", "",
          "![calibration](figures/phase4_quality_calibration.png)", "",
          "## One threshold per exercise", "",
          "A repetition counts as incorrect when its calibrated P(incorrect) reaches its exercise's threshold. The "
          "model's own cut (0.5 before calibration; the class-balanced training already puts it in a good place) is "
          "the default. An exercise gets its own threshold (best F1 on a 0.10-0.90 grid) only if, chosen on 4 folds "
          "and tried on the 5th, it beats the model's cut on that exercise (higher mean, better in at least 80 % of "
          "the folds): thresholds chosen on few people often do not carry over to new ones.", "",
          md_table(th_table), "",
          f"Overall with these thresholds: F1 **{M.mean_sd(at_t.score('f1'))}** (cross-fitted).", "",
          "## Per dataset at the thresholds", "", md_table(per_group(at_t, "dataset")), "",
          "## The deep models", "", md_table(training), "",
          f"The chosen deep model ({ST.NAMES[deep['kind']]}, {final['parameters']:,} parameters) was fitted on all "
          f"training people with 3 seeds (best epochs {final['best_epochs']}) and saved with the calibration map and "
          "the thresholds in `models/artifacts/quality_deep/` (not in git). "
          + ("It is part of the chosen ensemble." if final["in_ensemble"] else
             "It is **not** part of the chosen model; it is kept for phase 6 (pre-training) and the report."), "",
          "The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test on "
          "the test people (phase 10) gives the honest number.", ""]
    write("phase4_quality_deep", md)


if __name__ == "__main__":
    main()
