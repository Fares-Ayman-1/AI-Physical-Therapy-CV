# 10 — Phase 4 (CUT REPS): one repetition per recording

The app counts and scores **one repetition at a time**, so the training data must be single repetitions
too. After phase 3 some recordings are whole **sets**:
- KIMORE has about 5 reps per recording;
- MobiPhysio has about 9;
- UI-PRMD's 200 full sets have 10 each.

Phase 4 finds where each repetition starts and ends, and writes one recording per repetition.

It does not guess blindly. Two **answer keys** measure the cutter:
- UI-PRMD's authors also published every set already cut into single reps, so we know the exact
  boundaries of 2000 reps;
- another research group marked every repetition of KIMORE by hand.

```
3_clean/<dataset>  --cut_recording()-->  4_reps/<dataset>   one Recording per REP and view
                                         (+ stats.csv, report.md, skeleton_check.png, cutting_check.png)
```

---

**File:** [`data_pipeline/cut_reps.py`](../../../data_pipeline/cut_reps.py) — 481 lines

## Lines 1–33 — docstring

```python
"""Phase 4 (CUT REPS): one repetition per recording - the unit the app counts and scores.

    python -m data_pipeline.cut_reps                # every dataset found in data/interim/3_clean
    python -m data_pipeline.cut_reps kimore         # only some

What happens to each dataset (input: data/interim/3_clean, one Recording per view):
  - sets (KIMORE, MobiPhysio)   cut into repetitions; all views of a recording are cut at the same times
  - single repetitions          kept whole (UI-PRMD reps, IRDS, ExeCheck). The cutter still runs on them
                                as a check and flags files that hide several repetitions
  - KERAAL                      every recording is ONE execution (hiding face: raise, hold ~10 s, lower;
                                flank stretch / torso rotation: one side, then the other) -> kept whole
  - UI-PRMD full sets           NOT written: the authors' single reps are the very same frames. They are
                                the answer key that measures the cutter (10 reps per set, exact frames)

How a set is cut:
  1. a movement signal that goes UP during every repetition: the hips going down (squats, lunges), the
     highest wrist going up (arm raises), the highest ankle going up (leg raises); for every other
     exercise the main direction of motion (PCA), oriented so the starting pose is low
  2. peaks: every peak that rises above its neighbouring valleys (its "prominence") by at least 20 % of
     what the big peaks of the recording rise, and at least 0.6 s from the next peak
  3. a peak counts only if the signal comes back down about as far as it went up (a last movement that
     never returns, or a recording that starts mid-movement, is not a repetition)
  4. a rep starts at the last moment near rest before its peak and ends at the first moment back near
     rest after it (within 10 % of its movement) - like the app's counter (prototype/pt_demo/counter.py)

Every output says what it is (meta): unit = rep | execution | cut_rep | multi_rep_file; label_scope = what
its labels belong to (rep | execution | file | set); cut_reliability = not_cut | counts_checked |
not_checked | uncertain. A single-rep file in which the check finds 2+ repetitions stays whole but becomes
unit = multi_rep_file with segmented = False, so it is never taken for one repetition.

Output (data/interim/4_reps/): <dataset>/recordings.pkl (+ index.csv, warnings.txt), stats.csv,
report.md (with the checks against known answers), skeleton_check.png and cutting_check.png.
"""
```

- **1** — the goal: one repetition per recording, because that is the unit the app counts and scores.
- **3–4** — the commands.
- **6–13** — what happens to each dataset:
  - KIMORE and MobiPhysio sets are **cut**.
  - Files that already are one repetition are kept whole, but the cutter still runs on them as a check.
  - KERAAL recordings are each one execution (we looked at the videos), so they are kept whole.
  - UI-PRMD's full sets are not written at all (their reps already exist); they are the answer key.
- **15–24** — the four steps of cutting a set; each is explained below at its code.
- **25–29** — every output says **what it is**:
  - `unit` — a real repetition, one execution, a repetition we cut, or a multi-rep file;
  - `label_scope` — what its labels belong to;
  - `cut_reliability` — how far the cut was checked.

  A file that should hold one repetition but holds several stays whole and is marked `multi_rep_file`,
  so nothing later takes it for one repetition.
- **31–32** — the output files.

## Lines 34–47 — imports

```python
from __future__ import annotations

import argparse
import time
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from .readers.common import Log
from .recording import DATA, INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13
```

- **38** — `defaultdict(list)`: a dictionary that creates an empty list the first time a key is used.
- **42** — `find_peaks` from SciPy finds the local maxima of a signal and measures how much each one
  stands out (its "prominence").
- **44–47** — the shared tools: the warning log, the folders (`DATA`, `INTERIM`), loading/saving, the
  report helpers and the 13 joint names.

## Lines 49–56 — the settings

```python
# ---------------------------------------------------------------- settings (measured, see the report)
MIN_PEAK_GAP_S = 0.6     # two repetitions are never closer than this
REL_PROMINENCE = 0.2     # a peak must rise at least 20 % of what the recording's big peaks rise
RETURN_RATIO = 0.5       # ... and come back down at least half as far as it went up (and the other way)
REST_SHARE = 0.1         # "near rest" = within 10 % of the movement from the valley
MIN_REP_S = 0.5          # shorter "repetitions" are noise
REST_REF_S = 0.5         # PCA signal: the first 0.5 s = the starting pose (low side of the signal)
MAX_MISSING_SHARE = 0.2  # a cut rep with shoulders/hips missing in more frames than this is not usable
```

- **50** — two repetitions are never closer than 0.6 s (no exercise in our data is that fast).
- **51** — a peak must rise at least 20 % of what the big peaks rise. A patient's shallow rep still counts;
  a wiggle does not.
