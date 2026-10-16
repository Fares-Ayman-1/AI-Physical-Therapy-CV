# Data pipeline

Turns the raw datasets in `data/` into one clean training set, in 7 phases (all done; next: training models).
Each phase saves its result in its own folder: `data/interim/1_read/`, `data/interim/2_mapped/`, ...

| Phase | What | Command | Status |
|---|---|---|---|
| **1. READ** | one reader per dataset → the same `Recording` object | `python -m data_pipeline.read` | ✅ done |
| **2. MAP** | every skeleton → our 13 common joints, one set of axes | `python -m data_pipeline.map` | ✅ done |
| **3. CLEAN** | 30 fps, fill gaps, remove spikes and impossible bodies, centre + scale, 3D → 2D camera views | `python -m data_pipeline.clean` | ✅ done |
| **4. CUT REPS** | sets → single repetitions (KIMORE, MobiPhysio), checked against known answers | `python -m data_pipeline.cut_reps` | ✅ done |
| **5. LABELS** | one label table for every dataset: scope, source and status of every label | `python -m data_pipeline.labels` | ✅ done |
| **6. FEATURES** | joint angles per frame with the app's formulas, their reliability, and summaries per sample | `python -m data_pipeline.features` | ✅ done |
| **7. SPLIT** | train / test **by person**, person-grouped folds, leakage checks, train-only scaler | `python -m data_pipeline.split` | ✅ done |

Run every command from the project folder (`D:\pre Ai-Physical-Therapy`).

---

## Phase 1 — READ

```bash
python -m data_pipeline.read                      # all datasets except qevd
python -m data_pipeline.read uiprmd irds          # only some
python -m data_pipeline.read keraal --limit 20    # quick try
python -m data_pipeline.read qevd --limit 2       # the slow one: MediaPipe on 100 long videos
```

KERAAL, MobiPhysio and QEVD are videos, so the reader runs MediaPipe (cached in
`data/interim/_pose_cache/`, so only once). To do it faster, several videos at the same time:

```bash
python -m data_pipeline.precache keraal --workers 4
```

Output in `data/interim/1_read/`:

| File | What |
|---|---|
| `<dataset>/recordings.pkl` | all recordings (arrays + labels) |
| `<dataset>/index.csv` | one row per recording — open it in Excel |
| `<dataset>/warnings.txt` | problems found in the raw data |
| `report.md` | summary of every dataset |
| `skeleton_check.png` | one skeleton per dataset — every one must look like a person |

### The `Recording` object (`recording.py`)

Every reader returns the same thing, whatever the dataset:

| Field | Example | Meaning |
|---|---|---|
| `rec_id` | `irds/101_18_0_1_1_stand` | unique name |
| `dataset` | `irds` | |
| `subject` | `irds_101` | the **person** — used for the person split |
| `exercise` | `elbow_flexion_right` | the dataset's own name (mapped to app names in phase 5) |
| `skeleton` | `kinect_v2_25` | joint list in `skeletons.py` |
| `joints` | array `[frames, joints, 3]` | NaN = joint missing in that frame |
| `units` | `m`, `cm`, `normalized`, `spine_lengths` | |
| `fps` | `30.0` | |
| `segmented` | `True` / `False` / `None` | one rep / a whole set / unknown |
| `labels` | `{"correct": 1, ...}` | correct, error_type, body_part, score, ... |
| `meta` | `{"side": "left", "axes": ...}` | everything else |
| `extra` | `{"tracking": ..., "time_s": ...}` | more per-frame arrays |

### Use it in Python

```python
from data_pipeline.recording import load_dataset

recs = load_dataset("irds", "2_mapped")          # stage "1_read", "2_mapped", "3_clean" or "4_reps"
r = recs[0]
print(r.rec_id, r.exercise, r.joints.shape, r.fps, r.labels)
print(r.joint_names)
```

`recordings.pkl` holds plain dicts, so it also loads with `pickle` alone.

### What each reader takes care of (the traps we found)

