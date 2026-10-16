# 12 — Phase 6 (FEATURES): the numbers a model learns from

A model does not look at raw joint positions frame by frame the way we do. It learns better from a few
meaningful numbers: how far the knee bends, how much the trunk leans, how fast the arm rises. Phase 6
computes these numbers for every frame of every repetition, and a summary of each over the repetition.

The most important rule: **compute them the way the app does.** The app measures a squat by the
hip–knee–ankle angle, using `joint_angle()` in `prototype/pt_demo/geometry.py`. A model trained on a
differently computed angle would not work in the app. So the joint angle and trunk tilt here use the
app's formulas, and the tests prove they give the same numbers.

```
4_reps/<dataset>  --frame_features() + summarize()-->  6_features/<dataset>/frames.pkl   per frame
                                                       6_features/rep_features.csv      per sample and view
```

---

**File:** [`data_pipeline/features.py`](../../../data_pipeline/features.py) — 363 lines

## Lines 1–28 — docstring

```python
"""Phase 6 (FEATURES): the numbers a model learns from, computed the way the app computes them.

    python -m data_pipeline.features                # every dataset in data/interim/4_reps

Input: data/interim/4_reps (one Recording per sample and view: 2D, torso units, y up, 30 fps).
Output (data/interim/6_features/):
  <dataset>/frames.pkl   per sample and view: time_s [T] and features [T, F] (float32)
  rep_features.csv       one row per sample and view: summary numbers of every feature over the sample
  feature_names.json     the per-frame features: name, how it is computed, whether the app uses it
  report.md, features_check.png

Per frame (F = 24):
  - 8 joint angles, both sides: elbow, shoulder, hip, knee - the app's joint_angle()
    (prototype/pt_demo/geometry.py; same formula, tested equal)
  - 8 reliabilities, one per angle: how long its two limbs look in the picture compared with their real
    length (the shorter of the two). A limb pointing at the camera looks short and its 2D angle jumps
    (measured: 30 % of frames jump below 0.1, 0.7 % at 0.4-0.5, 0.04 % above 0.8). The angle is kept;
    summaries use only frames where the reliability is at least MIN_LIMB_RATIO.
  - trunk tilt from vertical: the app's trunk_tilt() for each side, and the middle of the body
  - pipeline extras (not in the app yet): signed sideways trunk lean, shoulder- and hip-line tilt,
    shoulder and hip width (2D width / real width: it shrinks when the body turns)

Rules:
  - no labels in these files: join them from 5_labels/samples.csv by sample_id when training, so a
    feature can never be computed from a label
  - nothing is scaled across samples here: any scaling is fitted on the training people only (phase 7)
  - not available: the app's shoulder_elevation needs the ear, which the 13 common joints do not have
"""
```

- **3** — the command.
- **5** — the input: phase 4's samples, as 2D views in torso units with y pointing up.
- **6–10** — the outputs: the per-frame numbers, the summary table, the list of feature names, a report
  and a picture.
- **12–21** — the 24 per-frame features (explained below at their code).
- **23–27** — the rules:
  - **no labels** in these files, so no feature can ever be computed from a label;
  - **no scaling across samples**: scaling uses all samples' numbers, so it must be fitted on the
    training people only, in phase 7;
  - **one app measure is missing**: `shoulder_elevation` needs the ear, which our 13 joints don't have.

## Lines 29–43 — imports

```python
from __future__ import annotations

import argparse
import json
import pickle
import time
from collections import defaultdict

import numpy as np
import pandas as pd

from .labels import movement_of
from .recording import INTERIM, ROOT, load_dataset
from .report import ORDER, TITLES
from .skeletons import COMMON_13
```

- **33** — `pickle` saves the per-frame arrays.
- **40** — `movement_of` from phase 5: the shared movement name (e.g. `squat`), to find the app's camera
  view.
- **41** — `ROOT` = the project folder, to find the app's exercise files.

## Lines 45–57 — settings

