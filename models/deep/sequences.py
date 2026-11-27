"""Frame sequences for the deep models (docs/models/00_foundations.md, section 6).

From each repetition's 24 frame features (30 fps) come 32 channels:
   0-7   the 8 joint angles; where an angle's reliability is below 0.4 it counts as missing
   8-15  trunk tilt (left, right, middle), trunk lean, shoulder- and hip-line tilt, shoulder and hip width
  16-23  the speed of each angle (degrees per second, from neighbouring frames at 30 fps)
  24-31  "was missing" masks of the 8 angles (1 = not reliable in that frame)
Missing values are filled by interpolation in time; a channel with no value at all stays NaN and becomes 0
after scaling (its mask says so). Sequences longer than MAX_LEN are stored shortened: model A resamples them
(it looks at the whole repetition), model B keeps their middle (it looks at 2-second windows).
"""
from __future__ import annotations

import pickle

import numpy as np

from models.common.data import ARTIFACTS
from models.recognition.windows import FEATURES, feature_names

FPS = 30
MIN_LIMB_RATIO = 0.4               # data_pipeline.features.MIN_LIMB_RATIO
MAX_LEN = 256
N_CHANNELS = 32
VALUE_CHANNELS = 24                # scaled; the 8 masks are not
ANGLES = ["elbow_left", "elbow_right", "shoulder_left", "shoulder_right", "hip_left", "hip_right", "knee_left",
          "knee_right"]
OTHER = ["trunk_tilt_left", "trunk_tilt_right", "trunk_tilt_mid", "trunk_lean", "shoulder_line_tilt",
         "hip_line_tilt", "shoulder_width", "hip_width"]
VERSION = 1
CACHE = ARTIFACTS / "deep" / "sequences.pkl"


def fill_time(x: np.ndarray) -> np.ndarray:
    """Fill NaNs of every column by linear interpolation in time (ends hold their nearest value)."""
    out = x.copy()
    idx = np.arange(len(x))
    for j in range(x.shape[1]):
        ok = np.isfinite(x[:, j])
        if ok.any() and not ok.all():
            out[:, j] = np.interp(idx, idx[ok], x[ok, j])
    return out


def prepare(feats: np.ndarray, names: list[str]) -> np.ndarray:
    """[T, 24] frame features -> [T, 32] channels (see the module text)."""
    col = {n: i for i, n in enumerate(names)}
    angles = feats[:, [col[a] for a in ANGLES]].astype(np.float64)
    rel = feats[:, [col[f"{a}_reliability"] for a in ANGLES]].astype(np.float64)
    with np.errstate(invalid="ignore"):
        missing = ~np.isfinite(angles) | ~(rel >= MIN_LIMB_RATIO)
    angles[missing] = np.nan
    values = fill_time(np.concatenate([angles, feats[:, [col[o] for o in OTHER]].astype(np.float64)], axis=1))
    speed = np.zeros_like(values[:, :8])
    if len(values) > 1:
        speed[1:] = np.diff(values[:, :8], axis=0) * FPS
        speed[0] = speed[1]
    return np.concatenate([values, speed, missing.astype(np.float64)], axis=1).astype(np.float32)


def shorten(x: np.ndarray, mode: str, max_len: int = MAX_LEN) -> np.ndarray:
    """mode "whole": resample to max_len frames (speeds stay in degrees per second); "windows": keep the middle."""
    n = len(x)
    if n <= max_len:
        return x
    if mode == "windows":
        s = (n - max_len) // 2
        return x[s:s + max_len]
    t_old, t_new = np.linspace(0, 1, n), np.linspace(0, 1, max_len)
    return np.stack([np.interp(t_new, t_old, x[:, j]) for j in range(x.shape[1])], axis=1).astype(np.float32)


def load(rec_ids: set[str], datasets: list[str]) -> dict[str, np.ndarray]:
    """{rec_id: [T, 32]} at full length (cached in models/artifacts/deep/sequences.pkl)."""
    if CACHE.exists():
        with open(CACHE, "rb") as f:
            cached = pickle.load(f)
        if cached.get("version") == VERSION and rec_ids <= set(cached["seqs"]):
            return {r: cached["seqs"][r] for r in rec_ids}
    names = feature_names()
    seqs = {}
    for ds in datasets:
        with open(FEATURES / ds / "frames.pkl", "rb") as f:
            for item in pickle.load(f):
                if item["rec_id"] in rec_ids:
                    seqs[item["rec_id"]] = prepare(np.asarray(item["features"]), names)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "wb") as f:
        pickle.dump({"version": VERSION, "seqs": seqs}, f, protocol=pickle.HIGHEST_PROTOCOL)
    return seqs


def pack(seqs: list[np.ndarray], mode: str) -> tuple[np.ndarray, np.ndarray]:
    """Stack sequences into [N, C, L] (zero-padded at the end; C = 32 frame channels, or 65 joint channels) and
    their lengths [N]."""
    short = [shorten(s, mode) for s in seqs]
    lengths = np.array([len(s) for s in short], dtype=np.int64)
    out = np.zeros((len(short), short[0].shape[1], lengths.max()), dtype=np.float32)
    for i, s in enumerate(short):
        out[i, :, :len(s)] = s.T
    return out, lengths


class Scaler:
    """Mean and standard deviation of every value channel over the real frames of the TRAINING sequences."""

    def fit(self, x: np.ndarray, lengths: np.ndarray) -> Scaler:
        valid = np.arange(x.shape[2])[None, :] < lengths[:, None]                 # [N, L]
        v = np.where(valid[:, None, :], x[:, :VALUE_CHANNELS], np.nan)
        self.mean = np.nanmean(v, axis=(0, 2))
        self.std = np.nanstd(v, axis=(0, 2))
        self.std[~(self.std > 1e-6)] = 1.0
        self.mean = np.nan_to_num(self.mean)
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        out = x.copy()
        out[:, :VALUE_CHANNELS] = (x[:, :VALUE_CHANNELS] - self.mean[None, :, None]) / self.std[None, :, None]
        return np.nan_to_num(out, nan=0.0)