| Dataset | Reader | Trap → what the reader does |
|---|---|---|
| 01 UI-PRMD | `readers/uiprmd.py` | Positions are **relative to the parent joint** → rebuild the body with the angles. The authors' MATLAB code uses rotation order Z·Y·X, which **breaks the legs** (feet move 42 cm in a squat). We tested all 36 options: **Z·X·Y** keeps the feet still (6 cm) → used. Files mix commas and spaces. **s07 and s10 use the LEFT side** in m06–m10 (found in phase 2) → `meta.side`. |
| 02 IntelliRehabDS | `readers/irds.py` | Raw lines hold 3D + 2D + tracking quality. Some 2D values are `-∞` → NaN. Label `3` is undocumented → `correct=None`. 5 spellings of the position → normalised. Subject 217 flagged. **Gesture sides are named by the side that really moves** (gesture 0 = right elbow; found in phase 2). 161 files dropped frames → keep `extra.time_s`. |
| 03 KERAAL | `readers/keraal.py` | **The authors' BlazePose files are misaligned with the videos** (sideways squeeze 65–97 %, shift up to 19 %, different per video; found in phase 2) → we run **our own MediaPipe** on the videos. Two annotators: A saved **UTF-16**, B **UTF-8** → the XML parser gets raw bytes; 2 files have `end="tart:"`. Disagreement (1 in 5) → `correct=None`. Group 3 labels come from the file name (`C`, `E2B3`). |
| 04 ExeCheck | `readers/execheck.py` | Reps sit in 160-frame slots **padded with zeros** → cut to the real length (RepSeg.csv). Names starting with `m` are **mirror copies** → same `subject` as the original. Already rotated, centred, scaled and smoothed by the authors; y points down. |
| 05 KIMORE | `readers/kimore.py` | Blank lines inside the CSVs; time in 100-ns ticks; 5 recordings missing; extra `Es6` folders ignored. In 4 files Kinect tracked **2–3 people** → keep the person on the floor spot used most often; frames with only the other person → NaN (`meta.frames_without_patient`). Scores TS = PO + CF. **9 folders hold 2–4 takes** (false starts, retakes; found in phase 4) → keep the **last** take (e.g. S_ID5 Es1: 2 s, then 41 s). |
| 06 MobiPhysio | `readers/mobiphysio.py` | Video only → MediaPipe. Scores: 3 rows per video; average kept, judges' names not kept. **Scores only exist for people P01–P24.** **Test only.** |
| 07 QEVD | `readers/qevd.py` | Video only → MediaPipe on every 2nd frame. Exercise start/end times as labels. Not in the default run (hours). |

08 QEVD-FIT-300K is not downloaded; 09 FitAQA is already plain tables (parquet), nothing to read.

---

## Phase 2 — MAP

```bash
python -m data_pipeline.map                 # every dataset in data/interim/1_read
python -m data_pipeline.map irds kimore     # only some
```

### The common skeleton: 13 joints

`head, left/right shoulder, elbow, wrist, hip, knee, ankle` — in **MediaPipe order**
(MediaPipe points 0, 11–16, 23–28), so the app can take them straight from MediaPipe.

| Common joint | MediaPipe (app, KERAAL, MobiPhysio) | Kinect v2 (IRDS, KIMORE) | Azure (ExeCheck) | UI-PRMD |
|---|---|---|---|---|
| head | nose | Head | NOSE | Head |
| shoulder | left_shoulder | ShoulderLeft | SHOULDER_LEFT | LeftUpperArm |
| elbow | left_elbow | ElbowLeft | ELBOW_LEFT | LeftForearm |
| wrist | left_wrist | WristLeft | WRIST_LEFT | LeftHand |
| hip | left_hip | HipLeft | HIP_LEFT | LeftUpperLeg |
| knee | left_knee | KneeLeft | KNEE_LEFT | LeftLowerLeg |
| ankle | left_ankle | AnkleLeft | ANKLE_LEFT | LeftFoot |

"head" is the nose in some skeletons and the head centre in others (~10 cm apart): use head-based
measures as **changes** from the person's own start, not as absolute values.

### The common axes

**x = to the right of the image, y = up, z = toward the camera.** A person facing the camera has the
left shoulder on the image right and the toes pointing to +z. Each dataset is turned into these axes
with a **rotation only** (never a mirror flip — a left arm always stays a left arm). The rotation of
each dataset was measured on the data:

| Dataset | Up | Person's left | Toes | Turn |
|---|---|---|---|---|
| UI-PRMD | +y | +x | +z | none (cm → m) |
| IntelliRehabDS, KIMORE (Kinect) | +y | −x | −z | 180° around y |
| ExeCheck | −y | +x | −z | 180° around x |
| KERAAL, MobiPhysio, QEVD (MediaPipe image) | −y | +x | −z | 180° around x, and x × width/height |

Units after mapping: `m` (UI-PRMD, Kinect), `spine_lengths` (ExeCheck), `image_heights` (MediaPipe).
Every mapped recording also gets `extra["confidence"]` (0–1 per joint and frame: Kinect tracking
2 → 1, inferred → 0.5; MediaPipe visibility; 0 where missing) and `meta["depth_reliable"]`
(False for MediaPipe image data, whose z is only a rough guess).

### The checks (in `data/interim/2_mapped/report.md`)

| Check | What it proves |
|---|---|
| **Mirror test** | (left hip − right hip) × up must point where the toes point → the body is real, not a mirror image, so left/right labels are right |
| **Faces camera** | left shoulder on the image right in front views |
| **Side test** | in one-side exercises, the named side's wrist (arms) or ankle (legs) moves more |
| **Proportions** | bone lengths / torso length per dataset |

For **video data** (KERAAL, MobiPhysio) the mirror test uses MediaPipe's rough depth guess, so 80–90 % is
normal there. KERAAL groups 1A/2A are the weakest: small 480×360 videos at 10 fps, the person far away,
no skeleton in 11–43 % of frames, and filmed partly from an angle (faces camera 62–80 %); group 3 is much
better (4–7 % missing, faces camera 97–99 %). Phase 3 must fill or drop those gaps.

These checks found 3 real problems in the data, all fixed in the phase 1 readers: IRDS sides
reversed (side test 2.5 % → 97.5 %), UI-PRMD s07/s10 left-sided (78.5 % → 98.5 %), and KERAAL's
misaligned BlazePose files. The proportions also show that 2D video data changes with where the
camera stands (e.g. a low camera makes the legs look longer), so later phases should rely on
**angles** (which do not depend on size) more than on lengths.