```python
# ---------------------------------------------------------------- settings
MIN_LIMB_RATIO = 0.4     # an angle counts when both its limbs look >= 40 % of their real length (see above)
VIDEO_REF_PCT = 95       # video: a limb's real length = its 95th-percentile 2D length in the recording
JUMP_DEG_S = 600         # for the report: how often a reliable angle still changes faster than this
ANGLES = {               # the app's three-point angles, measured at the middle joint
    "elbow": ("shoulder", "elbow", "wrist"),
    "shoulder": ("hip", "shoulder", "elbow"),
    "hip": ("shoulder", "hip", "knee"),
    "knee": ("hip", "knee", "ankle"),
}
STATS = ["start", "end", "min", "max", "range", "mean", "std", "max_change", "speed_p95", "t_min", "t_max"]
EXERCISES = ROOT / "prototype" / "exercises"
J = {n: i for i, n in enumerate(COMMON_13)}
```

- **46** — `MIN_LIMB_RATIO = 0.4`: an angle is reliable when both of its limbs look at least 40 % of their
  real length (see the key idea below).
- **47** — for video: a limb's real length = its 95th-percentile 2D length in the recording.
- **48** — for the report: a step faster than 600 degrees per second counts as a jump.
- **49–54** — `ANGLES`: the app's four three-point angles, measured at the middle joint. For example,
  `"knee": ("hip", "knee", "ankle")` is the squat angle of `prototype/exercises/squat.json`.
- **55** — the summary numbers computed for every feature.
- **56** — where the app's exercise files are.
- **57** — joint name → column.

> **Key idea — why a "reliability".** A 2D angle only means something when its limbs lie roughly in the
> picture. When a forearm points at the camera it looks very short, and a tiny movement changes the angle
> a lot. We measured it on the Kinect data. When the shorter limb looks under 10 % of its real length,
> 30 % of frames show an impossible jump (faster than 600 deg/s). At 40–50 % it is 0.7 %, and above
> 80 % only 0.04 %. So an angle counts only when both limbs look at least 40 % of their real length,
> about 66° or less from the picture plane. The angle is still kept; only the summaries skip unreliable
> frames.

## Lines 60–68 — `joint_angles()`: the app's formula for whole arrays

```python
# ---------------------------------------------------------------- the app's formulas, for whole arrays
def joint_angles(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """[T, 2] points -> [T] angle at b in degrees. The app's joint_angle() for every frame at once:
    NaN when an arm of the angle has (almost) no length."""
    ba, bc = a - b, c - b
    denom = np.linalg.norm(ba, axis=1) * np.linalg.norm(bc, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        cos = np.where(denom < 1e-6, np.nan, (ba * bc).sum(axis=1) / denom)
    return np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))
```

- **60** — a separator comment: the app's formulas start here.
- **64** — the two arms of the angle: from the middle joint b to a, and from b to c.
- **65** — the product of their lengths.
- **66–67** — cos(angle) = (dot product) ÷ (product of lengths). The app returns NaN when an arm has
  almost no length (< 1e-6), and so does this.
- **68** — `clip` keeps the value between −1 and 1 (rounding can give 1.0000001), then `arccos` gives the
  angle, turned into degrees.
- The app's `joint_angle()` does this for **one** frame; this does it for all frames at once (much faster).
  A test compares both on 200 random frames.

## Lines 71–78 — `tilt_from_vertical()`

```python
def tilt_from_vertical(bottom: np.ndarray, top: np.ndarray) -> np.ndarray:
    """[T] angle between bottom -> top and straight up (0 = upright). The app's tilt_from_vertical(),
    for our axes: the app's image y points down, ours points up, so "up" is (0, +1) here."""
    v = top - bottom
    norm = np.linalg.norm(v, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        cos = np.where(norm < 1e-6, np.nan, v[:, 1] / norm)
    return np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))
```

- **74–75** — the vector from bottom to top, and its length.
- **76–77** — cos(tilt) = its y part ÷ its length, i.e. the dot product with "up" = (0, 1).
- **78** — the angle in degrees: 0 = straight up, 90 = horizontal.
- The app works in **image** coordinates, where y grows **downward**, so its "up" is (0, −1). Ours is
  (0, +1). It is the same tilt, and a test proves it by flipping y.

