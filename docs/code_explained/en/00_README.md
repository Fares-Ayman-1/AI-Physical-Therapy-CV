# 00 — Start here: the big picture and the Python you need

## 1. What we have built so far

The project has **three parts of code**. They do not depend on each other yet:

```
PART A  The demo app (prototype/)                 runs NOW on a webcam
        camera -> MediaPipe -> 33 body points -> joint angle -> rep counter
               -> error rules -> feedback on screen + voice -> session report

PART B  The download script (data/download_data.py)
        internet -> data/01_UI-PRMD ... data/09_FitAQA   (archives/ + raw/)

PART C  The data pipeline (data_pipeline/)         prepares data to TRAIN models later
        data/*/raw  --phase 1 READ-->  data/interim/1_read/    (one common Recording format)
                    --phase 2 MAP--->  data/interim/2_mapped/  (13 joints, one set of axes)
                    --phase 3 CLEAN->  data/interim/3_clean/   (30 fps, cleaned, 2D views like the app)
                    --phase 4 CUT--->  data/interim/4_reps/    (one repetition per recording)
                    --phase 5 LABELS>  data/interim/5_labels/  (one label table: scope, source, status)
                    --phase 6 FEAT-->  data/interim/6_features/ (the app's angles per frame + summaries)
                    --phase 7 SPLIT->  data/interim/7_split/    (train / test by person, folds)
                    --(next) ...--> ML models --> back into PART A
```

- **Part A** works without machine learning: rules written by hand
  (example: "if the knee angle never goes below 110°, the squat is not deep enough").
- **Part C** prepares thousands of recorded exercises so that later we can **train** a model that
  replaces or improves those hand-written rules.
- The common skeleton of Part C (13 joints, MediaPipe order) was chosen so the trained model can be
  plugged into Part A directly.

## 2. Which page explains which file

| Page | Files |
|---|---|
| 01 | `prototype/run_demo.py`, `download_model.py`, `pt_demo/landmarks.py`, `geometry.py`, `filters.py`, `pose.py`, `app.py`, `overlay.py` |
| 02 | `pt_demo/exercise.py`, `counter.py`, `rules.py`, `session.py`, `tracker.py`, `feedback.py`, `exercises/*.json` |
| 03 | `prototype/tests/test_logic.py` |
| 04 | `data/download_data.py` |
| 05 | `data_pipeline/__init__.py`, `skeletons.py`, `recording.py`, `read.py`, `report.py`, `precache.py`, `readers/__init__.py`, `readers/common.py` |
| 06 | `data_pipeline/readers/uiprmd.py`, `irds.py`, `execheck.py`, `kimore.py` |
| 07 | `data_pipeline/readers/video_pose.py`, `keraal.py`, `mobiphysio.py`, `qevd.py` |
| 08 | `data_pipeline/map.py` |
| 09 | `data_pipeline/clean.py` |
| 10 | `data_pipeline/cut_reps.py` |
| 11 | `data_pipeline/labels.py` |
| 12 | `data_pipeline/features.py` |
| 13 | `data_pipeline/split.py` |
| 14 | `data_pipeline/tests/test_readers.py`, `tests/test_map.py`, `tests/test_clean.py`, `tests/test_cut_reps.py`, `tests/test_labels.py`, `tests/test_features.py`, `tests/test_split.py` |

## 3. How to read these pages

Every code file is cut into small pieces. For each piece you see:

1. a heading **"Lines a–b — what this piece does"**,
2. the code exactly as it is in the file (lines a to b),
3. bullets: **a** or **a–b** → what that line does and **why**.

Open the code file next to the page (the link under each file title) and follow line by line.
Lines that are trivial (imports, blank lines, a closing bracket) are explained together.

## 4. The Python you need (a short primer)

Everything below is used many times in the project. Read it once; later pages refer to it.

### 4.1 `import`

```python
import numpy as np                      # use the numpy library, short name "np"
from pathlib import Path                # take only "Path" from the pathlib library
from .geometry import joint_angle       # "." = from a file in the SAME folder (package)
from ..recording import Recording       # ".." = from the folder ONE LEVEL UP
```

### 4.2 Functions, default values and type hints

```python
def joint_angle(a, b, c) -> float:      # "-> float" only TELLS the reader what comes back
    ...
def read(limit: int | None = None):     # "limit" may be an int or None; None if not given
    ...
```

Type hints (`: int`, `-> float`) do nothing when the program runs. They are notes for humans and
for the editor. `int | None` means "a whole number, or nothing".

### 4.3 `@dataclass` — a class that is mostly data

```python
from dataclasses import dataclass, field

@dataclass
class RepStats:
    start_t: float                      # a field with no default: must be given
    peak_angle: float = 0.0             # a field with a default
    errors: list = field(default_factory=list)   # a NEW empty list for every object
```

Python writes `__init__` for us: `RepStats(start_t=1.5)` works. `field(default_factory=list)` is
needed because `= []` would share ONE list between all objects (a classic bug).

### 4.4 `@property`

```python
@property
def duration(self):
    return self.end_t - self.start_t
```

Lets you write `rep.duration` (no brackets) even though it is computed each time.

