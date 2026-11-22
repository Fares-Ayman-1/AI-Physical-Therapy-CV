"""2-second windows: what model B sees, like the app, which looks at the last 2 seconds of movement.

From every repetition's frame features (data/interim/6_features/<dataset>/frames.pkl, 30 fps, [T, 24]):
  centre      the centred 60-frame window: the one used for validation and testing
  random_1/2  random 60-frame windows (training only, as augmentation); none for reps of 60 frames or less
Repetitions shorter than 60 frames are padded by repeating their first and last frame (the rest pose), as
the live camera sees the rest pose around a short repetition.

Every window is summarised with the pipeline's own function (data_pipeline.features.summarize), so a
window has the same 184 summary numbers as a whole repetition. The windows are cached in
models/artifacts/recognition/windows.pkl.
"""
from __future__ import annotations

import json
import pickle
import zlib

import numpy as np
import pandas as pd

from models.common.data import ARTIFACTS, ROOT

WINDOW = 60
FPS = 30
N_RANDOM = 2
SEED = 20261113
VERSION = 1                                       # change when the windows change, to rebuild the cache
FEATURES = ROOT / "data" / "interim" / "6_features"
CACHE = ARTIFACTS / "recognition" / "windows.pkl"


def feature_names() -> list[str]:
    return [d["name"] for d in json.loads((FEATURES / "feature_names.json").read_text(encoding="utf-8"))]


def cut(feats: np.ndarray, start: int, window: int = WINDOW) -> np.ndarray:
    """A [window, n] slice starting at `start`; shorter sequences padded with their first and last frame."""
    n = len(feats)
    if n >= window:
        return feats[start:start + window]
    before = (window - n) // 2
    after = window - n - before
    return np.concatenate([np.repeat(feats[:1], before, axis=0), feats, np.repeat(feats[-1:], after, axis=0)])


def starts(n_frames: int, rec_id: str, n_random: int = N_RANDOM, window: int = WINDOW) -> list[tuple[str, int]]:
    """[("centre", s), ("random_1", s), ...]; the random starts depend only on the rec_id and SEED."""
    out = [("centre", max(0, (n_frames - window) // 2))]
    if n_frames > window:
        rng = np.random.default_rng([SEED, zlib.crc32(rec_id.encode())])
        out += [(f"random_{i + 1}", int(rng.integers(0, n_frames - window + 1))) for i in range(n_random)]
    return out


def summaries(rec_ids: set[str], datasets: list[str]) -> pd.DataFrame:
    """One row per (rec_id, window) with the 184 summary columns."""
    from data_pipeline.features import summarize
    names = feature_names()
    t = np.arange(WINDOW, dtype=np.float64) / FPS
    rows = []
    for ds in datasets:
        with open(FEATURES / ds / "frames.pkl", "rb") as f:
            frames = pickle.load(f)
        for item in frames:
            if item["rec_id"] not in rec_ids:
                continue
            feats = np.asarray(item["features"], dtype=np.float64)
            for kind, s in starts(len(feats), item["rec_id"]):
                row = {"rec_id": item["rec_id"], "window": kind, "window_start": s}
                row.update(summarize(names, cut(feats, s), t))
                rows.append(row)
    return pd.DataFrame(rows)


def load(table: pd.DataFrame) -> pd.DataFrame:
    """The windows of every row of `table` (cached; rebuilt when rows are missing or VERSION changed)."""
    need = set(table.rec_id)
    if CACHE.exists():
        with open(CACHE, "rb") as f:
            cached = pickle.load(f)
        if cached.get("version") == VERSION and need <= set(cached["windows"].rec_id):
            w = cached["windows"]
            return w[w.rec_id.isin(need)].reset_index(drop=True)
    w = summaries(need, sorted(table.dataset.unique()))
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "wb") as f:
        pickle.dump({"version": VERSION, "windows": w}, f, protocol=pickle.HIGHEST_PROTOCOL)
    return w
