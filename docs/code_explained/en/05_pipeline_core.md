# 05 — Data pipeline: the core

The data pipeline (`data_pipeline/`) turns the raw datasets into one clean training set. This page
explains the shared pieces that every phase uses:

| File | Job |
|---|---|
| `skeletons.py` | the joint names of every skeleton format, the common 13 joints, and drawing bones |
| `recording.py` | the **`Recording`** object every reader returns, and save / load |
| `readers/common.py` | small helpers for readers: find `raw/`, read number tables, collect warnings |
| `readers/__init__.py` | the list of readers |
| `read.py` | phase 1 command: run the readers and save the results |
| `report.py` | the report and the skeleton check picture of a phase |
| `precache.py` | run MediaPipe on many videos at the same time |

```
python -m data_pipeline.read  ->  READERS[name]() yields Recordings  ->  save_dataset(stage="1_read")
                              ->  write_report() + draw_check()
```

`python -m data_pipeline.read` = "run the module `read` inside the package `data_pipeline`". It must be run
from the project folder, so Python can find the package.

---

## `data_pipeline/__init__.py`

**File:** [`data_pipeline/__init__.py`](../../../data_pipeline/__init__.py) — 5 lines

```python
"""Data pipeline: turns the 9 raw datasets in data/ into one clean training set.

Phase 1 (READ): every dataset has a reader in readers/ that returns Recording objects
(see recording.py). Run it with:   python -m data_pipeline.read
"""
```

- **1–5** — Makes `data_pipeline` a package (like `pt_demo`, page 01) and describes it.

---

## `data_pipeline/skeletons.py` — joint names

**File:** [`data_pipeline/skeletons.py`](../../../data_pipeline/skeletons.py) — 130 lines

Every dataset uses a different skeleton. A recording's `joints` array has one column per joint; this
file says **which joint is in which column**.

### Lines 1–5

```python
"""Joint names (and drawing bones) of every skeleton format the readers return.

The index of a name in its list = the joint's position in Recording.joints[:, j, :].
Phase 2 (MAP) converts all of them to our common 13-joint skeleton.
"""
```

- **1–5** — the position of a name in its list = its column in `joints[:, j, :]`.

### Lines 7–15 — Kinect v2 (25 joints)

```python
# Microsoft Kinect v2 (IntelliRehabDS, KIMORE, KERAAL kinect files)
KINECT_V2_25 = [
    "SpineBase", "SpineMid", "Neck", "Head",
    "ShoulderLeft", "ElbowLeft", "WristLeft", "HandLeft",
    "ShoulderRight", "ElbowRight", "WristRight", "HandRight",
    "HipLeft", "KneeLeft", "AnkleLeft", "FootLeft",
    "HipRight", "KneeRight", "AnkleRight", "FootRight",
    "SpineShoulder", "HandTipLeft", "ThumbLeft", "HandTipRight", "ThumbRight",
]
```

- **8–15** — the order used by Microsoft's Kinect v2 (IntelliRehabDS, KIMORE). `SpineBase` is column 0,
  `Head` is 3, `ShoulderLeft` is 4, and so on.

### Lines 17–26 — UI-PRMD (22 joints)

```python
# UI-PRMD Kinect (recorded with Brekel Pro Body; order from the authors' Animation.m).
# "UpperArm" = shoulder joint, "Forearm" = elbow, "Hand" = wrist,
# "UpperLeg" = hip, "LowerLeg" = knee, "Foot" = ankle.
UIPRMD_KINECT_22 = [
    "Waist", "Spine", "Chest", "Neck", "Head", "HeadTip",
    "LeftCollar", "LeftUpperArm", "LeftForearm", "LeftHand",
    "RightCollar", "RightUpperArm", "RightForearm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftLegToes",
    "RightUpperLeg", "RightLowerLeg", "RightFoot", "RightLegToes",
]
```

- **17–19** — UI-PRMD names joints by the **bone that starts there** (BVH style): `LeftUpperArm` is the
  shoulder joint, `LeftForearm` the elbow, `LeftHand` the wrist, `LeftUpperLeg` the hip, `LeftLowerLeg`
  the knee, `LeftFoot` the ankle. The order comes from the authors' `Animation.m`.
- **20–26** — the 22 names.

### Lines 28–36 — Azure Kinect, ExeCheck's 21 joints

```python
# Azure Kinect, the 21-joint subset used by ExeCheck (processing_scripts/joints21_handfoot.txt)
AZURE_21 = [
    "PELVIS", "SPINE_NAVEL", "SPINE_CHEST", "NECK",
    "SHOULDER_LEFT", "ELBOW_LEFT", "WRIST_LEFT",
    "SHOULDER_RIGHT", "ELBOW_RIGHT", "WRIST_RIGHT",
    "HIP_LEFT", "KNEE_LEFT", "ANKLE_LEFT",
    "HIP_RIGHT", "KNEE_RIGHT", "ANKLE_RIGHT",
    "NOSE", "HAND_LEFT", "HAND_RIGHT", "FOOT_LEFT", "FOOT_RIGHT",
]
```

- **29–36** — the 21 joints ExeCheck kept from the Azure Kinect's 32 (listed in its
  `joints21_handfoot.txt`; the reader checks that the file agrees).

### Lines 38–47 — MediaPipe (33 points)