---

## Phase 3 — CLEAN

```bash
python -m data_pipeline.clean                 # every dataset in data/interim/2_mapped
python -m data_pipeline.clean keraal          # only some
```

Goal: every recording looks like what **the app** sees: 30 frames per second, a 2D camera view, hips at
0, sizes in torso lengths, smoothed with the app's own filter. Nothing is deleted silently: a bad
recording stays in the files with its **flags**, and `meta["usable"]` says whether to train on it.

| Step | What | Why |
|---|---|---|
| 0. Left/right swaps (video only) | if a limb jumps and swapping the left and right labels is 2× smoother, swap back | MediaPipe swaps the arms for a frame or two (33,108 frames fixed in KERAAL) |
| 1. Low confidence | points with confidence < 0.5 → missing | same limit as the app |
| 1b. Impossible bodies | whole frame → missing if the torso points more than 120° away from up, or (video) is outside 0.6–1.5 × the person's usual torso | the pose model fitted the body upside down, or jumped to a chair or to someone walking past (see below) |
| 2. Spikes | a point that jumps > ¼ torso for 1–3 frames and comes straight back → missing | sensor glitches; a real fast movement does not come straight back |
| 3. Trim | cut the start/end without shoulders and hips | nothing to centre on there |
| 4. Resample | to 30 fps using the **real time** of every frame; fill holes up to 0.5 s with straight lines; longer holes stay missing | datasets run at 7–60 fps; a long hole is never invented |
| 5. Centre + scale | median mid-hip → 0, median torso → 1 | people of every size and distance become comparable |
| 6. Smooth | the app's One-Euro filter (`prototype/pt_demo/filters.py`), not for ExeCheck (already smoothed) | the model learns from movements as smooth as the app's |
| 7. Views | 3D data → turned to face the camera, then a **front** and a **side** view (virtual cameras); video → its own camera view | the app only has one 2D camera |
| 8. Flags | see below | |

"The person's usual torso" = the median torso over all recordings of the same person and exercise
(`usual_torsos()`). A recording where MediaPipe mostly followed a chair has a wrong median of its own;
the person's other recordings still give the right size.

Output in `data/interim/3_clean/`: one `Recording` **per view**, `rec_id = "<id>@front"` (or `@side_left`,
`@side_right`, `@camera`), `joints [frames, 13, 2]`, `units = "torso"`, `fps = 30`.
`extra`: `time_s`, `confidence`, `filled` (True where a hole was filled), `joints_3d` (3D datasets).
`meta`: `quality_flags`, `usable`, `missing_by_joint`, `wrong_body_share`, `torso_size_ratio`, and
`cleaned` (what was changed: swaps, spikes, wrong-body frames, filled points, centre and scale used).
Also `stats.csv` (one row per recording), `report.md`, `skeleton_check.png` and `cleaning_check.png`
(a joint before / after: spikes, filled holes, wrong-body frames).

### Flags

| Hard flag (→ not usable) | Meaning |
|---|---|
| `too_short` | shorter than 0.5 s |
| `many_holes` | shoulders or hips missing in > 20 % of the frames after filling |
| `wrong_body` | > 20 % of the frames were an impossible body: the rest is not trusted either |
| `excluded_by_authors` | the dataset's authors marked it (IRDS) |
| `side_mismatch` | the named side is not the side that moves (phase 2 side test) |
| `mirror_suspect` | 3D data failed the mirror test |

Soft flags are only notes: `long_gap` (a hole > 0.5 s was left empty), `patient_not_visible` (KIMORE
frames with only another person), `not_facing_camera`, `mirror_test_low_video`, `torso_size_unusual`
(the recording's torso is outside 0.6–1.5 × the person's usual one).

### Results (2026-10-16)

| Dataset | Usable recordings | Main reason for the rest |
|---|---|---|
| UI-PRMD | 2183 / 2200 (99 %) | side_mismatch |
| IntelliRehabDS | 2465 / 2589 (95 %) | excluded by the authors, side_mismatch |
| KERAAL | 612 / 841 (73 %) | wrong_body, many_holes |
| ExeCheck | 1400 / 1400 (100 %) | |
| KIMORE | 383 / 385 (99 %) | many_holes |
| MobiPhysio | 52 / 53 (98 %) | wrong_body |

### What the cleaning found

- **Impossible bodies in video.** The limits were measured on all datasets first. No frame of UI-PRMD,
  IRDS or ExeCheck has the torso more than 120° from up, and people lying down (MobiPhysio hip-flexion
  videos) are at ~95°, so they are kept. In video:
  - MediaPipe's chair fits were 0.4–0.56 × the person's usual torso.
  - People walking past close to the camera were > 1.5 ×.
  - 90 % of all KERAAL frames are 0.83–1.17 × (MobiPhysio: 0.95–1.09 ×).

  What the rules caught:
  - **KERAAL group 3, person P3:** small in the picture and wearing a motion-capture suit. MediaPipe
    fits the body upside down in most frames, so only **39 of 180** recordings are usable (P1: 170,
    P2: 171).
  - **KERAAL session R6-Roscoff:** 15 of 42 usable.
  - **MobiPhysio `E01_P02`** (a test video): the head is put at the feet in 64 % of the frames.

  A bigger pose model, or cropping around the person before MediaPipe, may win P3 back later.
