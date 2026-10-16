# 07 — Readers for the video datasets

KERAAL, MobiPhysio and QEVD give us **videos**. To get skeletons we run **MediaPipe ourselves** — the same
model as the app — so these skeletons look exactly like what the app will see. This page explains the
MediaPipe runner (`video_pose.py`) and the three readers that use it.

```
video file --video_pose.pose_from_video()--> 33 points per frame (cached .npz)
           --reader--> Recording (+ labels from XML / CSV / JSON)
```

---

## `readers/video_pose.py` — MediaPipe on a video file, with a cache

@file data_pipeline/readers/video_pose.py

### Lines 1–6 — docstring
@code data_pipeline/readers/video_pose.py 1-6

- **3–5** — same model file as the app; results are **cached**: each video is processed once, later runs
  load the saved result in a fraction of a second.

### Lines 7–20 — imports, quiet logs, model folder
@code data_pipeline/readers/video_pose.py 7-20

- **12–13** — hide TensorFlow's technical messages (must happen before `cv2`/MediaPipe are imported —
  that is why the imports below carry `# noqa: E402`, "import not at the top on purpose").
- **18** — `INTERIM` (where the cache lives) and `ROOT` (the project folder).
- **20** — the app's model folder: `prototype/models/`.

### Lines 23–30 — the function and the cache check
@code data_pipeline/readers/video_pose.py 23-30

- **24–26** — what it returns: points (fractions of the image + rough depth), visibility, **world**
  landmarks (MediaPipe's 3D estimate in metres, centred on the hips), the frame numbers used, the fps, and
  the video size. `stride=2` uses every 2nd frame.
- **27** — the cache file: e.g. `data/interim/_pose_cache/keraal/<video>_full_s1.npz`.
- **28–30** — already done → load it and return a normal dict.

### Lines 32–43 — load MediaPipe and set it up
@code data_pipeline/readers/video_pose.py 32-43

- **32–34** — import MediaPipe only when a video really has to be processed.
- **36–38** — the model file, with a clear message if it is missing.
- **39–43** — the same options as the app (page 01): VIDEO mode, one person, 0.5 confidence levels.

### Lines 44–48 — open the video
@code data_pipeline/readers/video_pose.py 44-48

- **44–46** — open the file; its fps (30 if unknown) and its size in pixels.
- **47** — a "no person" frame: 33 × 3 NaN.
- **48** — lists to fill.

### Lines 49–69 — the frame loop
@code data_pipeline/readers/video_pose.py 49-69

- **49** — create the landmarker; `with` frees it at the end.
- **51** — `cap.grab()` moves to the next frame without fully decoding it (cheap); the loop ends at the end
  of the file.
- **52–55** — only every `stride`-th frame is decoded (`retrieve`) and analysed.
- **56** — BGR → RGB, wrapped in a MediaPipe image.
- **57** — run MediaPipe; the timestamp in ms comes from the frame number and the fps.
- **58–62** — person found: the 33 points (x, y, z), the visibility, the world points.
- **63–66** — nobody: NaN rows, so every frame keeps its place in time.
- **67** — remember which video frame this row is.
- **69** — close the video.

### Lines 70–80 — build the result and save the cache
@code data_pipeline/readers/video_pose.py 70-80

- **70–77** — numpy arrays (float32 for points, int32 for indices), and the effective fps
  (`video_fps / stride`).
- **78–79** — create the cache folder and save compressed (`savez_compressed`).
- **80** — return the dict.

---

## `readers/keraal.py` — KERAAL (dataset 03)

@file data_pipeline/readers/keraal.py

### Lines 1–20 — docstring
@code data_pipeline/readers/keraal.py 1-20

- **3–9** — **why we run our own MediaPipe**: the authors' BlazePose files do not line up with the videos we
  have (found in phase 2 by drawing them on the frames: squeezed sideways 65–97 % and shifted up to 19 %,
  differently per video). That would ruin every arm angle. `source="authors"` still reads their files.
- **11–18** — the two kinds of labels: XML files from **two annotators** (groups 1A/2A; A saved UTF-16,
  B UTF-8), and labels inside the file name (group 3: `C` or `E2B3`).
- **16** — how the doctor's words become `correct`: Correct → 1; Incorrect or Incomplete → 0;
  Motionless or annotators disagree → None.

### Lines 21–36 — imports and tables
@code data_pipeline/readers/keraal.py 21-36

- **24** — Python's XML reader (`ET`).
- **26** — OpenCV, to read the video size.
- **32** — the MediaPipe runner above.
- **34** — exercise codes → names. **35** — the three groups.
- **36** — the evaluation word → correct (see line 16).

### Lines 39–54 — `read_blazepose()`: the authors' JSON (kept for comparison)
@code data_pipeline/readers/keraal.py 39-54

- **42–44** — the file holds `{"positions": {"1.0": {"Nose": [x, y, z], ...}, ...}}`; empty → None.
- **45–47** — frame keys sorted as numbers; an array of NaN for all frames.
- **48–53** — fill each frame; joint names are matched in lower case to MediaPipe's names (KERAAL writes
  `Left_shoulder`, MediaPipe `left_shoulder`).