- **52** — the **return rule**: a repetition comes back down at least half as far as it went up.
- **53** — "near rest" = within 10 % of the movement from the valley.
- **54** — anything shorter than 0.5 s is noise, not a repetition.
- **55** — for the generic signal: the first 0.5 s show the starting pose.
- **56** — a cut rep with shoulders or hips missing in more than 20 % of its frames is not usable.

## Lines 57–77 — which signal for which exercise, and the dataset rules

```python
# A simple signal per exercise where the movement is clear (checked against known answers: e.g. side
# lunge 80 % -> 100 % exact counts, KIMORE squat 71 % -> 84 %); every other exercise uses PCA.
SIGNALS = {
    "hips_down": {"deep_squat", "inline_lunge", "side_lunge", "squatting", "squat"},
    "wrist_up": {"standing_shoulder_abduction", "standing_shoulder_scaption", "lifting_of_the_arms",
                 "abduction", "shoulder_abduction"},
    "ankle_up": {"standing_active_straight_leg_raise", "hurdle_step"},
}
CUT_SETS = {"kimore", "mobiphysio"}
ONE_EXECUTION = {"keraal"}
# KIMORE's hand-made annotations agree poorly for this exercise (31 % exact, 61 % within 1 rep): a small
# pelvis twist that Kinect follows badly. Its reps are cut but marked, and are not valid repetitions.
UNCERTAIN = {"pelvis_rotation"}
# Where our rep COUNTS were compared with hand-made annotations (KIMORE, 72-89 % exact). The boundaries
# themselves are not verified there (the annotators' video clock differs from the skeleton clock).
COUNTS_CHECKED = {"kimore"}
HARD_FLAGS = {"many_holes"}
ANNOTATIONS = DATA / "05_KIMORE" / "rep_annotations"          # optional, never uploaded (see .gitignore)

J = {n: i for i, n in enumerate(COMMON_13)}
CORE = [J["left_shoulder"], J["right_shoulder"], J["left_hip"], J["right_hip"]]
```

- **57–64** — `SIGNALS`: exercises whose movement is obvious get a simple signal:
  - `hips_down`: squats and lunges (the hips go down);
  - `wrist_up`: arm raises (the highest wrist goes up);
  - `ankle_up`: leg raises (the highest ankle goes up).

  Every other exercise uses the generic main direction of motion. Each name is written out exactly
  (a set of names): an unchecked exercise is never given a signal by accident.
- **65** — the datasets whose recordings are sets and get cut.
- **66** — KERAAL: one execution per recording.
- **67–69** — pelvis rotation agrees poorly with the hand annotations, so its reps get a warning flag and
  are **not valid repetitions** (they are never used as per-rep training rows in phase 5).
- **70–72** — `COUNTS_CHECKED`: the datasets whose rep **counts** were compared with hand annotations
  (KIMORE). Only the counts: the boundaries are not verified, because the annotators' video clock differs
  from ours.
- **73** — the only hard rep flag.
- **74** — where the optional KIMORE annotations live (only on our computer).
- **76–77** — joint name → column, and the four core joints (shoulders, hips).

## Lines 80–90 — `fill_gaps()`

```python
# ---------------------------------------------------------------- the signal
def fill_gaps(p: np.ndarray) -> np.ndarray:
    """Missing values -> straight lines between the known ones (only to draw the signal; the rep's
    joints keep their holes). A coordinate that is never known becomes 0."""
    X = p.reshape(len(p), -1).astype(np.float64)
    for c in range(X.shape[1]):
        ok = np.isfinite(X[:, c])
        if ok.all():
            continue
        X[:, c] = np.interp(np.arange(len(X)), np.flatnonzero(ok), X[ok, c]) if ok.sum() > 1 else 0.0
    return X.reshape(p.shape)
```

- **80** — a separator comment: the signal functions start here.
- **84** — the joints as a 2D table: one row per frame, one column per coordinate (13 × 3 = 39).
- **85–89** — for every column with holes, draw straight lines between the known values (`np.interp`).
  A column that is never known becomes 0.
- **90** — back to `[frames, 13, dims]`.
- This copy is only used to **draw the signal**. The repetition itself keeps its holes (NaN): phase 4 never
  invents data.

## Lines 93–94 — `signal_kind()`

```python
def signal_kind(exercise: str) -> str:
    return next((kind for kind, names in SIGNALS.items() if exercise in names), "main_motion")
```

- **94** — the first kind whose set of names contains the exercise; `"main_motion"` if none does.
  `next(..., default)` returns the first item of a generator, or the default when it is empty.

## Lines 97–112 — `movement_signal()`: one number per frame

```python
def movement_signal(p: np.ndarray, exercise: str, fps: float) -> tuple[np.ndarray, str]:
    """[frames, 13, 2 or 3] (y up) -> a 1D signal that goes UP in every repetition, and its kind."""
    p = fill_gaps(p)
    kind = signal_kind(exercise)
    hip = (p[:, J["left_hip"], 1] + p[:, J["right_hip"], 1]) / 2
    if kind == "hips_down":
        return -hip, kind
    if kind == "wrist_up":
        return p[:, [J["left_wrist"], J["right_wrist"]], 1].max(axis=1) - hip, kind
    if kind == "ankle_up":
        return p[:, [J["left_ankle"], J["right_ankle"]], 1].max(axis=1) - hip, kind
    X = p.reshape(len(p), -1)
    direction = np.linalg.svd(X - X.mean(axis=0), full_matrices=False)[2][0]   # the main direction of motion
    s = X @ direction
    s = s - np.median(s[:max(1, int(REST_REF_S * fps))])                     # the starting pose -> 0
    return (s if abs(np.percentile(s, 95)) >= abs(np.percentile(s, 5)) else -s), kind
```

- **99** — fill the holes (for the signal only).
- **101** — the height of the middle of the hips in every frame (y is up).
- **102–103** — squats and lunges: **minus** the hip height, so going down makes the signal go **up**.
- **104–105** — arm raises: the higher of the two wrists, measured from the hips. Taking the higher wrist
  works for one arm and for both arms.
