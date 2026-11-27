"""Phase 6 (model B): ST-GCN and a small Transformer on 2-second windows of the joints, pre-training on unlabelled
reps, and the ensemble with the model chosen so far (the phase 3 LightGBM).

    python -m models.recognition.advanced
    python -m models.recognition.advanced --trials-scale 0.1 --max-epochs 3 --pretrain-epochs 2     (a quick check)
    python -m models.recognition.advanced --reuse-tuning                                            (report again)

Steps B-4a, B-4b, B-4c, B-5a: see models/deep/advanced.py. Output: models/reports/phase6_recognition_advanced.md,
rows in models/experiment_log.csv, models/artifacts/recognition_advanced/.
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from models.common import data as D
from models.common import metrics as M
from models.deep import advanced as ADV
from models.deep import augment as AUG
from models.deep import train as TR
from models.recognition.deep import ladder_row, per_class

METRIC = "macro_f1"
CLASSES = list(D.FAMILIES)
TRIALS = {"stgcn": 6, "transformer": 6}
SETUP = TR.Setup(task="multiclass", mode="windows", target="family", classes=CLASSES, label_smoothing=0.05,
                 input="joints",
                 aug=AUG.AugConfig(kind="joints", tempo_windows=(0.8, 1.2), jitter=0.3, hide_p=0.3, mirror_p=0.5))


def breakdown(res) -> pd.DataFrame:
    by_class = per_class(res).rename(columns={"class": "group"})
    by_dataset = res.summary(METRIC, by="dataset").rename(columns={METRIC: "F1"})[["group", "F1"]]
    return pd.concat([by_class.assign(kind="class"), by_dataset.assign(kind="dataset (macro F1)")])[
        ["kind", "group", "F1"]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trials-scale", type=float, default=1.0)
    ap.add_argument("--reuse-tuning", action="store_true")
    ap.add_argument("--max-epochs", type=int, default=SETUP.max_epochs)
    ap.add_argument("--pretrain-epochs", type=int, default=60)
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    SETUP.max_epochs = args.max_epochs
    SETUP.patience = min(SETUP.patience, args.max_epochs)
    b = D.recognition_table()
    cfg = ADV.Config(
        letter="B", title="MODEL B, SKELETON MODELS AND PRE-TRAINING", command="python -m models.recognition.advanced",
        report="phase6_recognition_advanced", table=b[~b.lookalike], setup=SETUP, metric=METRIC,
        score=lambda val, p: M.multiclass(val.family, p, CLASSES)[METRIC], task="multiclass", classes=CLASSES,
        groups=("dataset",), trials={k: max(1, round(v * args.trials_scale)) for k, v in TRIALS.items()},
        chosen_name="B-2b phase 3 (LightGBM)", chosen_oof=pd.read_pickle(D.ARTIFACTS / "oof" / "b_2b_lightgbm.pkl"),
        out=D.ARTIFACTS / "recognition_advanced",
        data_text="rep_unlabelled without look-alikes; measured on the centred window of the app view",
        inputs_text="60-frame window x 13 joints (x, y, speeds, not seen)",
        ladder_row=ladder_row, breakdown=breakdown)
    ADV.run(cfg, reuse=args.reuse_tuning, pretrain_epochs=args.pretrain_epochs)


if __name__ == "__main__":
    main()
