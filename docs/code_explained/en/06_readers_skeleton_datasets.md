# 06 — Readers for the skeleton datasets

A **reader** opens one dataset's raw files and `yield`s one `Recording` (page 05) per recording, with the
joints, labels and meta filled in. This page covers the four datasets recorded with a depth camera
(Kinect), which already contain 3D skeletons: UI-PRMD, IntelliRehabDS, ExeCheck and KIMORE.

All four readers have the same shape:

```python
def read(limit=None, log=None):
    log = log or Log("<dataset>")          # collect data problems
    for <each raw file>:
        <parse it, fix its traps, log.warn(...) on problems>
        yield Recording(...)
        if limit and count >= limit: return  # --limit for quick tries
```

---

## `readers/uiprmd.py` — UI-PRMD (dataset 01)

**File:** [`data_pipeline/readers/uiprmd.py`](../../../data_pipeline/readers/uiprmd.py) — 125 lines

### Lines 1–13 — docstring: the trap and the fix

```python
"""UI-PRMD reader (dataset 01): Kinect skeletons, correct + incorrect, segmented + full recordings.

TRAP: the Kinect "positions" files are RELATIVE: each joint is stored as an offset from its
parent joint, in the parent's rotated frame. Only joint 0 (Waist) is absolute. The real body
shape must be rebuilt with the joint angles (forward kinematics), following the chains of the
authors' MATLAB file  raw/UI-PRMD Visualize/Animation.m.
FIX: Animation.m combines the 3 angles as R = Rz*Ry*Rx and the authors say the lower body then
looks wrong (m03, m04, m05). We tested all 36 column/order combinations: R = Rz*Rx*Ry (the
usual Brekel/BVH "ZXY" order) keeps the feet still during deep squats (5.9 cm of movement
vs 41.9 cm with Rz*Ry*Rx) and gives the same arms. So we use ZXY.

Vicon files (39 markers) and "Reduced Data" (Vicon angles + quality scores) are not read here.
"""
```

- **3–6** — **The trap**: UI-PRMD's Kinect positions are **relative**. Each joint is stored as an offset from
  its parent joint, turned by the parent's rotation; only the waist is absolute. The real body must be
  rebuilt joint by joint from the angles ("forward kinematics").
- **7–10** — **The fix**: the authors' MATLAB combines the 3 angles in the order Z·Y·X, which breaks the
  legs. We tried all 36 combinations; Z·X·Y keeps the feet still in deep squats (5.9 cm instead of 41.9 cm).
- **12** — the Vicon data and the "Reduced Data" are not read (yet).

### Lines 14–21 — imports

```python
from __future__ import annotations

import re

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir, read_table
```

- **16** — `re` for the file-name pattern. **20–21** — `Recording`, and the helpers from page 05.

### Lines 23–31 — movement names and sides

```python
MOVEMENTS = {
    1: "deep_squat", 2: "hurdle_step", 3: "inline_lunge", 4: "side_lunge", 5: "sit_to_stand",
    6: "standing_active_straight_leg_raise", 7: "standing_shoulder_abduction",
    8: "standing_shoulder_extension", 9: "standing_shoulder_internal_external_rotation",
    10: "standing_shoulder_scaption",
}
RIGHT_SIDE = {6, 7, 8, 9, 10}         # Animation.m: "Right leg raise", "Right arm raise", ...
LEFT_SIDE_SUBJECTS = {7, 10}          # measured in phase 2: s07 and s10 do m06-m10 with the LEFT side
                                      # (the README's "subject used a different arm/leg")
```

