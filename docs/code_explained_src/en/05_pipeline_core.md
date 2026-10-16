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

@file data_pipeline/__init__.py

@code data_pipeline/__init__.py 1-5

- **1–5** — Makes `data_pipeline` a package (like `pt_demo`, page 01) and describes it.

---

## `data_pipeline/skeletons.py` — joint names

@file data_pipeline/skeletons.py

Every dataset uses a different skeleton. A recording's `joints` array has one column per joint; this
file says **which joint is in which column**.

### Lines 1–5
@code data_pipeline/skeletons.py 1-5

- **1–5** — the position of a name in its list = its column in `joints[:, j, :]`.

### Lines 7–15 — Kinect v2 (25 joints)
@code data_pipeline/skeletons.py 7-15

- **8–15** — the order used by Microsoft's Kinect v2 (IntelliRehabDS, KIMORE). `SpineBase` is column 0,
  `Head` is 3, `ShoulderLeft` is 4, and so on.

### Lines 17–26 — UI-PRMD (22 joints)
@code data_pipeline/skeletons.py 17-26

- **17–19** — UI-PRMD names joints by the **bone that starts there** (BVH style): `LeftUpperArm` is the
  shoulder joint, `LeftForearm` the elbow, `LeftHand` the wrist, `LeftUpperLeg` the hip, `LeftLowerLeg`
  the knee, `LeftFoot` the ankle. The order comes from the authors' `Animation.m`.
- **20–26** — the 22 names.

### Lines 28–36 — Azure Kinect, ExeCheck's 21 joints
@code data_pipeline/skeletons.py 28-36

- **29–36** — the 21 joints ExeCheck kept from the Azure Kinect's 32 (listed in its
  `joints21_handfoot.txt`; the reader checks that the file agrees).

### Lines 38–47 — MediaPipe (33 points)
@code data_pipeline/skeletons.py 38-47

- **39–47** — MediaPipe's official order (the same as the app's `landmarks.py`): 0 nose, 1–10 face,
  11–22 arms and hands, 23–32 legs and feet.

### Lines 49–55 — our common 13 joints
@code data_pipeline/skeletons.py 49-55

- **49–50** — phase 2 converts everything to these 13 points, in **MediaPipe's order** (MediaPipe
  numbers 0, 11–16, 23–28). The app can then take the same 13 points straight from MediaPipe.
- **51–55** — head, shoulders, elbows, wrists, hips, knees, ankles.

### Lines 57–75 — which source joint becomes each common joint
@code data_pipeline/skeletons.py 57-75

- **57–61** — notes: UI-PRMD's names, and the "head" warning: it is the **nose** in MediaPipe/Azure but the
  **head centre** in Kinect (~10 cm apart). Measures using the head must be **changes** from the person's
  own start (e.g. the shrug check), not absolute values.
- **62–75** — for each source skeleton, the 13 source names in the common order. Example: Kinect's
  `"ShoulderLeft"` becomes `"left_shoulder"`.

### Lines 77–83 — `SKELETONS`: name → joint list
@code data_pipeline/skeletons.py 77-83

- **77–83** — a `Recording` stores only the skeleton's name (e.g. `"kinect_v2_25"`); this dict finds the
  joint list.

### Lines 86–97 — `_sym`: write a bone once, get both sides
@code data_pipeline/skeletons.py 86-97

- **86–87** — to draw a skeleton we list bones for the LEFT side only; this function adds the RIGHT copy.
- **90** — keep the bone as given.
- **91–92** — a bone that already joins left and right (e.g. shoulder to shoulder) must not be copied
  (we fixed a bug here: it used to create a zero-length "right_shoulder–right_shoulder" bone).
- **93–96** — the three spellings of left/right used by the skeletons (`Left`, `left`, `LEFT`): replace
  and add the mirrored bone.

### Lines 100–130 — `BONES`: lines to draw
@code data_pipeline/skeletons.py 100-130

- **100–130** — for each skeleton, the bones (pairs of joint names) used only by the check pictures:
  trunk, arms, legs, and the head.

---

## `data_pipeline/recording.py` — the common format

@file data_pipeline/recording.py

### Lines 1–8 — docstring
@code data_pipeline/recording.py 1-8

- **1–8** — every phase saves its result in `data/interim/<stage>/<dataset>/`: the arrays in
  `recordings.pkl` and a table in `index.csv`.

### Lines 9–21 — imports and folders
@code data_pipeline/recording.py 9-21

- **9** — `from __future__ import annotations` lets us write type hints like `float | None` freely
  (they are not evaluated when the program runs).
- **11–17** — `json`, `pickle`, `dataclass`, `Path`, numpy, and **pandas** (tables, like Excel in Python).
- **19–21** — `ROOT` = the project folder (two levels up from this file), `DATA` = `data/`,
  `INTERIM` = `data/interim/`.