```python
# MediaPipe Pose / BlazePose (our app, KERAAL blazepose files, MobiPhysio, QEVD)
MEDIAPIPE_33 = [
    "nose", "left_eye_inner", "left_eye", "left_eye_outer",
    "right_eye_inner", "right_eye", "right_eye_outer", "left_ear", "right_ear",
    "mouth_left", "mouth_right", "left_shoulder", "right_shoulder",
    "left_elbow", "right_elbow", "left_wrist", "right_wrist",
    "left_pinky", "right_pinky", "left_index", "right_index", "left_thumb", "right_thumb",
    "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle",
    "left_heel", "right_heel", "left_foot_index", "right_foot_index",
]
```

- **39–47** — MediaPipe's official order (the same as the app's `landmarks.py`): 0 nose, 1–10 face,
  11–22 arms and hands, 23–32 legs and feet.

### Lines 49–55 — our common 13 joints

```python
# OUR COMMON SKELETON (phase 2): the 13 points every dataset has, in MediaPipe order
# (MediaPipe index 0, 11-16, 23-28), so the app can take them straight from MediaPipe.
COMMON_13 = [
    "head", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee",
    "left_ankle", "right_ankle",
]
```

- **49–50** — phase 2 converts everything to these 13 points, in **MediaPipe's order** (MediaPipe
  numbers 0, 11–16, 23–28). The app can then take the same 13 points straight from MediaPipe.
- **51–55** — head, shoulders, elbows, wrists, hips, knees, ankles.

### Lines 57–75 — which source joint becomes each common joint

```python
# Which source joint becomes each common joint (same order as COMMON_13).
# Note the different names for the same point: UI-PRMD "LeftUpperArm" = shoulder joint,
# "LeftForearm" = elbow, "LeftHand" = wrist, "LeftUpperLeg" = hip, "LeftLowerLeg" = knee, "LeftFoot" = ankle.
# "head" is the nose (MediaPipe, Azure) or the head centre (Kinect): about 10 cm apart, so use
# head-based measures as CHANGES from the person's own start, not as absolute values.
TO_COMMON_13 = {
    "mediapipe_33": ["nose", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
                     "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee",
                     "left_ankle", "right_ankle"],
    "kinect_v2_25": ["Head", "ShoulderLeft", "ShoulderRight", "ElbowLeft", "ElbowRight",
                     "WristLeft", "WristRight", "HipLeft", "HipRight", "KneeLeft", "KneeRight",
                     "AnkleLeft", "AnkleRight"],
    "azure_21": ["NOSE", "SHOULDER_LEFT", "SHOULDER_RIGHT", "ELBOW_LEFT", "ELBOW_RIGHT",
                 "WRIST_LEFT", "WRIST_RIGHT", "HIP_LEFT", "HIP_RIGHT", "KNEE_LEFT", "KNEE_RIGHT",
                 "ANKLE_LEFT", "ANKLE_RIGHT"],
    "uiprmd_kinect_22": ["Head", "LeftUpperArm", "RightUpperArm", "LeftForearm", "RightForearm",
                         "LeftHand", "RightHand", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg",
                         "RightLowerLeg", "LeftFoot", "RightFoot"],
}
```

- **57–61** — notes: UI-PRMD's names, and the "head" warning: it is the **nose** in MediaPipe/Azure but the
  **head centre** in Kinect (~10 cm apart). Measures using the head must be **changes** from the person's
  own start (e.g. the shrug check), not absolute values.
- **62–75** — for each source skeleton, the 13 source names in the common order. Example: Kinect's
  `"ShoulderLeft"` becomes `"left_shoulder"`.

### Lines 77–83 — `SKELETONS`: name → joint list

```python
SKELETONS = {
    "common_13": COMMON_13,
    "kinect_v2_25": KINECT_V2_25,
    "uiprmd_kinect_22": UIPRMD_KINECT_22,
    "azure_21": AZURE_21,
    "mediapipe_33": MEDIAPIPE_33,
}
```

- **77–83** — a `Recording` stores only the skeleton's name (e.g. `"kinect_v2_25"`); this dict finds the
  joint list.

### Lines 86–97 — `_sym`: write a bone once, get both sides

```python
def _sym(pairs):
    """Bones given once for the left side are repeated for the right side."""
    out = []
    for a, b in pairs:
        out.append((a, b))
        if "right" in (a + b).lower():          # already joins left and right (e.g. the shoulder line)
            continue
        for left, right in (("Left", "Right"), ("left", "right"), ("LEFT", "RIGHT")):
            if left in a or left in b:
                out.append((a.replace(left, right), b.replace(left, right)))
                break
    return out
```

- **86–87** — to draw a skeleton we list bones for the LEFT side only; this function adds the RIGHT copy.
- **90** — keep the bone as given.
- **91–92** — a bone that already joins left and right (e.g. shoulder to shoulder) must not be copied
  (we fixed a bug here: it used to create a zero-length "right_shoulder–right_shoulder" bone).
- **93–96** — the three spellings of left/right used by the skeletons (`Left`, `left`, `LEFT`): replace
  and add the mirrored bone.

### Lines 100–130 — `BONES`: lines to draw

