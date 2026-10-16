# 09 — Phase 3 (CLEAN): smooth, complete movements, seen like the app sees them

After phase 2 every recording has the same 13 joints and the same axes, but the recordings are still
very different from what the app sees:

- different speeds (7 to 60 frames per second);
- holes, glitches and sometimes a skeleton on the wrong thing (a chair, someone walking past);
- 3D points in metres, while the app only has a **2D picture** from one camera.

Phase 3 makes every recording look like the app's view:

- 30 frames per second;
- short holes filled, spikes removed, impossible bodies removed;
- hips at 0, sizes in **torso lengths**;
- smoothed with **the app's own filter**;
- turned into 2D camera views.

Nothing is deleted silently. Every recording keeps **flags**, and `meta["usable"]` says whether to
train on it.

```
2_mapped/<dataset>  --clean_recording()-->  3_clean/<dataset>   one Recording per VIEW
                                            (+ stats.csv, report.md, skeleton_check.png, cleaning_check.png)
```

---

**File:** [`data_pipeline/clean.py`](../../../data_pipeline/clean.py) — 519 lines

## Lines 1–25 — docstring

```python
"""Phase 3 (CLEAN): smooth, complete and comparable movements, seen like the app sees them.

    python -m data_pipeline.clean                 # every dataset found in data/interim/2_mapped
    python -m data_pipeline.clean irds kimore     # only some

Steps for every recording (input: data/interim/2_mapped, 13 joints, common axes):
  0. left/right swaps (video only)      MediaPipe sometimes swaps the left and right arm (or leg)
                                         for a frame; if swapping back is much smoother, swap back
  1. low-confidence points -> missing   (Kinect "not tracked", MediaPipe visibility < 0.5)
 1b. impossible bodies -> missing       a whole frame whose skeleton cannot be a real body: upside down,
                                         or (video) far smaller/bigger than the person's usual torso
                                         (the model jumped to a chair or to someone walking past)
  2. remove spikes                     (a point that jumps away for 1-3 frames and comes back)
  3. trim the start/end                 (frames where a CORE joint - shoulders, hips - is missing)
  4. resample to 30 fps                 (using the REAL time of every frame) and fill holes
                                         up to 0.5 s; longer holes stay missing (never invented)
  5. centre and scale                   (median hip centre -> 0, median torso length -> 1)
  6. smooth                             (the app's One-Euro filter; not ExeCheck: already smoothed)
  7. 2D views like the app's camera     3D data -> a FRONT view and a SIDE view (virtual camera);
                                         video data -> its real camera view (x, y)
  8. quality flags                      nothing is deleted: meta["quality_flags"], meta["usable"]

Output (data/interim/3_clean/): <dataset>/recordings.pkl (+ index.csv, warnings.txt),
report.md, skeleton_check.png and cleaning_check.png (a joint before / after cleaning).
"""
```

- **1** — the goal: movements that are smooth, complete and comparable, **as the app sees them**.
- **3–4** — the commands: all datasets, or only the ones you name.
- **6–21** — the steps, in the order the code runs them. Each step is explained below where its code is.
  Step **1b** was added after step 1 had already been numbered: it removes whole frames whose skeleton
  cannot be a real body.
- **23–24** — what is written to `data/interim/3_clean/`.

## Lines 26–37 — imports

```python
from __future__ import annotations

import argparse
import time

import numpy as np
import pandas as pd

from .readers.common import Log
from .recording import INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13
```

- **26** — lets us write type hints like `float | None` anywhere (they are kept as text, never run).
- **28–29** — `argparse` reads the command line; `time` measures how long each dataset takes.
- **31–32** — `numpy` for the arrays; `pandas` for the statistics table and the report.
- **34** — `Log` collects warnings instead of crashing (page 05).
- **35** — `INTERIM` = `data/interim/`; `load_dataset`/`save_dataset` read and write `recordings.pkl`.
- **36** — report helpers shared by all phases: `ORDER` (the dataset order 01…06), `TITLES`
  (`"03 KERAAL"`…), `draw_check` (the skeleton picture), `write_report` (the `report.md` page).
- **37** — the 13 common joint names.

## Lines 39–55 — the settings

```python
# ---------------------------------------------------------------- settings (decided with the team)
TARGET_FPS = 30.0        # every dataset at the same speed
MAX_GAP_S = 0.5          # longest hole we fill
MIN_CONF = 0.5           # points with less confidence are treated as missing (same as the app's VISIBLE)
SPIKE_TORSO = 0.25       # a jump of more than 1/4 torso that comes straight back is a glitch
SPIKE_MAX_FRAMES = 3     # ... lasting 1-3 samples (MediaPipe glitches at 10 fps can last 2-3 frames)
SPIKE_MAX_SPAN_S = 0.6   # ... and the samples before/after it are at most 0.6 s apart
# Shoulders + hips: needed to centre and scale the body. They decide trimming and "many_holes".
# Other joints may be missing (e.g. legs outside a phone picture in an arm exercise): their own
# missing share is stored in meta["missing_by_joint"] so later phases decide per exercise.
# The app's One-Euro filter (prototype/pt_demo/filters.py) uses beta = 0.01 per pixel/s. In the app a
# torso is ~115 px (measured: 14-18 % of the picture height in real videos, 720p), so in torso
# units beta = 0.01 * 115 = ~1.15. Same smoothing as the app, in our units.
ONE_EURO = {"min_cutoff": 1.2, "beta": 1.15, "d_cutoff": 1.0}
NO_SMOOTHING = {"execheck"}   # the authors already low-pass filtered it (7.5 Hz)
SWAP_MIN_JUMP = 0.2      # a limb must jump more than 0.2 torso before we consider a left/right swap
SWAP_RATIO = 0.5         # ... and swapping must make the movement at least 2x smoother
```

All the numbers the phase uses are at the top, so they can be changed in one place.

- **40** — `TARGET_FPS`: every recording ends at 30 frames per second, about what the app's webcam gives.
- **41** — `MAX_GAP_S`: a hole of up to 0.5 s (15 frames at 30 fps) is filled; a longer one stays empty.
- **42** — `MIN_CONF`: a point the sensor is less than 50 % sure about is treated as missing. The app
  uses the same limit (`VISIBLE` in `pt_demo/landmarks.py`).
- **43–45** — what counts as a **spike**:
  - the point jumps more than ¼ torso away;
  - the jump lasts 1 to 3 samples;
  - the samples just before and after it are at most 0.6 s apart.
- **46–48** — a comment: shoulders and hips (the "core") decide trimming and "too many holes". A leg
  outside a phone picture during an arm exercise must not throw the recording away. Each joint's
  missing share is stored in `meta["missing_by_joint"]`, so later phases can decide per exercise.
- **49–52** — the One-Euro settings, converted from the app's units:
  - The app filters **pixels**, with `beta = 0.01` per pixel/second. We work in **torso lengths**,
    and in the app a torso is about 115 px tall.
  - A speed of 1 torso/s is therefore 115 px/s. To get the same smoothing, beta must be 115 times
    bigger: 0.01 × 115 ≈ **1.15**.
  - `min_cutoff` and `d_cutoff` do not depend on units, so they stay as in the app.