### 4.5 numpy arrays and their SHAPE
The pipeline stores a skeleton recording as a 3-D array:

```
joints.shape == (frames, joints, 3)      e.g. (300, 13, 3)
joints[10]          -> frame 10: 13 joints x (x, y, z)
joints[:, 4]        -> joint 4 in ALL frames: (300, 3)
joints[:, 4, 1]     -> the y of joint 4 in all frames: (300,)
joints[..., 0]      -> "..." = all the dimensions before: every x
```

Useful functions: `np.nan` (a "missing" value), `np.isnan`, `np.nanmean` / `np.nanstd`
(ignore missing values), `np.linalg.norm` (length of a vector), `np.degrees`, `np.arccos`,
`reshape` (same numbers, new shape), `astype(np.float32)` (change the number type, saves memory).

**Broadcasting:** `joints * np.array([1, -1, -1])` multiplies every point's x by 1, y by -1 and z by
-1 — numpy repeats the small array over all frames and joints automatically.

**`np.einsum("tij,tj->ti", R, v)`**: a compact way to say "for every frame t, multiply the 3x3 matrix
`R[t]` by the vector `v[t]`". The letters name the dimensions; letters that disappear on the right
(`j`) are summed.

### 4.6 Generators and `yield`

```python
def read():
    for path in files:
        yield Recording(...)            # give one result, then PAUSE here
recs = list(read())                     # run to the end and collect everything
```

A function with `yield` produces results one by one. The readers use it so a dataset can be
processed without first building everything in memory, and `limit` can stop early.

### 4.7 f-strings

```python
f"{name}: {count} recordings, {fps:.1f} fps, {share:.0%}"
```

`{...}` puts a value in the text; `:.1f` = 1 decimal; `:.0%` = as a percentage; `:5d` = width 5.

### 4.8 `pathlib.Path`

```python
root = Path("data") / "01_UI-PRMD" / "raw"     # "/" joins folder names (works on Windows too)
for f in sorted(root.glob("*.txt")): ...        # all .txt files, in a fixed order
f.stem, f.name, f.suffix                         # "m01_s01", "m01_s01.txt", ".txt"
```

### 4.9 `argparse` — reading the command line

```python
p = argparse.ArgumentParser()
p.add_argument("datasets", nargs="*")           # zero or more words after the command
p.add_argument("--limit", type=int)             # optional: --limit 5
args = p.parse_args()                            # -> args.datasets, args.limit
```

### 4.10 `pickle`
Saves Python objects (lists, dicts, numpy arrays) to a file and loads them back exactly.
The pipeline saves each dataset as `recordings.pkl`.

### 4.11 `try / except`

```python
try:
    value = float(text)
except ValueError:                  # the text was not a number (e.g. "-∞")
    value = float("nan")
```

Used everywhere the raw data can be broken: the program records a warning instead of crashing.

### 4.12 Comprehensions

```python
[n * 2 for n in nums if n > 0]                   # a new list
{name: i for i, name in enumerate(names)}        # a dict: name -> position
```

## 5. One more file: `.gitignore`

**File:** [`.gitignore`](../../../.gitignore) — 18 lines

This file tells Git (and GitHub) which files **not** to upload.

```gitignore
# Datasets are far too big for GitHub: teammates run  python data/download_data.py
# (the README.md files, data_links.txt and download_data.py ARE uploaded)
data/*/archives/
data/*/raw/
data/*/archive.zip
data/05_KIMORE/_drive_index.json
# third-party KIMORE rep annotations (no license file): used locally to check phase 4, never uploaded
data/05_KIMORE/rep_annotations/
data/interim/
data/processed/
```

- **1–2** — Comments (`#`). The datasets are tens of GB; GitHub refuses big files. Teammates get the
  data by running `download_data.py` instead. The README files and the download script ARE uploaded.
- **3–4** — `data/*/archives/` and `data/*/raw/`: the downloaded zips and the unpacked data of every
  dataset folder (`*` = any folder name).
- **5** — the Kaggle zip of dataset 07.
- **6** — KIMORE's list of Google Drive files, made by the download script.
- **7–8** — KIMORE's hand-made repetition annotations (from another research group, used to check phase
  4). Their repository has no license file, so we keep them on our computer only and never upload them.
- **9–10** — the pipeline's results (`interim`, later `processed`): anyone can rebuild them with the
  pipeline commands.

```gitignore
# MediaPipe model: re-download with  python prototype/download_model.py full
prototype/models/*.task
prototype/reports/

__pycache__/
*.pyc
.pytest_cache/
```

- **12–13** — the MediaPipe model file (`.task`, 9 MB): re-downloaded with `download_model.py`.
- **14** — the session reports the demo app writes.
- **16–18** — files Python and pytest create automatically while running (compiled code, caches).

## Summary
- Three parts: the demo app (rules, works now), the download script, the data pipeline (for training).
- Every page: code piece → line-by-line explanation → the "why".
- Learn the primer words: dataclass, numpy shape `(frames, joints, 3)`, `yield`, f-string, `Path`.

---

*Matches the code on 2026-10-17.*