## Lines 81–85 — `signed_angle()`

```python
def signed_angle(v: np.ndarray, ref: str) -> np.ndarray:
    """Signed angle in degrees of vectors [T, 2]: from vertical (ref="up": + = leaning to the image right)
    or from horizontal (ref="right": + = the line rises to the right)."""
    with np.errstate(invalid="ignore"):
        return np.degrees(np.arctan2(v[:, 0], v[:, 1]) if ref == "up" else np.arctan2(v[:, 1], v[:, 0]))
```

- **85** — `arctan2` gives a signed angle:
  - from vertical (`ref="up"`): + means leaning toward the image right;
  - from horizontal (`ref="right"`): + means the line rises to the right.

  The app's tilt has no sign. These extras tell left from right, which helps the side-to-side exercises.

## Lines 88–103 — the limbs and their lengths

```python
# ---------------------------------------------------------------- limb lengths and features of one view
def limbs() -> dict[str, tuple[str, str]]:
    """Every limb an angle uses, plus the shoulder and hip lines: name -> (joint, joint)."""
    out = {}
    for name, (a, b, c) in ANGLES.items():
        for side in ("left", "right"):
            out[f"{side}_{b}_{a}"] = (f"{side}_{b}", f"{side}_{a}")
            out[f"{side}_{b}_{c}"] = (f"{side}_{b}", f"{side}_{c}")
    out["shoulder_line"] = ("left_shoulder", "right_shoulder")
    out["hip_line"] = ("left_hip", "right_hip")
    return out


def lengths(p: np.ndarray) -> dict[str, np.ndarray]:
    """Every limb's length in every frame (2D or 3D points)."""
    return {n: np.linalg.norm(p[:, J[a]] - p[:, J[b]], axis=1) for n, (a, b) in limbs().items()}
```

- **88** — a separator comment.
- **91–95** — every limb an angle uses, on both sides. For the knee angle (hip, knee, ankle) these are
  `left_knee_hip` and `left_knee_ankle`: the two arms of the angle at the knee.
- **96–97** — plus the shoulder line and the hip line.
- **103** — the length of every limb in every frame.

## Lines 106–118 — a limb's real length

```python
def reference_from_points(p: np.ndarray, from_3d: bool) -> dict[str, float]:
    """Every limb's real length from points [T, 13, dims]: the median 3D length (bones keep their length),
    or the 95th-percentile 2D length (the limb seen at its longest = in the picture plane)."""
    pick = (lambda x: np.nanmedian(x)) if from_3d else (lambda x: np.nanpercentile(x, VIDEO_REF_PCT))
    return {n: float(pick(x)) if np.isfinite(x).any() else np.nan for n, x in lengths(p).items()}


def reference_lengths(views: list) -> dict[str, float]:
    """For the views of one recording: Kinect -> its 3D points; video -> the 2D points of the whole
    recording in this view (the camera does not move)."""
    if "joints_3d" in views[0].extra:
        return reference_from_points(np.concatenate([v.extra["joints_3d"] for v in views]), from_3d=True)
    return reference_from_points(np.concatenate([v.joints for v in views]), from_3d=False)
```

- **109** — choose how:
  - 3D points → the **median** 3D length (a bone keeps its length);
  - 2D points → the **95th percentile** of the 2D length (the limb at its longest, i.e. lying in the
    picture).
- **110** — the real length of every limb (NaN if the limb is never seen).
- **116–117** — Kinect data has 3D points: use them.
- **118** — video: use all the 2D frames of the **whole recording** in this view. The camera does not move
  during a recording, so its longest look at a limb is the same for all its repetitions.

## Lines 121–146 — `frame_features()`: the 24 numbers of every frame

