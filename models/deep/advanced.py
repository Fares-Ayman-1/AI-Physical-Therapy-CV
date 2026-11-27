"""Phase 6: the advanced step of the ladder for models A and B (docs/models/01 and 02, step 4), shared by
models/quality/advanced.py and models/recognition/advanced.py.

  X-4a  ST-GCN on the joints (65 channels: x, y, speeds, "not seen"; bones inside the network), tuned with Optuna
  X-4b  small Transformer on the joints, tuned
  X-4c  the better of the two, started from a body pre-trained on unlabelled reps (models/deep/pretrain.py; one
        pre-training per fold without that fold's people), fine-tuned with a 3x smaller learning rate
  X-5a  ensemble: the model chosen so far (phase 2 / 3 trees) and the best model of this phase, probabilities averaged
Every step is compared with the model chosen so far by the ladder rule (models.common.cv.beats). Only if one of
them is kept, it is calibrated (cross-fitted) and fitted on all training people; otherwise the earlier choice
stays and nothing else changes.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd
import torch

from models.common import calibrate as K
from models.common import cv, explog
from models.common import data as D
from models.common import metrics as M
from models.common.report import md_table, write
from models.deep import joints as JT
from models.deep import nets
from models.deep import pretrain as PT
from models.deep import steps as ST
from models.deep import train as TR

LR_FACTOR = 1 / 3          # fine-tuning a pre-trained body (guide: a 3-10x smaller learning rate)


@dataclass
class Config:
    letter: str                         # "A" or "B"
    title: str                          # for the report
    command: str
    report: str                         # report file name
    table: pd.DataFrame                 # the rows the model learns from (with fold / split / measured)
    setup: TR.Setup
    metric: str
    score: Callable                     # score(val, p) -> number to maximise (tuning)
    task: str
    classes: list | None
    groups: tuple
    trials: dict                        # arch -> Optuna trials
    chosen_name: str                    # the model chosen so far
    chosen_oof: pd.DataFrame
    out: object                         # artifacts folder
    data_text: str                      # experiment-log "data" column
    inputs_text: str
    ladder_row: Callable                # (name, CVResult, verdict) -> dict
    breakdown: Callable                 # CVResult -> DataFrame (per dataset / per class)


def pretrain_rows() -> pd.DataFrame:
    """Every usable rep of the training people (labels not used)."""
    r = D.recognition_table()
    return r[r.split == "train"]


def pretrain_all(arch: str, params: dict, seqs: dict, rows: pd.DataFrame, cfg: Config, epochs: int,
                 folds=(0, 1, 2, 3, 4)) -> tuple[dict, list]:
    """{fold: body pre-trained without that fold's people}; the cached bodies are reused when settings match."""
    dev = TR.device()
    path = cfg.out / f"pretrained_{arch}.pt"
    key = {"params": params, "epochs": epochs, "rows": int(len(rows)), "version": 1}
    if path.exists():
        saved = torch.load(path, weights_only=False)
        if saved.get("key") == key and all(k in saved["bodies"] for k in folds):
            print(f"  pre-trained bodies reused ({path.name})", flush=True)
            return saved["bodies"], saved["info"]
    bodies, info = {}, []
    for k in folds:
        use = rows[rows.fold != k] if k != "all" else rows
        body, h = PT.pretrain(arch, params, seqs, use, cfg.setup.aug, dev, epochs, seed=0, label=f"fold {k}")
        bodies[k] = body
        info.append({"without fold": k, "sequences": h["sequences"], "loss first epoch": round(h["first_loss"], 4),
                     "loss last epoch": round(h["last_loss"], 4)})
    cfg.out.mkdir(parents=True, exist_ok=True)
    torch.save({"key": key, "bodies": bodies, "info": info}, path)
    return bodies, info


def log(cfg: Config, s: dict, notes: str) -> None:
    r = s["result"]
    scores = "; ".join(f"{m} {M.mean_sd(r.score(m))}" for m in
                       ((cfg.metric, "pr_auc", "bal_acc") if cfg.task == "binary" else (cfg.metric, "accuracy")))
    explog.log_run(s["step"], data=cfg.data_text, inputs=cfg.inputs_text,
                   settings=json.dumps(s.get("params", {}), default=str), cv_score=scores,
                   per_dataset=explog.per_dataset_text(r, cfg.metric), notes=notes)


def calibrate(cfg: Config, best: dict) -> tuple[list, dict]:
    """Cross-fitted calibration of the newly chosen probabilities (as in phase 4)."""
    raw = best["result"].oof
    if cfg.task == "binary":
        rows = [{"probabilities": "not calibrated", "Brier": f"{np.mean((raw.p - raw.y) ** 2):.4f}",
                 "ECE": f"{K.ece_binary(raw.y, raw.p):.4f}"}]
        cals = {m: K.cross_fit_binary(raw, m) for m in ("isotonic", "sigmoid")}
        for m, c in cals.items():
            rows.append({"probabilities": m, "Brier": f"{np.mean((c.p - c.y) ** 2):.4f}",
                         "ECE": f"{K.ece_binary(c.y, c.p):.4f}"})
        method = min(cals, key=lambda m: np.mean((cals[m].p - cals[m].y) ** 2))
        calibrator = K.BinaryCalibrator(method).fit(raw.p.to_numpy(), raw.y.astype(int))
        base_t = float(calibrator(np.array([0.5]))[0])
        th, _, _ = K.choose_thresholds(cals[method], base_t)
        return rows, {"method": method, "calibrator": calibrator, "thresholds": th}
    y_idx = raw.y.map({c: i for i, c in enumerate(cfg.classes)}).to_numpy()
    temperature = K.fit_temperature(raw[[f"p_{c}" for c in cfg.classes]].to_numpy(), y_idx)
    crossed = K.cross_fit_temperature(raw, cfg.classes)
    rows = [{"probabilities": "not calibrated", "log loss": f"{K.nll_multi(raw, cfg.classes):.4f}",
             "ECE (top class)": f"{K.ece_multi(raw, cfg.classes):.4f}"},
            {"probabilities": "temperature scaling", "log loss": f"{K.nll_multi(crossed, cfg.classes):.4f}",
             "ECE (top class)": f"{K.ece_multi(crossed, cfg.classes):.4f}"}]
    return rows, {"method": "temperature", "temperature": temperature}


def run(cfg: Config, *, reuse: bool, pretrain_epochs: int) -> None:
    t0 = time.time()
    explog.drop_steps((f"{cfg.letter}-4", f"{cfg.letter}-5a ensemble (phase 6"))
    p_rows = pretrain_rows()
    seqs = JT.load(set(cfg.table.rec_id) | set(p_rows.rec_id), sorted(set(cfg.table.dataset) | set(p_rows.dataset)))
    print(f"device: {TR.device()}; {len(seqs)} joint sequences ready in {time.time() - t0:.0f} s", flush=True)

    chosen = {"step": cfg.chosen_name, "result": cv.from_oof(cfg.chosen_name, cfg.task, cfg.chosen_oof, cfg.classes,
                                                              cfg.groups)}
    best, steps, verdicts = chosen, [], {}

    def judge(s: dict, extra: str = "") -> None:
        nonlocal best
        ok, why = cv.beats(s["result"], best["result"], cfg.metric)
        verdicts[s["step"]] = ("kept" if ok else "not kept") + f" vs {best['step']}: {why}"
        log(cfg, s, verdicts[s["step"]] + extra)
        print(f"  {verdicts[s['step']]}", flush=True)
        if ok:
            best = s

    for step, arch in ((f"{cfg.letter}-4a ST-GCN", "stgcn"), (f"{cfg.letter}-4b Transformer", "transformer")):
        print(f"{step} ...", flush=True)
        s = ST.run(step, arch, cfg.table, cfg.setup, seqs, cfg.trials[arch], cfg.out, cfg.score, cfg.metric,
                   task=cfg.task, classes=cfg.classes, groups=cfg.groups, reuse=reuse)
        steps.append(s)
        judge(s, f"; {s['trials']} trials ({s['pruned']} pruned); 3 seeds averaged")

    base = max(steps, key=lambda s: s["result"].mean(cfg.metric))
    arch = base["kind"]
    print(f"pre-training the {ST.NAMES[arch]} body ({pretrain_epochs} epochs per fold) ...", flush=True)
    bodies, pt_info = pretrain_all(arch, base["params"], seqs, p_rows, cfg, pretrain_epochs)
    step = f"{cfg.letter}-4c {ST.NAMES[arch]} + pre-training"
    print(f"{step} ...", flush=True)
    s = ST.run_fixed(step, arch, base["params"], cfg.table, cfg.setup, seqs, cfg.out, task=cfg.task,
                     classes=cfg.classes, groups=cfg.groups, pretrained=bodies, lr_factor=LR_FACTOR, reuse=reuse)
    steps.append(s)
    ok_pt, why_pt = cv.beats(s["result"], base["result"], cfg.metric)
    judge(s, f"; against the same model without pre-training: {'better' if ok_pt else 'not better'} ({why_pt})")

    deep = max(steps, key=lambda s: s["result"].mean(cfg.metric))
    ens_oof = K.blend([chosen["result"].oof, deep["result"].oof], [1, 1], cfg.classes if cfg.task != "binary" else None)
    ens = {"step": f"{cfg.letter}-5a ensemble (phase 6: {cfg.chosen_name.split()[0]} + {deep['step'].split()[0]})",
           "result": None}
    ens["result"] = cv.from_oof(ens["step"], cfg.task, ens_oof, cfg.classes, cfg.groups)
    cv.save_oof(ens["result"])
    judge(ens, "; probabilities averaged")

    calibration, saved = [], None
    if best is not chosen:
        print(f"chosen: {best['step']} -> calibration and the final model", flush=True)
        calibration, cal = calibrate(cfg, best)
        saved = save_final(cfg, best, deep, seqs, bodies if "pre-training" in deep["step"] else None, p_rows, cal,
                           pretrain_epochs)
    else:
        print(f"chosen stays: {chosen['step']}", flush=True)
    report(cfg, chosen, steps, ens, verdicts, best, pt_info, base, calibration, saved, time.time() - t0)
    print(f"done in {(time.time() - t0) / 60:.0f} min; report: {D.REPORTS / (cfg.report + '.md')}")


def save_final(cfg: Config, best: dict, deep: dict, seqs: dict, bodies, p_rows, cal: dict, epochs: int) -> dict:
    """The best deep model of this phase on all training people (3 seeds), with the calibration."""
    pretrained = None
    if bodies is not None:
        body, _ = PT.pretrain(deep["kind"], deep["params"], seqs, p_rows, cfg.setup.aug, TR.device(), epochs,
                              label="all training people")
        pretrained = {"all": body}
    train = cfg.table[cfg.table.split == "train"]
    _, models, hist = TR.fit_models(deep["kind"], deep["params"], cfg.setup, seqs, train, ST.SEEDS, pretrained,
                                    LR_FACTOR if pretrained else 1.0)
    info = {"step": deep["step"], "arch": deep["kind"], "params": deep["params"], "chosen": best["step"],
            "pretrained": pretrained is not None, "parameters": nets.n_parameters(models[0]),
            "best_epochs": [h["best_epoch"] for h in hist],
            "calibration": {k: v for k, v in cal.items() if k != "calibrator"}}
    cfg.out.mkdir(parents=True, exist_ok=True)
    torch.save({**info, "states": [m.state_dict() for m in models], "calibrator": cal.get("calibrator")},
               cfg.out / "model_phase6.pt")
    (cfg.out / "final.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    return info


def report(cfg, chosen, steps, ens, verdicts, best, pt_info, base, calibration, saved, seconds):
    ladder = pd.DataFrame([cfg.ladder_row(chosen["step"], chosen["result"], "the model to beat (chosen so far)")]
                          + [cfg.ladder_row(s["step"], s["result"], verdicts[s["step"]]) for s in steps]
                          + [cfg.ladder_row(ens["step"], ens["result"], verdicts[ens["step"]])])
    training = pd.DataFrame([{"model": s["step"], "settings": json.dumps(s["params"], default=str),
                              "best epoch (median of folds x seeds)": ST.median_epoch(s["history"]),
                              "trials": f"{s['trials']} ({s['pruned']} pruned)" if s["trials"] else "-"}
                             for s in steps])
    deep = max(steps, key=lambda s: s["result"].mean(cfg.metric))
    md = [f"# Phase 6 ({cfg.title}) report", "",
          f"Made by `{cfg.command}` in {seconds / 60:.0f} minutes on {TR.device()}.", "",
          "The skeleton models read the 13 joints themselves (x, y, their speeds and a \"not seen\" mask; the bones "
          "are computed inside the network), resampled like the phase 4 models. They train on 3 of the 4 training "
          "folds and stop early on the 4th; every number is measured on the 5th, with 3 seeds averaged. "
          f"Pre-training (step {cfg.letter}-4c) hides 15 % of the frames of the training people's unlabelled reps and "
          "learns to predict them back; each fold's body was pre-trained WITHOUT that fold's people.", "",
          "## The ladder", "", md_table(ladder), "",
          f"**Chosen: {best['step']}.**" + ("" if best is not chosen else " (the earlier choice stays)"), "",
          f"## The best model of this phase ({deep['step']}), per group", "",
          md_table(cfg.breakdown(deep["result"])), "",
          "## Pre-training", "",
          f"Body: {ST.NAMES[base['kind']]} with the settings of {base['step'].split()[0]}. Loss = squared error of the "
          "hidden joints' positions (torso lengths squared).", "", md_table(pd.DataFrame(pt_info)), "",
          "## Training", "", md_table(training), ""]
    if calibration:
        md += ["## Calibration of the new choice (cross-fitted)", "", md_table(pd.DataFrame(calibration)), "",
               f"Saved: `{cfg.out.name}/model_phase6.pt` ({saved['parameters']:,} parameters per seed, 3 seeds). "
               "Its ONNX export and the app need a follow-up step (the exported models are still the earlier "
               "ones).", ""]
    md += ["The settings were tuned on the same 5 folds, so these numbers are slightly optimistic; the final test on "
           "the test people (phase 10) gives the honest number.", ""]
    write(cfg.report, md)