```python
# Bones, used only for drawing check pictures
BONES = {
    "common_13": _sym([
        ("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("head", "left_shoulder"),
        ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"), ("left_shoulder", "left_hip"),
        ("left_hip", "left_knee"), ("left_knee", "left_ankle"),
    ]),
    "kinect_v2_25": _sym([
        ("SpineBase", "SpineMid"), ("SpineMid", "SpineShoulder"), ("SpineShoulder", "Neck"), ("Neck", "Head"),
        ("SpineShoulder", "ShoulderLeft"), ("ShoulderLeft", "ElbowLeft"), ("ElbowLeft", "WristLeft"),
        ("WristLeft", "HandLeft"), ("SpineBase", "HipLeft"), ("HipLeft", "KneeLeft"),
        ("KneeLeft", "AnkleLeft"), ("AnkleLeft", "FootLeft"),
    ]),
    "uiprmd_kinect_22": _sym([
        ("Waist", "Spine"), ("Spine", "Chest"), ("Chest", "Neck"), ("Neck", "Head"), ("Head", "HeadTip"),
        ("Chest", "LeftCollar"), ("LeftCollar", "LeftUpperArm"), ("LeftUpperArm", "LeftForearm"),
        ("LeftForearm", "LeftHand"), ("Waist", "LeftUpperLeg"), ("LeftUpperLeg", "LeftLowerLeg"),
        ("LeftLowerLeg", "LeftFoot"), ("LeftFoot", "LeftLegToes"),
    ]),
    "azure_21": _sym([
        ("PELVIS", "SPINE_NAVEL"), ("SPINE_NAVEL", "SPINE_CHEST"), ("SPINE_CHEST", "NECK"), ("NECK", "NOSE"),
        ("SPINE_CHEST", "SHOULDER_LEFT"), ("SHOULDER_LEFT", "ELBOW_LEFT"), ("ELBOW_LEFT", "WRIST_LEFT"),
        ("WRIST_LEFT", "HAND_LEFT"), ("PELVIS", "HIP_LEFT"), ("HIP_LEFT", "KNEE_LEFT"),
        ("KNEE_LEFT", "ANKLE_LEFT"), ("ANKLE_LEFT", "FOOT_LEFT"),
    ]),
    "mediapipe_33": _sym([
        ("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("nose", "left_ear"),
        ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"), ("left_shoulder", "left_hip"),
        ("left_hip", "left_knee"), ("left_knee", "left_ankle"), ("left_ankle", "left_foot_index"),
    ]),
}
```

- **100–130** — for each skeleton, the bones (pairs of joint names) used only by the check pictures:
  trunk, arms, legs, and the head.

---

## `data_pipeline/recording.py` — the common format

**File:** [`data_pipeline/recording.py`](../../../data_pipeline/recording.py) — 90 lines

### Lines 1–8 — docstring

```python
"""The one object every reader returns: a Recording = one skeleton sequence + its labels.

Every dataset is different, but after phase 1 each one is a list of Recordings. Every phase
saves its result in its own folder:
    data/interim/<stage>/<dataset>/recordings.pkl   (the arrays)
    data/interim/<stage>/<dataset>/index.csv        (one row per recording, easy to open in Excel)
with stage = "1_read", "2_mapped", ...
"""
```

- **1–8** — every phase saves its result in `data/interim/<stage>/<dataset>/`: the arrays in
  `recordings.pkl` and a table in `index.csv`.

### Lines 9–21 — imports and folders

```python
from __future__ import annotations

import json
import pickle
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
INTERIM = DATA / "interim"
```

- **9** — `from __future__ import annotations` lets us write type hints like `float | None` freely
  (they are not evaluated when the program runs).
- **11–17** — `json`, `pickle`, `dataclass`, `Path`, numpy, and **pandas** (tables, like Excel in Python).
- **19–21** — `ROOT` = the project folder (two levels up from this file), `DATA` = `data/`,
  `INTERIM` = `data/interim/`.

### Lines 24–37 — `Recording`: one skeleton sequence + its labels

```python
@dataclass
class Recording:
    rec_id: str                 # unique: "<dataset>/<original name>"
    dataset: str                # uiprmd, irds, keraal, execheck, kimore, mobiphysio, qevd
    subject: str                # the PERSON, prefixed with the dataset ("irds_101"); used for the person split
    exercise: str               # the dataset's own exercise name (mapped to our app names in phase 5)
    skeleton: str               # key of skeletons.SKELETONS
    joints: np.ndarray          # [frames, joints, dims] float32; NaN = joint not available in that frame
    units: str                  # "m", "cm", "normalized" (fraction of the image width/height)
    fps: float | None           # None if the source was stretched to a fixed number of frames
    segmented: bool | None      # True = one repetition, False = a whole set, None = unknown
    labels: dict = field(default_factory=dict)   # correct (1/0/None), error_type, body_part, score, ...
    meta: dict = field(default_factory=dict)     # everything else: side, group, source file, axes, ...
    extra: dict = field(default_factory=dict)    # more per-frame arrays: timestamps, tracking, visibility, ...
```

- **26** — `rec_id`: a unique name, e.g. `irds/101_18_0_1_1_stand`.
- **27** — `dataset`: short name (`uiprmd`, `irds`, …).
- **28** — `subject`: the **person**, prefixed with the dataset (`irds_101`). Used later to split train and
  test by person — the most important field for honest results.
- **29** — `exercise`: the dataset's own exercise name (renamed to app names in phase 5).
- **30** — `skeleton`: which joint list (key of `SKELETONS`).
- **31** — `joints`: the array `[frames, joints, 3]`; **NaN** where a joint is missing (never 0, because 0 is
  a real position).
