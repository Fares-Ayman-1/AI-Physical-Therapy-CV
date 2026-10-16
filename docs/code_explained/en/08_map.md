# 08 — Phase 2 (MAP): one skeleton, one set of axes

After phase 1 every dataset is a list of `Recording`s, but each still has its own skeleton (22, 25, 21 or
33 joints), its own units (cm, m, fractions of the picture…) and its own **axes** (which way is up,
left, toward the camera). Phase 2 converts all of them to:

- **13 common joints** (head, shoulders, elbows, wrists, hips, knees, ankles) in MediaPipe order, and
- **one set of axes**: x = right of the image, y = up, z = toward the camera.

It also **checks** the result (mirror test, facing test, side test, body proportions). Those checks found
three real problems in the raw data (IRDS sides reversed, UI-PRMD s07/s10 left-sided, KERAAL's
misaligned BlazePose files), which were then fixed in the readers.

```
1_read/<dataset>  --map_recording()-->  2_mapped/<dataset>   (+ checks.csv, report.md, skeleton_check.png)
```

---

**File:** [`data_pipeline/map.py`](../../../data_pipeline/map.py) — 262 lines

## Lines 1–20 — docstring

```python
"""Phase 2 (MAP): every skeleton -> our common 13 joints, in ONE set of axes.

    python -m data_pipeline.map                 # every dataset found in data/interim/1_read
    python -m data_pipeline.map irds kimore     # only some

Common axes (the camera's point of view, right-handed):
    x = to the RIGHT of the image,  y = UP,  z = TOWARD the camera
A person facing the camera then has the left shoulder on the image right and the toes toward +z.
Each dataset is turned into these axes with a ROTATION only (never a mirror flip), so a left arm
always stays a left arm. The rotations were measured on the data (see AXES below).

Output (data/interim/2_mapped/): <dataset>/recordings.pkl, index.csv, warnings.txt,
report.md (with the checks below) and skeleton_check.png.

Checks written to the report:
  mirror test  the body is not a mirror image: (left hip - right hip) x up must point where the toes point
  facing       share of frames where the left shoulder is on the image right (person faces the camera)
  side test    in one-side exercises (e.g. "elbow_flexion_left") the named side moves more
  proportions  bone lengths / torso length per dataset (shows how the skeletons differ)
"""
```

- **3–4** — the commands.
- **6–8** — the common axes, and what a person facing the camera looks like in them.
- **9–10** — **rotation only, never a mirror flip**: a mirror would turn a left arm into a right arm.
- **12–13** — the outputs.
- **15–19** — the four checks.

## Lines 21–33 — imports

```python
from __future__ import annotations

import argparse
import re
import time

import numpy as np
import pandas as pd

from .readers.common import Log
from .recording import INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13, SKELETONS, TO_COMMON_13
```

- **24** — `re` (find "left"/"right" at the end of an exercise name).
- **30–33** — `Log`, the Recording tools, the report functions and lists, and the skeleton tables.

## Lines 35–56 — the settings measured on the data

```python
CANONICAL_AXES = "common: x right (image), y up, z toward the camera"

# (sign x, sign y, sign z) per dataset = a 180-degree turn (2 signs -1) or nothing.
# Measured in phase 2 on the raw data (person's left, up and toe directions):
AXES = {
    "uiprmd": (1, 1, 1),       # Brekel: left +x, up +y, toes +z            -> already the common axes
    "irds": (-1, 1, -1),       # Kinect: left -x, up +y, toes -z            -> turn 180 deg around y
    "kimore": (-1, 1, -1),     # Kinect, same as irds
    "execheck": (1, -1, -1),   # authors' frame: left +x, up -y, toes -z    -> turn 180 deg around x
    "keraal": (1, -1, -1),     # MediaPipe image: left +x, y down, toes -z  -> turn 180 deg around x
    "mobiphysio": (1, -1, -1),
    "qevd": (1, -1, -1),
}
UNITS = {"cm": ("m", 0.01), "m": ("m", 1.0), "spine_lengths": ("spine_lengths", 1.0),
         "normalized": ("image_heights", 1.0)}
TOES = {  # source points used only for the mirror test
    "uiprmd_kinect_22": ("LeftFoot", "RightFoot", "LeftLegToes", "RightLegToes"),
    "kinect_v2_25": ("AnkleLeft", "AnkleRight", "FootLeft", "FootRight"),
    "azure_21": ("ANKLE_LEFT", "ANKLE_RIGHT", "FOOT_LEFT", "FOOT_RIGHT"),
    "mediapipe_33": ("left_ankle", "right_ankle", "left_foot_index", "right_foot_index"),
}
J = {n: i for i, n in enumerate(COMMON_13)}
```