- **53** — ExeCheck's authors already smoothed their data, so we don't smooth it a second time.
- **54–55** — the left/right swap fix (step 0): a limb must jump more than 0.2 torso, and swapping the
  labels must make the jump at least 2 times smaller (0.5).

## Lines 56–67 — impossible bodies and the flags

```python
# Impossible bodies. Limits measured on all datasets (2026-10-16): in UI-PRMD, IRDS and ExeCheck no frame
# has the torso (hips -> shoulders) more than 120 deg away from "up"; people lying down are at ~90-100 deg.
# In video, MediaPipe's chair fits were 0.4-0.56 x the person's usual torso, people walking past > 1.5 x,
# while 90 % of all KERAAL frames are 0.83-1.17 x. Kinect (3D) is not size-checked: a real body, and one IRDS
# wheelchair session has a steady but longer torso (noted as torso_size_unusual, not removed).
UPSIDE_DOWN_DEG = 120
BODY_SIZE_RANGE = (0.6, 1.5)     # video: torso / the person's usual torso (same person + exercise)
MAX_WRONG_BODY_SHARE = 0.2       # more wrong-body frames than this -> the rest is not trusted either
MIN_DURATION_S = 0.5
MAX_MISSING_SHARE = 0.2  # more missing points than this after cleaning -> not usable
HARD_FLAGS = {"too_short", "many_holes", "excluded_by_authors", "side_mismatch", "mirror_suspect", "wrong_body"}
SOFT_FLAGS = ["long_gap", "patient_not_visible", "not_facing_camera", "mirror_test_low_video", "torso_size_unusual"]
```

- **56–60** — how the limits were found: they were **measured on all datasets** first (2026-10-16).
  - No Kinect frame in UI-PRMD, IRDS or ExeCheck has the torso more than 120° from "up". People lying
    down are at about 90–100°.
  - In video, MediaPipe's chair fits were 0.4–0.56 × the person's usual torso, and people walking past
    were above 1.5 ×. 90 % of all KERAAL frames are between 0.83 and 1.17 ×.
- **61** — `UPSIDE_DOWN_DEG = 120`: a torso pointing more than 120° away from up is upside down.
- **62** — `BODY_SIZE_RANGE`: in video, a frame's torso must be 0.6 to 1.5 times the person's usual
  torso (same person, same exercise).
- **63** — if more than 20 % of a recording's frames were impossible bodies, we don't trust the rest
  either.
- **64** — a recording shorter than 0.5 s is useless.
- **65** — if shoulders or hips are missing in more than 20 % of the frames after cleaning, the
  recording is not usable.
- **66** — `HARD_FLAGS` (a set): any one of these makes a recording **not usable**.
- **67** — `SOFT_FLAGS` (a list): only notes, written in the report.

## Lines 69–73 — joint numbers

```python
J = {n: i for i, n in enumerate(COMMON_13)}
LS, RS, LH, RH = J["left_shoulder"], J["right_shoulder"], J["left_hip"], J["right_hip"]
CORE = [LS, RS, LH, RH]
SWAP_GROUPS = [([J["left_elbow"], J["left_wrist"]], [J["right_elbow"], J["right_wrist"]]),   # arms
               ([J["left_knee"], J["left_ankle"]], [J["right_knee"], J["right_ankle"]])]     # legs
```

- **69** — `J`: joint name → column (`J["left_hip"]` = 7).
- **70** — the four core joints: left/right shoulder (1, 2) and left/right hip (7, 8).
- **71** — `CORE`: the list of those four.
- **72–73** — `SWAP_GROUPS`: for the swap fix, each limb is a pair (left joints, right joints): the arms
  are elbow + wrist, the legs are knee + ankle.

## Lines 76–84 — `frame_times()`: the real time of every frame

```python
# ---------------------------------------------------------------- the steps
def frame_times(rec: Recording) -> np.ndarray:
    """Real time (s) of every frame: recorded times if we have them, else frame number / fps."""
    if "time_s" in rec.extra and len(rec.extra["time_s"]) == rec.n_frames:
        return np.asarray(rec.extra["time_s"], dtype=np.float64)
    if "frame_index" in rec.extra:
        video_fps = rec.fps * rec.meta.get("stride", 1)
        return np.asarray(rec.extra["frame_index"], dtype=np.float64) / video_fps
    return np.arange(rec.n_frames, dtype=np.float64) / rec.fps
```

- **76** — a separator comment: the step functions start here.
- **79–80** — if the reader stored real times (IRDS drops frames, KIMORE has timestamps), use them.
  Assuming "frame number ÷ fps" there would make the movement look faster or slower than it was.
- **81–83** — video: the frame's number in the video ÷ the video's fps. `rec.fps` is the pose fps. With
  `stride` = 2 (QEVD, every 2nd frame) the video itself runs 2 times faster.
- **84** — otherwise: frame number ÷ fps.

## Lines 87–91 — `torso_length()`

```python
def torso_length(p: np.ndarray, dims: int = 3) -> float:
    """Median distance mid-shoulder -> mid-hip over the recording (in the recording's units).
    dims=2 for video data: MediaPipe's depth guess would make the torso look longer."""
    t = np.linalg.norm(((p[:, LS] + p[:, RS]) / 2 - (p[:, LH] + p[:, RH]) / 2)[:, :dims], axis=1)
    return float(np.nanmedian(t)) if np.isfinite(t).any() else float("nan")
```

- **90** — for every frame: middle of the shoulders minus middle of the hips, keep the first `dims`
  coordinates, and take the length of that vector.
- **91** — the median over all frames (`nanmedian` ignores missing frames); NaN if no frame has a torso.
- `dims = 2` for video: MediaPipe's depth (z) is only a guess and would make the torso look longer.

## Lines 94–100 — `body_size()`: one recording's torso

```python
def body_size(rec: Recording) -> float:
    """The recording's torso length once low-confidence points are removed (2D for video).
    usual_torsos() takes the median of these per person + exercise."""
    p = rec.joints.astype(np.float64).copy()
    conf = rec.extra.get("confidence", np.ones(p.shape[:2]))
    p[conf < MIN_CONF] = np.nan
    return torso_length(p, dims=3 if rec.meta.get("depth_reliable", True) else 2)
```

- **97** — a float64 copy (the phase-2 data is never changed).
- **98** — the confidence of every point (all 1 if the dataset has none).
- **99** — hide low-confidence points, as in step 1.
- **100** — the torso length: 3D for Kinect, 2D for video.

## Lines 103–108 — `usual_torsos()`: each person's usual size

```python
def usual_torsos(recs: list[Recording]) -> dict:
    """{(subject, exercise): median torso over that person's recordings of that exercise}. A recording
    where the pose model mostly followed a chair has a wrong median of its own; the person's other
    recordings still give the right size."""
    sizes = pd.DataFrame([(r.subject, r.exercise, body_size(r)) for r in recs], columns=["subject", "exercise", "size"])
    return sizes.groupby(["subject", "exercise"])["size"].median().to_dict()
```

- **107** — a small table, one row per recording: person, exercise, torso size.
- **108** — group by (person, exercise), take the median of each group, and turn it into a dictionary:
  `{("keraal_G3_P1", "hiding_face"): 0.165, ...}`.

