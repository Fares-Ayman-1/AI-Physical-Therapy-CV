"""Joint sequences for the skeleton models (docs/models/00_foundations.md, section 6: "Skeleton models on joints").

From each repetition's cleaned 2D joints (data/interim/4_reps: 13 joints, torso units, centred on the hips, y up,
30 fps) come 5 x 13 = 65 channels, stored [T, 65] with the channel index kind * 13 + joint:
  kind 0-1   x, y of every joint
  kind 2-3   their speeds (torso lengths per second / SPEED_SCALE, from neighbouring frames at 30 fps)
  kind 4     "not seen" mask (1 = the joint was missing in that frame)
Missing joints are filled by interpolation in time; a joint never seen stays 0 with its mask at 1. Values are
already in torso units, so they are not scaled further (the network's input stays in real units, which keeps
mirroring, rotation and scaling simple). Bones (each joint minus its parent) are computed inside the network.
Cached in models/artifacts/deep/joints.pkl.
"""
from __future__ import annotations

import pickle

import numpy as np

from models.common.data import ARTIFACTS
from models.deep.sequences import FPS, fill_time

JOINTS = ("head", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist",
          "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle")   # COMMON_13
V = len(JOINTS)
KINDS = 5
N_CHANNELS = KINDS * V
SPEED_SCALE = 3.0           # speeds in torso lengths per second are often 0-6: divided to sit near the positions
J = {n: i for i, n in enumerate(JOINTS)}
# the graph of the guide (docs/models/01_rep_quality.md, step 4)
EDGES = [("head", "left_shoulder"), ("head", "right_shoulder"), ("left_shoulder", "right_shoulder"),
         ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"), ("right_shoulder", "right_elbow"),
         ("right_elbow", "right_wrist"), ("left_shoulder", "left_hip"), ("right_shoulder", "right_hip"),
         ("left_hip", "right_hip"), ("left_hip", "left_knee"), ("left_knee", "left_ankle"),
         ("right_hip", "right_knee"), ("right_knee", "right_ankle")]
# each joint's parent for the bone vectors (the hips are the root: their bone is the hip line's half)
PARENT = {"head": "left_shoulder", "left_shoulder": "left_hip", "right_shoulder": "right_hip",
          "left_elbow": "left_shoulder", "right_elbow": "right_shoulder", "left_wrist": "left_elbow",
          "right_wrist": "right_elbow", "left_hip": "right_hip", "right_hip": "left_hip", "left_knee": "left_hip",
          "right_knee": "right_hip", "left_ankle": "left_knee", "right_ankle": "right_knee"}
PARENT_INDEX = [J[PARENT[n]] for n in JOINTS]
MIRROR = [J[n.replace("left", "@").replace("right", "left").replace("@", "right")] for n in JOINTS]
VERSION = 1
CACHE = ARTIFACTS / "deep" / "joints.pkl"


def channel(kind: int, joint: int) -> int:
    return kind * V + joint


def prepare(p: np.ndarray) -> np.ndarray:
    """[T, 13, 2] joints -> [T, 65] channels (see the module text)."""
    p = np.asarray(p, dtype=np.float64)
    missing = ~np.isfinite(p).all(axis=2)                                   # [T, 13]
    xy = p.copy()
    xy[missing] = np.nan
    flat = fill_time(xy.reshape(len(p), -1))                                # [T, 26], x/y per joint interleaved
    flat = np.nan_to_num(flat, nan=0.0).reshape(len(p), V, 2)
    speed = np.zeros_like(flat)
    if len(p) > 1:
        speed[1:] = np.diff(flat, axis=0) * FPS / SPEED_SCALE
        speed[0] = speed[1]
    out = np.concatenate([flat[:, :, 0], flat[:, :, 1], speed[:, :, 0], speed[:, :, 1], missing.astype(np.float64)],
                         axis=1)
    return out.astype(np.float32)


def load(rec_ids: set[str], datasets: list[str]) -> dict[str, np.ndarray]:
    """{rec_id: [T, 65]} at full length (cached)."""
    if CACHE.exists():
        with open(CACHE, "rb") as f:
            cached = pickle.load(f)
        if cached.get("version") == VERSION and rec_ids <= set(cached["seqs"]):
            return {r: cached["seqs"][r] for r in rec_ids}
    from data_pipeline.recording import load_dataset  # imported late: tests run without data
    seqs = {}
    for ds in datasets:
        for r in load_dataset(ds, "4_reps"):
            if r.rec_id in rec_ids:
                seqs[r.rec_id] = prepare(r.joints)
    missing = rec_ids - set(seqs)
    if missing:
        raise ValueError(f"{len(missing)} reps not found in 4_reps, e.g. {sorted(missing)[:3]}")
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "wb") as f:
        pickle.dump({"version": VERSION, "seqs": seqs}, f, protocol=pickle.HIGHEST_PROTOCOL)
    return seqs


def adjacency() -> np.ndarray:
    """The normalised adjacency of the joint graph with self-loops: D^-1/2 (A + I) D^-1/2."""
    a = np.eye(V)
    for u, v in EDGES:
        a[J[u], J[v]] = a[J[v], J[u]] = 1.0
    d = 1 / np.sqrt(a.sum(axis=1))
    return (a * d[:, None] * d[None, :]).astype(np.float32)