```python
def frame_features(p: np.ndarray, ref: dict[str, float]) -> tuple[list[str], np.ndarray]:
    """[T, 13, 2] (torso units, y up) -> (names, [T, F])."""
    g = lambda name: p[:, J[name]]
    mid = lambda a, b: (g(a) + g(b)) / 2
    seen = lengths(p)
    ratio = {n: seen[n] / ref[n] if ref.get(n) and np.isfinite(ref[n]) and ref[n] > 0 else np.full(len(p), np.nan)
             for n in seen}
    cols = {}
    for name, (a, b, c) in ANGLES.items():
        for side in ("left", "right"):
            cols[f"{name}_{side}"] = joint_angles(g(f"{side}_{a}"), g(f"{side}_{b}"), g(f"{side}_{c}"))
    for name, (a, b, c) in ANGLES.items():
        for side in ("left", "right"):
            with np.errstate(invalid="ignore"):                   # one limb unknown -> reliability unknown
                cols[f"{name}_{side}_reliability"] = np.minimum(ratio[f"{side}_{b}_{a}"], ratio[f"{side}_{b}_{c}"])
    for side in ("left", "right"):
        cols[f"trunk_tilt_{side}"] = tilt_from_vertical(g(f"{side}_hip"), g(f"{side}_shoulder"))
    sh, hip = mid("left_shoulder", "right_shoulder"), mid("left_hip", "right_hip")
    cols["trunk_tilt_mid"] = tilt_from_vertical(hip, sh)
    cols["trunk_lean"] = signed_angle(sh - hip, "up")
    cols["shoulder_line_tilt"] = signed_angle(g("left_shoulder") - g("right_shoulder"), "right")
    cols["hip_line_tilt"] = signed_angle(g("left_hip") - g("right_hip"), "right")
    cols["shoulder_width"] = ratio["shoulder_line"]
    cols["hip_width"] = ratio["hip_line"]
    names = list(cols)
    return names, np.stack([cols[n] for n in names], axis=1).astype(np.float32)
```

- **123–124** — `g(name)` = that joint in every frame; `mid(a, b)` = the middle of two joints.
- **125–127** — how long each limb looks now ÷ its real length (NaN if the real length is unknown).
- **129–131** — the 8 joint angles (4 angles × 2 sides), with the app's formula.
- **132–135** — the reliability of each angle: the **smaller** of its two limbs' ratios. `np.minimum` (not
  `np.fmin`) keeps NaN, so if one limb is unknown, the reliability is unknown too.
- **136–137** — the app's `trunk_tilt` for each side: hip → shoulder against vertical.
- **138–139** — the same for the middle of the body.
- **140** — the signed sideways lean of the trunk.
- **141–142** — the signed tilt of the shoulder line and of the hip line (e.g. one shoulder higher).
- **143–144** — the shoulder and hip width as a ratio. When the body turns, the line is seen at an angle
  and looks shorter.
- **145–146** — the names in order, and one array `[frames, 24]` as float32 (half the memory of float64).

## Lines 149–165 — describing each feature

```python
FEATURE_INFO = {                      # name pattern -> (how it is computed, used by the app?)
    "angle": ("joint_angle() at the middle joint, degrees (0-180)", True),
    "reliability": ("shorter limb of the angle: 2D length / real length (1 = in the picture plane)", False),
    "trunk_tilt": ("trunk_tilt(): hip -> shoulder vs vertical, degrees (0 = upright)", True),
    "trunk_tilt_mid": ("tilt_from_vertical(mid-hip, mid-shoulder), degrees", False),
    "trunk_lean": ("signed sideways lean of mid-hip -> mid-shoulder, degrees (+ = image right)", False),
    "line_tilt": ("signed tilt of the right -> left line from horizontal, degrees", False),
    "width": ("2D width / real width (smaller = the body is turned)", False),
}


def describe(name: str) -> dict:
    key = ("reliability" if name.endswith("_reliability") else "trunk_tilt_mid" if name == "trunk_tilt_mid"
           else "trunk_tilt" if name.startswith("trunk_tilt") else "trunk_lean" if name == "trunk_lean"
           else "line_tilt" if name.endswith("line_tilt") else "width" if name.endswith("_width") else "angle")
    how, app = FEATURE_INFO[key]
    return {"name": name, "how": how, "used_by_app": app}
```

- **149–157** — for each kind of feature: how it is computed, and whether the app uses it (the angles and
  `trunk_tilt` do).