> **Why the person's other recordings?** In KERAAL recording `G3-CTK-P1T3-Unknown-E3B3-1`, MediaPipe
> followed an empty chair in more than half of the frames. That recording's own median torso is the
> **chair's** (0.09), but P1's other 59 recordings of the same exercise say 0.165. The median of all of
> them is still 0.165, so the chair frames stand out.

## Lines 111–124 — `wrong_body_frames()`: frames that cannot be a real body

```python
def wrong_body_frames(p: np.ndarray, dims: int, usual_torso: float | None = None) -> np.ndarray:
    """True for frames whose skeleton cannot be a real body:
    - upside down: the torso (mid-hip -> mid-shoulder) points more than UPSIDE_DOWN_DEG away from up;
    - only if usual_torso is given (video): the torso is outside BODY_SIZE_RANGE x usual_torso.
    Frames without shoulders and hips are not judged (False)."""
    v = ((p[:, LS] + p[:, RS]) / 2 - (p[:, LH] + p[:, RH]) / 2)[:, :dims]
    length = np.linalg.norm(v, axis=1)
    seen = np.isfinite(length) & (length > 0)
    bad = np.zeros(len(p), dtype=bool)
    bad[seen] = v[seen, 1] / length[seen] < np.cos(np.radians(UPSIDE_DOWN_DEG))
    if usual_torso is not None and np.isfinite(usual_torso) and usual_torso > 0:
        ratio = length[seen] / usual_torso
        bad[seen] |= (ratio < BODY_SIZE_RANGE[0]) | (ratio > BODY_SIZE_RANGE[1])
    return bad
```

- **116** — `v` = the torso vector (mid-hip → mid-shoulder) in every frame.
- **117** — its length.
- **118** — `seen` = frames that have a torso (shoulders and hips present, length > 0). Only these are
  judged.
- **119** — start with "no frame is bad".
- **120** — the **upside-down test**. `v[:, 1] / length` is the cosine of the angle between the torso
  and "up" (0, 1, 0). cos(120°) = −0.5, so a value below −0.5 means more than 120° from up.
- **121–123** — the **size test**, only when the person's usual torso is given (video):
  ratio = torso ÷ usual torso, and outside 0.6–1.5 is bad. `|=` means "also bad if this is true".
- **124** — True/False for every frame.

> **Key idea — the angle test in numbers.** Standing: v = (0, 0.5) → cos = 1 → 0° ✓. Lying down
> (MobiPhysio hip flexion): v = (0.5, −0.04) → cos = −0.08 → 95° ✓ (kept). Fitted upside down
> (KERAAL P3): v = (0.02, −0.5) → cos = −1.0 → 178° ✗ (removed). The size test: P1's usual torso is
> 0.165; a chair frame with torso 0.07 gives 0.07 ÷ 0.165 = 0.42 < 0.6 ✗. Someone walking past with
> torso 0.40 gives 2.4 > 1.5 ✗.

## Lines 127–148 — `fix_left_right_swaps()` (step 0, video only)

```python
def fix_left_right_swaps(p: np.ndarray, conf: np.ndarray, min_jump: float) -> tuple[np.ndarray, np.ndarray, int]:
    """MediaPipe sometimes gives the left arm's points to the right arm for a frame (seen in KERAAL:
    both wrists swap places, then swap back). For every frame and limb (elbow+wrist, knee+ankle):
    compare the jump from the last known position when keeping the labels vs. when swapping them.
    If keeping means a big jump (> min_jump) and swapping is at least 2x smoother, swap back."""
    p, conf = p.copy(), conf.copy()
    swaps = 0
    last = p[0].copy()
    for i in range(1, len(p)):
        for left, right in SWAP_GROUPS:
            cl, cr, pl, pr = p[i, left, :2], p[i, right, :2], last[left, :2], last[right, :2]
            if not (np.isfinite(cl).all() and np.isfinite(cr).all() and np.isfinite(pl).all() and np.isfinite(pr).all()):
                continue
            keep = np.linalg.norm(cl - pl, axis=1).sum() + np.linalg.norm(cr - pr, axis=1).sum()
            swap = np.linalg.norm(cl - pr, axis=1).sum() + np.linalg.norm(cr - pl, axis=1).sum()
            if keep > min_jump and swap < SWAP_RATIO * keep:
                p[i, left], p[i, right] = p[i, right].copy(), p[i, left].copy()
                conf[i, left], conf[i, right] = conf[i, right].copy(), conf[i, left].copy()
                swaps += 1
        ok = np.isfinite(p[i]).all(axis=1)
        last[ok] = p[i, ok]
    return p, conf, swaps
```

- **132** — copies, so the input is not changed.
- **133** — how many swaps we fixed.
- **134** — `last` = the last known position of every joint.
- **135** — every frame from the second one.
- **136** — first the arms, then the legs.
- **137** — `cl`, `cr` = the current left and right points; `pl`, `pr` = the last known left and right.
  Only x and y (`:2`): in video z is a guess.
- **138–139** — if any of them is missing, we can't compare, so skip.
- **140** — `keep`: how far the points moved if the labels are right (left → left, right → right).
- **141** — `swap`: how far they moved if the labels are wrong (left → right, right → left).
- **142** — a swap only when keeping means a **big** jump (more than `min_jump`) **and** swapping is at
  least 2 times smaller.
- **143–144** — swap the points back, and their confidence too. `.copy()` is needed: without it both
  sides would point to the same numbers while swapping.
- **145** — count it.
- **146–147** — update the last known position of every joint that is present in this frame.
- **148** — the fixed points, confidences and count.

> **Key idea — the swap test in numbers (wrist only).** Last frame: left wrist (0.3, 1.0), right wrist
> (−0.3, 1.0). This frame MediaPipe says left (−0.3, 1.0), right (0.3, 1.0). keep = 0.6 + 0.6 = 1.2;
> swap = 0 + 0 = 0. 1.2 is big and 0 < 0.5 × 1.2, so we swap back. A real slow arm crossing moves a few
> hundredths per frame: `keep` stays small, so nothing happens (a test checks this).

## Lines 151–176 — `remove_spikes()` (step 2)

```python
def remove_spikes(p: np.ndarray, t: np.ndarray, limit: float, dims: int = 3) -> tuple[np.ndarray, int]:
    """Mark as missing a point that jumps more than `limit` away for 1 to SPIKE_MAX_FRAMES frames
    while the samples just before and after agree with each other (closer than limit/2) and are
    at most SPIKE_MAX_SPAN_S apart. Works per joint on its VALID samples only, so a glitch next
    to a missing frame is still found. Smooth fast movements are not touched: there the samples
    before and after are far apart (the joint does not come straight back)."""
    p = p.copy()
    removed = 0
    for j in range(p.shape[1]):
        ok = np.flatnonzero(np.isfinite(p[:, j, :dims]).all(axis=1))
        q, tq, n = p[ok, j, :dims], t[ok], len(ok)
        bad = np.zeros(n, dtype=bool)
        for width in range(1, SPIKE_MAX_FRAMES + 1):
            if n < width + 2:
                break
            before, after = q[:n - width - 1], q[width + 1:]
            spike = ((np.linalg.norm(before - after, axis=1) < limit / 2)
                     & (tq[width + 1:] - tq[:n - width - 1] <= SPIKE_MAX_SPAN_S))
            for k in range(1, width + 1):
                c = q[k:n - width - 1 + k]
                spike &= (np.linalg.norm(c - before, axis=1) > limit) & (np.linalg.norm(c - after, axis=1) > limit)
            for k in range(1, width + 1):
                bad[np.flatnonzero(spike) + k] = True
        p[ok[bad], j] = np.nan
        removed += int(bad.sum())
    return p, removed
```

