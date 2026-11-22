"""Test data for the app's feature-parity test (guide 08 §3): a few MediaPipe video recordings as the pipeline
received them, and the summary numbers the pipeline computed for each of their reps.

    python -m models.export.parity <output .json>

The app's TypeScript port (frontend/src/live/model/) must reproduce every summary from the raw frames within
0.0001. Input per recording = phase 2 (2_mapped): 13 joints in the common axes (x right, y up, image heights),
their confidence and the frame times; plus the person's usual torso length (clean.usual_torsos) and each rep's
first and last frame in the cleaned 30 fps timeline. Arrays are base64 little-endian (float32 joints and
confidence as stored, float64 times). Expected values: data_pipeline.features on the phase 4 reps (null = NaN).
"""
from __future__ import annotations

import base64
import json
import sys
from collections import defaultdict

import numpy as np

from data_pipeline import clean as C
from data_pipeline import features as FE
from data_pipeline.recording import load_dataset

PICK = {"keraal": 3, "mobiphysio": 3}          # recordings per dataset (usable ones, spread over exercises)


def b64(a: np.ndarray, dtype) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode()


def clean_value(x: float):
    return None if not np.isfinite(x) else float(x)


def export(ds: str, n: int) -> list[dict]:
    mapped = {r.rec_id: r for r in load_dataset(ds, "2_mapped")}
    usual = C.usual_torsos(list(mapped.values()))
    cleaned = {r.rec_id.split("@")[0]: r for r in load_dataset(ds, "3_clean")}
    reps = defaultdict(list)
    for r in load_dataset(ds, "4_reps"):
        reps[r.meta["set_rec_id"]].append(r)
    by_exercise = defaultdict(list)
    for rid in sorted(reps):
        if rid in cleaned and rid in mapped:
            by_exercise[mapped[rid].exercise].append(rid)
    chosen = [ids[len(ids) // 2] for _, ids in sorted(by_exercise.items())][:n]
    out = []
    for rid in chosen:
        m, c, rr = mapped[rid], cleaned[rid], sorted(reps[rid], key=lambda r: r.rec_id)
        p = m.joints.astype(np.float32)
        if not np.array_equal(np.isfinite(p[..., 0]), np.isfinite(p[..., 2])):
            raise AssertionError(f"{rid}: z missing where x is known")
        t_clean = np.asarray(c.extra["time_s"])
        ref = FE.reference_lengths(rr)
        items = []
        for r in rr:
            t = np.asarray(r.extra["time_s"])
            a = int(np.flatnonzero(t_clean == t[0])[0])
            names, feats = FE.frame_features(r.joints, ref)
            summary = FE.summarize(names, feats, t.astype(np.float64))
            items.append({"rep_id": r.rec_id, "a": a, "b": a + len(t) - 1, "n_frames": r.n_frames,
                          "duration_s": round(r.duration_s, 3),
                          "expected": {k: clean_value(v) for k, v in summary.items()}})
        out.append({"rec_id": rid, "dataset": ds, "exercise": m.exercise,
                    "usual_torso": float(usual[(m.subject, m.exercise)]),
                    "frames": int(m.n_frames), "frames_clean": int(c.n_frames),
                    "t": b64(C.frame_times(m), "<f8"), "xy": b64(p[..., :2], "<f4"),
                    "conf": b64(m.extra["confidence"], "<f4"), "reps": items})
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    recs = [r for ds, n in PICK.items() for r in export(ds, n)]
    data = {"note": __doc__.strip().splitlines()[0], "recordings": recs}
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"{len(recs)} recordings, {sum(len(r['reps']) for r in recs)} reps -> {sys.argv[1]}")


if __name__ == "__main__":
    main()