- **160–165** — `describe(name)` finds the kind from the name. It is written into `feature_names.json` and
  the report, so whoever trains a model knows exactly what each column is.

## Lines 168–199 — `summarize()`: a few numbers per feature for the whole sample

```python
# ---------------------------------------------------------------- summaries over one sample
def summarize(names: list[str], feats: np.ndarray, t: np.ndarray) -> dict:
    """Summary numbers of every feature over the sample. Angles use only their reliable frames.
    max_change = the largest distance from the starting value: the app's "change" metrics
    (trunk_tilt_change, upper_arm_drift) and its range of motion are of this kind."""
    out = {}
    col = {n: feats[:, i].astype(np.float64) for i, n in enumerate(names)}
    duration = float(t[-1] - t[0]) if len(t) > 1 else 0.0
    for n in names:
        if n.endswith("_reliability"):
            continue
        x = col[n].copy()
        rel = col.get(f"{n}_reliability")
        if rel is not None:
            ok = np.isfinite(rel) & (rel >= MIN_LIMB_RATIO)
            out[f"{n}__reliable_share"] = round(float(ok.mean()), 4) if len(x) else np.nan
            x[~ok] = np.nan
        good = np.flatnonzero(np.isfinite(x))
        if not len(good):
            out.update({f"{n}__{s}": np.nan for s in STATS})
            continue
        v = x[good]
        start, end = v[0], v[-1]
        dx = np.diff(x) / np.diff(t) if len(t) > 1 else np.array([])
        speed = np.abs(dx[np.isfinite(dx)])
        out.update({f"{n}__start": start, f"{n}__end": end, f"{n}__min": v.min(), f"{n}__max": v.max(),
                    f"{n}__range": v.max() - v.min(), f"{n}__mean": v.mean(), f"{n}__std": v.std(),
                    f"{n}__max_change": np.abs(v - start).max(),
                    f"{n}__speed_p95": np.percentile(speed, 95) if len(speed) else np.nan,
                    f"{n}__t_min": (t[good[v.argmin()]] - t[0]) / duration if duration else np.nan,
                    f"{n}__t_max": (t[good[v.argmax()]] - t[0]) / duration if duration else np.nan})
    return out
```

- **168** — a separator comment.
- **174** — each feature as its own column (float64 for exact summaries).
- **175** — the sample's duration.
- **177–178** — the reliabilities are not summarised themselves; they are used for their angle.
- **180–184** — for an angle: the share of reliable frames, and the unreliable frames are set to NaN, so
  they are skipped below.
- **185–188** — no usable frame → every summary is NaN.
- **189–190** — the usable values; start = the first, end = the last.
- **191–192** — the speed between neighbouring frames, in units per second. A step that touches a skipped
  frame is NaN and is left out.
- **193–198** — the summaries:
  - start, end, min, max, range, mean, standard deviation;
  - `max_change`: the largest distance from the start;
  - `speed_p95`: the 95th-percentile speed, so one leftover jump does not decide it;
  - `t_min`, `t_max`: when the minimum / maximum happens, from 0 (start) to 1 (end).

> **Key idea — `max_change` is the app's kind of measure.** The app checks "how much did the trunk tilt
> **change** since the rep started" (`trunk_tilt_change`) and "how much did the upper arm **drift**"
> (`upper_arm_drift`). Its range of motion is also |peak − start|. All three are the largest distance from
> the starting value. Example knee angles 170, 150, 100, 140, 165 → start 170, min 100, `max_change` 70,
> `t_min` 0.5 (halfway).

## Lines 202–219 — the app's camera view

```python
# ---------------------------------------------------------------- the app's camera view per movement
def app_camera_views() -> dict[str, str]:
    """{movement: "front" / "side"} from the app's exercise files (prototype/exercises/*.json)."""
    out = {}
    for f in sorted(EXERCISES.glob("*.json")):
        ex = json.loads(f.read_text(encoding="utf-8"))
        out[ex["id"]] = ex.get("camera_view")
    return out


def view_matches_app(view: str, app_view: str | None) -> bool | None:
    """Does this view show the body the way the app's camera would? None = cannot tell."""
    if not app_view:
        return None
    kind = view.replace("camera_", "")
    if kind == "camera":
        return None                                       # a video whose camera position is not known
    return kind.startswith(app_view)
```