- **106–107** — leg raises: the higher ankle, from the hips.
- **108–112** — every other exercise: the **main direction of motion**.
  - **108** — each frame becomes one row of all its coordinates (39 numbers in 3D).
  - **109** — subtract the average pose and run SVD. Its third result lists directions in this 39-number
    space, the most important first; `[0]` takes the direction along which the poses spread the most.
    That is the movement repeated again and again.
  - **110** — project every frame onto it (`@`): one number per frame.
  - **111** — subtract the median of the first 0.5 s, so the starting pose is 0.
  - **112** — the direction from SVD has no sign. Flip the signal if it goes further down than up, so the
    repetitions point **up**.

> **Why a simple signal when we can?** The generic direction follows the **biggest** movement. In some
> KIMORE squats the person first raises the arms forward and holds them there. That one big arm movement
> is larger than the squats, so the generic signal sees one long bump. The hip height does not care
> about the arms. Measured on the answer keys:
> - side lunge: 80 % → **100 %** exact counts;
> - inline lunge: 75 % → 85 %;
> - KIMORE squat: 71 % → **84 %**.

## Lines 115–119 — `valleys()`

```python
# ---------------------------------------------------------------- the repetitions
def valleys(s: np.ndarray, peaks: np.ndarray) -> list[int]:
    """The lowest point before the first peak, between every two peaks, and after the last one."""
    edges = [0, *peaks, len(s) - 1]
    return [edges[i] + int(np.argmin(s[edges[i]:edges[i + 1] + 1])) for i in range(len(edges) - 1)]
```

- **118** — the edges: the start, every peak, and the end.
- **119** — between every two edges, the position of the lowest value (`argmin`). With 3 peaks you get 4
  valleys: before the first, between each pair, and after the last.

## Lines 122–147 — `find_reps()`: where each repetition starts, peaks and ends

```python
def find_reps(s: np.ndarray, fps: float) -> list[tuple[int, int, int, float]]:
    """-> [(start, peak, end, prominence)] frame numbers of every repetition in signal s."""
    pk, props = find_peaks(s, prominence=1e-9, distance=max(1, int(MIN_PEAK_GAP_S * fps)))
    if not len(pk):
        return []
    prom = props["prominences"]
    typical = np.median(prom[prom >= 0.5 * prom.max()])                    # what the big peaks rise
    pk = pk[prom >= REL_PROMINENCE * typical]
    while len(pk):                                                          # the return rule
        v = valleys(s, pk)
        rise, drop = s[pk] - s[v[:-1]], s[pk] - s[v[1:]]
        ok = np.minimum(rise, drop) >= RETURN_RATIO * np.maximum(rise, drop)
        if ok.all():
            break
        pk = pk[ok]                                                         # valleys change: check again
    if not len(pk):
        return []
    v = valleys(s, pk)
    reps = []
    for i, k in enumerate(pk):
        lo, hi = v[i], v[i + 1]
        start = lo + int(np.flatnonzero(s[lo:k + 1] <= s[lo] + REST_SHARE * (s[k] - s[lo]))[-1])
        end = k + int(np.flatnonzero(s[k:hi + 1] <= s[hi] + REST_SHARE * (s[k] - s[hi]))[0])
        if (end - start) / fps >= MIN_REP_S:
            reps.append((start, int(k), end, float(min(s[k] - s[lo], s[k] - s[hi]))))
    return reps
```

- **124** — every local maximum at least 0.6 s from the next, with its prominence.
- **125–126** — no peak → no repetition.
- **128** — the "typical" rise: the median prominence of the big peaks (those at least half the biggest).
  The median ignores one huge outlier.
- **129** — keep the peaks that rise at least 20 % of that.
- **130–136** — the **return rule**:
  - for every peak, `rise` = how far it went up from the valley before, and `drop` = how far it comes
    down to the valley after;
  - the smaller of the two must be at least half the bigger;
  - removing a peak changes the valleys, so check again until all peaks pass.
- **137–138** — nothing left → no repetition.
- **139** — the final valleys.
- **141–146** — for every repetition:
  - **142** — its valley before (`lo`) and after (`hi`).
  - **143** — **start** = the last frame between `lo` and the peak that is still within 10 % of the movement
    from the valley. That is the moment the body leaves rest. `[-1]` takes the last one.
  - **144** — **end** = the first frame after the peak that is back within 10 % of the valley after.
  - **145–146** — keep it if it lasts at least 0.5 s, together with its prominence (the smaller of the two
    drops).

> **Key idea — prominence in numbers.** A peak at 1.0 with the valley before it at 0.1 and the valley after
> it at 0.3: its prominence is 1.0 − 0.3 = **0.7**, how far it stands out above the higher of its two
> valleys. Two bumps of one slow movement, separated by a dip of 0.05, have a tiny prominence, so they
> are not counted as two reps.

> **Key idea — the return rule in numbers.** Ten arm raises, then the person lifts the arm once more and
> the recording ends with the arm up. The last peak rose 2.0 but only drops 0.1 before the end:
> 0.1 < 0.5 × 2.0, so **not a repetition**. The same happens to a recording that starts in the middle of a
> movement (a drop with no rise).

> **Key idea — where a repetition starts.** The valley is 0 and the peak 2.0, so "near rest" means up to
> 0.2. The rep starts at the last frame at or below 0.2 before the peak, which is when the movement really
> begins. The app's counter (page 02) does the same: a rep starts at the last moment at rest.

## Lines 150–152 — `signal_of()`

```python
def signal_of(rec: Recording) -> tuple[np.ndarray, str]:
    """The movement signal of a cleaned recording (3D points if it has them, else its 2D view)."""
    return movement_signal(rec.extra.get("joints_3d", rec.joints), rec.exercise, rec.fps)
```

