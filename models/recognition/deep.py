"""Phase 4 (model B): deep models on 2-second windows, the ensemble with the classic model, and calibration.

    python -m models.recognition.deep                 (tuning on the GPU if there is one)
    python -m models.recognition.deep --trials-scale 0.1 / --reuse-tuning

Steps (docs/models/02_exercise_recognition.md, steps 3 and 5):
  B-3a  1D-CNN (TCN) on a 60-frame window x 32 channels (random windows while training, the centred one to measure)
  B-3b  bidirectional GRU with attention, same inputs
        each tuned with Optuna (one seed per trial), then the 5 folds with 3 seeds averaged; cross-entropy with
        every class weighing the same, label smoothing 0.05; augmentation: tempo 0.8-1.2x, uneven speed, noise,
        hidden joints and left/right mirror (the class does not depend on the side)
  B-5a  ensemble: the phase 3 model (B-2b LightGBM) and the best deep model, probabilities averaged
  B-5b  temperature scaling of the chosen probabilities, cross-fitted (log loss, ECE)

Output: models/reports/phase4_recognition_deep.md, rows B-3a ... B-5b in models/experiment_log.csv,
models/artifacts/recognition_deep/ (tuning trials, the deep model on all training people, the temperature).
"""
from __future__ import annotations

import argparse
import json
import sys
import time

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

METRIC = "macro_f1"
CLASSES = list(D.FAMILIES)
TRIALS = {"tcn": 12, "gru": 10}
OUT = D.ARTIFACTS / "recognition_deep"
PHASE3_OOF = D.ARTIFACTS / "oof" / "b_2b_lightgbm.pkl"
SETUP = TR.Setup(task="multiclass", mode="windows", target="family", classes=CLASSES, label_smoothing=0.05,
                 aug=AUG.AugConfig(tempo_windows=(0.8, 1.2), jitter=0.3, noise=0.05, hide_p=0.3, mirror_p=0.5))
REUSE = {"on": False}


def score(val, p):
    return M.multiclass(val.family, p, CLASSES)[METRIC]


def log_step(s: dict, notes: str, inputs="60-frame window x 32 channels"):
    r = s["result"]
    explog.log_run(s["step"], data="rep_unlabelled without look-alikes; measured on the centred window of the app view",
                   inputs=inputs, settings=json.dumps(s.get("params", {}), default=str),
                   cv_score=f"macro F1 {M.mean_sd(r.score('macro_f1'))}; accuracy {M.mean_sd(r.score('accuracy'))}",
                   per_dataset=explog.per_dataset_text(r, "macro_f1"), notes=notes)


def ladder_row(name: str, r: cv.CVResult, verdict: str) -> dict:
    return {"step": name, "macro F1": M.mean_sd(r.score("macro_f1")), "accuracy": M.mean_sd(r.score("accuracy")),
            "balanced accuracy": M.mean_sd(r.score("bal_acc")), "verdict": verdict}