- **202** — a separator comment.
- **206–208** — read every app exercise file and keep its `camera_view`: squat and elbow flexion `side`,
  shoulder abduction `front`.
- **214–215** — no app exercise for this movement → cannot tell (None).
- **216–218** — `camera_front` → `front`. A video whose camera position is not known (`camera`) → None.
- **219** — `side_left` starts with `side`, so it matches a side-view exercise.

## Lines 222–255 — `run_dataset()`

```python
# ---------------------------------------------------------------- one dataset
def run_dataset(name: str, app_views: dict) -> tuple[list[dict], list[dict], dict]:
    recs = load_dataset(name, "4_reps")
    by_set_view = defaultdict(list)                       # the reference lengths come from the recording
    for r in recs:
        by_set_view[(r.meta["set_rec_id"], r.meta.get("view"))].append(r)
    refs = {k: reference_lengths(v) for k, v in by_set_view.items()}
    frames, rows, jumps = [], [], {"reliable_steps": 0, "fast_steps": 0}
    for r in recs:
        view = r.meta.get("view", "")
        names, feats = frame_features(r.joints, refs[(r.meta["set_rec_id"], view)])
        t = np.asarray(r.extra["time_s"], dtype=np.float64)
        frames.append({"rec_id": r.rec_id, "sample_id": r.rec_id.split("@")[0], "view": view,
                       "time_s": t.astype(np.float32), "features": feats})
        movement = movement_of(name, r.exercise)
        app_view = app_views.get(movement)
        row = {"rec_id": r.rec_id, "sample_id": r.rec_id.split("@")[0], "set_id": r.meta["set_rec_id"],
               "dataset": name, "subject": r.subject, "exercise": r.exercise, "movement": movement,
               "view": view, "view_type": r.meta.get("view_type"), "app_camera_view": app_view,
               "view_matches_app": view_matches_app(view, app_view),
               "n_frames": r.n_frames, "duration_s": round(r.duration_s, 3)}
        row.update(summarize(names, feats, t))
        rows.append(row)
        for i, n in enumerate(names):                     # how often a reliable angle still jumps
            if n in {f"{a}_{s}" for a in ANGLES for s in ("left", "right")}:
                x, rel = feats[:, i].astype(float), feats[:, names.index(f"{n}_reliability")]
                ok = (rel[1:] >= MIN_LIMB_RATIO) & (rel[:-1] >= MIN_LIMB_RATIO) & np.isfinite(np.diff(x))
                jumps["reliable_steps"] += int(ok.sum())
                jumps["fast_steps"] += int((np.abs(np.diff(x))[ok] * r.fps > JUMP_DEG_S).sum())
    out = INTERIM / "6_features" / name
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "frames.pkl", "wb") as f:
        pickle.dump(frames, f, protocol=pickle.HIGHEST_PROTOCOL)
    return frames, rows, jumps
```

- **222** — a separator comment.
- **225–228** — group the samples by (recording, view), and find the real limb lengths once per group.
- **230–235** — for every sample and view: its 24 features per frame, kept with its times.
- **236–242** — the summary row's first columns:
  - who and what, the view, and the app's camera view;
  - whether this view matches the app's;
  - frames and duration. **No label column.**
- **243–244** — add the summaries.
- **245–250** — for the report: count steps between two reliable frames, and how many of them are faster
  than 600 deg/s. These are pose errors that are still left.
- **251–255** — save `frames.pkl` for the dataset.

## Lines 258–293 — `report()`