- **32** — `units`: `m`, `cm`, `normalized` (fraction of the picture), later `image_heights`, `spine_lengths`.
- **33** — `fps`: frames per second.
- **34** — `segmented`: True = one repetition, False = a whole set, None = unknown.
- **35–37** — three dicts: `labels` (correct, error type, score…), `meta` (everything else: side, group,
  source file, axes…), `extra` (more per-frame arrays: time, tracking quality, visibility…).

### Lines 39–55 — check the shape, handy properties

```python
    def __post_init__(self):
        self.joints = np.asarray(self.joints, dtype=np.float32)
        if self.joints.ndim != 3:
            raise ValueError(f"{self.rec_id}: joints must be [frames, joints, dims], got {self.joints.shape}")

    @property
    def n_frames(self) -> int:
        return self.joints.shape[0]

    @property
    def duration_s(self) -> float | None:
        return self.n_frames / self.fps if self.fps else None

    @property
    def joint_names(self) -> list[str]:
        from .skeletons import SKELETONS
        return SKELETONS[self.skeleton]
```

- **39** — `__post_init__` runs right after the dataclass's automatic `__init__`.
- **40** — store joints as `float32` (half the memory of float64, enough precision).
- **41–42** — refuse anything that is not 3-D: a wrong shape is caught at once, not three phases later.
- **44–46** — number of frames. **48–50** — duration in seconds (frames ÷ fps), or None.
- **52–55** — the joint names of this recording (imported inside the function to avoid an import loop
  between the two files).

### Lines 57–75 — `index_row()`: one row for `index.csv`

```python
    def index_row(self) -> dict:
        """One flat row for index.csv."""
        lab = self.labels
        row = {
            "rec_id": self.rec_id, "dataset": self.dataset, "subject": self.subject,
            "exercise": self.exercise, "skeleton": self.skeleton,
            "frames": self.n_frames, "joints": self.joints.shape[1], "dims": self.joints.shape[2],
            "units": self.units, "fps": self.fps,
            "duration_s": round(self.duration_s, 2) if self.duration_s else None,
            "segmented": self.segmented,
            "correct": lab.get("correct"), "error_type": lab.get("error_type"),
            "body_part": lab.get("body_part"), "score": lab.get("score"), "score_max": lab.get("score_max"),
            "nan_frac": round(float(np.isnan(self.joints).mean()), 4),
        }
        for k, v in self.meta.items():
            if isinstance(v, (str, int, float, bool)) or v is None:
                row[f"meta_{k}"] = v
        row["labels_json"] = json.dumps(lab, ensure_ascii=False, default=str)
        return row
```

- **60–70** — the main facts in one flat dict: ids, shape, units, fps, duration, labels, and `nan_frac`
  (the share of missing values).
- **71–73** — every simple `meta` value becomes a column `meta_<name>` (lists and dicts are skipped).
- **74** — all labels as JSON text in one column (`default=str` turns anything unusual into text).

### Lines 78–85 — `save_dataset()`

```python
def save_dataset(name: str, recordings: list[Recording], warnings: list[str], stage: str = "1_read") -> Path:
    out = INTERIM / stage / name
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "recordings.pkl", "wb") as f:   # plain dicts, so it loads without this package too
        pickle.dump([vars(r) for r in recordings], f, protocol=pickle.HIGHEST_PROTOCOL)
    pd.DataFrame([r.index_row() for r in recordings]).to_csv(out / "index.csv", index=False, encoding="utf-8")
    (out / "warnings.txt").write_text("\n".join(warnings) + ("\n" if warnings else ""), encoding="utf-8")
    return out
```

- **79–80** — the stage folder, e.g. `data/interim/2_mapped/irds/`.
- **81–82** — save all recordings with pickle. `vars(r)` = the object's fields as a **plain dict**, so the
  file also loads without this package (a teammate can open it with `pickle` alone).
- **83** — the table: one row per recording → `index.csv` (open it in Excel).
- **84** — the warnings, one per line.

### Lines 88–90 — `load_dataset()`

```python
def load_dataset(name: str, stage: str = "1_read") -> list[Recording]:
    with open(INTERIM / stage / name / "recordings.pkl", "rb") as f:
        return [Recording(**d) for d in pickle.load(f)]
```

- **89–90** — read the pickle and turn every dict back into a `Recording` (`**d` = the dict as named arguments).

---

## `data_pipeline/readers/common.py` — helpers for readers

**File:** [`data_pipeline/readers/common.py`](../../../data_pipeline/readers/common.py) — 43 lines

### Lines 1–8

```python
"""Small helpers shared by the readers."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from ..recording import DATA
```

- **8** — `..recording` = `recording.py` one folder up (readers/ is inside data_pipeline/).

### Lines 11–16 — `raw_dir()`

```python
def raw_dir(folder: str) -> Path:
    """data/<folder>/raw, with a clear message if the dataset was not downloaded."""
    path = DATA / folder / "raw"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Download it first:  python data/download_data.py")
    return path
```

- **13–16** — `data/<folder>/raw`; if it does not exist, a clear message tells you to download it first.
  `read.py` catches this error and skips that dataset.

### Lines 19–27 — `read_table()`: numbers from any text table