### Lines 24–37 — `Recording`: one skeleton sequence + its labels
@code data_pipeline/recording.py 24-37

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
@code data_pipeline/recording.py 39-55

- **39** — `__post_init__` runs right after the dataclass's automatic `__init__`.
- **40** — store joints as `float32` (half the memory of float64, enough precision).
- **41–42** — refuse anything that is not 3-D: a wrong shape is caught at once, not three phases later.
- **44–46** — number of frames. **48–50** — duration in seconds (frames ÷ fps), or None.
- **52–55** — the joint names of this recording (imported inside the function to avoid an import loop
  between the two files).

### Lines 57–75 — `index_row()`: one row for `index.csv`
@code data_pipeline/recording.py 57-75

- **60–70** — the main facts in one flat dict: ids, shape, units, fps, duration, labels, and `nan_frac`
  (the share of missing values).
- **71–73** — every simple `meta` value becomes a column `meta_<name>` (lists and dicts are skipped).
- **74** — all labels as JSON text in one column (`default=str` turns anything unusual into text).

### Lines 78–85 — `save_dataset()`
@code data_pipeline/recording.py 78-85

- **79–80** — the stage folder, e.g. `data/interim/2_mapped/irds/`.
- **81–82** — save all recordings with pickle. `vars(r)` = the object's fields as a **plain dict**, so the
  file also loads without this package (a teammate can open it with `pickle` alone).
- **83** — the table: one row per recording → `index.csv` (open it in Excel).
- **84** — the warnings, one per line.

### Lines 88–90 — `load_dataset()`
@code data_pipeline/recording.py 88-90

- **89–90** — read the pickle and turn every dict back into a `Recording` (`**d` = the dict as named arguments).

---

## `data_pipeline/readers/common.py` — helpers for readers

@file data_pipeline/readers/common.py

### Lines 1–8
@code data_pipeline/readers/common.py 1-8

- **8** — `..recording` = `recording.py` one folder up (readers/ is inside data_pipeline/).

### Lines 11–16 — `raw_dir()`
@code data_pipeline/readers/common.py 11-16

- **13–16** — `data/<folder>/raw`; if it does not exist, a clear message tells you to download it first.
  `read.py` catches this error and skips that dataset.

### Lines 19–27 — `read_table()`: numbers from any text table
@code data_pipeline/readers/common.py 19-27

- **20–21** — the problems it solves: UI-PRMD mixes commas and spaces; IntelliRehabDS and KIMORE have
  trailing commas and blank lines.