- **35** — the axes text stored in every mapped recording.
- **37–47** — `AXES`: for each dataset, the sign to multiply x, y and z by. Two `-1`s = a 180° turn (a real
  rotation); one or three `-1`s would be a mirror — the test file checks that never happens. The comments
  say what we **measured** in each dataset: where the person's left, the "up" direction and the toes point.
  - UI-PRMD already matches the common axes.
  - Kinect (IRDS, KIMORE): left is −x and the toes point −z → turn 180° around the vertical axis.
  - ExeCheck and MediaPipe images: y points down → turn 180° around the left–right axis.
- **48–49** — `UNITS`: the new unit and the factor (cm × 0.01 → m; MediaPipe fractions → "image heights").
- **50–55** — `TOES`: ankle and toe points of each skeleton, used only by the mirror test (they are not part
  of the 13 joints).
- **56** — `J`: common joint name → column (`J["left_hip"]` = 7).

## Lines 59–69 — `to_common_axes()`

```python
# ---------------------------------------------------------------- conversion
def to_common_axes(rec: Recording, points: np.ndarray) -> np.ndarray:
    """[T, K, 3] source coordinates -> common axes and units (metres where known)."""
    p = points.astype(np.float64).copy()
    if rec.units == "normalized":                       # fractions of width / height -> same unit
        w, h = rec.meta.get("width"), rec.meta.get("height")
        aspect = (w / h) if w and h else 1.0
        p[..., 0] *= aspect
        p[..., 2] *= aspect                             # MediaPipe z uses the scale of x
    p *= UNITS[rec.units][1]
    return p * np.array(AXES[rec.dataset], dtype=np.float64)
```

