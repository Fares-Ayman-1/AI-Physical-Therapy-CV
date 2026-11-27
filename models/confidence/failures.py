"""Tracking-failure test reps for model E (guide 05 §3): normal reps broken the way pose tracking breaks.

Made from the rep's 2D joints (data/interim/4_reps, torso units, y up, 30 fps), then the frame features and the
184 summaries are computed again with the pipeline's own functions (data_pipeline.features) and the
recording's own reference limb lengths, so a broken rep is summarised exactly like a real one.

  jitter        every joint shakes: Gaussian noise of JITTER torso lengths in every frame
  frozen        the joint that moves most (and the joints below it on its limb) stays at its first position
  swap          left and right joints swapped for the middle 40-60 % of the rep (MediaPipe's side mix-up)
  jump          one joint jumps 0.6-1.0 torso lengths away for 5-15 frames, then comes back
  legs_missing  knees and ankles not found (NaN) in every frame

Every broken rep depends only on its rec_id, its kind and SEED. Made once and cached in
models/artifacts/confidence/failures.pkl, so every step is measured on the same broken reps. The sequence models
of phase 9 read the broken reps' frame sequences (`load_sequences`, the 32 channels of models/deep/sequences.py),
cached in failure_seqs.pkl.
"""
from __future__ import annotations

import pickle
import zlib
from collections import defaultdict

import numpy as np
import pandas as pd

from models.common.data import ARTIFACTS

KINDS = ("jitter", "frozen", "swap", "jump", "legs_missing")
SEED = 20261113
VERSION = 1                                           # change when the failures change, to rebuild the cache
JITTER = 0.15
JUMP = (0.6, 1.0)
JUMP_FRAMES = (5, 15)
SWAP_SHARE = (0.4, 0.6)
CACHE = ARTIFACTS / "confidence" / "failures.pkl"
CACHE_SEQS = ARTIFACTS / "confidence" / "failure_seqs.pkl"

JOINTS = ("head", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist",
          "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle")   # COMMON_13
J = {n: i for i, n in enumerate(JOINTS)}
BELOW = {"shoulder": ("elbow", "wrist"), "elbow": ("wrist",), "hip": ("knee", "ankle"), "knee": ("ankle",)}
LEGS = [J[f"{s}_{p}"] for s in ("left", "right") for p in ("knee", "ankle")]
PAIRS = [(J[f"left_{p}"], J[f"right_{p}"]) for p in ("shoulder", "elbow", "wrist", "hip", "knee", "ankle")]


def rng_for(rec_id: str, kind: str) -> np.random.Generator:
    return np.random.default_rng([SEED, zlib.crc32(f"{rec_id}|{kind}".encode())])


def most_moving(p: np.ndarray) -> int:
    """The joint (not the head) that travels furthest over the rep."""
    step = np.linalg.norm(np.diff(p, axis=0), axis=2)                 # [T-1, 13]
    path = np.nansum(step, axis=0)
    path[J["head"]] = -1
    return int(np.argmax(path))


def break_rep(p: np.ndarray, kind: str, rng: np.random.Generator) -> np.ndarray:
    """p [T, 13, 2] -> a broken copy."""
    q = np.array(p, dtype=np.float64, copy=True)
    n = len(q)
    if kind == "jitter":
        q += rng.normal(0.0, JITTER, size=q.shape)
    elif kind == "frozen":
        j = most_moving(p)
        side, part = JOINTS[j].split("_", 1)
        for idx in [j] + [J[f"{side}_{b}"] for b in BELOW.get(part, ())]:
            ok = np.flatnonzero(np.isfinite(q[:, idx, 0]))
            if len(ok):
                q[:, idx] = q[ok[0], idx]
    elif kind == "swap":
        length = max(1, int(round(n * rng.uniform(*SWAP_SHARE))))
        a = (n - length) // 2
        for left, right in PAIRS:
            q[a:a + length, [left, right]] = q[a:a + length, [right, left]]
    elif kind == "jump":
        j = int(rng.choice([i for i in range(len(JOINTS)) if i != J["head"]]))
        length = min(n, int(rng.integers(JUMP_FRAMES[0], JUMP_FRAMES[1] + 1)))
        a = int(rng.integers(0, n - length + 1))
        angle = rng.uniform(0, 2 * np.pi)
        q[a:a + length, j] += rng.uniform(*JUMP) * np.array([np.cos(angle), np.sin(angle)])
    elif kind == "legs_missing":
        q[:, LEGS] = np.nan
    else:
        raise ValueError(kind)
    return q