- **157–158** — a copy and a counter.
- **159** — one joint at a time.
- **160** — `ok` = the frame numbers where this joint has a value. We work on these **valid samples
  only**, so a glitch right next to a missing frame is still found.
- **161** — `q` = its points, `tq` = their times, `n` = how many.
- **162** — `bad` marks the samples to remove.
- **163** — try runs of 1, 2 and 3 samples.
- **164–165** — too few samples for a run of this width, so stop.
- **166** — for a run of `width` samples starting at sample i+1: `before` = sample i and `after` =
  sample i+width+1. The two slices line up every possible run at once (no inner loop over frames).
- **167–168** — condition 1: the samples before and after the run **agree** (closer than half the
  limit) and are at most 0.6 s apart.
- **169–171** — condition 2: **every** sample inside the run is more than the limit away from both
  `before` and `after`. `&=` means "and also".
- **172–173** — mark the samples of each run that passed.
- **174** — `ok[bad]` turns sample numbers back into frame numbers; those points become NaN.
- **175–176** — count and return.

> **Key idea — spike or real movement?** limit = 0.25 torso. A knee's height over 4 samples: 0.55,
> 0.55, **1.35**, 0.55 → before = after = 0.55 (they agree), and 1.35 is 0.8 away from both → a spike,
> removed. A fast arm raise: 0.0, 0.5, 1.0 → before (0.0) and after (1.0) are 1.0 apart → they don't
> agree → kept. A real movement doesn't come straight back.

## Lines 179–185 — `trim()` (step 3)

```python
def trim(p: np.ndarray, t: np.ndarray, extra: dict) -> tuple[np.ndarray, np.ndarray, dict] | None:
    """Cut start/end frames where a core joint (shoulders, hips) is missing."""
    good = np.flatnonzero(np.isfinite(p[:, CORE]).all(axis=(1, 2)))
    if len(good) < 2:
        return None
    a, b = good[0], good[-1] + 1
    return p[a:b], t[a:b], {k: v[a:b] for k, v in extra.items()}
```

- **181** — the frames where all four core joints are present.
- **182–183** — fewer than 2 such frames: nothing to keep (`None`).
- **184** — from the first good frame to the last one (+1, because a slice stops **before** its end).
- **185** — cut the points, the times and every extra array (the confidence) the same way.

## Lines 188–208 — `resample()` (step 4): 30 fps on the real time line

```python
def resample(p: np.ndarray, t: np.ndarray, fps: float = TARGET_FPS, max_gap: float = MAX_GAP_S):
    """Linear interpolation of every joint onto a regular time grid, using only real samples.
    Between two real samples more than `max_gap` apart the result stays NaN.
    -> (values [T', J, C], new times [T'], filled [T', J] = True where a hole was filled)."""
    t_new = np.arange(t[0], t[-1] + 1e-9, 1.0 / fps)
    out = np.full((len(t_new),) + p.shape[1:], np.nan)
    filled = np.zeros((len(t_new), p.shape[1]), dtype=bool)
    for j in range(p.shape[1]):
        idx = np.flatnonzero(np.isfinite(p[:, j]).all(axis=1))
        if len(idx) < 2:
            continue
        tv = t[idx]
        k = np.clip(np.searchsorted(tv, t_new, side="right"), 1, len(tv) - 1)
        t0, t1 = tv[k - 1], tv[k]
        gap = t1 - t0
        good = (t_new >= tv[0]) & (t_new <= tv[-1]) & (gap <= max_gap + 1e-9)
        w = np.where(gap > 0, (t_new - t0) / np.where(gap > 0, gap, 1), 0.0)[:, None]
        val = p[idx[k - 1], j] * (1 - w) + p[idx[k], j] * w
        out[good, j] = val[good]
        filled[good, j] = (idx[k] - idx[k - 1] > 1)[good]
    return out, t_new, filled
```

- **192** — the new times: from the first to the last real time, every 1/30 s. `+ 1e-9` makes sure
  the last time is included even with rounding.
- **193** — the output, full of NaN: (new frames, joints, coordinates).
- **194** — `filled` = True where we filled a hole.
- **195** — one joint at a time.
- **196** — `idx` = the frames where this joint has a real value.
- **197–198** — fewer than 2 real values: nothing to draw a line between, so it stays NaN.
- **199** — `tv` = the times of those real values.
- **200** — `searchsorted(..., side="right")` gives, for every new time, the position of the first real
  time **after** it. `clip` keeps it between 1 and the last one, so `k − 1` and `k` always exist.
- **201** — `t0`, `t1` = the real times just before and just after each new time.
- **202** — the gap between them.
- **203** — a new time gets a value only if it is inside the real time range **and** the gap is at most
  0.5 s. A long hole stays empty: we never invent a movement.
- **204** — `w` = how far the new time is between `t0` (0) and `t1` (1). The inner `np.where` avoids
  dividing by zero.
- **205** — a straight line: value = (1 − w) × before + w × after.
- **206** — write only the good ones.
- **207** — "filled" if the two real samples were **not** neighbours (a missing frame was between them).
- **208** — the values, the new times and the filled marks.

> **Key idea — in numbers.** Real times 0.0, 0.1, 0.2, 0.7 s (frames 3–6 were missing). New time
> 0.45 s: the first real time after it is 0.7 (k = 3), so t0 = 0.2, t1 = 0.7, gap = 0.5 s ≤ 0.5 → filled.
> w = (0.45 − 0.2) ÷ 0.5 = 0.5 → exactly halfway between the two real values. If the gap had been 1.3 s,
> every new time inside it would stay NaN.

## Lines 211–229 — `one_euro()` (step 6): the app's filter

```python
def one_euro(p: np.ndarray, fps: float, min_cutoff: float, beta: float, d_cutoff: float) -> np.ndarray:
    """The app's One-Euro filter (same formulas as prototype/pt_demo/filters.py), for every
    coordinate at once, at a fixed fps. A missing value stays missing and restarts the filter."""
    dt = 1.0 / fps
    alpha = lambda cutoff: 1.0 / (1.0 + (1.0 / (2 * np.pi * cutoff)) / dt)
    out = np.full_like(p, np.nan)
    x_prev, dx_prev = p[0].copy(), np.zeros_like(p[0])
    out[0] = p[0]
    a_d = alpha(d_cutoff)
    for i in range(1, len(p)):
        x = p[i]
        ok = np.isfinite(x) & np.isfinite(x_prev)
        dx = np.where(ok, (x - x_prev) / dt, 0.0)
        dx_hat = a_d * dx + (1 - a_d) * dx_prev
        a = alpha(min_cutoff + beta * np.abs(dx_hat))
        x_hat = np.where(ok, a * x + (1 - a) * x_prev, x)     # no previous value -> start from x
        out[i] = x_hat
        x_prev, dx_prev = x_hat, np.where(ok, dx_hat, 0.0)
    return out
```