- **62** — a float64 copy (we never change the phase-1 data).
- **63–67** — MediaPipe gives x as a fraction of the **width** and y as a fraction of the **height**. On a
  640×480 video a step of 0.1 in x is 64 px but 0.1 in y is 48 px. Multiplying x (and MediaPipe's z, which
  uses x's scale) by width ÷ height puts everything in "image heights", so angles are correct.
- **68** — unit factor (cm → m).
- **69** — multiply by the dataset's signs (the rotation).

## Lines 72–83 — `confidence()`: how much to trust each point

```python
def confidence(rec: Recording, idx: list[int]) -> np.ndarray:
    """0..1 per joint and frame: Kinect tracking (2 -> 1, inferred -> 0.5), MediaPipe visibility,
    else 1. Always 0 where the joint is missing (NaN)."""
    T = rec.n_frames
    if "tracking" in rec.extra:
        c = np.select([rec.extra["tracking"] == 2, rec.extra["tracking"] == 1], [1.0, 0.5], 0.0)[:, idx]
    elif "visibility" in rec.extra:
        c = np.nan_to_num(rec.extra["visibility"][:, idx], nan=0.0)
    else:
        c = np.ones((T, len(idx)))
    c[~np.isfinite(rec.joints[:, idx]).all(axis=2)] = 0.0
    return c.astype(np.float32)
```

- **76–77** — Kinect tracking state: 2 (tracked) → 1.0, 1 (inferred, a guess) → 0.5, 0 → 0. `np.select`
  picks a value by the first true condition; `[:, idx]` keeps the 13 joints.
- **78–79** — MediaPipe visibility (0–1), NaN → 0.
- **80–81** — other datasets have no quality value → 1.
- **82** — where a point is missing, the confidence is always 0.

## Lines 86–101 — `map_recording()`: one recording → common skeleton

```python
def map_recording(rec: Recording) -> Recording:
    src = SKELETONS[rec.skeleton]
    idx = [src.index(n) for n in TO_COMMON_13[rec.skeleton]]
    joints = to_common_axes(rec, rec.joints[:, idx]).astype(np.float32)
    extra = {"confidence": confidence(rec, idx)}
    for key in ("time_s", "frame_index"):
        if key in rec.extra:
            extra[key] = rec.extra[key]
    if "world" in rec.extra:                            # MediaPipe 3D in metres (hip-centred)
        extra["world"] = (rec.extra["world"][:, idx] * np.array([1, -1, -1])).astype(np.float32)
    meta = dict(rec.meta)
    meta.update(axes=CANONICAL_AXES, source_skeleton=rec.skeleton, source_units=rec.units,
                depth_reliable=rec.units != "normalized")
    return Recording(rec_id=rec.rec_id, dataset=rec.dataset, subject=rec.subject, exercise=rec.exercise,
                     skeleton="common_13", joints=joints, units=UNITS[rec.units][0], fps=rec.fps,
                     segmented=rec.segmented, labels=rec.labels, meta=meta, extra=extra)
```

- **87–88** — the source joint list and the 13 column numbers to take.
- **89** — take those 13 joints and convert their axes and units.
- **90** — the confidence.
- **91–93** — keep the frame times and frame numbers (phase 3 needs them).
- **94–95** — MediaPipe's world points: the same 13 joints, same rotation (no aspect correction: already in metres).
- **96–98** — copy the meta and add: the common axes, the original skeleton and units, and
  `depth_reliable` (False for MediaPipe image data, whose z is only a rough guess).
- **99–101** — a new Recording with skeleton `common_13`; labels unchanged.

## Lines 104–118 — `mirror_test()`

```python
# ---------------------------------------------------------------- checks
def mirror_test(rec: Recording) -> float | None:
    """Share of frames where the body is NOT a mirror image (should be ~1)."""
    names = SKELETONS[rec.skeleton]
    if rec.skeleton not in TOES:
        return None
    pts = to_common_axes(rec, rec.joints)
    g = lambda n: pts[:, names.index(n)]
    m = TO_COMMON_13[rec.skeleton]
    lh, rh, ls, rs = g(m[J["left_hip"]]), g(m[J["right_hip"]]), g(m[J["left_shoulder"]]), g(m[J["right_shoulder"]])
    la, ra, lt, rt = (g(n) for n in TOES[rec.skeleton])
    up = (ls + rs) / 2 - (lh + rh) / 2
    hand = np.einsum("ti,ti->t", np.cross(lh - rh, up), (lt - la + rt - ra) / 2)
    ok = np.isfinite(hand)
    return float((hand[ok] > 0).mean()) if ok.any() else None
```

- **107–109** — needs the toe points, so it works on the **source** skeleton.
- **110** — convert all source points to the common axes.
- **111** — `g(name)` = that joint in all frames.
- **113** — left/right hip and shoulder.
- **114** — ankles and toes.
- **115** — "up" = from the middle of the hips to the middle of the shoulders.
- **116** — per frame: `cross(left hip − right hip, up)` · `(toe direction)`. Positive = a real body.
- **117–118** — the share of frames with a positive value.

> **Key idea — the mirror test.** For a real person (right-handed axes): the line from the right hip to the
> left hip, crossed with "up", points **forward** — where the toes point. In a mirror image it points
> backward. Example, person facing the camera: right→left hip = (1, 0, 0), up = (0, 1, 0),
> cross = (0, 0, 1) = toward the camera; the toes also point to +z → dot product > 0 ✓.
> Swapping the left/right labels (or flipping one axis) makes it negative.

## Lines 121–125 — `facing_share()`

```python
def facing_share(m: Recording) -> float | None:
    """Share of frames with the left shoulder on the image right (= facing the camera)."""
    d = m.joints[:, J["left_shoulder"], 0] - m.joints[:, J["right_shoulder"], 0]
    ok = np.isfinite(d)
    return float((d[ok] > 0).mean()) if ok.any() else None
```

- **123–125** — the share of frames where the left shoulder's x is larger than the right shoulder's x
  (left shoulder on the image right = the person faces the camera).

## Lines 128–130 — words that tell arm or leg

```python
ARM_WORDS = ("elbow", "shoulder", "arm", "abduction", "scaption", "extension", "rotation", "flexion")
LEG_WORDS = ("leg", "knee", "hip", "tap", "step")
EXECHECK_ONE_SIDE = {"high_knee_raise", "hip_abduction", "leg_extension", "shoulder_external_rotation"}
```

- **128–129** — words in exercise names that mean an arm or a leg exercise.
- **130** — the ExeCheck exercises done with one side only (marked [L] in the authors' table).

## Lines 133–149 — `stated_side()`: which side should move

```python
def stated_side(m: Recording) -> tuple[str, str] | None:
    """(side, limb) the exercise says should move, e.g. ('left', 'arm'); None if not one-sided."""
    ex = m.exercise
    side = m.meta.get("side")
    if m.dataset == "execheck":
        if ex not in EXECHECK_ONE_SIDE:
            return None                                  # both sides move (squat, lunge, both arms, ...)
        side = "right" if m.meta.get("mirrored") else "left"   # [L] in the authors' table; mirror = right
    m_side = re.search(r"(left|right)$", ex)
    side = m_side.group(1) if m_side else side
    if side not in ("left", "right"):
        return None
    if any(w in ex for w in LEG_WORDS) and not any(w in ex for w in ("shoulder", "elbow")):
        return side, "leg"
    if any(w in ex for w in ARM_WORDS):
        return side, "arm"
    return None
```

- **136** — the side written by the reader in `meta` (if any).
- **137–140** — ExeCheck: only the one-side exercises; originals use the left side, mirror copies the right.
- **141–142** — a name ending in `left`/`right` wins (e.g. `elbow_flexion_right`).
- **143–144** — no side → no test.
- **145–148** — decide leg or arm from the words ("shoulder"/"elbow" mean arm even if "extension" appears).
- **149** — cannot tell → no test.

## Lines 152–164 — `side_test()`

```python
def side_test(m: Recording) -> bool | None:
    """True if the named side moves more than the other side (wrist for arms, ankle for legs)."""
    s = stated_side(m)
    if s is None:
        return None
    side, limb = s
    end = "wrist" if limb == "arm" else "ankle"
    hip = (m.joints[:, J["left_hip"]] + m.joints[:, J["right_hip"]]) / 2
    move = {k: np.nanstd(m.joints[:, J[f"{k}_{end}"]] - hip, axis=0).sum() for k in ("left", "right")}
    if not all(np.isfinite(v) for v in move.values()):
        return None
    other = "right" if side == "left" else "left"
    return bool(move[side] > move[other])
```

- **158** — measure the wrist for arm exercises, the ankle for leg exercises.
- **159** — the middle of the hips (subtracting it removes walking or swaying of the whole body).
- **160** — how much each side's end point moves: standard deviation over time, summed over x, y, z.
- **161–162** — cannot measure → no answer.
- **163–164** — True if the named side moves more than the other.

> This test caught two labelling problems: IntelliRehabDS's "left" gestures moved the **right** arm in
> 97.5 % of files (the names were reversed), and UI-PRMD's subjects s07 and s10 used the left side.
> After fixing the readers: 97.5 % and 98.5 % pass.

## Lines 167–181 — `proportions()`

```python
def proportions(m: Recording) -> dict:
    """Median bone lengths divided by the torso length (mid-shoulder to mid-hip)."""
    p = m.joints
    seg = lambda a, b: np.linalg.norm(p[:, J[a]] - p[:, J[b]], axis=1)
    torso = np.linalg.norm((p[:, J["left_shoulder"]] + p[:, J["right_shoulder"]]) / 2
                           - (p[:, J["left_hip"]] + p[:, J["right_hip"]]) / 2, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return {
            "shoulder width": np.nanmedian(seg("left_shoulder", "right_shoulder") / torso),
            "hip width": np.nanmedian(seg("left_hip", "right_hip") / torso),
            "upper arm": np.nanmedian((seg("left_shoulder", "left_elbow") + seg("right_shoulder", "right_elbow")) / 2 / torso),
            "forearm": np.nanmedian((seg("left_elbow", "left_wrist") + seg("right_elbow", "right_wrist")) / 2 / torso),
            "thigh": np.nanmedian((seg("left_hip", "left_knee") + seg("right_hip", "right_knee")) / 2 / torso),
            "shin": np.nanmedian((seg("left_knee", "left_ankle") + seg("right_knee", "right_ankle")) / 2 / torso),
        }
```

- **170** — `seg(a, b)` = the length of the bone a–b in every frame.
- **171–172** — the torso length: middle of the shoulders to middle of the hips.
- **173** — hide warnings for frames where something is missing (division by NaN).
- **174–181** — the median of each length ÷ torso: shoulder width, hip width, upper arm, forearm, thigh,
  shin (left and right averaged). Dividing by the torso makes tall and short people comparable.

## Lines 184–206 — `run_dataset()`: map one dataset

```python
# ---------------------------------------------------------------- run
def run_dataset(name: str):
    log = Log(name)
    src = load_dataset(name, "1_read")
    out, checks = [], []
    for rec in src:
        if rec.skeleton not in TO_COMMON_13:
            log.warn(f"{rec.rec_id}: no mapping for skeleton {rec.skeleton}")
            continue
        m = map_recording(rec)
        c = {"mirror_ok": mirror_test(rec), "facing": facing_share(m), "side_ok": side_test(m),
             **proportions(m)}
        m.meta.update(mirror_test=round(c["mirror_ok"], 3) if c["mirror_ok"] is not None else None,
                      facing_camera=round(c["facing"], 3) if c["facing"] is not None else None,
                      side_test=c["side_ok"])
        if c["mirror_ok"] is not None and c["mirror_ok"] < 0.5:
            log.warn(f"{rec.rec_id}: mirror test failed in {1 - c['mirror_ok']:.0%} of frames")
        if c["side_ok"] is False:
            log.warn(f"{rec.rec_id}: '{rec.exercise}' but the other side moves more")
        out.append(m)
        checks.append({"dataset": name, "camera": rec.meta.get("camera", "front"), **c})
    save_dataset(name, out, log.items, stage="2_mapped")
    return out, checks, log
```

- **187** — load the dataset from `1_read`.
- **189–192** — a skeleton without a mapping → warning.
- **193** — map it.
- **194–195** — run the checks.
- **196–198** — store the results in the recording's meta (so later phases can filter, e.g. drop recordings
  that fail the side test).
- **199–202** — warnings for failed checks.
- **205** — save to `2_mapped/`.

## Lines 209–235 — `checks_markdown()`: the checks part of the report

```python
def checks_markdown(checks: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(checks["dataset"])]:
        c = checks[checks.dataset == d]
        front = c[c.camera == "front"]
        side = c["side_ok"].dropna().astype(bool)
        rows.append({
            "Dataset": TITLES[d],
            "Mirror test (frames OK)": f"{c['mirror_ok'].mean():.1%}",
            "Faces camera (front views)": f"{front['facing'].mean():.1%}" if len(front) else "-",
            "Side test (one-side exercises)": f"{side.mean():.1%} of {len(side)}" if len(side) else "-",
        })
    props = (checks.groupby("dataset")[["shoulder width", "hip width", "upper arm", "forearm", "thigh", "shin"]]
             .median().reindex([d for d in ORDER if d in set(checks["dataset"])]).round(2))
    props.index = [TITLES[d] for d in props.index]
    return [
        "## Checks", "",
        pd.DataFrame(rows).to_markdown(index=False), "",
        "- **Mirror test**: (left hip - right hip) x up must point where the toes point. "
        "100% = the body is a real body, not a mirror image (left/right correct).",
        "- **Faces camera**: left shoulder on the image right. Expected ~100% for front views.",
        "- **Side test**: in exercises named left/right, that side's wrist (arms) or ankle (legs) moves more.", "",
        "## Body proportions (median length / torso length)", "",
        props.to_markdown(), "",
        "Big differences between rows come from how each skeleton defines its points "
        "(e.g. Kinect puts the hips close together). Phase 3 must not assume one body shape.", "",
    ]
```

- **211–220** — one row per dataset: mirror test share, facing share (front-camera recordings only), side
  test share and how many recordings had a side.
- **221–223** — the proportions table: the median per dataset, in the usual order, rounded.
- **224–235** — the Markdown text: both tables and their explanations.

## Lines 238–258 — `main()`

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/1_read")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "1_read" / d / "recordings.pkl").exists()]
    all_checks, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, checks, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_checks += checks
        print(f"    {len(out)} recordings mapped, {len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_checks)
    path = INTERIM / "2_mapped" / "checks.csv"
    if path.exists():                                   # keep the checks of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    print("report:", write_report("2_mapped", "Phase 2 (MAP) report", "map", timings, checks_markdown(df)))
    print("check picture:", draw_check("2_mapped", "Phase 2 check (common 13 joints, common axes)"))
```

- **242** — no names given → every dataset that has a phase-1 result.
- **244–250** — map each dataset and print a line.
- **251–256** — save every check row in `checks.csv`; rows of datasets not re-run this time are kept from
  the previous file (so running only `map keraal` still gives a full report).
- **257–258** — the report and the check picture of `2_mapped`.

## Lines 261–262

```python
if __name__ == "__main__":
    main()
```

- **261–262** — run `main()` when started directly.

---

## Summary
- Pick 13 joints, convert units, and **rotate** (never mirror) each dataset into x right / y up / z toward camera.
- MediaPipe fractions are scaled by width ÷ height so angles are correct.
- Every mapped recording gets a per-joint **confidence** and keeps its times.
- Checks (mirror, facing, side, proportions) prove left/right and axes are right — and found 3 real data problems.

---

*Matches the code on 2026-10-17.*