```python
def read_table(path: Path) -> np.ndarray:
    """A text table of numbers -> [rows, cols]. Works with commas OR spaces (UI-PRMD mixes both)
    and ignores blank lines and trailing commas (IntelliRehabDS, KIMORE)."""
    lines = [ln for ln in Path(path).read_text().splitlines() if ln.strip()]
    values = " ".join(lines).replace(",", " ").split()
    table = np.array(values, dtype=np.float64)
    if table.size % len(lines):
        raise ValueError(f"{path}: rows have different lengths")
    return table.reshape(len(lines), -1)
```

- **20–21** — the problems it solves: UI-PRMD mixes commas and spaces; IntelliRehabDS and KIMORE have
  trailing commas and blank lines.
- **22** — keep only non-empty lines.
- **23** — join all lines, turn commas into spaces, split on spaces → one long list of number texts.
- **24** — convert them all to numbers at once (fast).
- **25–26** — if the count does not divide evenly by the number of lines, some row is longer or shorter →
  error (this is how we found KIMORE's lines with 2–3 people).
- **27** — reshape into `[rows, columns]`.

### Lines 30–43 — `Log`: collect the data problems

```python
class Log:
    """Collects warnings (problems in the data) so they end up in the report."""

    def __init__(self, dataset: str):
        self.dataset = dataset
        self.items: list[str] = []

    def warn(self, msg: str):
        self.items.append(msg)

    def summary(self, limit: int = 15) -> list[str]:
        if len(self.items) <= limit:
            return self.items
        return self.items[:limit] + [f"... and {len(self.items) - limit} more of the same kind"]
```

- **30–35** — a small object holding a list of warnings for one dataset.
- **37–38** — `warn()`: add one. Readers call it instead of crashing on a bad file.
- **40–43** — `summary()`: the first 15 and "... and N more".

---

## `data_pipeline/readers/__init__.py` — the list of readers

**File:** [`data_pipeline/readers/__init__.py`](../../../data_pipeline/readers/__init__.py) — 14 lines

```python
"""One reader per dataset. Each has  read(limit=None, log=None) -> iterator of Recording."""
from . import execheck, irds, keraal, kimore, mobiphysio, qevd, uiprmd

READERS = {
    "uiprmd": uiprmd.read,          # 01
    "irds": irds.read,              # 02
    "keraal": keraal.read,          # 03
    "execheck": execheck.read,      # 04
    "kimore": kimore.read,          # 05
    "mobiphysio": mobiphysio.read,  # 06 (runs MediaPipe on the videos, ~5 min the first time)
    "qevd": qevd.read,              # 07 (runs MediaPipe on 100 long videos: hours; not in the default run)
}
DEFAULT = ["uiprmd", "irds", "keraal", "execheck", "kimore", "mobiphysio"]
# 08 QEVD-FIT-300K: not downloaded.  09 FitAQA: already plain tables (parquet), nothing to read.
```

- **2** — import the seven reader files (pages 06 and 07).
- **4–12** — name → reading function. `read.py` looks a dataset up here.
- **13** — the datasets read when no name is given (QEVD is left out: it takes hours).
- **14** — why 08 and 09 have no reader.

---

## `data_pipeline/read.py` — the phase 1 command

**File:** [`data_pipeline/read.py`](../../../data_pipeline/read.py) — 60 lines

### Lines 1–14 — docstring (also the `--help` text)

```python
"""Phase 1 (READ): read every dataset into the common Recording format.

    python -m data_pipeline.read                      # all datasets except qevd (~5-10 min first time)
    python -m data_pipeline.read uiprmd irds          # only some
    python -m data_pipeline.read keraal --limit 20    # quick try on 20 recordings
    python -m data_pipeline.read qevd --limit 2       # the slow one (MediaPipe on long videos)

Output (data/interim/1_read/):
    <dataset>/recordings.pkl   all recordings (load with data_pipeline.recording.load_dataset)
    <dataset>/index.csv        one row per recording (open in Excel)
    <dataset>/warnings.txt     problems found in the raw data
    report.md                  summary of everything
    skeleton_check.png         one skeleton per dataset, to check by eye
"""
```

- **3–6** — example commands. **8–13** — what is written to `data/interim/1_read/`.

### Lines 15–25 — imports

```python
from __future__ import annotations

import argparse
import sys
import time
import traceback

from .readers import DEFAULT, READERS
from .readers.common import Log
from .recording import save_dataset
from .report import draw_check, write_report
```

- **20** — `traceback` prints the full error of a failed dataset.
- **22–25** — the readers, `Log`, `save_dataset`, and the report functions.

### Lines 28–36 — options

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help=f"any of: {', '.join(READERS)} (default: {' '.join(DEFAULT)})")
    p.add_argument("--limit", type=int, help="read only the first N recordings of each dataset (for testing)")
    args = p.parse_args()
    names = args.datasets or DEFAULT
    unknown = [n for n in names if n not in READERS]
    if unknown:
        sys.exit(f"unknown dataset(s): {unknown}. Choose from: {', '.join(READERS)}")
```

- **30** — dataset names (zero or more). **31** — `--limit N` for a quick try.
- **33** — none given → the default list.
- **34–36** — unknown names → stop with the list of valid names.

### Lines 38–56 — read, save, report

```python
    timings = {}
    for name in names:
        print(f"=== {name}")
        t0, log = time.time(), Log(name)
        try:
            recs = list(READERS[name](limit=args.limit, log=log))
        except FileNotFoundError as e:
            print(f"    skipped: {e}")
            continue
        except Exception:                      # one broken dataset must not stop the others
            print(f"    FAILED, nothing saved for {name}:")
            traceback.print_exc()
            continue
        out = save_dataset(name, recs, log.items, stage="1_read")
        timings[name] = time.time() - t0
        print(f"    {len(recs)} recordings, {len({r.subject for r in recs})} people, "
              f"{len(log.items)} warnings, {timings[name]:.0f} s -> {out}")
    print("report:", write_report("1_read", timings=timings))
    print("check picture:", draw_check("1_read"))