### Lines 57–62 — `_time()`
@code data_pipeline/readers/keraal.py 57-62

- **57–62** — a time in seconds, or None if broken: two of annotator B's files have `end="tart:"` (a typo).

### Lines 65–81 — `read_anvil()`: one annotator's XML
@code data_pipeline/readers/keraal.py 65-81

- **67** — give the parser the **raw bytes**: it reads the encoding from the file itself (UTF-16 with a
  byte-order mark, or UTF-8). Decoding it ourselves broke half of the files on the first try.
- **68** — what we collect.
- **69–71** — every "track" (Global evaluation, Global error, Temporal error) and every element in it.
- **72** — its attributes as a dict, names in lower case (`bodyPart` → `bodypart`).
- **73–74** — start and end times; count broken ones.
- **75–76** — the overall evaluation word.
- **77–80** — errors: type (`Error1`…), body part (`BothArms`, `Spine`…), severity (`SmallError`,
  `LargeError`) and time span — saved in the global or the temporal list.

### Lines 84–100 — `labels_from_annotators()`: combine A and B
@code data_pipeline/readers/keraal.py 84-100

- **85** — each annotator's evaluation word.
- **86–88** — turn the words into 1 / 0 / None; if every annotator gives the same value they **agree**.
- **89–90** — disagreement → warning (this happened in 62 of ~300 recordings).
- **91–92** — the first global error, and the set of error types named by the annotators.
- **93–100** — the labels: correct, agreement, the words, the error type and body part (only if the
  recording is incorrect and both name the same type), all error time spans, and the full annotations.

### Lines 103–112 — `video_info()`
@code data_pipeline/readers/keraal.py 103-112

- **104–105** — fps, width and height of a group's video. Width and height are **needed**: MediaPipe's x and
  y are fractions of the width and the height, so angles are only correct after scaling them back.
- **106–112** — find the video by name, read the three values, default 10 fps.

### Lines 115–130 — `read()`: every group, every video
@code data_pipeline/readers/keraal.py 115-130

- **119–123** — the three groups; a missing group → warning.
- **125** — the anonymised videos of the group (`*-Anon-*`).
- **127** — `G1A-Anon-CTK-R1-Brest-022` → parts `[G1A, BP, CTK, R1, Brest, 022]` (we put `BP` back so the
  names match the label files).
- **128** — exercise, person code, clinic.
- **129–130** — the group's fps and size, read from its first video only (same camera for the whole group).

### Lines 131–149 — skeleton source and meta
@code data_pipeline/readers/keraal.py 131-149

- **132–137** — default: our MediaPipe on the video (from the cache), with visibility, world points and
  frame numbers.
- **138–144** — `source="authors"`: their JSON instead (missing or empty → skip).
- **145–149** — group, clinic, video size, which pose model, the axes, the source.

### Lines 150–156 — group 3 labels from the file name
@code data_pipeline/readers/keraal.py 150-156

- **151** — `...-E2B3-4` → label `E2B3`, recording `4`.
- **152** — `P1T1` = person 1, trial 1 → subject `keraal_G3_P1` (all trials of a person = one person).
- **154–156** — `C` → correct; `E2B3` → incorrect, `Error2`, `Bodypart3`; keep the raw label.

### Lines 157–175 — groups 1A / 2A labels from the two annotators
@code data_pipeline/readers/keraal.py 157-175

- **159** — the person is code + clinic (`R1_Brest`): `S1` exists in both Brest and Roscoff and they are
  different people.
- **161–171** — read annotator A's and B's file if present; a broken XML or a broken time → warning.
- **172–175** — no file → warning; otherwise combine them.

### Lines 176–188 — the Recording
@code data_pipeline/readers/keraal.py 176-188