def summaries_of(rec, ref: dict, kinds=KINDS) -> list[dict]:
    """The unbroken rep ("none") and every broken copy, each summarised like the pipeline does."""
    from data_pipeline.features import frame_features, summarize
    t = np.asarray(rec.extra["time_s"], dtype=np.float64)
    rows = []
    for kind in ("none",) + tuple(kinds):
        p = rec.joints if kind == "none" else break_rep(rec.joints, kind, rng_for(rec.rec_id, kind))
        names, feats = frame_features(np.asarray(p, dtype=np.float32), ref)
        rows.append({"rec_id": rec.rec_id, "failure": kind, **summarize(names, feats, t)})
    return rows


def make(rec_ids: set[str], datasets: list[str]) -> pd.DataFrame:
    """One row per (rec_id, failure) with the 184 summaries; failure "none" = the rep as it is (a check that
    the summaries match the pipeline's)."""
    from data_pipeline.features import reference_lengths
    from data_pipeline.recording import load_dataset
    rows = []
    for ds in datasets:
        recs = load_dataset(ds, "4_reps")
        by_set_view = defaultdict(list)
        for r in recs:
            by_set_view[(r.meta["set_rec_id"], r.meta.get("view"))].append(r)
        for r in recs:
            if r.rec_id in rec_ids:
                ref = reference_lengths(by_set_view[(r.meta["set_rec_id"], r.meta.get("view"))])
                rows.extend(summaries_of(r, ref))
    return pd.DataFrame(rows)


def load(table: pd.DataFrame) -> pd.DataFrame:
    """The broken reps of every row of `table` (cached; rebuilt when rows are missing or VERSION changed)."""
    need = set(table.rec_id)
    if CACHE.exists():
        with open(CACHE, "rb") as f:
            cached = pickle.load(f)
        if cached.get("version") == VERSION and need <= set(cached["failures"].rec_id):
            out = cached["failures"]
            return out[out.rec_id.isin(need)].reset_index(drop=True)
    out = make(need, sorted(table.dataset.unique()))
    missing = need - set(out.rec_id)
    if missing:
        raise ValueError(f"{len(missing)} reps not found in 4_reps, e.g. {sorted(missing)[:3]}")
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "wb") as f:
        pickle.dump({"version": VERSION, "failures": out}, f, protocol=pickle.HIGHEST_PROTOCOL)
    return out


def sequences_of(rec, ref: dict, kinds=KINDS) -> dict:
    """{"rec_id|kind": [T, 32]} for the unbroken rep ("none") and every broken copy (models/deep/sequences.py)."""
    from data_pipeline.features import frame_features
    from models.deep.sequences import prepare
    out = {}
    for kind in ("none",) + tuple(kinds):
        p = rec.joints if kind == "none" else break_rep(rec.joints, kind, rng_for(rec.rec_id, kind))
        names, feats = frame_features(np.asarray(p, dtype=np.float32), ref)
        out[f"{rec.rec_id}|{kind}"] = prepare(np.asarray(feats), list(names))
    return out


def load_sequences(table: pd.DataFrame) -> dict:
    """The frame sequences of the broken copies of every row of `table` (cached like `load`)."""
    from data_pipeline.features import reference_lengths
    from data_pipeline.recording import load_dataset
    need = set(table.rec_id)
    if CACHE_SEQS.exists():
        with open(CACHE_SEQS, "rb") as f:
            cached = pickle.load(f)
        if cached.get("version") == VERSION and need <= cached["rec_ids"]:
            return {k: v for k, v in cached["seqs"].items() if k.split("|")[0] in need}
    seqs = {}
    for ds in sorted(table.dataset.unique()):
        recs = load_dataset(ds, "4_reps")
        by_set_view = defaultdict(list)
        for r in recs:
            by_set_view[(r.meta["set_rec_id"], r.meta.get("view"))].append(r)
        for r in recs:
            if r.rec_id in need:
                seqs.update(sequences_of(r, reference_lengths(by_set_view[(r.meta["set_rec_id"], r.meta.get("view"))])))
    found = {k.split("|")[0] for k in seqs}
    if need - found:
        raise ValueError(f"{len(need - found)} reps not found in 4_reps, e.g. {sorted(need - found)[:3]}")
    CACHE_SEQS.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_SEQS, "wb") as f:
        pickle.dump({"version": VERSION, "rec_ids": need, "seqs": seqs}, f, protocol=pickle.HIGHEST_PROTOCOL)
    return seqs