```

- **41** — start time and a fresh `Log`.
- **43** — run the reader to the end (`list(...)` collects everything the generator yields).
- **44–46** — dataset not downloaded → skip it.
- **47–50** — any other error → print it and continue with the next dataset (one broken dataset must not
  stop the others — added after IntelliRehabDS's `-∞` values stopped the first run).
- **51** — save to `data/interim/1_read/<name>/`.
- **52–54** — time taken and a one-line result: recordings, people, warnings.
- **55–56** — the report and the check picture for everything in `1_read`.

### Lines 59–60

```python
if __name__ == "__main__":
    main()
```

- **59–60** — run `main()` when started directly.

---

## `data_pipeline/report.py` — report and check picture

**File:** [`data_pipeline/report.py`](../../../data_pipeline/report.py) — 138 lines

### Lines 1–6 — docstring

```python
"""Report of a phase: a summary table per dataset + a picture with one skeleton from each dataset.

    data/interim/<stage>/report.md
    data/interim/<stage>/skeleton_check.png   (every skeleton must look like a person;
                                               the person's LEFT side is blue, RIGHT side orange)
"""
```

- **1–6** — the two outputs of every phase; in the picture the person's left is **blue** and right **orange**.

### Lines 7–23 — imports and constants

```python
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from .recording import INTERIM, load_dataset
from .skeletons import BONES, SKELETONS

ORDER = ["uiprmd", "irds", "keraal", "execheck", "kimore", "mobiphysio", "qevd"]
TITLES = {"uiprmd": "01 UI-PRMD", "irds": "02 IntelliRehabDS", "keraal": "03 KERAAL", "execheck": "04 ExeCheck",
          "kimore": "05 KIMORE", "mobiphysio": "06 MobiPhysio", "qevd": "07 QEVD-FIT-COACH"}
# one recording to draw per dataset: (exercise, prefer correct)
SHOW = {"uiprmd": "deep_squat", "irds": "shoulder_abduction_right", "keraal": "torso_rotation",
        "execheck": "squat", "kimore": "squatting", "mobiphysio": "abduction", "qevd": "workout"}
```

- **10** — today's date for the report.
- **15–16** — load recordings, and the joint names / bones.
- **18** — the dataset order. **19–20** — nice titles.
- **22–23** — which exercise to draw for each dataset (one that is easy to recognise).

### Lines 26–41 — two helpers

```python
def _available(stage):
    return [d for d in ORDER if (INTERIM / stage / d / "index.csv").exists()]


def _label_text(df: pd.DataFrame) -> str:
    parts = []
    c = df["correct"]
    if c.notna().any():
        parts.append(f"correct {int((c == 1).sum())} / incorrect {int((c == 0).sum())}"
                     + (f" / unknown {int(c.isna().sum())}" if c.isna().any() else ""))
    if df["error_type"].notna().any():
        parts.append(f"{df['error_type'].nunique()} error types")
    if df["score"].notna().any():
        s = df["score"].dropna()
        parts.append(f"score {s.min():.0f}-{s.max():.0f} (mean {s.mean():.1f})")
    return "; ".join(parts) or "-"
```

- **26–27** — the datasets that have an `index.csv` in this stage.
- **30–41** — a short text about the labels of a dataset: correct/incorrect/unknown counts, number of
  error types, score range and mean. `(c == 1).sum()` counts the Trues.

### Lines 44–61 — `write_report()`: one summary row per dataset

```python
def write_report(stage: str = "1_read", title: str = "Phase 1 (READ) report", command: str = "read",
                 timings: dict | None = None, extra_md: list[str] | None = None) -> str:
    rows, sections = [], []
    for d in _available(stage):
        df = pd.read_csv(INTERIM / stage / d / "index.csv")
        fps = df["fps"].dropna()
        seg = df["segmented"].map({True: "rep", False: "set"}).fillna("?").value_counts().to_dict()
        rows.append({
            "Dataset": TITLES[d], "Recordings": len(df), "People": df["subject"].nunique(),
            "Exercises": df["exercise"].nunique(), "Skeleton": df["skeleton"].iloc[0],
            "Units": df["units"].iloc[0],
            "FPS": (f"{fps.median():.0f}" + (f" ({fps.min():.0f}-{fps.max():.0f})" if fps.max() - fps.min() > 1 else "")
                    if len(fps) else "-"),
            "Hours": round(df["duration_s"].sum() / 3600, 2),
            "Rep / set": ", ".join(f"{k} {v}" for k, v in seg.items()),
            "Labels": _label_text(df),
            "Missing points": f"{df['nan_frac'].mean():.1%}",
        })