- **152** — the signal of a cleaned recording: from the 3D points if it has them (more exact), otherwise
  from its 2D camera view.

## Lines 155–168 — `rep_views()`: cut every view at the same frames

```python
# ---------------------------------------------------------------- one recording (all its views)
def rep_views(views: list[Recording], a: int, b: int, i: int, n: int, info: dict,
              segmented: bool = True) -> list[Recording]:
    """Frames a..b of every view -> one Recording per view. The labels are copied UNCHANGED (they still
    belong to what meta["label_scope"] says: a set's score is not this rep's score)."""
    out = []
    for v in views:
        base, view = v.rec_id.split("@")
        extra = {k: x[a:b + 1] for k, x in v.extra.items() if isinstance(x, np.ndarray) and len(x) == v.n_frames}
        out.append(Recording(
            rec_id=f"{base}#r{i:02d}@{view}", dataset=v.dataset, subject=v.subject, exercise=v.exercise,
            skeleton=v.skeleton, joints=v.joints[a:b + 1], units=v.units, fps=v.fps, segmented=segmented,
            labels=v.labels, meta=dict(v.meta, set_rec_id=base, rep_index=i, reps_in_set=n, **info), extra=extra))
    return out
```

- **155** — a separator comment: one recording (all its views) from here on.
- **156–157** — `segmented` is True unless the caller says otherwise (a multi-rep file passes False).
- **158–159** — the labels are copied **unchanged**. They still belong to what `label_scope` says: a set's
  score is not this rep's score.
- **161–162** — for every view, split its name `"kimore/E_ID1_Es1@front"` into the recording and the view.
- **163** — cut every per-frame array in `extra` (time, confidence, filled marks, 3D points) to frames
  a..b. Only arrays as long as the recording are per-frame, so only those are cut.
- **164–167** — the new Recording:
  - its name puts the rep number before the view, `kimore/E_ID1_Es1#r03@front` (`:02d` = two digits);
  - frames a..b (`b + 1` because a slice stops before its end);
  - `segmented` as given, the same labels;
  - meta = the recording's meta + the set's name, the rep number, how many reps, and the extra
    information `info`.

## Lines 171–225 — `cut_recording()`: one recording → its repetitions

```python
def cut_recording(views: list[Recording], log: Log) -> tuple[list[Recording], dict]:
    first = views[0]
    base = first.rec_id.split("@")[0]
    s, kind = signal_of(first)
    found = find_reps(s, first.fps)
    t = first.extra["time_s"]
    set_usable = bool(first.meta.get("usable", True))
    stats = {"rec_id": base, "dataset": first.dataset, "exercise": first.exercise, "signal": kind,
             "set_usable": set_usable, "reps_found": len(found)}
    out, flags_seen = [], []
```

- **172–173** — all views share frames and times, so the first view is enough to find the reps.
- **174–176** — the signal, the repetitions and the frame times.
- **177** — was the whole recording usable in phase 3?
- **178–180** — statistics for the report, and empty lists for the output and the flags seen.

```python
    if first.dataset in CUT_SETS:
        stats.update(source="cut", unit="cut_rep")
        if not found:
            log.warn(f"{base}: no repetition found, nothing written")
        durations = np.array([(b - a) / first.fps for a, _, b, _ in found])
        proms = np.array([p for *_, p in found])
        for i, (a, k, b, prom) in enumerate(found, 1):
            flags = []
            if prom < 0.5 * np.median(proms):
                flags.append("small_rep")
            if durations[i - 1] > 2 * np.median(durations):
                flags.append("long_rep")
            if first.exercise in UNCERTAIN:
                flags.append("cut_uncertain")
            if np.isnan(first.joints[a:b + 1][:, CORE]).any(axis=(1, 2)).mean() > MAX_MISSING_SHARE:
                flags.append("many_holes")
            flags_seen += flags
            reliability = ("uncertain" if first.exercise in UNCERTAIN else
                           "counts_checked" if first.dataset in COUNTS_CHECKED else "not_checked")
            info = {"rep_source": "cut", "unit": "cut_rep", "label_scope": "set", "cut_reliability": reliability,
                    "rep_signal": kind, "rep_start_s": round(float(t[a]), 3),
                    "rep_peak_s": round(float(t[k]), 3), "rep_end_s": round(float(t[b]), 3),
                    "rep_flags": flags, "rep_quality": ";".join(flags), "set_usable": set_usable,
                    "usable": set_usable and not (set(flags) & HARD_FLAGS)}
            out += rep_views(views, a, b, i, len(found), info)
```

The recording is a **set** (KIMORE, MobiPhysio):
- **182** — note it as cut, with unit `cut_rep`.
- **183–184** — no repetition found → a warning; nothing is written.
- **185–186** — every rep's duration and prominence, to compare each rep with the others of the same set.
- **187** — `enumerate(found, 1)` numbers the reps from 1.
- **189–190** — `small_rep`: less than half the set's usual size (a note).
- **191–192** — `long_rep`: more than twice the usual duration (a note; maybe two reps stuck together).
- **193–194** — `cut_uncertain`: an exercise whose cutting was checked as weak (pelvis rotation).
- **195–196** — `many_holes` (hard): shoulders or hips missing in more than 20 % of the rep's frames.
- **198–199** — how far this cut can be trusted:
  - `uncertain` for pelvis rotation;
  - `counts_checked` for KIMORE (counts compared with hand annotations);
  - otherwise `not_checked` (MobiPhysio: no annotations).
- **200–204** — the rep's information:
  - how it was made: unit `cut_rep`, and `label_scope = set`, because its labels belong to the whole set;
  - the reliability and the signal;
  - start / peak / end in seconds on the recording's time line;
  - its flags, whether the whole set was usable, and usable = the set was usable and no hard flag.
- **205** — one Recording per view for this rep.