- **176–178** — more than 20 % of frames without a skeleton → warning.
- **179–183** — the Recording: MediaPipe skeleton in image fractions, 10 fps, a whole set (cut into reps in
  phase 4), labels, meta and extras.
- **187–188** — finish the progress line.

---

## `readers/mobiphysio.py` — MobiPhysio (dataset 06)

@file data_pipeline/readers/mobiphysio.py

### Lines 1–7 — docstring
@code data_pipeline/readers/mobiphysio.py 1-7

- **1** — **test data only** (never used for training, so the final test stays fair).
- **4–5** — the scores file has 3 rows per video; we keep the numbers but **not the judges' names**.

### Lines 8–23 — imports and code tables
@code data_pipeline/readers/mobiphysio.py 8-23

- **18–20** — `E01`…`E09` → exercise names. **21** — camera angles. **22–23** — the 7 recording conditions.

### Lines 26–30 — `_num()`
@code data_pipeline/readers/mobiphysio.py 26-30

- **26–30** — a number, or None for an empty cell.

### Lines 33–50 — `read_scores()`
@code data_pipeline/readers/mobiphysio.py 33-50

- **36–37** — read the CSV (`utf-8-sig` removes an invisible marker some Excel files start with).
- **38** — skip the 2 header rows.
- **41–44** — a row with a video name starts a new video: the average score is in the last column (or the
  one before).
- **45–49** — every row (the 1st and the next two) is one judge: 4 primary factors, 3 control factors,
  total, score out of 100.
- **50** — `{video name: {"score": ..., "judges": [...]}}`.

### Lines 53–74 — `read()`: scores, then each video
@code data_pipeline/readers/mobiphysio.py 53-74

- **56–59** — find and read the scores file (its name ends with a space before `.csv`).
- **60–61** — every downloaded video (or only the first `limit`).
- **62–66** — `E01_P02_AF_VFL_GM` → its 5 parts.
- **67–68** — progress line; MediaPipe (from the cache after the first run).
- **69–71** — warn if MediaPipe found nobody in more than 20 % of frames.
- **72–74** — the video's scores; none → warning (scores only exist for people P01–P24).

### Lines 75–90 — the Recording
@code data_pipeline/readers/mobiphysio.py 75-90

- **76–78** — subject `mobiphysio_P02`; MediaPipe skeleton; the video's real fps; segmented unknown.
- **79–80** — no correct/incorrect label, a score out of 100 and the three judges' numbers.
- **81–86** — exercise code, camera angle, condition, gender, video size, model, **test_only**, axes, source.
- **87** — visibility, world points, frame numbers.

---

## `readers/qevd.py` — QEVD-FIT-COACH (dataset 07)

@file data_pipeline/readers/qevd.py

### Lines 1–6 — docstring
@code data_pipeline/readers/qevd.py 1-6

- **3–5** — the Kaggle copy has videos and exercise times but **no coach comments**; slow (100 long
  videos), so it is not in the default run.

### Lines 7–15 — imports
@code data_pipeline/readers/qevd.py 7-15

- **9** — `json` for the labels file.

### Lines 18–35 — `read()`: every workout video
@code data_pipeline/readers/qevd.py 18-35

- **18** — `stride=2` by default (~11 fps instead of 22: half the work).
- **20–22** — the dataset folder and its JSON list (one entry per video), cut to `limit`.
- **24–27** — the video file; missing → warning.
- **29** — MediaPipe (cached).
- **30–31** — the workout's exercises with their start and end seconds, zipped together.
- **32** — the per-frame time file, if present.
- **33–35** — extras; the real time of each frame we used (only if the time file covers all frames).

### Lines 36–47 — the Recording
@code data_pipeline/readers/qevd.py 36-47

- **37** — the people in QEVD are not identified, so each video is its own "subject".
- **38–40** — exercise "workout" (several exercises), a whole set, the segments as labels.
- **41–44** — number of exercises, stride, model, a note about subjects, axes, source.

---

## Summary
- `pose_from_video()` runs the app's MediaPipe model on a video once and caches the result.
- KERAAL: our MediaPipe replaces the authors' misaligned BlazePose; labels come from two annotators' XML
  (UTF-16 / UTF-8, read from raw bytes) or from group 3's file names; disagreement → unknown.
- MobiPhysio: physio scores from the CSV (3 judges, names dropped); test only.
- QEVD: exercise segments as labels; each video is its own subject.