```

- **44–45** — the stage, title, command name, optional timings and optional extra text (phase 2 adds its checks).
- **48** — read the dataset's `index.csv` into a pandas table.
- **49** — the frame rates.
- **50** — count recordings that are one rep / a whole set / unknown.
- **51–61** — the row: recordings, people, exercises, skeleton, units, FPS as "median (min–max)", total
  hours, rep/set counts, label text, and the average share of missing points.

### Lines 62–74 — one section per dataset

```python
        warn = (INTERIM / stage / d / "warnings.txt").read_text(encoding="utf-8").strip().splitlines()
        ex = df.groupby("exercise").agg(recordings=("rec_id", "size"), people=("subject", "nunique"),
                                        correct=("correct", lambda s: int((s == 1).sum())),
                                        incorrect=("correct", lambda s: int((s == 0).sum())))
        text = [f"### {TITLES[d]}", "", ex.to_markdown(), ""]
        if warn:
            text += [f"**Problems found in the data ({len(warn)}):**", ""]
            text += [f"- {w}" for w in warn[:12]]
            if len(warn) > 12:
                text.append(f"- ... and {len(warn) - 12} more (see `data/interim/{stage}/{d}/warnings.txt`)")
        else:
            text.append("No problems found.")
        sections.append("\n".join(text))
```

- **62** — the warnings.
- **63–65** — a table per exercise: recordings, people, correct, incorrect (`groupby` + `agg`).
- **66** — `to_markdown()` turns the table into Markdown text.
- **67–73** — the first 12 warnings, then "… and N more", or "No problems found."

### Lines 75–85 — put the report together and save it

```python
    md = [f"# {title}", "", f"Made on {date.today()} by `python -m data_pipeline.{command}`.", "",
          "## Summary", "", pd.DataFrame(rows).to_markdown(index=False), "",
          "- **rep** = the file holds one repetition; **set** = a whole set (cut into reps in phase 4).",
          "- **Missing points** = joints with no value (NaN), e.g. frames where MediaPipe found no person.",
          "- Check `skeleton_check.png`: every dataset must look like a person.", ""]
    if timings:
        md += ["Reading time: " + ", ".join(f"{k} {v:.0f} s" for k, v in timings.items()), ""]
    md += (extra_md or []) + ["## Per dataset", ""] + sections
    out = INTERIM / stage / "report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return str(out)