```python
    else:
        source = "one_execution" if first.dataset in ONE_EXECUTION else "single_rep_file"
        stats["source"] = source
        flags = []
        if source == "single_rep_file" and len(found) != 1:
            flags.append("several_reps_inside" if len(found) > 1 else "no_rep_found")
        flags_seen += flags
        multi = "several_reps_inside" in flags            # kept whole, but NOT one repetition
        unit = "execution" if source == "one_execution" else "multi_rep_file" if multi else "rep"
        info = {"rep_source": source, "unit": unit,
                "label_scope": {"execution": "execution", "multi_rep_file": "file", "rep": "rep"}[unit],
                "cut_reliability": "not_cut", "rep_signal": kind, "rep_start_s": round(float(t[0]), 3),
                "rep_peak_s": round(float(t[int(np.argmax(s))]), 3), "rep_end_s": round(float(t[-1]), 3),
                "reps_found_check": len(found), "rep_flags": flags, "rep_quality": ";".join(flags),
                "set_usable": set_usable, "usable": set_usable}
        out = rep_views(views, 0, first.n_frames - 1, 1, 1, info, segmented=not multi)
        stats["unit"] = unit
    stats.update(reps_out=len(out) // len(views), usable_reps=sum(r.meta["usable"] for r in out) // len(views),
                 flags=";".join(flags_seen))
    return out, stats
```

The recording already is **one repetition** (or one KERAAL execution):
- **207–208** — `one_execution` for KERAAL, otherwise `single_rep_file`.
- **210–211** — the check: a single-rep file should give exactly 1. Otherwise it gets `several_reps_inside`
  or `no_rep_found` (notes). KERAAL is not checked, because one execution has two sides, so 2 bumps are
  normal.
- **213** — `multi` = the check found several repetitions in a file that should hold one.
- **214** — its unit: `execution` (KERAAL), `multi_rep_file` (several inside), or `rep`.
- **215–220** — the information:
  - the unit, and what its labels belong to (`execution`, `file` or `rep`);
  - `not_cut`;
  - the whole recording, with the highest point of the signal as the "peak";
  - how many reps the check found, its flags, and usable.
- **221** — the whole recording (frames 0 to the last) as rep 1 of 1. A multi-rep file gets
  `segmented = False`, so it is **never** taken for one repetition.
- **222** — the unit, for the report.
- **223–225** — statistics per recording (outputs ÷ views = reps), and the flags seen.

## Lines 228–233 — `by_recording()`

```python
def by_recording(views: list[Recording]) -> dict[str, list[Recording]]:
    """3_clean has one Recording per view: group the views of each recording (same frames, same times)."""
    groups = defaultdict(list)
    for v in views:
        groups[v.rec_id.split("@")[0]].append(v)
    return groups
```

- **229–233** — phase 3 wrote one Recording per view. Group them back by the part of the name before `@`.

## Lines 236–246 — `run_dataset()`

```python
def run_dataset(name: str):
    log = Log(name)
    out, stats = [], []
    for base, views in by_recording(load_dataset(name, "3_clean")).items():
        if name == "uiprmd" and not views[0].segmented:
            continue                                      # a full set: the answer key, not training data
        reps, st = cut_recording(views, log)
        out += reps
        stats.append(st)
    save_dataset(name, out, log.items, stage="4_reps")
    return out, stats, log
```

- **239** — every recording (all its views).
- **240–241** — UI-PRMD full sets are skipped: they are the same frames as the authors' single reps,
  and keeping both would put the same movement twice into training.
- **242–244** — cut, and collect the reps and statistics.
- **245** — save to `4_reps/`.

## Lines 249–266 — `uiprmd_answer_key()`: the true boundaries

```python
# ---------------------------------------------------------------- checks against known answers
def uiprmd_answer_key() -> dict[str, list[tuple[float, float]]]:
    """UI-PRMD: each authors' single rep is an exact piece of the full set (checked: difference 0.0).
    Find where each one starts -> {set rec_id: [(start_s, end_s), ...]} (10 per set)."""
    raw = load_dataset("uiprmd", "1_read")
    reps = defaultdict(list)
    for r in raw:
        if r.segmented:
            reps[(r.subject, r.exercise, r.labels.get("correct"))].append(r)
    key = {}
    for full in (r for r in raw if not r.segmented):
        X = full.joints.reshape(full.n_frames, -1)
        spans = []
        for r in reps[(full.subject, full.exercise, full.labels.get("correct"))]:
            i = int(np.argmin(np.nanmax(np.abs(X - r.joints.reshape(r.n_frames, -1)[0]), axis=1)))
            spans.append((i / full.fps, (i + r.n_frames) / full.fps))
        key[full.rec_id] = sorted(spans)
    return key
```

- **249** — a separator comment: the checks against known answers start here.
- **253** — the **phase-1** data, still exactly as in the files (cleaning would change the set and the reps
  differently).
- **254–257** — group the single reps by person, exercise and correct/incorrect.
- **259–260** — every full set as a table: one row per frame, all its numbers.
- **262–264** — for each of its reps: how far each frame of the set is from the rep's **first** frame
  (the biggest difference over all numbers). The frame where this is 0 is where the rep starts. Its end
  = the start + the rep's length. Frame numbers ÷ fps = seconds.
- **265** — the 10 spans of the set, in time order.

> **Why this works.** We checked it first: every single rep of UI-PRMD equals a piece of its full set to the
> last digit (difference 0.0). So the authors' cut points can be found exactly; no human guess is involved.

## Lines 269–301 — `check_uiprmd()`: the cutter vs the authors