- **IRDS wheelchair patient 201.** One session's Kinect torso is a steady 0.67 m, against 0.39 m in the
  same person's other sessions (18 recordings). It is not a frame glitch, so these recordings are only
  noted (`torso_size_unusual`), not removed.
- **Not solved yet.** In KERAAL group 1A a single joint (e.g. a wrist) can jump for longer than 3 frames
  (middle picture in `cleaning_check.png`). Those jumps are not removed. Joint angles in phase 6 should
  be checked for this.

All limits in this phase are **data-quality** settings (`clean.py`, top of the file), not clinical rules.

---

## Phase 4 — CUT REPS

```bash
python -m data_pipeline.cut_reps                # every dataset in data/interim/3_clean
python -m data_pipeline.cut_reps kimore         # only some
```

Goal: every output recording is **one repetition**, the unit the app counts and scores.

| Dataset | What a recording was | What phase 4 does |
|---|---|---|
| KIMORE, MobiPhysio | a whole set (about 5 / 9 reps) | **cut** into repetitions; all views of a recording at the same times |
| UI-PRMD reps, IRDS, ExeCheck | one repetition | kept whole; the cutter runs as a **check** (flags files that hide several reps) |
| KERAAL | **one execution** (hiding face: raise, hold ~10 s, lower; flank stretch / torso rotation: one side, then the other; checked on the videos) | kept whole |
| UI-PRMD full sets (200) | 10 reps each | **not written**: the authors' single reps are the very same frames. They are the **answer key** that measures the cutter |

### How a set is cut

1. **A movement signal** that goes up in every repetition:
   - the hips going down (squats, lunges);
   - the highest wrist going up (arm raises);
   - the highest ankle going up (leg raises);
   - for every other exercise, the **main direction of motion** (PCA), turned so the starting pose is
     low.

   The simple signals beat PCA wherever they apply. For example, side lunge goes from 80 % to 100 % exact
   counts, and KIMORE squat from 71 % to 84 %. They also ignore a "setup" move, such as raising the arms
   forward before squatting, which can fool PCA.
2. **Peaks:** a peak must rise above its neighbouring valleys by at least 20 % of what the recording's big
   peaks rise, and be at least 0.6 s from the next one. A shallow rep of a patient still counts; a wiggle
   does not.
3. **It must come back:** the signal must fall about as far as it rose. A last movement that never
   returns, or a recording that starts mid-movement, is not a repetition.
4. **Boundaries:** from the last moment near rest before the peak to the first moment back near rest
   after it. This is how the app's counter (`prototype/pt_demo/counter.py`) times a rep. The pause between
   reps is left out.

Output in `data/interim/4_reps/`: `rec_id = "<recording>#r03@front"` and the recording's labels, **copied
unchanged**. They still belong to what `label_scope` says: a KIMORE or MobiPhysio score is the **set's**
score, never a repetition's (phase 5 keeps it at set level).