```python
# ---------------------------------------------------------------- report and picture
def report(df: pd.DataFrame, names: list[str], jumps: dict, timings: dict) -> str:
    angle_names = [f"{a}_{s}" for a in ANGLES for s in ("left", "right")]
    rows = []
    for d in [x for x in ORDER if x in set(df.dataset)]:
        s = df[df.dataset == d]
        rel = s[[f"{n}__reliable_share" for n in angle_names]].median()
        m = s.view_matches_app
        rows.append({"Dataset": TITLES[d], "Sample-views": len(s), "Samples": s.sample_id.nunique(),
                     "Frames": int(s.n_frames.sum()),
                     "Reliable angle frames (median per angle)": f"{rel.min():.0%}-{rel.max():.0%}",
                     "Reliable angles that still jump": f"{jumps[d]['fast_steps'] / max(jumps[d]['reliable_steps'], 1):.3%}",
                     "Views like the app's camera": f"{int(m.eq(True).sum())} yes / {int(m.eq(False).sum())} no / "
                                                    f"{int(m.isna().sum())} unknown",
                     "Time (s)": round(timings[d])})
    feats = pd.DataFrame([describe(n) for n in names])
    md = ["# Phase 6 (FEATURES) report", "", "Made by `python -m data_pipeline.features`.", "",
          "## Summary", "", pd.DataFrame(rows).to_markdown(index=False), "",
          f"- **Reliable angle frames**: both limbs of the angle look at least {MIN_LIMB_RATIO:.0%} of their real "
          "length. Shorter = the limb points at the camera and the 2D angle is not trustworthy (it is kept, "
          "but summaries skip it).",
          f"- **Reliable angles that still jump**: steps between two reliable frames faster than {JUMP_DEG_S} deg/s "
          "(pose errors that remain, e.g. a wrist that jumps for several frames in KERAAL group 1A).",
          "- **Views like the app's camera**: the app films squats and elbow flexion from the side and shoulder "
          "abduction from the front (prototype/exercises/*.json); unknown = no matching app exercise or "
          "the video's camera position is not known.",
          "- No labels and no scaling across samples in these files (see phase 7).", "",
          "## Per-frame features", "", feats.to_markdown(index=False), "",
          f"Summaries per feature in `rep_features.csv` (one row per sample and view): {', '.join(STATS)}; "
          "angles also `reliable_share`. `max_change` = largest distance from the starting value (the app's "
          "trunk_tilt_change and upper_arm_drift are of this kind); `t_min` / `t_max` = when the minimum / "
          "maximum happens (0 = start, 1 = end).", "",
          "Not available: the app's `shoulder_elevation` (needs the ear, not one of the 13 common joints).", ""]
    out = INTERIM / "6_features" / "report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return str(out)
```

- **258** — a separator comment.
- **262–272** — one row per dataset:
  - sample-views, samples and frames;
  - the median reliable share of the least and most reliable angle;
  - the remaining jump rate;
  - how many views match the app's camera;
  - the time taken.
- **273** — the feature table from `describe()`.
- **274–290** — the Markdown text: the tables, what each column means, the summaries, and the missing
  `shoulder_elevation`.
- **291–293** — write `report.md`.

## Lines 296–332 — `draw_features_check()`

```python
def draw_features_check(df: pd.DataFrame, names: list[str]) -> str:
    """Example angle curves: one rep of each app movement, in the view the app uses."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    picks = []
    for movement, angle in (("squat", "knee"), ("shoulder_abduction", "shoulder"), ("elbow_flexion", "elbow")):
        s = df[(df.movement == movement) & df.view_matches_app.eq(True)]
        for d in [x for x in ORDER if x in set(s.dataset)][:2]:
            row = s[s.dataset == d].iloc[0]
            picks.append((row, angle))
    if not picks:
        return ""
    fig, axes = plt.subplots(len(picks), 1, figsize=(10, 2.2 * len(picks)), squeeze=False)
    cache = {}
    for ax, (row, angle) in zip(axes[:, 0], picks):
        if row.dataset not in cache:
            with open(INTERIM / "6_features" / row.dataset / "frames.pkl", "rb") as f:
                cache[row.dataset] = {x["rec_id"]: x for x in pickle.load(f)}
        fr = cache[row.dataset][row.rec_id]
        t = fr["time_s"] - fr["time_s"][0]
        for side, colour in (("left", "#1f6feb"), ("right", "#e8710a")):
            x = fr["features"][:, names.index(f"{angle}_{side}")]
            rel = fr["features"][:, names.index(f"{angle}_{side}_reliability")] >= MIN_LIMB_RATIO
            ax.plot(t, np.where(rel, x, np.nan), "-", color=colour, lw=1.5, label=f"{side} (reliable)")
            ax.plot(t, np.where(~rel, x, np.nan), ".", color="#999999", ms=3)
        ax.set_title(f"{row['sample_id']} [{row['view']}] — {angle} angle", fontsize=8)   # row.view = a pandas method
        ax.set_ylabel("degrees", fontsize=7)
        ax.tick_params(labelsize=7)
        ax.legend(fontsize=6, loc="best")
    axes[-1, 0].set_xlabel("time in the repetition (s); grey = not reliable (limb points at the camera)")
    fig.tight_layout()
    out = INTERIM / "6_features" / "features_check.png"
    fig.savefig(out, dpi=100)
    plt.close(fig)
    return str(out)
```

