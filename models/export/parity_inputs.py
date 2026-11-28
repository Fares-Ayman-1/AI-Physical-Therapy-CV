"""Test data for the app's phase 11 parity test: for reps of the feature-parity recordings (models.export.parity),
the inputs that models B-5a and E-4b get in Python, so the TypeScript port can be checked against them.

    python -m models.export.parity_inputs <parity .json made by models.export.parity> <output .json>

Per rep (at most MAX_REPS per recording), from the pipeline's phase 4 rep (data/interim/4_reps):
  joints   [65, 60]   models/deep/joints.py channels at the joint window of models/export/advanced.py
  seq      [32, 64]   models/deep/sequences.py channels resampled to 64 frames (models/export/advanced.py)
  window   {184}      the summaries of the centred 60-frame window (models/recognition/windows.py)
null = NaN.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

import numpy as np

from data_pipeline import features as FE
from data_pipeline.recording import load_dataset
from models.deep import joints as JT
from models.deep import sequences as SQ
from models.export.advanced import joint_window, nan_list, resample64
from models.recognition import windows as W

MAX_REPS = 4


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        parity = json.load(f)
    want = {rec["rec_id"]: [r["rep_id"] for r in rec["reps"]] for rec in parity["recordings"]}
    datasets = sorted({rec["dataset"] for rec in parity["recordings"]})
    out = {}
    t60 = np.arange(W.WINDOW, dtype=np.float64) / W.FPS
    for ds in datasets:
        reps = defaultdict(list)
        for r in load_dataset(ds, "4_reps"):
            if r.meta["set_rec_id"] in want:
                reps[r.meta["set_rec_id"]].append(r)
        for rid, rr in reps.items():
            rr = sorted(rr, key=lambda r: r.rec_id)
            ref = FE.reference_lengths(rr)
            for r in rr[:MAX_REPS]:
                names, feats = FE.frame_features(r.joints, ref)
                feats = np.asarray(feats)
                kind, s = W.starts(len(feats), r.rec_id)[0]
                window = FE.summarize(names, W.cut(feats, s), t60)
                out[r.rec_id] = {"joints": nan_list(joint_window(JT.prepare(r.joints))),
                                 "seq": nan_list(resample64(SQ.prepare(feats, list(names)))),
                                 "window": {k: (None if not np.isfinite(v) else float(v)) for k, v in window.items()}}
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump({"note": __doc__.strip().splitlines()[0], "reps": out}, f, separators=(",", ":"))
    print(f"{len(out)} reps -> {sys.argv[2]}")


if __name__ == "__main__":
    main()