`meta` holds:
- `set_rec_id`, `rep_index`, `reps_in_set`;
- `rep_start_s` / `rep_peak_s` / `rep_end_s` (on the recording's time line);
- `rep_signal`, `rep_source` (`cut`, `single_rep_file`, `one_execution`);
- `unit`:
  - `rep` — the authors' single repetition;
  - `execution` — one KERAAL execution;
  - `cut_rep` — a repetition we cut from a set;
  - `multi_rep_file` — a file that should hold one repetition but holds several; kept whole,
    `segmented = False`.
- `label_scope`: what the labels belong to (`rep`, `execution`, `file` or `set`).
- `cut_reliability`:
  - `counts_checked` — KIMORE: counts compared with the hand annotations; boundaries not verified;
  - `uncertain` — pelvis rotation: **not valid repetitions**;
  - `not_checked` — MobiPhysio: no annotations to compare with;
  - `not_cut` — we did not cut it.
- `rep_flags`, `usable`, and `set_usable` (was the whole recording usable in phase 3?).

Rep flags:
- `many_holes` is hard: shoulders or hips missing in more than 20 % of the rep.
- These are only notes:
  - `small_rep`
  - `long_rep`
  - `cut_uncertain`
  - `several_reps_inside`
  - `no_rep_found`

### Checked against known answers (2026-10-16)

| Answer key | Result |
|---|---|
| **UI-PRMD**: the authors' own cuts, 200 sets × 10 reps, exact frames | exact count **93.5 %**, within 1 rep 98.5 %, **99.0 %** of true reps found in the right place, 7 extra reps in 200 sets |
| **KIMORE**: hand-made rep annotations of 346 recordings (Abedi et al. 2023) | exact / within 1 rep: arm lifting **89 / 100 %**, squat **85 / 99 %**, trunk rotation 76 / 97 %, lateral tilt 72 / 97 %, pelvis rotation 31 / 61 % → its reps are marked `cut_uncertain` |
| **Single-rep files**: should give exactly 1 | UI-PRMD 99.0 %, ExeCheck 98.6 %, IRDS 91.6 % |

The KIMORE annotations come from github.com/abediai/repetition-segmentation. The repository has no
license file, so they are kept **locally only** (`data/05_KIMORE/rep_annotations/`, in `.gitignore`).
Without them that check is skipped. Their video clock differs from the skeleton clock by up to ~10 s, so
only counts are compared.

Results: KIMORE 385 sets → **1990 reps** (1983 usable); MobiPhysio 53 videos → **333 reps** (325 usable).

### What the cutting found

- **KIMORE reader bug, fixed in phase 1.** 9 exercise folders hold 2–4 takes, and the reader used the
  first one: for S_ID5 Es1 that was a 2-second false start instead of the 41-second take. Now the
  **last** take is used; where the annotations can tell, it is the annotated one.
- **IRDS:** 79 "single-repetition" files hold several repetitions; some of these files are 10–175 s
  long. ExeCheck has 6 more such files, marked the same way to be safe. All of them:
  - are kept whole, because their one label covers the whole file;
  - become `unit = multi_rep_file`, with `segmented = False` and `label_scope = file`;
  - get the flag `several_reps_inside`.

  They are **never** used as single-repetition samples.
- **Pelvis rotation:** its cuts are flagged `uncertain`. They are not valid repetitions until they are
  checked against ground-truth boundaries.
- **KERAAL recordings are not sets.** Each one is a single execution, so they are kept whole and the
  error times in their labels stay valid.
- In KIMORE, **trunk rotation and lateral tilt** count one side + the other side as one repetition, as
  the annotators did.

---

## Phase 5 — LABELS

```bash
python -m data_pipeline.labels                  # every dataset in data/interim/4_reps
```

Goal: one label table for every dataset. Every label says three things:
- **what it belongs to** (scope): a repetition, an execution, a whole file, or a whole set;
- **where it comes from** (source): the authors, both annotators, a file-name code;
- **how sure it is** (status).

Rules agreed with the team:
- **Nothing is guessed.** An unknown, undocumented or conflicting label stays **empty**, and its status
  says why.
- **A set's score stays a set score.** No repetition gets a score: `rep_score` is empty everywhere.
- **The raw labels are never changed.** `sets.csv` keeps them exactly as phase 1 read them, and this is
  checked: all 7,176 recordings are identical.
- Per-rep training rows **exclude** multi-rep files and uncertain cuts (pelvis rotation).
- KERAAL error codes are decoded **only where the authors' guide clearly says what they mean**.

Output in `data/interim/5_labels/`:
- `samples.csv` — one row per sample, with its camera views in one row.
- `sets.csv` — one row per original recording, including sets in which no repetition was found.
- `report.md` — the counts.

Read both tables with `labels.read_tables()`. It reads every number back exactly; pandas' default reader
can lose the last digit.

| `samples.csv` | |
|---|---|
| who / what | `sample_id`, `set_id`, `dataset`, `subject` (the person), `exercise` (the dataset's name), `movement` + `side` (shared names, only where the dataset's name is clear), `views` |
| unit | `unit` (`rep`, `execution`, `cut_rep`, `multi_rep_file`), `label_scope`, `usable`, `set_usable`, `cut_reliability`, `rep_flags`, time span |
| correct / incorrect | `correct` (1 / 0 / empty), `correct_scope`, `correct_source` (`authors`, `annotators_agree`, `file_name_code`), `correct_status` |
| KERAAL extras | `evaluation` (the guide's class when both annotators agree), `annotator_a`, `annotator_b` (their original answers), `error_type_raw`, `body_part_raw` (unchanged codes), `error_status`, `error_meaning`, `body_part_meaning` (only where the guide is clear), `error_spans_raw` |
| score | `rep_score` (always empty), `rep_score_status` (`set_level_only` when the set has a score) |
| training rows | `use_rep_labelled`, `use_rep_unlabelled` |

| `sets.csv` | |
|---|---|
| who / what | `set_id`, `dataset`, `subject`, `exercise`, `movement`, `set_unit`, `n_samples` |
| quality | `set_usable`, `cut_reliability` |
| score | `score` (KIMORE: + `score_po`, `score_cf`), `score_max` (empty when not documented), `score_scope = set`, `score_source`, `score_status`, `use_set_score` |
| raw | `raw_labels`: the original labels, exactly as phase 1 read them |

| Status | Meaning |
|---|---|
| `verified` | a documented label for exactly this unit |
| `disagreement` | the annotators gave different answers → empty; both answers kept |
| `undocumented` | a code whose meaning the dataset does not document → empty |
| `other_class` | the annotators agree on a class that is neither correct nor incorrect (KERAAL "Incomplete", "Motionless") → empty |
| `set_level_only` | the label exists only for the whole set (in `sets.csv`) → empty here |
| `not_applicable` / `not_available` | no such label for this sample |

### Rules per dataset

| Dataset | `correct` | Score |
|---|---|---|
| UI-PRMD | per rep, from the authors' folders (Segmented / Incorrect Segmented) | — |
| IntelliRehabDS | `CorrectLabel` 1 → 1, 2 → 0, **3 → empty** (`undocumented`, 12 files). Multi-rep files: scope `file`, never a per-rep row | — |
| ExeCheck | per rep, from the authors' files | — |
| KERAAL 1A / 2A | from **both annotators' original answers**: both Correct → 1, both Incorrect → 0, different answers → empty (`disagreement`, 65), both Incomplete or Motionless → empty (`other_class`, 24). Error type and body part only when both name the same worst error | — |
| KERAAL 3 | from the file name: `C` → 1, `E2B3` → 0 with codes Error2 / Bodypart3 | — |
| KIMORE | none in the dataset | TS (+ PO, CF) per **set**, in `sets.csv` (380 of 385 sets) |
| MobiPhysio | none in the dataset | 0–100 per **video**, in `sets.csv` (32 of 53: only people P01–P24 were scored) |

> **Found in phase 5:** phase 1 counts KERAAL's "Incomplete" as incorrect. So when one annotator said
> Incomplete and the other Incorrect, phase 1 reads "agree, incorrect" (3 recordings). The guide lists
> Incomplete as a class of its own. Phase 1's raw labels are kept as they are; phase 5 works from the
> annotators' original answers and leaves those labels empty.

### Training rows

| Column | Rule | Rows |
|---|---|---|
| `use_rep_labelled` | usable, a real repetition or execution (not a cut rep, not a multi-rep file), `correct` verified, cut not uncertain | UI-PRMD 1985, IRDS 2384, KERAAL 539, ExeCheck 1394 |
| `use_rep_unlabelled` | usable, not a multi-rep file, cut not uncertain: for tasks without a label (rep counting, movement features) | + KIMORE 1484 (pelvis rotation excluded), MobiPhysio 325 |
| `use_set_score` (sets) | usable set with a verified score; the model learns **per set** (the reps are only its input) | KIMORE 378, MobiPhysio 31 (test only) |

### KERAAL error codes

The authors' annotation guide, `LabellisationDesVideos_fr.pdf`, is in their GitHub repository. Our copy
is in `data/03_KERAAL/archives/`, which is not uploaded. It defines:
- the overall label: Correct, Incorrect, Incomplete or Motionless;
- the worst error, with type, body part and severity;
- the times of each error.

Body parts are named: left arm, right arm, both arms, spine. Error 1–3 are explained for two of the three
exercises:

| Exercise | Error 1 | Error 2 | Error 3 |
|---|---|---|---|
| torso rotation (RTK, guide: "Rotation du tronc") | the arm(s) not raised to horizontal | the torso not turned enough | lifts the buttocks off the chair and leans to the side during the rotation |
| flank stretch (ELK, guide: "Étirements latéraux") | the arm that is not raised is not kept along the body | no lean to the side to stretch the flank | lifts the buttocks off the chair and leans too far |

Not decoded, because the guide is not clear about them:
- **Hiding face (CTK):** the guide's third exercise is called "Respiration". It matches CTK only by
  elimination.
- **Group 3's numbered codes:** the guide does not number body parts, and does not say that group 3's
  Error numbers follow the same table.

Their raw codes stay in `error_type_raw` / `body_part_raw`, unchanged.

### Splitting without leakage (decided now, built in phase 7)

- **Split by person:** all samples of a person go into one split: every rep, view, take and trial, and
  ExeCheck's mirror copies.
- **MobiPhysio is test-only.**
- **Balance:** keep KIMORE patients vs healthy, KERAAL group and clinic, and correct vs incorrect
  balanced.
- **Small datasets** (ExeCheck 7 people, UI-PRMD 10, KERAAL group 3: 3 people): a fixed test group of
  people, plus person-grouped cross-validation among the training people.
- **Train-only fitting:** scaling, thresholds and feature choices are fitted on training people only.
- **Saved split:** the split is saved in a file with a fixed seed, and tests check that no person is in
  two splits.
- **Known leaks:**
  - The phase 4 cutter was tuned on all data, using rep counts and boundaries, not quality labels.
  - KERAAL group 2A and group 3 healthy volunteers may include the same people, and we cannot link them.

---

## Phase 6 — FEATURES

```bash
python -m data_pipeline.features                # every dataset in data/interim/4_reps
```

Goal: the numbers a model learns from, computed **the way the app computes them**. The joint angle and
trunk tilt use the same formulas as `prototype/pt_demo/geometry.py`, and the tests prove they give the
same numbers.

Output in `data/interim/6_features/`:
- `<dataset>/frames.pkl` — a list with one item per sample and view: `rec_id`, `sample_id`, `view`,
  `time_s [T]` and `features [T, 24]` (float32);
- `feature_names.json` — the 24 per-frame features: name, how each is computed, and whether the app
  uses it;
- `rep_features.csv` — one row per sample and view: summary numbers of every feature;
- `report.md` and `features_check.png`.

### Per-frame features (24)

| Features | How | In the app? |
|---|---|---|
| `elbow_*`, `shoulder_*`, `hip_*`, `knee_*` (left, right) | `joint_angle()` at the middle joint: shoulder–elbow–wrist, hip–shoulder–elbow, shoulder–hip–knee, hip–knee–ankle (degrees) | ✅ the app's squat, shoulder abduction and elbow flexion angles |
| `*_reliability` (one per angle) | the shorter of the angle's two limbs: its 2D length / its real length | — |
| `trunk_tilt_left`, `trunk_tilt_right` | `trunk_tilt()`: hip → shoulder against vertical (0 = upright) | ✅ |
| `trunk_tilt_mid` | the same for mid-hip → mid-shoulder | — |
| `trunk_lean` | signed sideways lean of the trunk (+ = image right) | — |
| `shoulder_line_tilt`, `hip_line_tilt` | signed tilt of the right → left line from horizontal | — |
| `shoulder_width`, `hip_width` | 2D width / real width (smaller = the body is turned) | — |

**Real length of a limb:**
- for Kinect data, its 3D length (bones keep their length);
- for video, its longest 2D length in the recording (the 95th percentile), because the camera does not
  move.

The app's image y points down and ours points up. Joint angles are the same either way; the tilt flips
"up", and a test proves it matches.

**Not available:** the app's `shoulder_elevation`. It needs the ear, which is not one of the 13 common
joints.

### Reliable angles

A 2D angle is only meaningful when its limbs lie roughly in the picture. A limb pointing at the camera
looks short, and its angle jumps. This was measured on the Kinect data (the share of frames where the
angle changes faster than 600 deg/s, by how long the shorter limb looks):

| Limb looks | < 10 % | 20–30 % | 30–40 % | 40–50 % | > 80 % of its real length |
|---|---|---|---|---|---|
| Angle jumps | 30 % | 3.8 % | 1.5 % | 0.7 % | 0.04 % of frames |

So an angle counts as **reliable** when both of its limbs look at least **40 %** of their real length,
which is roughly within 66° of the picture plane.
- The angle itself is **always kept**.
- The summaries use only its reliable frames.
- `*_reliable_share` says how many frames were reliable.

After this, only **0.04–0.24 %** of steps between reliable frames still jump (report). That remainder
includes the KERAAL wrist jumps from phase 3.

### Summaries (`rep_features.csv`)

For every feature, computed **over that sample only**:
- `start`, `end`, `min`, `max`, `range`, `mean`, `std`;
- `max_change` — the largest distance from the starting value. The app's `trunk_tilt_change`,
  `upper_arm_drift` and range of motion are of this kind;
- `speed_p95` — degrees per second, the 95th percentile, so one leftover jump does not decide it;
- `t_min`, `t_max` — when the minimum / maximum happens (0 = start, 1 = end).

Each row also has `n_frames`, `duration_s`, the person, the exercise, the shared movement name, the view,
and two columns about the app's camera:
- `app_camera_view` — the view the app uses for this movement (squat and elbow flexion: side; shoulder
  abduction: front);
- `view_matches_app` — whether this view is the one the app would see. Training for the app should prefer
  those rows.

**Leakage rules:**
- **No labels** are in these files. Join them from `5_labels/samples.csv` by `sample_id` when training,
  so a feature can never be computed from a label (a test checks the columns).
- **Nothing is scaled across samples.** Any scaling or normalisation is fitted on the training people
  only (phase 7).

### Results (2026-10-16)

| Dataset | Sample-views | Frames | Reliable angle frames (median per angle) | Views like the app's camera |
|---|---|---|---|---|
| UI-PRMD | 4000 | 302,316 | 100 % | 400 yes / 400 no |
| IntelliRehabDS | 5178 | 529,536 | 100 % | 1071 / 1071 |
| KERAAL | 749 | 583,316 | 75–100 % | camera position unknown |
| ExeCheck | 2800 | 253,400 | 100 % | 280 / 280 |
| KIMORE | 3980 | 354,520 | 100 % | 392 / 392 |
| MobiPhysio | 333 | 22,527 | 100 % | 259 yes |

The other views belong to exercises the app does not have yet.

The example curves (`features_check.png`) look right:
- squats bend the knee from about 170° to 50–90° and back;
- in shoulder abduction the moving arm goes from about 25° to 150–160° while the other stays still;
- elbow flexion goes from about 160° to 60°.

---

## Phase 7 — SPLIT

```bash
python -m data_pipeline.split
```

Goal: decide once, and for good, which **people** are for training and which for testing, so that a
model is always tested on people it has never seen.

**Rules (agreed with the team):**
- **The unit is the person.** All samples of a person go into one split: every rep, camera view, KIMORE
  take, KERAAL trial and ExeCheck mirror copy.
- **MobiPhysio is test-only.** It is our external test set.
- **About 20 % of each dataset's people are test people**, drawn **inside each group**, so every group is
  in both splits:
  - KIMORE: healthy expert, healthy non-expert, back pain, Parkinson, stroke;
  - KERAAL: group 1A, 2A, 3;
  - IRDS: ID ranges 1xx / 2xx / 3xx. Their meaning is not documented; they are used only to spread
    people evenly.
- **Folds for choosing models.** The training people get a fold from 0 to 4 (person-grouped
  cross-validation). Choose models with the folds; look at the test people only once, at the end. This
  matters most for the small datasets.
- **Train-only fitting.** Anything fitted on numbers (scaling, thresholds, feature choices) uses training
  rows only. `fit_scaler()` does this, and a test proves that test rows cannot change it.
- **Fixed seed.** Running the split again gives the same split, whatever order the people are read in.

Output in `data/interim/7_split/`:
- `people.csv` — **the source of truth**: one row per person, with dataset, group, `split` and `fold`;
- `samples.csv` — every sample with its person's split and fold (join key `sample_id`);
- `sets.csv` — every recording with its person's split and fold (join key `set_id`);
- `scaler.json` — mean and std of every `rep_features` number, from training rows only;
- `report.md`.

`split.training_table(kind)` joins features, labels and split, filtered by the phase 5 rules:
- `rep_labelled` — rows with verified per-rep labels;
- `rep_unlabelled` — rows usable without a label;
- `set_score` — sets with a verified set-level score, learned per **set**.

### Result (2026-10-17): all leakage checks passed

| Dataset | People train / test | Samples train / test | Correct share train / test |
|---|---|---|---|
| UI-PRMD | 8 / 2 | 1600 / 400 | 50 % / 50 % |
| IntelliRehabDS | 25 / 5 | 2122 / 467 | 83 % / 79 % |
| KERAAL | 13 / 3 (one per group) | 526 / 223 | 34 % / 30 % |
| ExeCheck | 6 / 1 | 1200 / 200 | 50 % / 50 % |
| KIMORE | 63 / 15 (in every group) | 1616 / 374 | set score mean 37.6 / 37.1 |
| MobiPhysio | 0 / 45 | 0 / 333 | test only |

The checks (run every time, and tested):
- no person appears in two splits;
- no recording's samples are split up;
- every sample and recording has a split;
- MobiPhysio is test-only;
- test people have no fold, and every training person has one;
- every dataset and group of 3 or more people has test people;
- ExeCheck mirror copies sit with their originals.

**Known limits:**
- **KERAAL groups 2A and 3** are both healthy volunteers and may include the same people. The dataset
  gives no way to link them.
- **Phase 3 and 4 settings were chosen on all data.** They never used a quality label, so they cannot
  leak correct / incorrect or scores, but the cutter's accuracy numbers are in-sample.
- **Small datasets have few test people** (ExeCheck 1, UI-PRMD 2). Report test results per dataset, and
  use the folds for model choices.

---

## Add a reader (template for teammates)

1. Copy a simple reader (e.g. `readers/irds.py`) to `readers/<name>.py`.
2. Write `read(limit=None, log=None)` that **yields** `Recording` objects. Rules:
   - `subject` = `"<dataset>_<person id>"`, the same for every recording of that person (mirror copies too).
   - `joints` = `[frames, joints, 3]`; use NaN for missing values, never 0.
   - Put the joint names in `skeletons.py` if the skeleton is new, and its 13-joint list in `TO_COMMON_13`.
   - Call `log.warn("...")` for every problem in the data instead of crashing.
3. Add it to `READERS` in `readers/__init__.py` and its axes to `AXES` in `map.py`
   (measure them: which way are up, the person's left and the toes?).
4. Run `python -m data_pipeline.read <name> --limit 5` and `python -m data_pipeline.map <name>`,
   then look at both `skeleton_check.png` pictures and the checks in the phase 2 report.

## Tests

```bash
python data_pipeline/tests/test_readers.py
python data_pipeline/tests/test_map.py
python data_pipeline/tests/test_clean.py
python data_pipeline/tests/test_cut_reps.py
python data_pipeline/tests/test_labels.py
python data_pipeline/tests/test_features.py
python data_pipeline/tests/test_split.py
```

Small made-up inputs check the tricky parts:
- **phases 1–2:** rotation order, commas vs spaces, UTF-16 vs UTF-8, zero padding, two people in one
  Kinect frame, the last KIMORE take, mirror detection, axes and units;
- **phase 3:** the One-Euro filter equals the app's, spikes vs real movement, left/right swaps,
  upside-down and wrong-size bodies vs people lying down, resampling with real times;
- **phase 4:** five bumps = five reps, shallow reps kept and wiggles not, a movement that never comes back
  is not a rep, squats cut by the hips despite an arm setup, every view cut at the same frames.
  Pelvis cuts are `uncertain`; a file with several reps becomes `multi_rep_file`.
- **phase 5:**
  - annotators who disagree give an empty label, with both answers kept;
  - Incomplete is its own class, not "incorrect";
  - IRDS code 3 stays empty;
  - KERAAL codes are decoded only where the guide is clear;
  - set scores keep scope `set`;
  - multi-rep files and uncertain cuts are never per-rep training rows.
- **phase 6:**
  - the joint angle and trunk tilt equal the app's own functions;
  - known poses give known angles;
  - a limb pointing at the camera makes its angle unreliable;
  - an unknown limb gives unknown reliability;
  - the summaries are the app's kind of measures;
  - views are matched to the app's camera.
- **phase 7:**
  - about a fifth of every group is test;
  - the split is the same every time and in any order;
  - MobiPhysio is test-only;
  - the checks catch a person in two splits;
  - the scaler never sees test rows.

Other tests read real files (skipped if a dataset is missing). For example:
- feet must stay still in UI-PRMD squats;
- mirror copies keep the same person;
- the mapped data must pass the mirror and side tests;
- the KERAAL chair recording must be flagged;
- the cutter must match the authors' UI-PRMD cuts;
- all raw labels are identical to phase 1, and no repetition has a score;
- the features hold no label column, cover every sample and view, and deep squats seen from the side
  bend the knee below 100°;
- the real split passes every leakage check, ExeCheck mirror copies sit with their originals, and the
  training tables keep only the rows the phase 5 rules allow.