```python
def check_uiprmd(key: dict) -> tuple[list[str], pd.DataFrame]:
    rows = []
    for base, views in by_recording(load_dataset("uiprmd", "3_clean")).items():
        if views[0].segmented or base not in key:
            continue
        r, truth = views[0], key[base]
        t = r.extra["time_s"]
        s, kind = signal_of(r)
        found = find_reps(s, r.fps)
        hit = {j for _, k, _, _ in found for j, (a, b) in enumerate(truth) if a <= t[k] < b}
        offsets = [(t[a] - truth[j][0], t[b] - truth[j][1]) for a, k, b, _ in found
                   for j, (ta, tb) in enumerate(truth) if ta <= t[k] < tb]
        rows.append({"exercise": r.exercise, "signal": kind, "true": len(truth), "found": len(found),
                     "matched": len(hit), "extra": len(found) - len(hit),
                     "start_off": np.median([o[0] for o in offsets]) if offsets else np.nan,
                     "end_off": np.median([o[1] for o in offsets]) if offsets else np.nan})
    df = pd.DataFrame(rows)
    g = df.groupby("exercise")
    table = pd.DataFrame({"signal": g.signal.first(), "sets": g.size(),
                          "exact count": g.apply(lambda x: f"{(x.found == x.true).mean():.0%}", include_groups=False),
                          "within 1": g.apply(lambda x: f"{((x.found - x.true).abs() <= 1).mean():.0%}", include_groups=False),
                          "reps found": g.apply(lambda x: f"{x.matched.sum() / x.true.sum():.1%}", include_groups=False),
                          "extra reps": g.extra.sum()})
    md = ["### UI-PRMD full sets vs. the authors' own cuts", "",
          f"{len(df)} sets, {int(df.true.sum())} true repetitions with exact boundaries. "
          f"**Exact count: {(df.found == df.true).mean():.1%}**, within 1 rep: "
          f"{((df.found - df.true).abs() <= 1).mean():.1%}, true reps found in the right place: "
          f"{df.matched.sum() / df.true.sum():.1%}, extra reps: {int(df.extra.sum())}.", "",
          table.to_markdown(), "",
          f"- Our reps start {df.start_off.median():+.2f} s and end {df.end_off.median():+.2f} s from the "
          "authors' (median). The authors cut back to back, so their reps include the pause between "
          "repetitions; ours start when the movement starts and end when it is back at rest, like the app.", ""]
    return md, df
```

- **271–273** — every full set that has an answer.
- **274–277** — the true spans, our signal and our repetitions.
- **278** — `hit` = the true reps that contain one of our peaks (a set, so each true rep is counted once).
- **279–280** — for every match: how far our start and end are from the authors'.
- **281–284** — one row per set: true count, found count, matched, extra (found but matching nothing),
  and the median offsets.
- **285–291** — per exercise: the signal used, the share of sets with the exact count, within 1 rep, the
  share of true reps found, and the extra reps. `include_groups=False` tells pandas not to pass the
  grouping column itself to the function.
- **292–301** — the Markdown text. The offsets are explained: the authors cut back to back (pauses
  included), while we cut from the start of the movement to the return to rest, like the app.

## Lines 304–316 — `kimore_annotations()`

```python
def kimore_annotations() -> dict | None:
    """Hand-made rep annotations (Abedi et al. 2023, github.com/abediai/repetition-segmentation), if
    downloaded: {(person, exercise_no): (number of reps, first start s, last end s)}."""
    reps_file, map_file = ANNOTATIONS / "kimore_annotations_all_exercises.csv", ANNOTATIONS / "video_person_exercise_mapping.csv"
    if not (reps_file.exists() and map_file.exists()):
        return None
    a = pd.read_csv(reps_file)
    m = pd.read_csv(map_file)
    seconds = lambda x: sum(float(v) * f for v, f in zip(str(x).split(":"), (3600, 60, 1)))
    a["ex"] = a["Exercise"].str[-1].astype(int)          # their exercises are numbered 0-4, KIMORE's 1-5
    a["t0"], a["t1"] = a["Start"].map(seconds), a["End"].map(seconds)
    a = a.merge(m, left_on=["ex", "Video"], right_on=["ExerciseNum", "AnnotationVideoNum"])
    return {(p, ex + 1): (len(g), g.t0.min(), g.t1.max()) for (p, ex), g in a.groupby(["PersonID", "ex"])}
```

- **307–309** — the two files are optional: if they are missing, return `None` (the check is skipped).
- **310–311** — read the reps file and the file that maps their video numbers to KIMORE people.
- **312** — `"0:00:05.22"` → 5.22 seconds (hours × 3600 + minutes × 60 + seconds).
- **313** — their exercises are numbered 0–4; the last character of `"Exercise_0"` gives the number.
- **314** — start and end in seconds.
- **315** — join the two tables: each rep now knows its person (e.g. `E_ID12`).
- **316** — for each (person, KIMORE exercise 1–5): the number of reps, the first start and the last end.

## Lines 319–348 — `check_kimore()`: counts vs the hand annotations

```python
def check_kimore(stats: pd.DataFrame) -> list[str]:
    ann = kimore_annotations()
    if ann is None:
        return ["### KIMORE vs. hand-made annotations", "",
                f"Not checked: the annotation files are not in `{ANNOTATIONS.relative_to(DATA.parent)}`.", ""]
    rows, short = [], 0
    durations = {b: v[0].duration_s for b, v in by_recording(load_dataset("kimore", "3_clean")).items()}
    for _, st in stats[stats.dataset == "kimore"].iterrows():
        person, es = st.rec_id.split("/")[1].rsplit("_Es", 1)
        if (person, int(es)) not in ann:
            continue
        n, t0, t1 = ann[(person, int(es))]
        if durations[st.rec_id] < 0.7 * (t1 - t0):          # the skeleton file is shorter than the video
            short += 1
            continue
        rows.append({"exercise": st.exercise, "signal": st.signal, "annotated": n, "found": st.reps_found})
    df = pd.DataFrame(rows)
    g = df.groupby("exercise")
    table = pd.DataFrame({"signal": g.signal.first(), "recordings": g.size(),
                          "annotated reps (median)": g.annotated.median(), "found (median)": g.found.median(),
                          "exact count": g.apply(lambda x: f"{(x.found == x.annotated).mean():.0%}", include_groups=False),
                          "within 1": g.apply(lambda x: f"{((x.found - x.annotated).abs() <= 1).mean():.0%}", include_groups=False)})
    return ["### KIMORE vs. hand-made annotations", "",
            "Two researchers marked every repetition on the KIMORE videos (Abedi et al. 2023, "
            "github.com/abediai/repetition-segmentation; kept locally, not uploaded). Their video clock differs "
            "from the skeleton clock by up to ~10 s, so only the **counts** are compared. "
            f"{len(df)} recordings ({short} skipped: the skeleton file is much shorter than the annotated video).", "",
            table.to_markdown(), "",
            "- Trunk rotation and lateral tilt: one repetition = one side + the other side, as the annotators count.",
            "- Pelvis rotation agrees poorly, so its reps carry the flag `cut_uncertain`.", ""]
```