```

- **75–79** — title, date, the summary table, three explanation lines.
- **80–81** — reading times if given.
- **82** — the extra text (if any), then every dataset's section.
- **83–85** — write `report.md` and return its path.

### Lines 88–104 — `draw_check()`: choose what to draw

```python
def draw_check(stage: str = "1_read", title: str = "Phase 1 check") -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sets = _available(stage)
    fig, axes = plt.subplots(1, len(sets), figsize=(2.6 * len(sets), 4.2))
    axes = np.atleast_1d(axes)
    for ax, d in zip(axes, sets):
        recs = load_dataset(d, stage)
        pick = [r for r in recs if r.exercise.startswith(SHOW[d]) and r.labels.get("correct") in (1, None)
                and np.isfinite(r.joints).all(axis=(1, 2)).mean() > 0.8] or recs
        rec = pick[0]
        names = SKELETONS[rec.skeleton]
        y_down = "y DOWN" in rec.meta.get("axes", "")
        good = np.flatnonzero(np.isfinite(rec.joints).all(axis=(1, 2)))
        frames = [good[0], good[len(good) // 2]] if len(good) else []
```

- **89–91** — matplotlib (charts). `use("Agg")` = draw into a file without opening a window.
- **94–95** — one small chart per dataset, side by side.
- **97–100** — load the dataset; pick a recording of the chosen exercise, correct (or unlabelled), with at
  least 80 % complete frames; if none, take any.
- **101–102** — its joint names; whether its y axis points down (written in `meta["axes"]`).
- **103–104** — the frames with no missing joint; draw the first one and the middle one.

### Lines 105–129 — draw and save

```python
        for f, faded, lw in zip(frames, (True, False), (1.5, 2.6)):
            p = rec.joints[f].copy()
            if rec.units == "normalized" and rec.meta.get("width") and rec.meta.get("height"):
                p[:, 0] *= rec.meta["width"] / rec.meta["height"]     # fractions -> true proportions
            for a, b in BONES[rec.skeleton]:
                i, j = names.index(a), names.index(b)
                both = (a + b).lower()
                side = ("mid" if "left" in both and "right" in both else
                        "left" if "left" in both else "right" if "right" in both else "mid")
                color = {"left": "#1f6feb", "right": "#e8710a", "mid": "#555555"}[side]
                ax.plot([p[i, 0], p[j, 0]], [p[i, 1], p[j, 1]], color=color, lw=lw, alpha=0.3 if faded else 1)
        ax.set_aspect("equal")
        if y_down:
            ax.invert_yaxis()
        if "sensor's left" in rec.meta.get("axes", ""):
            ax.invert_xaxis()                    # Kinect x points to the sensor's left: flip to look natural
        ax.set_xticks([]), ax.set_yticks([])
        ax.set_title(f"{TITLES[d]}\n{rec.exercise}\n{rec.rec_id.split('/')[-1][:22]}", fontsize=7.5)
    fig.suptitle(f"{title}: start of the recording (faded) and middle (solid). "
                 "Person's LEFT = blue, RIGHT = orange", fontsize=10)
    fig.tight_layout()
    out = INTERIM / stage / "skeleton_check.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return str(out)
```

- **105** — two passes: the first frame faded (thin), the middle frame solid (thick).
- **106–108** — copy the points; for MediaPipe fractions, stretch x by width ÷ height so the body has its
  true proportions (otherwise it looks squeezed).
- **109–115** — every bone: blue if it is on the left, orange on the right, grey in the middle (a bone
  touching both sides counts as middle); `alpha` = transparency.
- **116** — equal scale on both axes (a circle stays a circle).
- **117–120** — flip the y axis for image data (y down), flip x for raw Kinect data (its x points to the
  sensor's left) — only for drawing, the data is not changed.
- **121–122** — no tick numbers; a 3-line title (dataset, exercise, recording).
- **123–129** — the main title, tight layout, save as `skeleton_check.png`, close the figure (frees memory).

### Lines 132–138

```python
def main():
    print(write_report())
    print(draw_check())


if __name__ == "__main__":
    main()
```

- **132–138** — `python -m data_pipeline.report` rebuilds phase 1's report and picture.

---

## `data_pipeline/precache.py` — MediaPipe on many videos at once

**File:** [`data_pipeline/precache.py`](../../../data_pipeline/precache.py) — 58 lines

### Lines 1–8 — docstring

```python
"""Run MediaPipe on many videos AT THE SAME TIME and save the results in the pose cache.
The readers then find every video already done, so `python -m data_pipeline.read` is fast.

    python -m data_pipeline.precache keraal --workers 4
    python -m data_pipeline.precache mobiphysio qevd --workers 4

Safe to stop and restart: finished videos are skipped.
"""
```

- **1–8** — runs MediaPipe on several videos **at the same time** and stores the results in the cache that
  the readers use. Safe to stop and restart.

### Lines 9–18 — imports and settings

```python
from __future__ import annotations

import argparse
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from .recording import DATA
from .readers.video_pose import pose_from_video

STRIDE = {"qevd": 2}
```

- **13** — `ProcessPoolExecutor` runs work in several **separate processes** (each uses its own CPU core);
  `as_completed` gives results in the order they finish.
- **16** — the function that runs MediaPipe on one video and caches it (page 07).
- **18** — QEVD uses every 2nd frame (its videos are long).

### Lines 21–28 — `videos_of()`: the video files of a dataset

```python
def videos_of(dataset: str):
    if dataset == "keraal":
        return sorted((DATA / "03_KERAAL" / "raw").glob("group*/videos/*-Anon-*.*"))
    if dataset == "mobiphysio":
        return sorted((DATA / "06_MobiPhysio" / "raw" / "videos").glob("*.mp4"))
    if dataset == "qevd":
        return sorted((DATA / "07_QEVD-FIT-COACH" / "raw").glob("*/long_range_videos/*.mp4"))
    raise SystemExit(f"no videos for {dataset}; choose keraal, mobiphysio or qevd")
```

- **22–27** — the same file patterns the readers use (KERAAL: every group's anonymised videos).
- **28** — any other name → stop with a message.

### Lines 31–35 — `_one()`: the job of one worker

```python
def _one(args):
    video, dataset, stride = args
    t0 = time.time()
    out = pose_from_video(video, dataset, stride=stride)
    return video.name, len(out["joints"]), time.time() - t0
```

- **32–35** — run (or load from cache) one video; return its name, number of frames and time taken.
  It must be a top-level function so it can be sent to another process.

### Lines 38–54 — `main()`

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="+")
    p.add_argument("--workers", type=int, default=4, help="videos processed at the same time (default 4)")
    args = p.parse_args()
    for ds in args.datasets:
        jobs = [(v, ds, STRIDE.get(ds, 1)) for v in videos_of(ds)]
        print(f"=== {ds}: {len(jobs)} videos, {args.workers} at a time", flush=True)
        t0, done = time.time(), 0
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for fut in as_completed([pool.submit(_one, j) for j in jobs]):
                name, frames, sec = fut.result()
                done += 1
                left = (time.time() - t0) / done * (len(jobs) - done)
                print(f"    {done}/{len(jobs)}  {name:42s} {frames:5d} frames {sec:5.1f} s   ~{left / 60:.0f} min left",
                      flush=True)
        print(f"    done in {(time.time() - t0) / 60:.1f} min", flush=True)
```

- **40–41** — one or more dataset names; `--workers` (default 4).
- **44** — one job per video.
- **47** — start the pool of worker processes; `with` closes it at the end.
- **48** — submit every job; take results as they finish.
- **49–53** — count, estimate the time left (average time per video × videos left), print a line.
  `flush=True` makes each line appear immediately in the log.
- **54** — total minutes.

> **Key idea — parallel processes.** One video takes ~11 s. One at a time: 841 videos ≈ 2.6 h.
> 4 workers on a 12-core PC: 4 videos at once, about 4× faster (the real KERAAL run took 36 min). Each worker is a separate Python
> process with its own MediaPipe; because every video is written to its own cache file, they never clash.

### Lines 57–58

```python
if __name__ == "__main__":
    main()
```

- **57–58** — run `main()` when started directly. (On Windows this guard is **required** for
  `ProcessPoolExecutor`: each worker re-imports the file and must not start the whole program again.)

---

## Summary
- `skeletons.py` = which joint is in which column, for every format, plus the common 13 joints.
- `Recording` = one sequence + labels + meta + extra arrays; saved as plain dicts in `recordings.pkl` plus `index.csv`.
- `read.py` runs each reader, keeps going if one fails, saves to `1_read/`, and writes a report + picture.
- `precache.py` runs MediaPipe on several videos in parallel; readers then load the cached results.

---

*Matches the code on 2026-10-17.*