- **302–307** — up to two examples for each app movement (squat knee, abduction shoulder, elbow flexion
  elbow), in the view the app uses.
- **311–316** — load each dataset's per-frame file once, and find the sample.
- **317–322** — both sides' angle over time. A line is drawn where it is reliable, grey dots where it is
  not.
- **323** — the title. `row['view']` with brackets: `row.view` would give a pandas method (a bug we hit),
  not the column.
- **327–332** — label, save, close.

## Lines 335–359 — `main()`

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/4_reps")
    args = p.parse_args()
    names_ds = args.datasets or [d for d in ORDER if (INTERIM / "4_reps" / d / "recordings.pkl").exists()]
    app_views = app_camera_views()
    all_rows, jumps, timings, names = [], {}, {}, None
    for name in names_ds:
        t0 = time.time()
        frames, rows, jumps[name] = run_dataset(name, app_views)
        timings[name] = time.time() - t0
        all_rows += rows
        names = names or frame_features(np.zeros((2, 13, 2)), {})[0]
        print(f"=== {name}: {len(rows)} sample-views, {sum(len(f['time_s']) for f in frames):,} frames, "
              f"{timings[name]:.0f} s")
    df = pd.DataFrame(all_rows)
    path = INTERIM / "6_features" / "rep_features.csv"
    if path.exists():                                   # keep the rows of datasets not run this time
        old = pd.read_csv(path, float_precision="round_trip")
        df = pd.concat([old[~old["dataset"].isin(names_ds)], df], ignore_index=True)
    df.to_csv(path, index=False)
    (INTERIM / "6_features" / "feature_names.json").write_text(
        json.dumps([describe(n) for n in names], indent=1), encoding="utf-8")
    print("report:", report(df[df.dataset.isin(names_ds)], names, jumps, timings))
    print("picture:", draw_features_check(df, names))
```

- **339** — no names given → every dataset with a phase-4 result.
- **340** — the app's camera views, read once.
- **342–349** — compute each dataset, time it, and print one line. `names` = the feature names, read from
  a dummy frame.
- **350–355** — save `rep_features.csv`, keeping the rows of datasets not re-run this time.
- **356–357** — save `feature_names.json`.
- **358–359** — the report and the picture.

## Lines 362–363

```python
if __name__ == "__main__":
    main()
```

- **362–363** — run `main()` when the file is started directly.

---

## Summary
- Per frame there are 24 numbers:
  - 8 joint angles and the trunk tilt, computed **with the app's formulas** (tested equal);
  - a reliability for every angle;
  - a few pipeline extras (signed lean, shoulder/hip line tilt, body turn).
- An angle whose limb points at the camera is kept but marked unreliable (both limbs must look ≥ 40 % of
  their real length, a limit we measured). The summaries skip such frames.
- Per sample and view there are summaries such as range, `max_change` (the app's kind of measure) and
  speed, plus whether the view matches the app's camera.
- No labels and no cross-sample scaling are in these files, so they can't leak into training.

---

*Matches the code on 2026-10-17.*