- **23–28** — movement number → name (`m01` = deep squat, `m07` = shoulder abduction, …).
- **29** — movements 6–10 are done with one side (the authors' code says "right").
- **30–31** — but subjects **s07 and s10 use the LEFT side** — we measured it in phase 2 (page 08): their
  left wrist/ankle moves, not the right one.

### Lines 33–41 — folders, file names, frame rate

```python
# (folder, one repetition per file?, correct?)
FOLDERS = [
    ("Segmented Movements", True, 1),
    ("Incorrect Segmented Movements", True, 0),
    ("Movements", False, 1),
    ("Incorrect Movements", False, 0),
]
FILE_RE = re.compile(r"^m(\d+)_s(\d+)(?:_e(\d+))?_positions(_inc)?\.txt$")
FPS = 30.0   # Kinect v2 (Brekel Pro Body); a full file of 10 deep squats has ~765 frames = ~2.5 s per rep
```

- **34–39** — the four folders: (name, one rep per file?, correct?). "Segmented" = one rep per file; the
  full "Movements" have 10 reps per file (useful later to test the rep counter).
- **40** — a regular expression for names like `m01_s05_e03_positions_inc.txt`: `(\d+)` captures the
  movement, the subject and the optional episode (`(?:_e(\d+))?` = "maybe"); `(_inc)?` = maybe incorrect.
- **41** — Kinect v2 records 30 frames per second.

### Lines 44–53 — `euler_zxy()`: 3 angles → a rotation matrix

```python
def euler_zxy(angles_deg: np.ndarray) -> np.ndarray:
    """[..., 3] angles (x, y, z) in degrees -> [..., 3, 3] rotation R = Rz * Rx * Ry (Brekel/BVH order;
    Animation.m uses Rz * Ry * Rx, which breaks the legs, see the note at the top)."""
    gx, by, az = np.moveaxis(np.radians(angles_deg), -1, 0)
    cx, sx, cy, sy, cz, sz = np.cos(gx), np.sin(gx), np.cos(by), np.sin(by), np.cos(az), np.sin(az)
    one, zero = np.ones_like(gx), np.zeros_like(gx)
    rx = np.stack([one, zero, zero, zero, cx, -sx, zero, sx, cx], -1).reshape(*gx.shape, 3, 3)
    ry = np.stack([cy, zero, sy, zero, one, zero, -sy, zero, cy], -1).reshape(*gx.shape, 3, 3)
    rz = np.stack([cz, -sz, zero, sz, cz, zero, zero, zero, one], -1).reshape(*gx.shape, 3, 3)
    return rz @ rx @ ry
```

- **47** — split the last dimension into the 3 angles (x, y, z), in radians.
  `moveaxis(..., -1, 0)` puts the "3" first so we can unpack it.
- **48–49** — cosines and sines; arrays of ones and zeros of the right shape.
- **50–52** — the three basic rotation matrices (around x, around y, around z), built for every frame and
  joint at once, each reshaped to `3 × 3`.
- **53** — **the order matters**: `Rz @ Rx @ Ry` (Z·X·Y). `@` is matrix multiplication.

> **Key idea — rotation order.** Turning 90° around x and then 90° around y does **not** give the same
> result as y then x. If the order is wrong, small errors at the hip grow down the leg (hip → knee → ankle →
> toes), which is why the authors' Z·Y·X order made the feet "fly" up to 60 cm while the arms looked fine.

### Lines 56–63 — `forward_kinematics()`: start

```python
def forward_kinematics(rel: np.ndarray, ang: np.ndarray) -> np.ndarray:
    """rel, ang: [frames, 22, 3] (relative offsets, Euler angles in degrees) -> absolute [frames, 22, 3]."""
    R = euler_zxy(ang)                       # rotation of every joint, [T, 22, 3, 3]
    out = np.zeros_like(rel)
    out[:, 0] = rel[:, 0]                    # Waist is absolute

    def place(j, parent, rot):
        out[:, j] = np.einsum("tij,tj->ti", rot, rel[:, j]) + out[:, parent]
```

- **58** — one rotation matrix per joint and frame: shape `[T, 22, 3, 3]`.
- **59–60** — an empty result; the waist (joint 0) is copied as it is (it is absolute).
- **62–63** — `place(j, parent, rot)`: position of joint j = its offset turned by `rot` + the parent's
  position. `einsum("tij,tj->ti")` = "matrix × vector" for every frame (primer 4.5).

### Lines 65–82 — `forward_kinematics()`: the chains

```python
    # chains exactly as in Animation.m (MATLAB joint k = index k-1 here)
    rot = R[:, 0]                                            # spine, chest, neck, head, head tip
    for j in range(1, 6):
        place(j, j - 1, rot)
        rot = rot @ R[:, j]
    for start in (6, 10):                                    # left arm 6-9, right arm 10-13 (from the chest)
        rot = R[:, 2]
        place(start, 2, rot)
        for j in range(start + 1, start + 4):
            rot = rot @ R[:, j - 1]
            place(j, j - 1, rot)
    for start in (14, 18):                                   # left leg 14-17, right leg 18-21 (from the waist)
        rot = R[:, 0]
        place(start, 0, rot)
        for j in range(start + 1, start + 4):
            rot = rot @ R[:, j - 1]
            place(j, j - 1, rot)
    return out
```

- **66–69** — the spine chain: waist → spine → chest → neck → head → head tip. After placing each joint,
  its own rotation is added to the running rotation (`rot = rot @ R[:, j]`).
- **70–75** — the two arms start at the chest (joint 2): collar → shoulder → elbow → wrist.
- **76–81** — the two legs start at the waist (joint 0): hip → knee → ankle → toes.
- **82** — the absolute positions.

> **Example with no rotation** (the test does this): waist at height 100, every bone 10 "up". Then
> head = 100 + 4×10 = 140, left hand = chest (120) + 4×10 = 160.

### Lines 85–104 — `read()`: find and check each file

```python
def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("uiprmd")
    root = raw_dir("01_UI-PRMD")
    count = 0
    for folder, segmented, correct in FOLDERS:
        pos_dir, ang_dir = root / folder / "Kinect" / "Positions", root / folder / "Kinect" / "Angles"
        for path in sorted(pos_dir.glob("*.txt")):
            m = FILE_RE.match(path.name)
            if not m:
                log.warn(f"unexpected file name: {folder}/{path.name}")
                continue
            mov, subj, ep = int(m.group(1)), int(m.group(2)), m.group(3)
            ang_path = ang_dir / path.name.replace("_positions", "_angles")
            if not ang_path.exists():
                log.warn(f"angles file missing for {folder}/{path.name}")
                continue
            rel, ang = read_table(path), read_table(ang_path)
            if rel.shape != ang.shape or rel.shape[1] != 66:
                log.warn(f"{folder}/{path.name}: positions {rel.shape} vs angles {ang.shape}, expected (*, 66)")
                continue
```

- **89–91** — every folder, every positions file in it (sorted, so the order is always the same).
- **92–95** — the name must match the pattern; otherwise a warning.
- **96** — movement, subject and episode numbers from the name.
- **97–100** — the matching angles file (same name with `_angles`); missing → warning.
- **101** — read both tables (commas or spaces — `read_table`, page 05).
- **102–104** — both must have the same shape and 66 columns (22 joints × 3).

### Lines 105–125 — rebuild the body and yield the Recording

```python
            frames = rel.shape[0]
            joints = forward_kinematics(rel.reshape(frames, 22, 3), ang.reshape(frames, 22, 3))
            name = path.name.replace("_positions", "").removesuffix(".txt") + ("" if segmented else "_full")
            yield Recording(
                rec_id=f"uiprmd/{name}", dataset="uiprmd", subject=f"uiprmd_s{subj:02d}",
                exercise=MOVEMENTS[mov], skeleton="uiprmd_kinect_22", joints=joints,
                units="cm", fps=FPS, segmented=segmented,
                labels={"correct": correct},
                meta={
                    "movement": f"m{mov:02d}", "episode": int(ep) if ep else None,
                    "side": (("left" if subj in LEFT_SIDE_SUBJECTS else "right") if mov in RIGHT_SIDE
                             else None),
                    "reps_in_file": 1 if segmented else 10,
                    "axes": "x right, y up, z toward the camera",
                    "source": f"{folder}/Kinect/Positions/{path.name}",
                },
                extra={"joint_angles_deg": ang.reshape(frames, 22, 3).astype(np.float32)},
            )
            count += 1
            if limit and count >= limit:
                return
```

- **105–106** — rebuild the absolute body from offsets + angles.
- **107** — the id: the file name without `_positions` and `.txt`; full files get `_full`.
- **109–112** — the person is `uiprmd_s05`; units cm; 30 fps; correct 1/0 from the folder.
- **114–116** — the movement code, the episode, and the side (left for s07/s10, right for the others, only
  for movements 6–10).
- **117** — 1 rep per segmented file, 10 per full file.
- **118** — the axes: x right, y up, z toward the camera (measured in phase 2).
- **121** — the original angles are kept too (`extra`).
- **123–125** — stop early if `--limit` is reached.

---

## `readers/irds.py` — IntelliRehabDS (dataset 02)

**File:** [`data_pipeline/readers/irds.py`](../../../data_pipeline/readers/irds.py) — 115 lines

### Lines 1–17 — docstring

```python
"""IntelliRehabDS reader (dataset 02): Kinect v2 skeletons of patients + healthy people, one rep per file.

We read RawData/ (not Simplified/) because it also has the time of every frame, the 2D image
position of every joint, and the tracking quality (Tracked / Inferred / NotTracked).
Line format:  frame_no, ?, time_ms, (JointName, State, x, y, z, u, v), ... 25 joints

Problems handled:
  - CorrectLabel "3" is not documented (12 files): stored as correct=None, raw value kept.
  - The position is written 5 ways (stand, Stand-frame, sit, chair, wheelchair): normalised.
  - Subject 217 stopped mid-recording (authors excluded it): flagged in meta["exclude_reason"].
  - Some 2D image positions are written as "-∞" / "∞" (joint outside the picture): stored as NaN.
  - SIDES: we name every one-side gesture by the side of the person's body that MOVES (checked in
    phase 2 with elbow / shoulder angles and ankle movement, which do not depend on the axes):
    gesture 0 bends the RIGHT elbow (119 deg vs 3 deg), 1 the left, 2/4/7 the right side, 3/5/8 the
    left. This is the opposite of the left/right we first took from the paper's list, so the
    paper's names are from the camera's point of view. meta["gesture_id"] keeps the original number.
"""
```

- **3–5** — we read `RawData/` because each line also has the frame time, the 2D image position and the
  tracking quality of every joint. **5** shows the line format.
- **7–16** — the five problems this reader handles, including the **side names**: the gesture list we
  first used named the sides the wrong way round; measured on the data (page 08), gesture 0 bends the
  **right** elbow.

### Lines 18–24 — imports

```python
from __future__ import annotations

import numpy as np

from ..recording import Recording
from ..skeletons import KINECT_V2_25
from .common import Log, raw_dir
```

- **23** — the Kinect joint order (to check / fix the order of each line).

### Lines 26–36 — tables

```python
# Gesture labels 0-8, named by the side of the person's body that moves (measured, see above)
GESTURES = {
    0: "elbow_flexion_right", 1: "elbow_flexion_left",
    2: "shoulder_flexion_right", 3: "shoulder_flexion_left",
    4: "shoulder_abduction_right", 5: "shoulder_abduction_left",
    6: "shoulder_forward_elevation", 7: "side_tap_right", 8: "side_tap_left",
}
POSITIONS = {"stand": "standing", "Stand-frame": "standing_with_frame", "sit": "seated",
             "chair": "seated", "wheelchair": "wheelchair"}
STATES = {"Tracked": 2, "Inferred": 1, "NotTracked": 0}
CORRECT = {"1": 1, "2": 0}
```

- **27–32** — gesture number → name, with the side that really moves.
- **33–34** — five spellings of the position → a few clean words.
- **35** — tracking quality: Tracked 2, Inferred 1 (Kinect guessed the joint), NotTracked 0.
- **36** — the correct label: "1" → 1, "2" → 0 ("3" is not in the table → None).

### Lines 39–44 — `_num()`

```python
def _num(text: str) -> float:
    """float, or NaN for values like '-∞' that Kinect writes when a joint is outside the picture."""
    try:
        return float(text)
    except ValueError:
        return float("nan")
```

- **39–44** — a number, or NaN if the text is not a number. Kinect writes `-∞` when a joint is outside the
  picture; `float("-∞")` fails, so we store NaN instead of crashing.

### Lines 47–69 — `parse_raw()`: one text file → arrays

```python
def parse_raw(text: str):
    """-> joints [T,25,3] (m), image_2d [T,25,2] (px), tracking [T,25], time_ms [T]."""
    joints, image, track, times = [], [], [], []
    for line in text.splitlines():
        if not line.startswith(tuple("0123456789")):
            continue                                   # "Version0.1" header
        head, *items = line.rstrip().rstrip(",").split(",(")
        times.append(float(head.split(",")[2]))
        names, j3, j2, st = [], [], [], []
        for item in items:
            name, state, x, y, z, u, v = item.rstrip(")").split(",")
            names.append(name)
            j3.append((_num(x), _num(y), _num(z)))
            j2.append((_num(u), _num(v)))
            st.append(STATES.get(state, -1))
        if names != KINECT_V2_25:
            order = [names.index(n) for n in KINECT_V2_25]
            j3, j2, st = [j3[i] for i in order], [j2[i] for i in order], [st[i] for i in order]
        joints.append(j3)
        image.append(j2)
        track.append(st)
    return (np.array(joints), np.array(image, dtype=np.float32),
            np.array(track, dtype=np.int8), np.array(times))
```

- **48** — returns 3D joints, 2D image points, tracking quality and times.
- **50–52** — skip lines that do not start with a digit (the `Version0.1` header).
- **53** — split `35578,4,4113,(SpineBase,...),(SpineMid,...)` at every `,(`: the first part is the
  header, the rest are the 25 joints.
- **54** — the 3rd header number is the time in milliseconds.
- **56–61** — each joint: name, state, x, y, z (metres), u, v (image pixels).
- **62–64** — if the joints are not in the standard order, reorder them by name.
- **65–67** — add this frame.
- **68–69** — turn the lists into numpy arrays.

### Lines 72–93 — `read()`: name, parse, check

```python
def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("irds")
    folder = raw_dir("02_IntelliRehabDS") / "SkeletonData" / "RawData"
    count = 0
    for path in sorted(folder.glob("*.txt")):
        parts = path.stem.split("_")
        if len(parts) != 6:
            log.warn(f"unexpected file name: {path.name}")
            continue
        subject, date_id, gesture, rep, correct_raw, position_raw = parts
        joints, image, track, times = parse_raw(path.read_bytes().decode("utf-8", errors="replace"))
        bad_2d = int(np.isnan(image).any(axis=2).sum())
        if bad_2d:
            log.warn(f"{path.name}: {bad_2d} 2D image points are not numbers (e.g. '-inf'), stored as NaN")
        if len(joints) < 2:
            log.warn(f"{path.name}: only {len(joints)} frame(s), skipped")
            continue
        fps = round(1000.0 / float(np.median(np.diff(times))), 1)
        if correct_raw not in CORRECT:
            log.warn(f"{path.name}: undocumented CorrectLabel '{correct_raw}' -> correct=None")
        if position_raw not in POSITIONS:
            log.warn(f"{path.name}: unknown position '{position_raw}'")
```

- **76–81** — the file name has 6 parts: subject, session, gesture, repetition, correct label, position.
- **82** — read the bytes and decode as UTF-8 (`errors="replace"` never crashes on a strange character).
- **83–85** — count image points that are not numbers and record a warning.
- **86–88** — fewer than 2 frames → skip.
- **89** — real frame rate from the times: 1000 ÷ median gap in ms (most files ≈ 30 fps; 161 files dropped
  frames and are slower, so later phases use `time_s`).
- **90–93** — warnings for the unknown label "3" and unknown positions.

### Lines 94–115 — meta and the Recording

```python
        meta = {
            "gesture_id": int(gesture), "session": date_id, "repetition": int(rep),
            "position": POSITIONS.get(position_raw, position_raw), "position_raw": position_raw,
            "side": "right" if gesture in "0247" else "left" if gesture in "1358" else "both",
            "subject_id_prefix": subject[0],     # 1xx / 2xx / 3xx groups; meaning not documented
            "axes": "Kinect camera space (m): x to the sensor's left, y up, z away from the sensor",
            "source": f"SkeletonData/RawData/{path.name}",
        }
        if subject == "217":
            meta["exclude_reason"] = "stopped in the middle of the recording (excluded by the authors)"
        yield Recording(
            rec_id=f"irds/{path.stem}", dataset="irds", subject=f"irds_{subject}",
            exercise=GESTURES[int(gesture)], skeleton="kinect_v2_25", joints=joints,
            units="m", fps=fps, segmented=True,
            labels={"correct": CORRECT.get(correct_raw), "correct_label_raw": correct_raw},
            meta=meta,
            extra={"time_s": ((times - times[0]) / 1000.0).astype(np.float32),
                   "image_2d": image, "tracking": track},
        )
        count += 1
        if limit and count >= limit:
            return
```

- **95–98** — gesture number, session, repetition, clean and raw position, the side that moves, and the
  first digit of the subject id (1xx/2xx/3xx — its meaning is not documented).
- **99** — Kinect's axes: x to the **sensor's** left, y up, z away from the sensor.
- **102–103** — subject 217 stopped mid-recording: flagged (not removed — later phases decide).
- **104–112** — the Recording: person `irds_<id>`, metres, real fps, one rep per file, the label (and the
  raw label), and extras: time in seconds from the start, the 2D points, the tracking quality.

---

## `readers/execheck.py` — ExeCheck (dataset 04)

**File:** [`data_pipeline/readers/execheck.py`](../../../data_pipeline/readers/execheck.py) — 94 lines

### Lines 1–14 — docstring

```python
"""ExeCheck reader (dataset 04): Azure Kinect skeletons, 10 exercises, correct/incorrect pairs.

We read the authors' processed arrays (raw videos are 48 GB). What gendata.py did to them:
  - kept 21 of the 32 Azure joints (skeletons.AZURE_21)
  - rotated each recording upright (right hip->left hip = +x; pelvis->neck ends up as -y in the
    saved arrays, i.e. y points DOWN, checked on the data)
    moved the pelvis of frame 0 to (0,0,0) and divided by the pelvis-neck length
  - smoothed with a low-pass filter (Butterworth 7.5 Hz at 30 fps)
  - cut into reps with RepSeg.csv and put each rep in a 160-frame slot
TRAP: a rep shorter than 160 frames is followed by ZEROS (padding), not stretched.
      We cut every rep back to its real length (from RepSeg.csv, checked against the zeros).
TRAP: names starting with "m" are MIRROR copies (left <-> right) of the same person.
      They keep the same subject id, so a person never ends up in both train and test.
"""
```

- **3–9** — what the authors' `gendata.py` already did to the arrays: kept 21 joints, rotated upright,
  centred on the pelvis, scaled by the pelvis–neck length, smoothed, cut into reps.
- **10–11** — **Trap 1**: each rep sits in a 160-frame slot **followed by zeros**. Keeping the zeros would
  teach a model that every rep ends with the body collapsing to one point.
- **12–13** — **Trap 2**: names starting with `m` are mirror copies of the same person → same subject id.

### Lines 15–24 — imports

```python
from __future__ import annotations

import csv
import pickle

import numpy as np

from ..recording import Recording
from ..skeletons import AZURE_21
from .common import Log, raw_dir
```

- **17–18** — `csv` (RepSeg.csv) and `pickle` (the label files).

### Lines 26–30 — constants

```python
FPS = 30.0
EXERCISES = ["arm_circle", "forward_lunge", "high_knee_raise", "hip_abduction", "leg_extension",
             "shoulder_abduction", "shoulder_external_rotation", "shoulder_flexion",
             "side_step_squat", "squat"]                               # order of the 1st label number
SIDES = {0: "both", 1: "original_side", 2: "mirrored_side"}   # 3rd label number; our reading, not documented
```

- **26** — Azure Kinect at 30 fps.
- **27–29** — the exercise list in the order of the label numbers.
- **30** — the 3rd label number: our reading (0 both sides, 1 original side, 2 mirrored side).

### Lines 33–45 — `rep_lengths()`: where each rep starts and how long it is

```python
def rep_lengths(repseg_path) -> dict:
    """RepSeg.csv -> {(person, exercise, correctness, rep): (start_frame, length)}."""
    out = {}
    with open(repseg_path, newline="") as f:
        for row in csv.reader(f):
            if not row or not row[0].startswith("file://"):
                continue
            person = row[0].split("/")[-2].lstrip("p")
            ex, cor = row[0].split("/")[-1].removesuffix(".mkv").rsplit("_", 1)
            cuts = [int(x) for x in row[1:] if x.strip()]
            for k, (a, b) in enumerate(zip(cuts[:-1], cuts[1:]), start=1):
                out[(person, ex, cor, k)] = (a, b - a)
    return out
```

- **38–39** — only lines that start with a `file://` path.
- **40** — `.../p3/squat_correct.mkv` → person `"3"`.
- **41** — `squat_correct` → `("squat", "correct")` (`rsplit("_", 1)` splits at the LAST underscore, so
  `side_step_squat_correct` works too).
- **42** — the 6 cut frames: boundaries of 5 reps.
- **43–44** — rep k goes from cut k to cut k+1: store (start, length).

### Lines 48–62 — `read()`: check the joint list, open the arrays

```python
def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("execheck")
    root = raw_dir("04_ExeCheck")
    names_file = root / "processing_scripts" / "joints21_handfoot.txt"
    listed = [ln.split("-", 1)[1].strip() for ln in names_file.read_text().splitlines()
              if "-" in ln and ln.split("-", 1)[0].strip().isdigit()]
    if listed[:21] != AZURE_21:
        log.warn(f"joint names in {names_file.name} differ from skeletons.AZURE_21: {listed[:21]}")
    lengths = rep_lengths(root / "processing_scripts" / "RepSeg.csv")
    base = root / "processed_dataset" / "execheck" / "xsub_v6"
    count = 0
    for split in ("train", "val"):
        data = np.load(base / f"seg_data_joint_{split}.npy", mmap_mode="r")      # [N, 3, 160, 21, 1]
        with open(base / f"seg_label_{split}.pkl", "rb") as f:
            names, tuples = pickle.load(f)
```

- **51–55** — read `joints21_handfoot.txt` (lines like `0-PELVIS`) and warn if it differs from our list.
- **56** — the rep lengths.
- **57** — the folder of the cross-subject split.
- **59–62** — for train and val: the array `[N, 3, 160, 21, 1]` (opened with `mmap_mode="r"` = read from
  disk only what is needed) and the names + label numbers.

### Lines 63–78 — one rep: cut the padding, check the labels

```python
        for i, (name, tup) in enumerate(zip(names, tuples)):
            person_tag, ex, cor, rep = name.split("-")
            mirrored = person_tag.startswith("m")
            person = person_tag.lstrip("m")
            joints = np.asarray(data[i, :, :, :, 0]).transpose(1, 2, 0)          # -> [160, 21, 3]
            nonzero = np.flatnonzero(np.abs(joints).sum(axis=(1, 2)) > 0)
            used = int(nonzero[-1]) + 1 if len(nonzero) else 0
            start, length = lengths.get((person, ex, cor, int(rep[1:])), (None, None))
            if length is None:
                log.warn(f"{name}: not in RepSeg.csv, length taken from the zero padding ({used})")
                length = used
            elif abs(length - used) > 1:
                log.warn(f"{name}: RepSeg length {length} but {used} non-zero frames")
            joints = joints[:length]
            if tup[0] != EXERCISES.index(ex) or tup[1] != (cor == "correct"):
                log.warn(f"{name}: label numbers {tup} do not match the name")
```

- **64–66** — `"m3-squat-correct-R2"` → mirrored, person `"3"`, exercise, correctness, rep.
- **67** — the rep's array, re-ordered from `[3, 160, 21]` to `[160, 21, 3]` (frames, joints, xyz).
- **68–69** — the last frame that is not all zeros → how many frames are really used.
- **70** — the real length from RepSeg.csv.
- **71–75** — not in RepSeg → use the zero test; both known but different by more than 1 → warning.
- **76** — **cut the zeros**.
- **77–78** — check that the label numbers agree with the name.

### Lines 79–94 — the Recording

```python
            yield Recording(
                rec_id=f"execheck/{name}", dataset="execheck", subject=f"execheck_p{person}",
                exercise=ex, skeleton="azure_21", joints=joints,
                units="spine_lengths", fps=FPS, segmented=True,
                labels={"correct": 1 if cor == "correct" else 0, "label_tuple": list(tup)},
                meta={"mirrored": mirrored, "repetition": int(rep[1:]), "authors_split": split,
                      "side_code": SIDES.get(tup[2], tup[2]) if len(tup) > 2 else None,
                      "start_frame_in_video": start,
                      "preprocessed": "rotated upright, pelvis-centred, divided by pelvis-neck length, "
                                      "low-pass 7.5 Hz",
                      "axes": "x = right hip -> left hip, y DOWN (neck is at -y from the pelvis)",
                      "source": f"processed_dataset/execheck/xsub_v6/seg_data_joint_{split}.npy[{i}]"},
            )
            count += 1
            if limit and count >= limit:
                return
```

- **80** — the subject `execheck_p3` is the **same** for the person's mirror copies.
- **82** — units: "spine lengths" (the authors divided by the pelvis–neck length).
- **83** — correct 1/0 and the raw label numbers.
- **84–90** — mirrored or not, the rep number, the authors' split, side code, where the rep starts in the
  original video, what the authors did to the data, the axes (y points down — measured), the source.

---

## `readers/kimore.py` — KIMORE (dataset 05)

**File:** [`data_pipeline/readers/kimore.py`](../../../data_pipeline/readers/kimore.py) — 152 lines

### Lines 1–12 — docstring

```python
"""KIMORE reader (dataset 05): Kinect v2 skeletons + clinical scores, 78 people, 5 exercises.

Folder: raw/<CG|GPP>/<group>/<person>/Es<1-5>/Raw/JointPosition*.csv, TimeStamp*.csv
                                            /Label/ClinicalAssessment_*.xlsx, SuppInfo_*.xlsx
JointPosition: per frame, 25 joints x (x, y, z, tracking state) = 100 numbers.
TimeStamp: Kinect time in 100-nanosecond ticks -> about 30 fps.
Problems handled: blank lines inside the CSV files, 5 Es folders without data,
an extra "Es6" folder for 2 people (ignored), and 4 files where some frames hold 2-3 BODIES
(someone else walked into the picture: 200 or 300 numbers on the line). We keep the patient
= the body on the floor spot where someone stands most often (see read_positions).
Score: TS = total, PO = primary outcome, CF = control factor (TS = PO + CF), per exercise.
"""
```

- **3–6** — the folder layout and the file formats (100 numbers per frame; time in 100-ns ticks).
- **7–10** — the problems handled, including frames with **2–3 people** (someone walked in).
- **11** — the clinical score: TS = PO + CF.

### Lines 13–23 — imports

```python
from __future__ import annotations

import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from ..recording import Recording
from .common import Log, raw_dir
```

- **15** — `warnings` (to silence a harmless Excel-library message).
- **16** — `datetime` reads the date and time written in a file name.
- **17** — `Path`, for the type hint of `pick_take()`.
- **20** — pandas reads Excel files.

### Lines 25–30 — constants

```python
BODY = 100          # 25 joints x (x, y, z, state)

EXERCISES = {1: "lifting_of_the_arms", 2: "lateral_tilt_of_the_trunk", 3: "trunk_rotation",
             4: "pelvis_rotation", 5: "squatting"}
GROUPS = {("CG", "Expert"): "healthy_expert", ("CG", "NotExpert"): "healthy_non_expert",
          ("GPP", "BackPain"): "back_pain", ("GPP", "Parkinson"): "parkinson", ("GPP", "Stroke"): "stroke"}
```

- **25** — one body = 25 joints × 4 numbers.
- **27–28** — the 5 exercises. **29–30** — the folder pairs → group names.

### Lines 33–37 — `read_excel_row()`

```python
def read_excel_row(path) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")            # openpyxl: "Unknown extension is not supported"
        df = pd.read_excel(path)
    return {str(k).strip(): v for k, v in df.iloc[0].items()}
```

- **34–36** — read the Excel file, hiding openpyxl's "Unknown extension" message.
- **37** — the first row as a dict: column name → value.

### Lines 40–54 — `read_positions()`: read every body of every frame

```python
def read_positions(path, log: Log) -> tuple[np.ndarray, int] | None:
    """JointPosition CSV -> ([frames, 25, 4], frames without the patient).
    When Kinect tracked several people, keep the patient: the person standing on the floor spot
    (hip x, z) where a body is found most often. Frames where nobody is within 50 cm of that
    spot become NaN instead of following the wrong person."""
    rows = []
    for line in path.read_text().splitlines():
        vals = [float(v) for v in line.replace(",", " ").split()]
        if vals:
            rows.append(vals)
    if not rows:
        return None
    if any(len(r) % BODY for r in rows):
        log.warn(f"{path.name}: a row length is not a multiple of {BODY}, file skipped")
        return None
```

- **41–44** — the rule: keep the person on the floor spot used most often; frames with nobody near it become NaN.
- **45–49** — read every non-empty line as a list of numbers (blank lines are skipped).
- **50–51** — empty file → None.
- **52–54** — a line whose length is not a multiple of 100 cannot be split into bodies → skip the file.

### Lines 55–72 — find the patient's spot and keep the patient

```python
    bodies = [np.array(r).reshape(-1, 25, 4) for r in rows]
    floor = np.concatenate([b[:, 0, [0, 2]] for b in bodies])            # hip (x, z) of every body seen
    cells = np.round(floor / 0.3)                                          # 30 cm grid
    uniq, counts = np.unique(cells, axis=0, return_counts=True)
    spot = np.median(floor[(cells == uniq[counts.argmax()]).all(axis=1)], axis=0)
    out = np.full((len(rows), 25, 4), np.nan)
    multi = lost = 0
    for i, b in enumerate(bodies):
        dist = np.linalg.norm(b[:, 0, [0, 2]] - spot, axis=1)
        multi += len(b) > 1
        if dist.min() <= 0.5:
            out[i] = b[dist.argmin()]
        else:
            lost += 1
    if multi or lost:
        log.warn(f"{path.name}: {multi} frames had 2-3 people; kept the patient; "
                 f"{lost} frames without the patient set to NaN")
    return out, lost
```

- **55** — each line → an array `[bodies, 25, 4]` (1, 2 or 3 bodies).
- **56** — the floor position (x, z of the spine base) of **every** body ever seen.
- **57–58** — put them on a 30-cm grid and count how often each cell is used.
- **59** — the patient's spot = the middle (median) of the positions in the busiest cell. The patient
  exercises in one place, while a visitor walks around.
- **60** — the output, NaN by default.
- **62–68** — for every frame: the distance of each body from the spot; keep the closest body if it is
  within 50 cm, otherwise the patient is not visible in this frame → stays NaN.
- **69–72** — one warning with the counts; return the positions and the number of frames without the patient.

> **Key idea — follow a place, not the previous frame.** Our first version followed "the body closest to
> the previous frame". When only the visitor was visible, it jumped to the visitor and then followed them
> (hip jumps of 3.5 m between two frames). Anchoring to the patient's floor spot fixed it.

### Lines 75–85 — `pick_take()`: which take to keep

```python
def pick_take(pos_files: list[Path]) -> Path:
    """9 exercise folders hold more than one take (file names end in date_time). The earlier ones are
    false starts or retakes (e.g. S_ID5 Es1: 2 s, then 41 s); where the hand-made rep annotations can
    tell, they belong to the LAST take. So we keep the last one (the longest would be wrong: P_ID3
    Es1's first file runs 4 minutes)."""
    def when(f: Path):                                  # "JointPosition040716_110849" -> 4 Jul 2016 11:08:49
        try:
            return datetime.strptime(f.stem[len("JointPosition"):], "%d%m%y_%H%M%S")
        except ValueError:
            return datetime.min
    return max(pos_files, key=lambda f: (when(f), f.name))
```

- **76–79** — why this exists:
  - 9 exercise folders hold 2–4 position files (takes). The earlier ones are false starts or retakes
    (S_ID5 Es1: a 2-second take, then a 41-second one).
  - Where the hand-made rep annotations can tell (phase 4), they belong to the **last** take.
  - "The longest take" would be wrong: P_ID3 Es1's first file runs 4 minutes.
  - We found this in phase 4: the first version of the reader took the first file.
- **80–84** — `when(f)` reads the date and time in the file name. In `JointPosition040716_110849`, the
  part after "JointPosition" is day 04, month 07, year 16, then 11:08:49. The pattern `%d%m%y_%H%M%S`
  says exactly that. A name that does not fit gets the earliest possible date (`datetime.min`), so it
  never wins.
- **85** — the file with the latest date and time; the name decides if two are equal.

> **Why not just sort the names?** The names start with the day, not the year. As text, "311215"
> (31 Dec 2015) comes after "040716" (4 Jul 2016), but it is earlier. Reading the real date avoids that trap.

### Lines 88–109 — `read()`: every person, every exercise

```python
def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("kimore")
    root = raw_dir("05_KIMORE")
    count = 0
    for (top, grp), group_name in GROUPS.items():
        for person_dir in sorted((root / top / grp).glob("*")):
            person = person_dir.name                                   # e.g. S_ID1
            info = None
            for es in range(1, 6):
                es_dir = person_dir / f"Es{es}"
                pos_files = sorted((es_dir / "Raw").glob("JointPosition*.csv"))
                if not pos_files:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: no JointPosition file (missing in the source)")
                    continue
                take = pick_take(pos_files)
                if len(pos_files) > 1:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: {len(pos_files)} takes, kept the last "
                             f"({take.name}), skipped {', '.join(f.name for f in pos_files[:-1])}")
                got = read_positions(take, log)
                if got is None:
                    continue
                pos, lost = got
```

- **92–94** — every group folder and every person in it (e.g. `S_ID1`).
- **95** — the person's info is read once.
- **96–101** — exercises 1–5 (Es6 is ignored); no position file → warning.
- **102** — choose the take.
- **103–105** — more than one take → a warning that names the take kept and the ones skipped.
- **106–109** — read the positions; skip if impossible.

### Lines 110–121 — the time of every frame

```python
                ts_files = sorted((es_dir / "Raw").glob("TimeStamp" + take.name[len("JointPosition"):]))
                time_s = fps = None
                if ts_files:
                    ticks = np.array([float(ln.replace(",", " ").split()[0])          # 1st value: extra
                                      for ln in ts_files[0].read_text().splitlines() if ln.strip()])  # bodies repeat it
                    if len(ticks) == len(pos):
                        time_s = ((ticks - ticks[0]) / 1e7).astype(np.float32)
                        fps = round(1.0 / float(np.median(np.diff(time_s))), 1)
                    else:
                        log.warn(f"{ts_files[0].name}: {len(ticks)} times for {len(pos)} frames")
                if fps is None:
                    fps = 30.0
```

- **110** — the time file **of the same take**: `JointPosition040716_110849.csv` → `TimeStamp040716_110849.csv`.
- **113–114** — the first value of each non-empty line (lines with several bodies repeat the time).
- **115–117** — same number of times as frames → seconds from the start (ticks ÷ 10,000,000) and the fps.
- **118–119** — otherwise a warning.
- **120–121** — default 30 fps.

### Lines 122–138 — scores and personal info

```python
                labels, meta_person = {"correct": None}, {}
                label_dir = es_dir / "Label"
                clin = sorted(label_dir.glob("ClinicalAssessment_*.xlsx"))
                if clin:
                    row = read_excel_row(clin[0])
                    ts, po, cf = (row.get(f"clinical {k} Ex#{es}") for k in ("TS", "PO", "CF"))
                    labels.update(score=None if pd.isna(ts) else float(ts),
                                  score_po=None if pd.isna(po) else float(po),
                                  score_cf=None if pd.isna(cf) else float(cf))
                else:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: no ClinicalAssessment file")
                if info is None:
                    supp = sorted(label_dir.glob("SuppInfo_*.xlsx"))
                    info = read_excel_row(supp[0]) if supp else {}
                if info:
                    age = info.get("Age")
                    meta_person = {"age": None if pd.isna(age) else int(age), "gender": info.get("Gender")}
```

- **122** — KIMORE has no correct/incorrect label (`None`), only scores.
- **124–130** — read the columns `clinical TS Ex#<n>`, `PO` and `CF` for this exercise
  (`pd.isna` turns empty cells into None).
- **131–132** — no score file → warning.
- **133–135** — the person's info (age, gender) from `SuppInfo_*.xlsx`, read only once.
- **136–138** — age as a whole number, gender.

### Lines 139–152 — the Recording

```python
                yield Recording(
                    rec_id=f"kimore/{person}_Es{es}", dataset="kimore", subject=f"kimore_{person}",
                    exercise=EXERCISES[es], skeleton="kinect_v2_25", joints=pos[:, :, :3],
                    units="m", fps=fps, segmented=False, labels=labels,
                    meta={"group": group_name, "patient": top == "GPP", "exercise_no": es, **meta_person,
                          "frames_without_patient": lost,
                          "axes": "Kinect camera space (m): x to the sensor's left, y up, z away from the sensor",
                          "source": f"{top}/{grp}/{person}/Es{es}/Raw/{take.name}"},
                    extra={"tracking": np.nan_to_num(pos[:, :, 3], nan=0).astype(np.int8),
                           **({"time_s": time_s} if time_s is not None else {})},
                )
                count += 1
                if limit and count >= limit:
                    return
```

- **141** — keep only x, y, z (`pos[:, :, :3]`); the 4th number is the tracking state.
- **142** — metres; the whole set of repetitions (phase 4 cuts it into single reps).
- **143–146** — group, patient or not, exercise number, age, gender, frames without the patient, axes,
  and the source = the take that was kept.
- **147–148** — tracking state (NaN → 0) and the time, if known.
- **150–152** — count, and stop early when `limit` is reached.

---

## Summary
- UI-PRMD: rebuild the body from relative offsets with the **Z·X·Y** rotation order; s07/s10 are left-sided.
- IntelliRehabDS: parse 3D + 2D + tracking per joint; `-∞` → NaN; sides named by the limb that moves.
- ExeCheck: cut the **zero padding**; mirror copies keep the **same person id**.
- KIMORE: several people in a frame → keep the person on the **most-used floor spot**; scores TS = PO + CF;
  several takes in one folder → keep the **last** one (by the date and time in the file name).

---

*Matches the code on 2026-10-17.*
