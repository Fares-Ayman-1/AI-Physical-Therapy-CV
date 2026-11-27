"""Phase 6 (model A): ST-GCN and a small Transformer on the joints, pre-training on unlabelled reps, and the
ensemble with the model chosen so far (the phase 2 LightGBM + its shoulder-flexion model).

    python -m models.quality.advanced
    python -m models.quality.advanced --trials-scale 0.1 --max-epochs 3 --pretrain-epochs 2     (a quick check)
    python -m models.quality.advanced --reuse-tuning                                            (report again)

Steps A-4a, A-4b, A-4c, A-5a: see models/deep/advanced.py. Output: models/reports/phase6_quality_advanced.md, rows
in models/experiment_log.csv, models/artifacts/quality_advanced/.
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
from models.quality.deep import ladder_row, per_group

METRIC = "f1"
TRIALS = {"stgcn": 8, "transformer": 8}
SETUP = TR.Setup(task="binary", mode="whole", target="incorrect", input="joints",
                 categorical={"family": list(D.FAMILIES), "cam": ["front", "side", "unknown"]}, use_duration=True,
                 aug=AUG.AugConfig(kind="joints", crop=0.10, tempo=0.10, jitter=0.3, hide_p=0.3, mirror_p=0.0))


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
    cfg = ADV.Config(
        letter="A", title="MODEL A, SKELETON MODELS AND PRE-TRAINING", command="python -m models.quality.advanced",
        report="phase6_quality_advanced", table=D.quality_table(), setup=SETUP, metric=METRIC,
        score=lambda val, p: M.binary(val.incorrect, p)[METRIC], task="binary", classes=None,
        groups=("dataset", "family"),
        trials={k: max(1, round(v * args.trials_scale)) for k, v in TRIALS.items()},
        chosen_name="A-2d phase 2 (LightGBM + per-exercise)",
        chosen_oof=pd.read_pickle(D.ARTIFACTS / "oof" / "a_2d_shared___per_exercise.pkl"),
        out=D.ARTIFACTS / "quality_advanced",
        data_text="rep_labelled, all datasets; trained on all views, measured on the app view",
        inputs_text="64 frames x 13 joints (x, y, speeds, not seen) + duration, exercise, camera",
        ladder_row=ladder_row, breakdown=lambda r: per_group(r, "dataset"))
    ADV.run(cfg, reuse=args.reuse_tuning, pretrain_epochs=args.pretrain_epochs)


if __name__ == "__main__":
    main()