- **321–323** — no annotation files → say so in the report.
- **325** — the duration of every cleaned KIMORE recording.
- **326–329** — every KIMORE recording that was annotated (`"kimore/E_ID1_Es3"` → person `E_ID1`,
  exercise 3).
- **330–333** — skip a recording whose skeleton file is much shorter than the annotated video (some KIMORE
  files stop early; the annotators saw the whole video).
- **334** — one row: exercise, signal, annotated count, our count.
- **335–340** — per exercise: medians, and the share with the exact count and within 1 rep.
- **341–348** — the Markdown text. Only **counts** are compared: the annotators' video clock is up to
  ~10 s away from the skeleton clock, so their times cannot be compared directly.

## Lines 351–365 — `check_single_files()`

```python
def check_single_files(stats: pd.DataFrame) -> list[str]:
    single = stats[stats.source == "single_rep_file"]
    if single.empty:
        return []
    rows = []
    for d in [x for x in ORDER if x in set(single.dataset)]:
        s = single[single.dataset == d]
        rows.append({"Dataset": TITLES[d], "Files": len(s), "Exactly 1 rep found": f"{(s.reps_found == 1).mean():.1%}",
                     "0 found": int((s.reps_found == 0).sum()), "2 or more found": int((s.reps_found > 1).sum())})
    return ["### Files that should hold one repetition", "",
            "The cutter also runs on files that already are single repetitions; it should find exactly 1.", "",
            pd.DataFrame(rows).to_markdown(index=False), "",
            "- Some IntelliRehabDS files are 10-175 s long and hold several repetitions. They are kept whole "
            "(their one label covers the whole file) but become `unit = multi_rep_file`, `segmented = False`, "
            "`label_scope = file`: they are never treated as one repetition.", ""]
```

- **352–354** — only the files that should hold one repetition.
- **356–359** — per dataset: how many files, the share where exactly 1 was found, how many gave 0, and how
  many gave 2 or more.
- **360–365** — the Markdown text. IRDS files that hide several repetitions are explained: they are kept
  whole but marked `multi_rep_file`, `segmented = False`, `label_scope = file`.

## Lines 368–404 — `stats_markdown()`: the cutting table

```python
# ---------------------------------------------------------------- report
def stats_markdown(df: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(df.dataset)]:
        s = df[df.dataset == d]
        flags = pd.Series([f for x in s["flags"].dropna() for f in str(x).split(";") if f]).value_counts()
        cut = s[s.source == "cut"]
        rows.append({
            "Dataset": TITLES[d], "Recordings in": len(s), "How": ", ".join(sorted(set(s.source))),
            "Reps out": int(s.reps_out.sum()), "Usable reps": int(s.usable_reps.sum()),
            "Reps per set": (f"{cut.reps_out.median():.0f} ({cut.reps_out.min()}-{cut.reps_out.max()})"
                             if len(cut) else "1"),
            "Units": ", ".join(f"{k} {v}" for k, v in s["unit"].value_counts().items()),
            "Signals": ", ".join(f"{k} {v}" for k, v in s.signal.value_counts().items()),
            "Flags": ", ".join(f"{k} {v}" for k, v in flags.items()) or "-",
        })
    return ["## Cutting", "",
            "Counts are per recording (each rep is written once per view: front + side for 3D data).", "",
            pd.DataFrame(rows).to_markdown(index=False), "",
            f"- Settings: peaks at least {MIN_PEAK_GAP_S} s apart that rise at least {REL_PROMINENCE:.0%} of the "
            f"recording's big peaks and come back down at least {RETURN_RATIO:.0%} as far; a rep runs from the last "
            f"moment within {REST_SHARE:.0%} of rest before its peak to the first one after it; reps shorter than "
            f"{MIN_REP_S} s are dropped.",
            "- Rep flags: `many_holes` (hard: shoulders/hips missing in more than "
            f"{MAX_MISSING_SHARE:.0%} of the rep) and the notes `small_rep` (less than half the set's usual size), "
            "`long_rep` (more than twice the usual duration), `cut_uncertain`, `several_reps_inside`, `no_rep_found`.",
            "- A rep is usable if its recording was usable in phase 3 and it has no hard flag.",
            "- **Units** (the table counts recordings): `rep` = the authors' single repetition, "
            "`execution` = one KERAAL execution, `cut_rep` = a repetition we cut from a set (its labels belong to "
            "the SET: `label_scope = set`), `multi_rep_file` = a file that should hold one repetition but holds "
            "several (kept whole, `label_scope = file`).",
            "- `cut_reliability`: `counts_checked` (KIMORE: counts compared with hand annotations; boundaries not "
            "verified), `uncertain` (pelvis rotation: not valid repetitions), `not_checked` (MobiPhysio: no "
            "annotations to compare with), `not_cut` (we did not cut it).",
            "- See `cutting_check.png`: the movement signal with the reps found (blue) and, for UI-PRMD, the "
            "authors' cuts (red lines).", "",
            "## Checks against known answers", ""]
```

