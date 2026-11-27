"""F1's phase labels, made by rules from the exercise's main angle (guide 06, F1), and how label sequences are
compared.

Main angle = the angle of the app's rule (backend/app/seed/library.py): knee for the squat and knee extension, hip
for sit-to-stand, shoulder for abduction and flexion, elbow for elbow flexion; of the two sides the one that moves
more in the rep. The angle (frame channels 0-7 of models/deep/sequences.py, 30 fps) is smoothed over 5 frames, its
speed taken from neighbouring frames. With start = the median of the first 5 frames, peak = the frame furthest
from the start, range R = that distance, and d = how far a frame has moved towards the peak (0 at the start,
1 at the peak):

  hold       d >= 0.9 and slow
  rest       d <= 0.1 and slow
  going      otherwise, up to the peak frame
  returning  otherwise, after the peak frame

slow = speed below SLOW x R per second. Reps whose main angle moves less than MIN_RANGE degrees, or is reliable in
fewer than half the frames, get no labels.
"""
from __future__ import annotations

import numpy as np

PHASES = ("rest", "going", "hold", "returning")
REST, GOING, HOLD, RETURNING = range(4)
FPS = 30
MAIN = {"squat": "knee", "knee_extension": "knee", "sit_to_stand": "hip", "shoulder_abduction": "shoulder",
        "shoulder_flexion": "shoulder", "elbow_flexion": "elbow"}
ANGLES = ["elbow_left", "elbow_right", "shoulder_left", "shoulder_right", "hip_left", "hip_right", "knee_left",
          "knee_right"]                                         # channels 0-7, masks 24-31
NEAR = 0.10
SLOW = 0.5
SMOOTH = 5
MIN_RANGE = 15.0
MIN_RELIABLE = 0.5


def smooth(a: np.ndarray, n: int = SMOOTH) -> np.ndarray:
    """Centred moving average (the ends average what they have)."""
    if len(a) < 2 or n <= 1:
        return a.astype(np.float64)
    k = np.ones(n)
    num = np.convolve(a, k, mode="same")
    den = np.convolve(np.ones_like(a), k, mode="same")
    return num / den


def main_channel(seq: np.ndarray, family: str) -> int | None:
    """The channel of the main angle that moves more (or None when neither side is reliable enough)."""
    joint = MAIN[family]
    best, best_range = None, -1.0
    for side in ("left", "right"):
        c = ANGLES.index(f"{joint}_{side}")
        ok = seq[:, 24 + c] < 0.5
        if ok.mean() < MIN_RELIABLE:
            continue
        a = seq[ok, c]
        r = float(np.percentile(a, 95) - np.percentile(a, 5))
        if r > best_range:
            best, best_range = c, r
    return best


def rule_labels(angle: np.ndarray) -> np.ndarray | None:
    """Phase per frame from one angle series (degrees, 30 fps); None when the angle hardly moves."""
    a = smooth(np.asarray(angle, dtype=np.float64))
    if len(a) < 2 * SMOOTH:
        return None
    start = float(np.median(a[:SMOOTH]))
    peak = int(np.argmax(np.abs(a - start)))
    r = abs(a[peak] - start)
    if r < MIN_RANGE:
        return None
    d = (a - start) * np.sign(a[peak] - start) / r
    speed = np.abs(np.gradient(a)) * FPS
    slow = speed < SLOW * r
    out = np.where(np.arange(len(a)) <= peak, GOING, RETURNING)
    out[(d <= NEAR) & slow] = REST
    out[(d >= 1 - NEAR) & slow] = HOLD
    return out.astype(np.int64)


def labels_for(seq: np.ndarray, family: str) -> tuple[np.ndarray | None, int | None]:
    c = main_channel(seq, family)
    if c is None:
        return None, None
    return rule_labels(seq[:, c]), c


# ---------------------------------------------------------------- comparing label sequences
def borders(lab: np.ndarray) -> tuple[float, float, float]:
    """Frames of the 3 borders: movement starts (first frame not rest), the peak is reached (first hold or
    returning frame), movement ends (the frame after the last non-rest frame). NaN when a border is missing."""
    lab = np.asarray(lab)
    moving = np.flatnonzero(lab != REST)
    top = np.flatnonzero((lab == HOLD) | (lab == RETURNING))
    b1 = float(moving[0]) if len(moving) else np.nan
    b2 = float(top[0]) if len(top) else np.nan
    b3 = float(moving[-1] + 1) if len(moving) else np.nan
    return b1, b2, b3


def changes(lab: np.ndarray) -> int:
    """How often the phase changes (rest-going-hold-returning-rest = 4; without a hold 3)."""
    lab = np.asarray(lab)
    return int((lab[1:] != lab[:-1]).sum()) if len(lab) > 1 else 0