def per_class(res: cv.CVResult) -> pd.DataFrame:
    return pd.DataFrame([{"class": c, "F1": M.mean_sd(res.score(f"f1_{c}"))} for c in CLASSES])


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
    explog.drop_steps(("B-3", "B-5"))
    b = D.recognition_table()
    t = b[~b.lookalike]
    seqs = S.load(set(t.rec_id), sorted(t.dataset.unique()))
    print(f"device: {TR.device()}; {len(seqs)} sequences ready in {time.time() - t0:.0f} s", flush=True)

    phase3 = {"step": "B-2b phase 3 (LightGBM)", "result": cv.from_oof(
        "B-2b phase 3", "multiclass", pd.read_pickle(PHASE3_OOF), CLASSES, groups=("dataset",))}
    steps, verdicts, best = [], {}, phase3
    for step, arch in (("B-3a 1D-CNN (TCN)", "tcn"), ("B-3b bidirectional GRU", "gru")):
        print(f"{step} ...", flush=True)
        s = ST.run(step, arch, t, SETUP, seqs, n[arch], OUT, score, METRIC, task="multiclass", classes=CLASSES,
                   groups=("dataset",), reuse=REUSE["on"])
        ok, why = cv.beats(s["result"], best["result"], METRIC)
        verdicts[step] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
        log_step(s, verdicts[step] + f"; {s['trials']} trials ({s['pruned']} pruned); 3 seeds averaged")
        steps.append(s)
        if ok:
            best = s
        print(f"  {verdicts[step]}", flush=True)
    deep = max(steps, key=lambda s: s["result"].mean(METRIC))

    ens_oof = K.blend([phase3["result"].oof, deep["result"].oof], [1, 1], CLASSES)
    ens = {"step": "B-5a ensemble (phase 3 + " + ST.NAMES[deep["kind"]] + ")",
           "result": cv.from_oof("B-5a ensemble", "multiclass", ens_oof, CLASSES, groups=("dataset",))}
    ok, why = cv.beats(ens["result"], best["result"], METRIC)
    verdicts[ens["step"]] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
    log_step(ens, verdicts[ens["step"]], inputs="average of the two models' probabilities")
    cv.save_oof(ens["result"])
    if ok:
        best = ens
    print(f"chosen before calibration: {best['step']}", flush=True)

    raw = best["result"].oof
    cal = K.cross_fit_temperature(raw, CLASSES)
    y_idx = raw.y.map({c: i for i, c in enumerate(CLASSES)}).to_numpy()
    temperature = K.fit_temperature(raw[[f"p_{c}" for c in CLASSES]].to_numpy(), y_idx)
    cal_rows = [{"probabilities": "not calibrated", "log loss": f"{K.nll_multi(raw, CLASSES):.4f}",
                 "ECE (top class)": f"{K.ece_multi(raw, CLASSES):.4f}"},
                {"probabilities": "temperature scaling", "log loss": f"{K.nll_multi(cal, CLASSES):.4f}",
                 "ECE (top class)": f"{K.ece_multi(cal, CLASSES):.4f}"}]
    explog.log_run("B-5b calibration", data="out-of-fold predictions of the chosen model", inputs="7 probabilities",
                   settings=f"temperature {temperature:.3f} (all folds)",
                   cv_score=f"log loss {K.nll_multi(cal, CLASSES):.4f}; ECE {K.ece_multi(cal, CLASSES):.4f}",
                   per_dataset="", notes="cross-fitted: each fold's temperature fitted on the other folds")

    OUT.mkdir(parents=True, exist_ok=True)
    prep, models, hist = TR.fit_models(deep["kind"], deep["params"], SETUP, seqs, t[t.split == "train"], ST.SEEDS)
    torch.save({"arch": deep["kind"], "params": deep["params"], "states": [m.state_dict() for m in models],
                "scaler_mean": prep.scaler.mean, "scaler_std": prep.scaler.std, "classes": CLASSES,
                "frames": AUG.WINDOW, "channels": S.N_CHANNELS, "temperature": temperature,
                "in_ensemble": best is ens}, OUT / "model_b_deep.pt")
    final = {"parameters": nets.n_parameters(models[0]), "best_epochs": [h["best_epoch"] for h in hist],
             "temperature": temperature, "in_ensemble": best is ens}
    (OUT / "final.json").write_text(json.dumps(final, indent=1), encoding="utf-8")
    report(phase3, steps, verdicts, ens, best, cal_rows, final, deep, time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.0f} min; report: {D.REPORTS / 'phase4_recognition_deep.md'}")


def report(phase3, steps, verdicts, ens, best, cal_rows, final, deep, seconds):
    ladder = pd.DataFrame([ladder_row(phase3["step"], phase3["result"], "the model to beat (phase 3)")]
                          + [ladder_row(s["step"], s["result"], verdicts[s["step"]]) for s in steps]
                          + [ladder_row(ens["step"], ens["result"], verdicts[ens["step"]])])
    training = pd.DataFrame([{"model": s["step"], "settings": json.dumps(s["params"], default=str),
                              "best epoch (median)": ST.median_epoch(s["history"]),
                              "trials": f"{s['trials']} ({s['pruned']} pruned)"} for s in steps])
    res = best["result"]
    per_ds = res.summary("macro_f1", by="dataset").merge(res.summary("accuracy", by="dataset").drop(columns="n"),
                                                         on="group")
    md = ["# Phase 4 (MODEL B, DEEP MODELS, ENSEMBLE, CALIBRATION) report", "",
          f"Made by `python -m models.recognition.deep` in {seconds / 60:.0f} minutes on {TR.device()}.", "",
          "The deep models read a 2-second window (60 frames at 30 fps) of 32 channels: 8 joint angles, 8 trunk and "
          "body-line values, the 8 angle speeds and 8 \"angle not visible\" masks. While training, every epoch takes "
          "a new random window of each repetition; to measure, the centred window, as in phase 3. They train on 3 of "
          "the 4 training folds and stop early on the 4th; the 3 seeds' probabilities are averaged.", "",
          "## The ladder", "", md_table(ladder), "",
          f"**Chosen: {best['step']}.**", "",
          "## Per class (chosen model)", "", md_table(per_class(res)), "",
          "## Per dataset (chosen model)", "", md_table(per_ds), "",
          "## Calibration", "",
          "The app takes a vote over the last 3 seconds, so the probabilities should mean what they say. Each fold's "
          "temperature was fitted on the other folds:", "", md_table(pd.DataFrame(cal_rows)), "",
          f"Temperature for the app (all folds): **{final['temperature']:.3f}** "
          "(above 1 = the model was too sure).", "",
          "## The deep models", "", md_table(training), "",
          f"The best deep model ({ST.NAMES[deep['kind']]}, {final['parameters']:,} parameters) was fitted on all "
          f"training people with 3 seeds (best epochs {final['best_epochs']}) and saved in "
          "`models/artifacts/recognition_deep/` (not in git). "
          + ("It is part of the chosen ensemble." if final["in_ensemble"] else
             "It is not part of the chosen model."), "",
          "The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test and "
          "the MobiPhysio phone videos (phase 10) give the honest numbers.", ""]
    write("phase4_recognition_deep", md)


if __name__ == "__main__":
    main()