- **22** — keep only non-empty lines.
- **23** — join all lines, turn commas into spaces, split on spaces → one long list of number texts.
- **24** — convert them all to numbers at once (fast).
- **25–26** — if the count does not divide evenly by the number of lines, some row is longer or shorter →
  error (this is how we found KIMORE's lines with 2–3 people).
- **27** — reshape into `[rows, columns]`.

### Lines 30–43 — `Log`: collect the data problems
@code data_pipeline/readers/common.py 30-43

- **30–35** — a small object holding a list of warnings for one dataset.
- **37–38** — `warn()`: add one. Readers call it instead of crashing on a bad file.
- **40–43** — `summary()`: the first 15 and "... and N more".

---

## `data_pipeline/readers/__init__.py` — the list of readers

@file data_pipeline/readers/__init__.py

@code data_pipeline/readers/__init__.py 1-14

- **2** — import the seven reader files (pages 06 and 07).
- **4–12** — name → reading function. `read.py` looks a dataset up here.
- **13** — the datasets read when no name is given (QEVD is left out: it takes hours).
- **14** — why 08 and 09 have no reader.

---

## `data_pipeline/read.py` — the phase 1 command

@file data_pipeline/read.py

### Lines 1–14 — docstring (also the `--help` text)
@code data_pipeline/read.py 1-14

- **3–6** — example commands. **8–13** — what is written to `data/interim/1_read/`.

### Lines 15–25 — imports
@code data_pipeline/read.py 15-25

- **20** — `traceback` prints the full error of a failed dataset.
- **22–25** — the readers, `Log`, `save_dataset`, and the report functions.

### Lines 28–36 — options
@code data_pipeline/read.py 28-36

- **30** — dataset names (zero or more). **31** — `--limit N` for a quick try.
- **33** — none given → the default list.
- **34–36** — unknown names → stop with the list of valid names.

### Lines 38–56 — read, save, report
@code data_pipeline/read.py 38-56

- **41** — start time and a fresh `Log`.
- **43** — run the reader to the end (`list(...)` collects everything the generator yields).
- **44–46** — dataset not downloaded → skip it.
- **47–50** — any other error → print it and continue with the next dataset (one broken dataset must not
  stop the others — added after IntelliRehabDS's `-∞` values stopped the first run).
- **51** — save to `data/interim/1_read/<name>/`.
- **52–54** — time taken and a one-line result: recordings, people, warnings.
- **55–56** — the report and the check picture for everything in `1_read`.

### Lines 59–60
@code data_pipeline/read.py 59-60

- **59–60** — run `main()` when started directly.

---

## `data_pipeline/report.py` — report and check picture

@file data_pipeline/report.py

### Lines 1–6 — docstring
@code data_pipeline/report.py 1-6

- **1–6** — the two outputs of every phase; in the picture the person's left is **blue** and right **orange**.

### Lines 7–23 — imports and constants
@code data_pipeline/report.py 7-23

- **10** — today's date for the report.
- **15–16** — load recordings, and the joint names / bones.
- **18** — the dataset order. **19–20** — nice titles.
- **22–23** — which exercise to draw for each dataset (one that is easy to recognise).

### Lines 26–41 — two helpers
@code data_pipeline/report.py 26-41

- **26–27** — the datasets that have an `index.csv` in this stage.
- **30–41** — a short text about the labels of a dataset: correct/incorrect/unknown counts, number of
  error types, score range and mean. `(c == 1).sum()` counts the Trues.

### Lines 44–61 — `write_report()`: one summary row per dataset
@code data_pipeline/report.py 44-61

- **44–45** — the stage, title, command name, optional timings and optional extra text (phase 2 adds its checks).
- **48** — read the dataset's `index.csv` into a pandas table.
- **49** — the frame rates.
- **50** — count recordings that are one rep / a whole set / unknown.
- **51–61** — the row: recordings, people, exercises, skeleton, units, FPS as "median (min–max)", total
  hours, rep/set counts, label text, and the average share of missing points.

### Lines 62–74 — one section per dataset
@code data_pipeline/report.py 62-74

- **62** — the warnings.
- **63–65** — a table per exercise: recordings, people, correct, incorrect (`groupby` + `agg`).
- **66** — `to_markdown()` turns the table into Markdown text.
- **67–73** — the first 12 warnings, then "… and N more", or "No problems found."

### Lines 75–85 — put the report together and save it
@code data_pipeline/report.py 75-85

- **75–79** — title, date, the summary table, three explanation lines.
- **80–81** — reading times if given.
- **82** — the extra text (if any), then every dataset's section.
- **83–85** — write `report.md` and return its path.

### Lines 88–104 — `draw_check()`: choose what to draw
@code data_pipeline/report.py 88-104

- **89–91** — matplotlib (charts). `use("Agg")` = draw into a file without opening a window.
- **94–95** — one small chart per dataset, side by side.
- **97–100** — load the dataset; pick a recording of the chosen exercise, correct (or unlabelled), with at
  least 80 % complete frames; if none, take any.
- **101–102** — its joint names; whether its y axis points down (written in `meta["axes"]`).
- **103–104** — the frames with no missing joint; draw the first one and the middle one.

### Lines 105–129 — draw and save
@code data_pipeline/report.py 105-129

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
@code data_pipeline/report.py 132-138

- **132–138** — `python -m data_pipeline.report` rebuilds phase 1's report and picture.

---

## `data_pipeline/precache.py` — MediaPipe on many videos at once

@file data_pipeline/precache.py

### Lines 1–8 — docstring
@code data_pipeline/precache.py 1-8

- **1–8** — runs MediaPipe on several videos **at the same time** and stores the results in the cache that
  the readers use. Safe to stop and restart.

### Lines 9–18 — imports and settings
@code data_pipeline/precache.py 9-18

- **13** — `ProcessPoolExecutor` runs work in several **separate processes** (each uses its own CPU core);
  `as_completed` gives results in the order they finish.
- **16** — the function that runs MediaPipe on one video and caches it (page 07).
- **18** — QEVD uses every 2nd frame (its videos are long).

### Lines 21–28 — `videos_of()`: the video files of a dataset
@code data_pipeline/precache.py 21-28

- **22–27** — the same file patterns the readers use (KERAAL: every group's anonymised videos).
- **28** — any other name → stop with a message.

### Lines 31–35 — `_one()`: the job of one worker
@code data_pipeline/precache.py 31-35

- **32–35** — run (or load from cache) one video; return its name, number of frames and time taken.
  It must be a top-level function so it can be sent to another process.

### Lines 38–54 — `main()`
@code data_pipeline/precache.py 38-54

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
@code data_pipeline/precache.py 57-58

- **57–58** — run `main()` when started directly. (On Windows this guard is **required** for
  `ProcessPoolExecutor`: each worker re-imports the file and must not start the whole program again.)

---

## Summary
- `skeletons.py` = which joint is in which column, for every format, plus the common 13 joints.
- `Recording` = one sequence + labels + meta + extra arrays; saved as plain dicts in `recordings.pkl` plus `index.csv`.
- `read.py` runs each reader, keeps going if one fails, saves to `1_read/`, and writes a report + picture.
- `precache.py` runs MediaPipe on several videos in parallel; readers then load the cached results.