The same formulas as the app's `OneEuroFilter` (page 01, `filters.py`). The app filters one frame at a
time; here we filter a whole recording, all joints and coordinates at once. A test proves both give
the same numbers.

- **214** — `dt` = time between frames (1/30 s).
- **215** — `alpha(cutoff)`: how much of the new value to take. A `lambda` is a one-line function.
- **216** — the output, NaN at first.
- **217** — the last filtered value and the last speed.
- **218** — the first frame stays as it is.
- **219** — the alpha used to smooth the speed.
- **220–221** — every following frame.
- **222** — `ok` = places where both this value and the previous one exist.
- **223** — the raw speed (0 where we can't compute it).
- **224** — the smoothed speed.
- **225** — the cutoff grows with the speed. Fast movement → bigger alpha → the filter follows quickly
  (no lag). Slow movement → small alpha → strong smoothing (no jitter).
- **226** — the blend. Where there was no previous value (after a hole), start again from the new value.
- **227–228** — store, and remember for the next frame. The speed restarts at 0 after a hole.
- **229** — the smoothed recording.

> **Key idea — alpha in numbers.** dt = 1/30. Standing still: cutoff = 1.2 → alpha = 1 ÷ (1 + 30 ÷
> (2π × 1.2)) ≈ 0.20, so each frame moves only 20 % toward the new value (smooth). Moving at 2 torso/s:
> cutoff = 1.2 + 1.15 × 2 = 3.5 → alpha ≈ 0.42 (follows faster).

## Lines 232–240 — `face_forward()`: turn the 3D body to face the camera

```python
def face_forward(p: np.ndarray) -> tuple[np.ndarray, float]:
    """Turn the 3D body around the vertical axis so the hip line (right -> left) points to +x.
    The person then faces +z. One turn for the whole recording (rotation exercises keep their
    rotation). -> (turned points, angle in degrees)."""
    v = np.nanmedian(p[:, LH] - p[:, RH], axis=0)
    theta = float(np.arctan2(v[2], v[0]))
    c, s = np.cos(theta), np.sin(theta)
    ry = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])
    return p @ ry.T, float(np.degrees(theta))
```

- **236** — the median hip line (left hip − right hip) over the recording.
- **237** — its angle on the floor (in the x–z plane). `arctan2(z, x)` gives the angle of the
  point (x, z) with the correct sign in all four quarters.
- **238–239** — a rotation matrix around the vertical axis (y stays the same).
- **240** — turn every point (`@` = matrix multiplication), and return the angle in degrees.
- **One** angle for the whole recording: in a trunk-rotation exercise the person must still be seen
  turning.

> **In numbers.** Hip line (0.7, 0, 0.7): the person stands turned by 45°. θ = arctan2(0.7, 0.7) = 45°.
> After the turn the hip line is (0.99, 0, 0): pointing to +x, so the person faces +z (the camera).

## Lines 243–249 — `views()`: virtual cameras

```python
def views(p3: np.ndarray, side: str | None) -> dict:
    """Virtual cameras for a body facing +z (left = +x): front, and the side camera on the
    working side (left if not known). In the left-side view the person faces the image left."""
    side = side if side in ("left", "right") else "left"
    sign = -1.0 if side == "left" else 1.0
    return {"front": p3[..., [0, 1]],
            f"side_{side}": np.stack([sign * p3[..., 2], p3[..., 1]], axis=-1)}
```

- **246** — the side camera is on the working side; if it is not known, use the left.
- **247** — the sign that makes the side picture a real view (not a mirror).
- **248** — the **front** camera sees x (left–right) and y (up).
- **249** — the **side** camera sees z (forward–back) as its left–right, and y as up. The app's user
  may stand facing the camera **or** sideways, so the model learns both.

## Lines 252–259 — `longest_gap_s()`

```python
def longest_gap_s(p2: np.ndarray, fps: float) -> float:
    """Longest run of frames with a core joint missing, inside the recording, in seconds."""
    miss = np.isnan(p2[:, CORE]).any(axis=(1, 2)).astype(int)
    if not miss.any():
        return 0.0
    edges = np.diff(np.r_[0, miss, 0])
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    return float((ends - starts).max() / fps)
```

- **254** — 1 for a frame with a core joint missing, else 0.
- **255–256** — nothing missing → 0 s.
- **257** — put a 0 at both ends and take the difference between neighbours: +1 where a missing run
  starts, −1 just after it ends.
- **258** — the positions of the starts and the ends.
- **259** — the longest run ÷ fps = seconds.

> **In numbers.** miss = [0, 1, 1, 0, 1] → with zeros added [0, 0, 1, 1, 0, 1, 0] → differences
> [0, +1, 0, −1, +1, −1] → starts 1, 4; ends 3, 5 → runs of 2 and 1 frames → 2 ÷ 30 = 0.07 s.

## Lines 262–271 — `clean_recording()`: the start

```python
# ---------------------------------------------------------------- one recording
def clean_recording(rec: Recording, log: Log, usual_torso: float | None = None) -> tuple[list[Recording], dict]:
    """usual_torso: the person's usual torso (from usual_torsos); used for video to find frames
    where the pose model followed something else. None = no size check."""
    depth_ok = bool(rec.meta.get("depth_reliable", True))
    dims = 3 if depth_ok else 2
    p = rec.joints.astype(np.float64).copy()
    conf = rec.extra.get("confidence", np.ones(p.shape[:2], dtype=np.float32)).astype(np.float64)
    stats = {"rec_id": rec.rec_id, "dataset": rec.dataset, "fps_in": rec.fps,
             "points_in": int(np.isfinite(p).all(axis=2).sum())}
```

- **262** — a separator comment: one recording from here on.
- **263** — the input is one recording, the logger and the person's usual torso. It returns a **list**
  of cleaned Recordings (one per view; empty if skipped) and a dictionary of statistics.
- **266** — `depth_ok` is False for video (MediaPipe's z is a guess).
- **267** — `dims`: measure in 3D for Kinect, 2D for video.
- **268** — a float64 copy of the points.
- **269** — the confidence of every point (all 1 if the dataset has none).
- **270–271** — the statistics start: name, dataset, input fps and how many points had a value.

## Lines 273–283 — step 0 (left/right swaps) and step 1 (low confidence)

```python
    # 0. left/right swaps (video data only: Kinect does not swap labels like this)
    stats["swaps_fixed"] = 0
    if not depth_ok:
        raw_torso = torso_length(p, dims=2)
        if np.isfinite(raw_torso) and raw_torso > 0:
            p, conf, stats["swaps_fixed"] = fix_left_right_swaps(p, conf, SWAP_MIN_JUMP * raw_torso)

    # 1. low confidence -> missing
    low = conf < MIN_CONF
    stats["low_conf_points"] = int((low & np.isfinite(p).all(axis=2)).sum())
    p[low] = np.nan
```

- **274** — 0 swaps unless we try.
- **275** — video only: Kinect does not swap labels like this.
- **276** — the torso before anything is removed (2D), to turn 0.2 torso into a real distance.
- **277–278** — if there is a torso, run the swap fix with `min_jump` = 0.2 × torso.
- **281** — `low` = points with confidence below 0.5.
- **282** — count the ones that had a value (for the report).
- **283** — they become NaN. `p[low]` uses the True/False table (frames × joints) and empties all 3
  coordinates of each such point.

## Lines 285–299 — step 1b (impossible bodies) and `skip()`

```python
    # 1b. impossible bodies -> missing (the whole frame: if the torso is wrong, nothing in it is right)
    own_torso = torso_length(p, dims=dims)
    size_ratio = own_torso / usual_torso if usual_torso and np.isfinite(usual_torso) else None
    body = np.isfinite(p[:, CORE, :dims]).all(axis=(1, 2))
    wrong = wrong_body_frames(p, dims, None if depth_ok else usual_torso)
    p[wrong] = np.nan
    stats.update(body_frames=int(body.sum()), wrong_body_frames=int(wrong.sum()),
                 wrong_body_share=float(wrong.sum() / max(body.sum(), 1)))

    def skip(why: str):
        if wrong.any():
            why += f" ({int(wrong.sum())} of {int(body.sum())} frames were an impossible body)"
        log.warn(f"{rec.rec_id}: {why}, skipped")
        stats.update(usable=False, flags="wrong_body" if stats["wrong_body_share"] > MAX_WRONG_BODY_SHARE else "")
        return [], stats
```

- **286** — the recording's own torso, before removing anything (for the soft note).
- **287** — the size ratio to the person's usual torso; `None` if there is no usual torso.
- **288** — `body` = frames that show shoulders and hips (the frames that can be judged).
- **289** — find the impossible frames. The size test only runs for video: for 3D the usual torso is
  replaced by `None`.
- **290** — the **whole frame** becomes NaN. If the torso is wrong, nothing in that frame is right.
- **291–292** — statistics: frames with a body, wrong frames, and their share.
- **294–299** — `skip()` is a function **inside** the function. It can use the outer variables (`rec`,
  `log`, `wrong`, `body`, `stats`).
  - It adds how many frames were impossible to the reason and writes the warning.
  - It marks the recording not usable, with the `wrong_body` flag if more than 20 % were impossible.
  - It returns "no recordings + statistics".
  - Every skip below uses it, so all of them report the same way.

## Lines 301–310 — step 2 (spikes)

```python
    # 2. spikes
    torso = torso_length(p, dims=dims)
    if not np.isfinite(torso) or torso <= 0:
        return skip("no frame with shoulders and hips")
    t = frame_times(rec)
    order = np.r_[True, np.diff(t) > 0]
    if not order.all():
        log.warn(f"{rec.rec_id}: {int((~order).sum())} frames with repeated/backward times dropped")
        p, t, conf = p[order], t[order], conf[order]
    p, stats["spikes_removed"] = remove_spikes(p, t, SPIKE_TORSO * torso, dims=dims)
```

- **302** — the torso after removing the impossible frames. This is the recording's **scale**.
- **303–304** — no torso left → skip.
- **305** — the real times.
- **306** — `order` = True where the time went forward (the first frame always counts).
- **307–309** — drop frames with a repeated or backward time, and warn. Interpolation needs times that
  only go forward.
- **310** — remove spikes; the limit is 0.25 × torso, in the units of this recording.

## Lines 312–321 — step 3 (trim) and step 4 (resample)

```python
    # 3. trim, 4. resample + fill
    cut = trim(p, t, {"conf": conf})
    if cut is None:
        return skip("fewer than 2 frames with shoulders and hips")
    p, t, rest = cut
    both = np.concatenate([p, rest["conf"][..., None]], axis=2)       # resample conf with the points
    both, t_new, filled = resample(both, t)
    p, conf = both[..., :3], np.nan_to_num(both[..., 3], nan=0.0)
    if not np.isfinite(p[:, CORE]).all(axis=(1, 2)).any():
        return skip("frames with shoulders and hips are too far apart to fill")
```

- **313** — trim, and cut the confidence the same way.
- **314–315** — fewer than 2 good frames → skip.
- **316** — the trimmed points, times and confidence.
- **317** — the confidence is added as a 4th "coordinate" (`[..., None]` adds an axis), so it is
  resampled together with the points.
- **318** — resample to 30 fps.
- **319** — split again: points and confidence (missing confidence → 0).
- **320–321** — if no new frame has all four core joints (the real frames were too far apart to fill),
  skip.

## Lines 323–327 — step 5 (centre + scale) and step 6 (smooth)

```python
    # 5. centre + scale, 6. smooth
    center = np.nanmedian((p[:, LH] + p[:, RH]) / 2, axis=0)
    p = (p - center) / torso
    if rec.dataset not in NO_SMOOTHING:
        p = one_euro(p, TARGET_FPS, **ONE_EURO)
```

- **324** — the centre = the median middle of the hips (x, y, z).
- **325** — subtract it and divide by the torso: the hips are now at 0 and the torso is 1 long. A tall
  adult and a small patient become comparable.
- **326–327** — smooth, except ExeCheck. `**ONE_EURO` passes the dictionary's keys as named arguments
  (`min_cutoff=1.2, beta=1.15, d_cutoff=1.0`).

## Lines 329–339 — step 7 (views)

```python
    # 7. views
    meta = dict(rec.meta)
    if depth_ok:
        p, yaw = face_forward(p)
        meta["yaw_turned_deg"] = round(yaw, 1)
        cams = views(p, meta.get("side"))
        extra_3d = {"joints_3d": p.astype(np.float32)}
    else:
        cam = meta.get("camera")
        cams = {f"camera_{cam}" if cam else "camera": p[..., [0, 1]]}
        extra_3d = {}
```

- **330** — a copy of the meta to add to.
- **331–335** — 3D data: turn it to face the camera, remember the angle, make the front and side views,
  and keep the 3D points too (`joints_3d`).
- **336–339** — video data: one view, its real camera. If the reader knows the camera position
  (MobiPhysio: `front`), the view is called `camera_front`; otherwise just `camera`. Only x and y are
  kept.

## Lines 341–371 — step 8 (quality flags)

```python
    # 8. quality
    duration = len(t_new) / TARGET_FPS
    missing = float(np.isnan(p[:, CORE]).any(axis=2).mean())         # core joints decide
    by_joint = {n: round(float(np.isnan(p[:, j]).any(axis=1).mean()), 3) for n, j in J.items()}
    gap = longest_gap_s(p, TARGET_FPS)
    flags = []
    if duration < MIN_DURATION_S:
        flags.append("too_short")
    if missing > MAX_MISSING_SHARE:
        flags.append("many_holes")
    if gap > 0:
        flags.append("long_gap")
    if "exclude_reason" in meta:
        flags.append("excluded_by_authors")
    if meta.get("side_test") is False:
        flags.append("side_mismatch")
    if meta.get("mirror_test") is not None and meta["mirror_test"] < 0.5:
        flags.append("mirror_suspect" if depth_ok else "mirror_test_low_video")
    facing = meta.get("facing_camera")
    if not depth_ok and meta.get("camera", "front") == "front" and facing is not None and facing < 0.5:
        flags.append("not_facing_camera")
    if meta.get("frames_without_patient"):
        flags.append("patient_not_visible")
    if stats["wrong_body_share"] > MAX_WRONG_BODY_SHARE:
        flags.append("wrong_body")
    if size_ratio is not None and not BODY_SIZE_RANGE[0] <= size_ratio <= BODY_SIZE_RANGE[1]:
        flags.append("torso_size_unusual")
    usable = not (set(flags) & HARD_FLAGS)
    stats.update(points_filled=int(filled.sum()), points_out=int(filled.size), missing_share=missing, longest_gap_s=gap,
                 limbs_missing=float(np.isnan(p).any(axis=2).mean()),
                 duration_s=duration, usable=usable, flags=";".join(flags), views=len(cams))
```

- **342** — the duration in seconds.
- **343** — the share of frames with a core joint still missing.
- **344** — the missing share of every joint, by name.
- **345** — the longest hole left.
- **346–367** — the flags, one `if` each:
  - **347–348** `too_short`: under 0.5 s.
  - **349–350** `many_holes`: core joints missing in more than 20 % of the frames.
  - **351–352** `long_gap`: a hole longer than 0.5 s was left empty (a note).
  - **353–354** `excluded_by_authors`: the IRDS reader stored the authors' reason.
  - **355–356** `side_mismatch`: the phase-2 side test **failed**. `is False` matters: `None` (no test)
    doesn't count.
  - **357–358** mirror test below 50 %: for 3D it is a real problem (`mirror_suspect`). For video it
    depends on MediaPipe's depth guess, so it is only a note (`mirror_test_low_video`).
  - **359–361** `not_facing_camera`: a front-camera video where the person mostly doesn't face the
    camera.
  - **362–363** `patient_not_visible`: KIMORE frames where only another person was tracked.
  - **364–365** `wrong_body`: more than 20 % impossible frames.
  - **366–367** `torso_size_unusual`: the recording's torso is outside 0.6–1.5 × the person's usual one
    (a note; e.g. the IRDS wheelchair session).
- **368** — usable = **no** hard flag. `&` between two sets keeps what they have in common.
- **369–371** — add everything to the statistics.

## Lines 373–393 — the meta, and one Recording per view

```python
    meta.update(cleaned={"swaps_fixed": stats["swaps_fixed"], "spikes_removed": stats["spikes_removed"],
                         "low_conf_points": stats["low_conf_points"], "wrong_body_frames": stats["wrong_body_frames"],
                         "points_filled": stats["points_filled"], "fps_in": rec.fps,
                         "norm_center": [round(float(c), 4) for c in center], "norm_scale": round(torso, 5),
                         "smoothed": rec.dataset not in NO_SMOOTHING},
                quality_flags=flags, quality=";".join(flags), usable=usable,
                missing_share=round(missing, 4), missing_by_joint=by_joint, longest_gap_s=round(gap, 2),
                wrong_body_share=round(stats["wrong_body_share"], 4),
                torso_size_ratio=None if size_ratio is None else round(float(size_ratio), 3),
                axes="2D view: x right, y up; hips centred, 1 = torso length")
    out = []
    for view, p2 in cams.items():
        m = dict(meta, view=view, view_type="virtual" if depth_ok else "camera")
        out.append(Recording(
            rec_id=f"{rec.rec_id}@{view}", dataset=rec.dataset, subject=rec.subject, exercise=rec.exercise,
            skeleton="common_13", joints=p2.astype(np.float32), units="torso", fps=TARGET_FPS,
            segmented=rec.segmented, labels=rec.labels, meta=m,
            extra={"time_s": t_new.astype(np.float32), "confidence": conf.astype(np.float32),
                   "filled": filled, **extra_3d},
        ))
    return out, stats
```

- **373–377** — `cleaned` = what this phase changed: swaps, spikes, low-confidence points, wrong-body
  frames and filled points. It also stores the centre and the scale, so anyone can turn the numbers back
  into metres or image heights.
- **378–382** — the quality results, and the new meaning of the axes.
- **383–392** — one new Recording **per view**:
  - `rec_id` gets `@front`, `@side_left`, `@camera_front`…;
  - the joints are 2D float32 (half the memory), units `"torso"`, 30 fps;
  - same person, exercise and labels as before;
  - `extra` holds the new times, the confidence, the filled marks and (3D data) the 3D points;
  - `dict(meta, view=...)` copies the meta and adds the view's name.
- **393** — the list and the statistics.

## Lines 396–407 — `run_dataset()`

```python
# ---------------------------------------------------------------- run + report
def run_dataset(name: str):
    log = Log(name)
    out, stats = [], []
    recordings = load_dataset(name, "2_mapped")
    usual = usual_torsos(recordings)
    for rec in recordings:
        recs, st = clean_recording(rec, log, usual.get((rec.subject, rec.exercise)))
        out += recs
        stats.append(st)
    save_dataset(name, out, log.items, stage="3_clean")
    return out, stats, log
```

- **398** — a warning collector for this dataset.
- **400** — load the phase-2 result.
- **401** — a **first pass**: every person's usual torso (it needs all recordings before cleaning any).
- **402–405** — clean every recording with its person's usual torso. `.get` gives `None` if there is
  none.
- **406** — save to `3_clean/` (with `index.csv` and `warnings.txt`).
- **407** — the results, statistics and warnings.

## Lines 410–446 — `stats_markdown()`: the cleaning table of the report

```python
def stats_markdown(df: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(df["dataset"])]:
        s = df[df.dataset == d]
        pts = s["points_in"].sum()
        flags = pd.Series([f for x in s["flags"].dropna() for f in str(x).split(";") if f]).value_counts()
        rows.append({
            "Dataset": TITLES[d], "Recordings in": len(s), "Usable": f"{int(s['usable'].sum())} ({s['usable'].mean():.0%})",
            "Views out": int(s["views"].sum()),
            "FPS in": f"{s['fps_in'].median():.0f}" + (f" ({s['fps_in'].min():.0f}-{s['fps_in'].max():.0f})"
                                                     if s['fps_in'].max() - s['fps_in'].min() > 1 else ""),
            "L/R swaps fixed": f"{int(s['swaps_fixed'].sum()):,}",
            "Low-confidence points": f"{s['low_conf_points'].sum() / max(pts, 1):.2%}",
            "Wrong-body frames": f"{int(s['wrong_body_frames'].sum()):,} "
                                 f"({s['wrong_body_frames'].sum() / max(s['body_frames'].sum(), 1):.2%})",
            "Spikes removed": f"{s['spikes_removed'].sum() / max(pts, 1):.3%}",
            "Points filled": f"{int(s['points_filled'].sum()):,} ({s['points_filled'].sum() / max(s['points_out'].sum(), 1):.2%})",
            "Still missing": f"{s['missing_share'].mean():.2%}",
            "Flags": ", ".join(f"{k} {v}" for k, v in flags.items()) or "-",
        })
    return [
        "## Cleaning", "",
        pd.DataFrame(rows).to_markdown(index=False), "",
        f"- Settings: {TARGET_FPS:.0f} fps, holes filled up to {MAX_GAP_S} s, confidence < {MIN_CONF} = missing, "
        f"left/right swap fixed if a limb jumps > {SWAP_MIN_JUMP} torso and swapping is {1 / SWAP_RATIO:.0f}x smoother (video only), "
        f"wrong-body frame = torso more than {UPSIDE_DOWN_DEG} deg from up, or (video) torso outside "
        f"{BODY_SIZE_RANGE[0]}-{BODY_SIZE_RANGE[1]} x the person's usual torso; "
        f"spike = jump > {SPIKE_TORSO} torso that comes straight back, One-Euro {ONE_EURO} "
        f"(not for {', '.join(sorted(NO_SMOOTHING))}).",
        "- **Views out**: 3D datasets give 2 views each (front + side, virtual camera); video datasets give 1 (their camera).",
        "- **Wrong-body frames**: the pose model fitted the skeleton upside down, or (video) jumped to a chair "
        "or to someone walking past. These frames are removed; above "
        f"{MAX_WRONG_BODY_SHARE:.0%} of the frames the recording gets the hard flag wrong_body.",
        "- **Usable** = no hard flag (" + ", ".join(sorted(HARD_FLAGS)) + "). Soft flags ("
        + ", ".join(SOFT_FLAGS) + ") are only notes.",
        "- See `cleaning_check.png`: a joint before (grey) and after (blue) cleaning.", "",
    ]
```

- **412–413** — every dataset in the usual order, and its rows.
- **414** — how many points came in (the base for the percentages).
- **415** — count the flags: each recording's flags are one text like `"long_gap;wrong_body"`; split
  it at `;` and count each word.
- **416–429** — one row of the table:
  - usable count and share;
  - views out;
  - input fps (with the range if it varies);
  - swaps fixed, low-confidence points, wrong-body frames, spikes removed, points filled;
  - what is still missing, and the flags.
- **430–446** — the Markdown text: the table, then a line with every setting and the explanations.
  Because the settings line is built from the constants, the report always shows the numbers that
  were really used.

## Lines 449–488 — `draw_cleaning_check()`: a joint before / after

```python
def draw_cleaning_check(df: pd.DataFrame) -> str:
    """Examples: the recording with the most spikes removed, and the usable ones with the most holes
    filled and the most wrong-body frames removed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    picks = []
    s = df[df.spikes_removed > 0].sort_values("spikes_removed", ascending=False)
    if len(s):
        picks.append(("Spikes removed", s.iloc[0]))
    f = df[df.usable & (df.points_filled > 0)].sort_values("points_filled", ascending=False)
    if len(f):
        picks.append(("Holes filled", f.iloc[0]))
    w = df[df.usable & (df.wrong_body_frames > 0)].sort_values("wrong_body_frames", ascending=False)
    if len(w):
        picks.append(("Wrong-body frames removed", w.iloc[0]))
    fig, axes = plt.subplots(len(picks), 1, figsize=(10, 3.2 * len(picks)), squeeze=False)
    for ax, (title, row) in zip(axes[:, 0], picks):
        raw = next(r for r in load_dataset(row.dataset, "2_mapped") if r.rec_id == row.rec_id)
        clean = next(r for r in load_dataset(row.dataset, "3_clean") if r.rec_id.startswith(row.rec_id + "@"))
        c = clean.meta["cleaned"]
        j = int(np.nanargmax(np.nanstd(raw.joints[:, :, 1], axis=0)))          # the joint that moves most up/down
        t_raw = frame_times(raw)
        y_raw = (raw.joints[:, j, 1] - c["norm_center"][1]) / c["norm_scale"]  # same centre/scale as the clean data
        ax.plot(t_raw, y_raw, ".", color="#999999", ms=3, label="before (2_mapped)")
        ax.plot(clean.extra["time_s"], clean.joints[:, j, 1], "-", color="#1f6feb", lw=1.5, label="after (3_clean)")
        filled = clean.extra["filled"][:, j]
        if filled.any():
            ax.plot(clean.extra["time_s"][filled], clean.joints[filled, j, 1], ".", color="#e8710a", ms=3,
                    label="filled hole")
        ax.set_title(f"{title}: {row.rec_id} — {COMMON_13[j]} (height)", fontsize=9)
        ax.set_xlabel("time (s)")
        ax.set_ylabel("height (torso lengths)")
        ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    out = INTERIM / "3_clean" / "cleaning_check.png"
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return str(out)
```

- **452–454** — matplotlib is imported here (only needed for the picture). `"Agg"` draws into a file,
  without opening a window.
- **456–465** — up to three examples:
  - the recording with the most spikes;
  - the usable one with the most filled points;
  - the usable one with the most wrong-body frames removed.
- **466** — one panel per example. `squeeze=False` keeps a 2D grid of axes even with one panel.
- **468–469** — the same recording before (`2_mapped`) and after (`3_clean`, its first view).
- **470** — what the cleaning changed (the centre and scale used).
- **471** — the joint that moves up and down the most (the clearest to look at).
- **472–473** — the raw height with the **same** centre and scale, so both curves share one scale.
- **474–475** — grey dots = before, blue line = after.
- **476–479** — orange dots where a hole was filled.
- **480–483** — title and labels.
- **484–488** — save the picture into `3_clean/` and close it (frees memory).

## Lines 491–515 — `main()`

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/2_mapped")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "2_mapped" / d / "recordings.pkl").exists()]
    all_stats, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, stats, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_stats += stats
        usable = sum(s.get("usable", False) for s in stats)
        print(f"    {len(stats)} recordings -> {len(out)} views, {usable} usable, "
              f"{len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_stats)
    path = INTERIM / "3_clean" / "stats.csv"
    if path.exists():                                   # keep the stats of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    df["usable"] = df["usable"].eq(True)                 # recordings that were skipped count as not usable
    print("report:", write_report("3_clean", "Phase 3 (CLEAN) report", "clean", timings, stats_markdown(df)))
    print("check picture:", draw_check("3_clean", "Phase 3 check (2D views, centred, 1 = torso)"))
    print("cleaning picture:", draw_cleaning_check(df))
```

- **492–494** — the command line. `RawDescriptionHelpFormatter` keeps the docstring's line breaks
  in `--help`.
- **495** — no names given → every dataset that has a phase-2 result, in the usual order.
- **496–505** — clean each dataset, time it, and print one line (recordings → views, usable,
  warnings, seconds).
- **506** — all statistics in one table.
- **507–510** — keep the rows of datasets **not** re-run this time from the old `stats.csv` (so
  `clean keraal` alone still gives a full report).
- **511** — save `stats.csv`.
- **512** — skipped recordings have no `usable` value; `.eq(True)` counts them as not usable.
- **513–515** — the report, the skeleton picture and the cleaning picture.

## Lines 518–519

```python
if __name__ == "__main__":
    main()
```

- **518–519** — run `main()` when the file is started directly.

---

## Summary
- Every recording is cleaned in steps:
  - swaps fixed;
  - low-confidence points, impossible bodies and spikes removed;
  - trimmed, then resampled to 30 fps on its **real** time line (holes up to 0.5 s filled, never longer);
  - centred on the hips and scaled to torso = 1;
  - smoothed with the app's own One-Euro filter;
  - turned into the 2D views the app's camera would see.
- Impossible bodies (upside down, or in video a torso far from the person's usual size) are removed
  frame by frame. The limits were **measured** on all datasets first.
- Nothing is deleted silently: hard flags make a recording not usable, soft flags are notes, and
  `meta["cleaned"]` records every change.
- Usable now: UI-PRMD 2183/2200, IRDS 2465/2589, KERAAL 612/841, ExeCheck 1400/1400, KIMORE 383/385,
  MobiPhysio 52/53.

---

*Matches the code on 2026-10-17.*