- **368** — a separator comment: the report starts here.
- **371–373** — every dataset in the usual order, and its flag counts (`"a;b"` → `a`, `b`).
- **374** — the recordings that were cut.
- **375–383** — one table row:
  - recordings in, how they were handled, reps out, usable reps;
  - reps per set (median and range);
  - the units (how many `rep`, `execution`, `cut_rep`, `multi_rep_file`);
  - the signals used, and the flags.
- **385–404** — the Markdown text:
  - the table, and the settings (built from the constants, so the report always shows the numbers really
    used);
  - the flag meanings, the units and the `cut_reliability` values;
  - the title of the checks section.

## Lines 407–444 — `draw_cutting_check()`: the picture

```python
def draw_cutting_check(uiprmd_key: dict | None) -> str:
    """One example per dataset/exercise kind: the signal and the reps found."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    examples = []
    for d in ("kimore", "mobiphysio"):
        if (INTERIM / "3_clean" / d / "recordings.pkl").exists():
            seen = set()
            for base, views in by_recording(load_dataset(d, "3_clean")).items():
                if views[0].exercise not in seen and views[0].meta.get("usable") and len(seen) < 5:
                    seen.add(views[0].exercise)
                    examples.append(views[0])
    if uiprmd_key:
        sets = [v[0] for b, v in by_recording(load_dataset("uiprmd", "3_clean")).items() if not v[0].segmented]
        examples += [next(r for r in sets if r.exercise == ex) for ex in ("side_lunge", "standing_shoulder_extension")]
    fig, axes = plt.subplots(len(examples), 1, figsize=(11, 1.9 * len(examples)), squeeze=False)
    for ax, r in zip(axes[:, 0], examples):
        s, kind = signal_of(r)
        t = r.extra["time_s"]
        ax.plot(t, s, color="#444444", lw=1)
        found = find_reps(s, r.fps)
        for a, k, b, _ in found:
            ax.axvspan(t[a], t[b], color="#1f6feb", alpha=0.18)
            ax.plot(t[k], s[k], "x", color="#1f6feb")
        base = r.rec_id.split("@")[0]
        if uiprmd_key and base in uiprmd_key:
            for a, b in uiprmd_key[base]:
                ax.axvline(a, color="#d1242f", lw=0.8)
        ax.set_title(f"{base} [{r.exercise}] signal: {kind}, {len(found)} reps", fontsize=8)
        ax.tick_params(labelsize=7)
    axes[-1, 0].set_xlabel("time (s)")
    fig.tight_layout()
    out = INTERIM / "4_reps" / "cutting_check.png"
    fig.savefig(out, dpi=100)
    plt.close(fig)
    return str(out)
```

- **409–411** — matplotlib, drawing into a file without a window.
- **413–420** — one usable example per exercise from KIMORE and MobiPhysio (up to 5 each).
- **421–423** — two UI-PRMD full sets: one with a simple signal (side lunge) and one with the generic
  signal (shoulder extension).
- **424–438** — for each example:
  - the signal as a grey line;
  - every repetition found as a blue band, with an × at its peak;
  - for UI-PRMD, the authors' start of each rep as a red line.
- **439–444** — label, save into `4_reps/`, close.

## Lines 447–477 — `main()`

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/3_clean")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "3_clean" / d / "recordings.pkl").exists()]
    all_stats, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, stats, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_stats += stats
        print(f"    {len(stats)} recordings -> {sum(s['reps_out'] for s in stats)} reps "
              f"({len(out)} with all views), {len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_stats)
    path = INTERIM / "4_reps" / "stats.csv"
    if path.exists():                                   # keep the stats of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    md = stats_markdown(df)
    key = None
    if (INTERIM / "1_read" / "uiprmd" / "recordings.pkl").exists() and (INTERIM / "3_clean" / "uiprmd").exists():
        key = uiprmd_answer_key()
        md += check_uiprmd(key)[0]
    if "kimore" in set(df.dataset):
        md += check_kimore(df)
    md += check_single_files(df)
    print("report:", write_report("4_reps", "Phase 4 (CUT REPS) report", "cut_reps", timings, md))
    print("check picture:", draw_check("4_reps", "Phase 4 check (one repetition each)"))
    print("cutting picture:", draw_cutting_check(key))
```

- **448–451** — the command line; no names → every dataset that has a phase-3 result.
- **453–460** — cut each dataset, time it, and print one line (recordings → reps, with all views,
  warnings, seconds).
- **461–466** — save `stats.csv`, keeping the rows of datasets not re-run this time.
- **467** — the cutting table.
- **468–471** — the UI-PRMD check (needs phase 1 and phase 3 of UI-PRMD).
- **472–473** — the KIMORE check.
- **474** — the single-file check.
- **475–477** — the report, the skeleton picture and the cutting picture.

## Lines 480–481

```python
if __name__ == "__main__":
    main()
```

- **480–481** — run `main()` when the file is started directly.

---

## Summary
- Sets (KIMORE, MobiPhysio) are cut into repetitions. Single-rep files and KERAAL executions are kept
  whole, with a check. UI-PRMD's full sets serve only as the answer key.
- Each recording becomes one signal that rises in every repetition:
  - a simple one where the movement is clear (hips down, wrist up, ankle up);
  - otherwise the main direction of motion.
- A repetition is a peak that stands out (prominence) and comes back down. It runs from the last moment at
  rest to the first moment back at rest, like the app's counter.
- Measured against known answers:
  - UI-PRMD: 93.5 % exact counts, 99 % of the true reps found;
  - KIMORE hand counts: 85–89 % exact for squats and arm lifts;
  - pelvis rotation is weak and marked.

---

*Matches the code on 2026-10-17.*
