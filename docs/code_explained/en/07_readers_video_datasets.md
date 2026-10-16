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

**File:** [`data_pipeline/readers/video_pose.py`](../../../data_pipeline/readers/video_pose.py) — 80 lines

### Lines 1–6 — docstring

```python
"""Run MediaPipe Pose on a video file (for MobiPhysio and QEVD, which only have videos).

Uses the same model file as the app (prototype/models/pose_landmarker_<model>.task), so the
skeletons look exactly like what the app produces. Results are cached in
data/interim/_pose_cache/<dataset>/ so every video is processed only once.
"""
```

- **3–5** — same model file as the app; results are **cached**: each video is processed once, later runs
  load the saved result in a fraction of a second.

### Lines 7–20 — imports, quiet logs, model folder

```python
from __future__ import annotations

import os
from pathlib import Path

for _var, _value in (("TF_CPP_MIN_LOG_LEVEL", "2"), ("GLOG_minloglevel", "2")):
    os.environ.setdefault(_var, _value)

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from ..recording import INTERIM, ROOT  # noqa: E402

MODEL_DIR = ROOT / "prototype" / "models"
```

- **12–13** — hide TensorFlow's technical messages (must happen before `cv2`/MediaPipe are imported —
  that is why the imports below carry `# noqa: E402`, "import not at the top on purpose").
- **18** — `INTERIM` (where the cache lives) and `ROOT` (the project folder).
- **20** — the app's model folder: `prototype/models/`.

### Lines 23–30 — the function and the cache check

```python
def pose_from_video(video: Path, dataset: str, model: str = "full", stride: int = 1) -> dict:
    """-> {joints [T,33,3] (x, y fraction of the image, z depth), visibility [T,33],
           world [T,33,3] (metres, hip-centred), frame_index [T], fps, video_fps, width, height}.
    stride=2 keeps every 2nd frame (twice as fast)."""
    cache = INTERIM / "_pose_cache" / dataset / f"{video.stem}_{model}_s{stride}.npz"
    if cache.exists():
        with np.load(cache) as z:
            return {k: z[k] for k in z.files}
```

- **24–26** — what it returns: points (fractions of the image + rough depth), visibility, **world**
  landmarks (MediaPipe's 3D estimate in metres, centred on the hips), the frame numbers used, the fps, and
  the video size. `stride=2` uses every 2nd frame.
- **27** — the cache file: e.g. `data/interim/_pose_cache/keraal/<video>_full_s1.npz`.
- **28–30** — already done → load it and return a normal dict.

### Lines 32–43 — load MediaPipe and set it up

```python
    import mediapipe as mp
    from mediapipe.tasks import python as mp_tasks
    from mediapipe.tasks.python import vision

    model_path = MODEL_DIR / f"pose_landmarker_{model}.task"
    if not model_path.exists():
        raise FileNotFoundError(f"{model_path} not found. Run:  python prototype/download_model.py {model}")
    options = vision.PoseLandmarkerOptions(
        base_options=mp_tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1,
        min_pose_detection_confidence=0.5, min_pose_presence_confidence=0.5, min_tracking_confidence=0.5,
    )
```

- **32–34** — import MediaPipe only when a video really has to be processed.
- **36–38** — the model file, with a clear message if it is missing.
- **39–43** — the same options as the app (page 01): VIDEO mode, one person, 0.5 confidence levels.

### Lines 44–48 — open the video

```python
    cap = cv2.VideoCapture(str(video))
    video_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    nan3 = np.full((33, 3), np.nan, dtype=np.float32)
    joints, vis, world, index = [], [], [], []
```

- **44–46** — open the file; its fps (30 if unknown) and its size in pixels.
- **47** — a "no person" frame: 33 × 3 NaN.
- **48** — lists to fill.

### Lines 49–69 — the frame loop

```python
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        i = 0
        while cap.grab():                                   # grab = decode cheaply; retrieve only kept frames
            if i % stride == 0:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                res = landmarker.detect_for_video(image, int(round(i * 1000.0 / video_fps)))
                if res.pose_landmarks:
                    lms, wl = res.pose_landmarks[0], res.pose_world_landmarks[0]
                    joints.append([[p.x, p.y, p.z] for p in lms])
                    vis.append([p.visibility if p.visibility is not None else np.nan for p in lms])
                    world.append([[p.x, p.y, p.z] for p in wl])
                else:
                    joints.append(nan3)
                    vis.append(np.full(33, np.nan))
                    world.append(nan3)
                index.append(i)
            i += 1
    cap.release()
```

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

```python
    out = {
        "joints": np.array(joints, dtype=np.float32).reshape(-1, 33, 3),
        "visibility": np.array(vis, dtype=np.float32).reshape(-1, 33),
        "world": np.array(world, dtype=np.float32).reshape(-1, 33, 3),
        "frame_index": np.array(index, dtype=np.int32),
        "fps": np.float32(video_fps / stride), "video_fps": np.float32(video_fps),
        "width": np.int32(width), "height": np.int32(height),
    }
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **out)
    return out
```

- **70–77** — numpy arrays (float32 for points, int32 for indices), and the effective fps
  (`video_fps / stride`).
- **78–79** — create the cache folder and save compressed (`savez_compressed`).
- **80** — return the dict.

---

## `readers/keraal.py` — KERAAL (dataset 03)

**File:** [`data_pipeline/readers/keraal.py`](../../../data_pipeline/readers/keraal.py) — 188 lines

### Lines 1–20 — docstring

```python
"""KERAAL reader (dataset 03): BlazePose (= MediaPipe) skeletons of low-back-pain exercises.

SKELETONS: we run OUR OWN MediaPipe (same model as the app) on the KERAAL videos.
The authors' blazepose/ JSON files do NOT line up with the videos we have: checked in phase 2
by drawing them on the video frames and by comparing with our MediaPipe on 6 videos - the
vertical position matches (slope 1.0) but the horizontal one is squeezed to 65-97% and shifted
by up to 19% of the image, differently in every video. That would ruin every arm angle.
Our run also has visibility values and recovers the 2 recordings whose JSON files are empty.
Use source="authors" to read their JSON files anyway (e.g. to compare).

Labels:
  - group1A (patients) + group2A (healthy): two annotators, XML files (.anvil).
    Annotator A saved UTF-16, annotator B UTF-8 -> we give the parser the raw bytes so it
    detects the encoding itself.
    Global evaluation: Correct / Incorrect / Incomplete / Motionless.
    correct = 1 (Correct), 0 (Incorrect or Incomplete), None (Motionless or annotators disagree).
  - group3 (healthy people making errors on purpose): label in the file name,
    "C" = correct, "E2B3" = error type 2 on body part 3.
Frames: one JSON key per video frame ("1.0", "2.0", ...); the videos are 10 fps.
"""
```

- **3–9** — **why we run our own MediaPipe**: the authors' BlazePose files do not line up with the videos we
  have (found in phase 2 by drawing them on the frames: squeezed sideways 65–97 % and shifted up to 19 %,
  differently per video). That would ruin every arm angle. `source="authors"` still reads their files.
- **11–18** — the two kinds of labels: XML files from **two annotators** (groups 1A/2A; A saved UTF-16,
  B UTF-8), and labels inside the file name (group 3: `C` or `E2B3`).
- **16** — how the doctor's words become `correct`: Correct → 1; Incorrect or Incomplete → 0;
  Motionless or annotators disagree → None.

### Lines 21–36 — imports and tables

```python
from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import cv2
import numpy as np

from ..recording import Recording
from ..skeletons import MEDIAPIPE_33
from .common import Log, raw_dir
from .video_pose import pose_from_video

EXERCISES = {"CTK": "hiding_face", "ELK": "flank_stretch", "RTK": "torso_rotation"}
GROUPS = {"group1A": "patients_labelled", "group2A": "healthy_labelled", "group3": "healthy_errors_on_purpose"}
EVAL_TO_CORRECT = {"Correct": 1, "Incorrect": 0, "Incomplete": 0, "Motionless": None}
```

- **24** — Python's XML reader (`ET`).
- **26** — OpenCV, to read the video size.
- **32** — the MediaPipe runner above.
- **34** — exercise codes → names. **35** — the three groups.
- **36** — the evaluation word → correct (see line 16).

### Lines 39–54 — `read_blazepose()`: the authors' JSON (kept for comparison)

```python
def read_blazepose(path) -> np.ndarray | None:
    """-> [frames, 33, 3] in MediaPipe order (x, y = fraction of the image, z = relative depth).
    None if the file has no frames (2 files in group1A: BlazePose found nobody)."""
    frames = json.loads(path.read_text())["positions"]
    if not frames:
        return None
    keys = sorted(frames, key=float)
    n = int(float(keys[-1]))
    out = np.full((n, 33, 3), np.nan, dtype=np.float32)
    for k in keys:
        pts = frames[k]
        if not pts:
            continue
        lower = {name.lower(): xyz for name, xyz in pts.items()}
        out[int(float(k)) - 1] = [lower.get(name, (np.nan,) * 3) for name in MEDIAPIPE_33]
    return out
```

- **42–44** — the file holds `{"positions": {"1.0": {"Nose": [x, y, z], ...}, ...}}`; empty → None.
- **45–47** — frame keys sorted as numbers; an array of NaN for all frames.
- **48–53** — fill each frame; joint names are matched in lower case to MediaPipe's names (KERAAL writes
  `Left_shoulder`, MediaPipe `left_shoulder`).

### Lines 57–62 — `_time()`

```python
def _time(text):
    """Seconds, or None for broken values (2 files of annotator B have end="tart:")."""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None
```

- **57–62** — a time in seconds, or None if broken: two of annotator B's files have `end="tart:"` (a typo).

### Lines 65–81 — `read_anvil()`: one annotator's XML

```python
def read_anvil(path) -> dict:
    """One annotator's XML -> {evaluation, global_errors[], temporal_errors[], bad_times}."""
    root = ET.fromstring(path.read_bytes())       # bytes: the parser reads the encoding itself
    out = {"evaluation": None, "global_errors": [], "temporal_errors": [], "bad_times": 0}
    for track in root.iter("track"):
        name = track.get("name")
        for el in track.iter("el"):
            attrs = {a.get("name").lower(): a.text for a in el.iter("attribute")}
            span = {"start_s": _time(el.get("start")), "end_s": _time(el.get("end"))}
            out["bad_times"] += (span["start_s"] is None) + (span["end_s"] is None)
            if name == "Global evaluation":
                out["evaluation"] = attrs.get("evaluation")
            elif name in ("Global error", "Temporal error"):
                err = {"error_type": attrs.get("type"), "body_part": attrs.get("bodypart"),
                       "severity": attrs.get("evaluation"), **span}
                out["global_errors" if name == "Global error" else "temporal_errors"].append(err)
    return out
```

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

```python
def labels_from_annotators(ann: dict, log: Log, rec: str) -> dict:
    evals = {a: d["evaluation"] for a, d in ann.items()}
    votes = {EVAL_TO_CORRECT.get(e) for e in evals.values()}
    agree = len(votes) == 1
    correct = votes.pop() if agree else None
    if not agree:
        log.warn(f"{rec}: annotators disagree {evals} -> correct=None")
    first = next((d["global_errors"][0] for d in ann.values() if d["global_errors"]), {})
    types = {d["global_errors"][0]["error_type"] for d in ann.values() if d["global_errors"]}
    return {
        "correct": correct, "annotators_agree": agree, "evaluations": evals,
        # error type / body part only when the annotators name the same error type
        "error_type": first.get("error_type") if len(types) == 1 and correct == 0 else None,
        "body_part": first.get("body_part") if len(types) == 1 and correct == 0 else None,
        "error_spans": [[e["start_s"], e["end_s"]] for d in ann.values() for e in d["temporal_errors"]],
        "annotators": ann,
    }
```

- **85** — each annotator's evaluation word.
- **86–88** — turn the words into 1 / 0 / None; if every annotator gives the same value they **agree**.
- **89–90** — disagreement → warning (this happened in 62 of ~300 recordings).
- **91–92** — the first global error, and the set of error types named by the annotators.
- **93–100** — the labels: correct, agreement, the words, the error type and body part (only if the
  recording is incorrect and both name the same type), all error time spans, and the full annotations.

### Lines 103–112 — `video_info()`

```python
def video_info(video_dir, stem_tail: str) -> tuple[float, int | None, int | None]:
    """fps, width, height of the matching video. Width/height are needed later: x and y are
    fractions of the image, so angles are only right after scaling x by width and y by height."""
    matches = list(video_dir.glob(f"*{stem_tail}.*")) if video_dir.exists() else []
    if not matches:
        return 10.0, None, None
    cap = cv2.VideoCapture(str(matches[0]))
    fps, w, h = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    cap.release()
    return (float(fps) if fps and fps > 0 else 10.0), int(w) or None, int(h) or None
```

- **104–105** — fps, width and height of a group's video. Width and height are **needed**: MediaPipe's x and
  y are fractions of the width and the height, so angles are only correct after scaling them back.
- **106–112** — find the video by name, read the three values, default 10 fps.

### Lines 115–130 — `read()`: every group, every video

```python
def read(limit: int | None = None, log: Log | None = None, source: str = "mediapipe"):
    log = log or Log("keraal")
    root = raw_dir("03_KERAAL")
    count = 0
    for group in GROUPS:
        gdir = root / group
        if not gdir.exists():
            log.warn(f"{group} not downloaded")
            continue
        fps = width = height = None
        videos = sorted((gdir / "videos").glob("*-Anon-*.*"))
        for n_vid, video in enumerate(videos, 1):
            parts = video.stem.replace("-Anon-", "-BP-").split("-")   # G1A-BP-CTK-R1-Brest-022 / G3-BP-CTK-P1T1-Unknown-E2B3-4
            ex, person, clinic = parts[2], parts[3], parts[4]
            if fps is None:                            # same camera setup for the whole group
                fps, width, height = video_info(gdir / "videos", "-".join(parts[2:]))
```

- **119–123** — the three groups; a missing group → warning.
- **125** — the anonymised videos of the group (`*-Anon-*`).
- **127** — `G1A-Anon-CTK-R1-Brest-022` → parts `[G1A, BP, CTK, R1, Brest, 022]` (we put `BP` back so the
  names match the label files).
- **128** — exercise, person code, clinic.
- **129–130** — the group's fps and size, read from its first video only (same camera for the whole group).

### Lines 131–149 — skeleton source and meta

```python
            extra = {}
            if source == "mediapipe":
                print(f"\r    MediaPipe {group} {n_vid}/{len(videos)}  {video.name:40s}", end="", flush=True)
                pose = pose_from_video(video, "keraal")
                joints = pose["joints"]
                extra = {"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]}
                skel_source = f"{group}/videos/{video.name} (our MediaPipe)"
            else:
                path = gdir / "blazepose" / ("-".join(parts) + ".json")
                joints = read_blazepose(path) if path.exists() else None
                if joints is None:
                    log.warn(f"{path.name}: BlazePose file missing or empty, skipped")
                    continue
                skel_source = f"{group}/blazepose/{path.name} (authors, misaligned in x)"
            meta = {"group": group, "group_type": GROUPS[group], "clinic": clinic,
                    "width": width, "height": height, "pose_model": "mediapipe_full" if source == "mediapipe"
                    else "authors_blazepose",
                    "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                    "source": skel_source}
```

- **132–137** — default: our MediaPipe on the video (from the cache), with visibility, world points and
  frame numbers.
- **138–144** — `source="authors"`: their JSON instead (missing or empty → skip).
- **145–149** — group, clinic, video size, which pose model, the axes, the source.

### Lines 150–156 — group 3 labels from the file name

```python
            if group == "group3":
                label, rec_no = parts[5], parts[6]
                subject = f"keraal_G3_{person[:2]}"    # P1T1 = person 1, trial 1
                meta.update(trial=person[2:], recording=int(rec_no))
                labels = ({"correct": 1} if label == "C" else
                          {"correct": 0, "error_type": f"Error{label[1]}", "body_part": f"Bodypart{label[3]}"})
                labels["label_raw"] = label
```

- **151** — `...-E2B3-4` → label `E2B3`, recording `4`.
- **152** — `P1T1` = person 1, trial 1 → subject `keraal_G3_P1` (all trials of a person = one person).
- **154–156** — `C` → correct; `E2B3` → incorrect, `Error2`, `Bodypart3`; keep the raw label.

### Lines 157–175 — groups 1A / 2A labels from the two annotators

```python
            else:
                rec_no = parts[5]
                subject = f"keraal_{person}_{clinic}"
                meta["recording"] = int(rec_no)
                ann = {}
                for who in ("A", "B"):
                    f = gdir / f"annotator{who}" / f"{parts[0]}-{ex}-{person}-{clinic}-{rec_no}.anvil"
                    if f.exists():
                        try:
                            ann[who] = read_anvil(f)
                        except ET.ParseError as e:
                            log.warn(f"{f.name}: cannot parse annotation ({e})")
                            continue
                        if ann[who].pop("bad_times"):
                            log.warn(f"annotator{who}/{f.name}: a start/end time is not a number, stored as None")
                stem = "-".join(parts)
                if not ann:
                    log.warn(f"{stem}: no annotation file")
                labels = labels_from_annotators(ann, log, stem) if ann else {"correct": None}
```

- **159** — the person is code + clinic (`R1_Brest`): `S1` exists in both Brest and Roscoff and they are
  different people.
- **161–171** — read annotator A's and B's file if present; a broken XML or a broken time → warning.
- **172–175** — no file → warning; otherwise combine them.

### Lines 176–188 — the Recording

```python
            missing = np.isnan(joints[:, 0, 0]).mean()
            if missing > 0.2:
                log.warn(f"{video.name}: {missing:.0%} of frames have no skeleton")
            yield Recording(
                rec_id=f"keraal/{'-'.join(parts).replace('-BP-', '-')}", dataset="keraal", subject=subject,
                exercise=EXERCISES.get(ex, ex), skeleton="mediapipe_33", joints=joints,
                units="normalized", fps=fps, segmented=False, labels=labels, meta=meta, extra=extra,
            )
            count += 1
            if limit and count >= limit:
                return
        if source == "mediapipe" and videos:
            print()
```

- **176–178** — more than 20 % of frames without a skeleton → warning.
- **179–183** — the Recording: MediaPipe skeleton in image fractions, 10 fps, a whole set (cut into reps in
  phase 4), labels, meta and extras.
- **187–188** — finish the progress line.

---

## `readers/mobiphysio.py` — MobiPhysio (dataset 06)

**File:** [`data_pipeline/readers/mobiphysio.py`](../../../data_pipeline/readers/mobiphysio.py) — 90 lines

### Lines 1–7 — docstring

```python
"""MobiPhysio reader (dataset 06): phone videos + physiotherapist scores. TEST data only.

No skeletons in the dataset, so we run MediaPipe ourselves (video_pose.py, cached).
Scores file: 3 rows per video (one per physiotherapist); the average (0-100) is on the
first row. We keep the judges' numbers but not their names.
File name: E01_P02_AF_VFL_GM = exercise, person, camera angle, variation, gender.
"""
```

- **1** — **test data only** (never used for training, so the final test stays fair).
- **4–5** — the scores file has 3 rows per video; we keep the numbers but **not the judges' names**.

### Lines 8–23 — imports and code tables

```python
from __future__ import annotations

import csv

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir
from .video_pose import pose_from_video

EXERCISES = {"E01": "abduction", "E02": "adduction", "E03": "lateral_rotation", "E04": "medial_rotation",
             "E05": "circumduction", "E06": "wrist_extension", "E07": "hip_joint_flexion",
             "E08": "both_leg_flexion", "E09": "back_extension"}
ANGLES = {"AF": "front", "AL": "left", "AR": "right"}
VARIATIONS = {"VFL": "full_light", "VML": "medium_light", "VLL": "low_light", "VLJ": "low_jitter",
              "VHJ": "high_jitter", "VO": "occlusion", "VLR": "low_resolution"}
```

- **18–20** — `E01`…`E09` → exercise names. **21** — camera angles. **22–23** — the 7 recording conditions.

### Lines 26–30 — `_num()`

```python
def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None
```

- **26–30** — a number, or None for an empty cell.

### Lines 33–50 — `read_scores()`

```python
def read_scores(path) -> dict:
    """-> {video name: {"score": average 0-100, "judges": [{primary, control, total, score_100}, ...]}}"""
    scores, current = {}, None
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    for row in rows[2:]:                                    # 2 header rows
        if len(row) < 11:
            continue
        if row[0].strip():
            current = row[0].strip()
            avg = _num(row[12]) if len(row) > 12 and _num(row[12]) is not None else _num(row[11])
            scores[current] = {"score": avg, "judges": []}
        if current:
            scores[current]["judges"].append({
                "primary": [_num(x) for x in row[2:6]], "control": [_num(x) for x in row[6:9]],
                "total": _num(row[9]), "score_100": _num(row[10]),
            })
    return scores
```

- **36–37** — read the CSV (`utf-8-sig` removes an invisible marker some Excel files start with).
- **38** — skip the 2 header rows.
- **41–44** — a row with a video name starts a new video: the average score is in the last column (or the
  one before).
- **45–49** — every row (the 1st and the next two) is one judge: 4 primary factors, 3 control factors,
  total, score out of 100.
- **50** — `{video name: {"score": ..., "judges": [...]}}`.

### Lines 53–74 — `read()`: scores, then each video

```python
def read(limit: int | None = None, log: Log | None = None, model: str = "full"):
    log = log or Log("mobiphysio")
    root = raw_dir("06_MobiPhysio")
    score_files = sorted(root.glob("Physiotherapist Exercise Marking*.csv"))
    scores = read_scores(score_files[0]) if score_files else {}
    if not scores:
        log.warn("scores CSV not found or empty")
    videos = sorted((root / "videos").glob("*.mp4"))
    for n, video in enumerate(videos[:limit] if limit else videos, 1):
        parts = video.stem.split("_")
        if len(parts) != 5:
            log.warn(f"unexpected file name: {video.name}")
            continue
        ex, person, angle, variation, gender = parts
        print(f"\r    MediaPipe {n}/{len(videos)}  {video.name:32s}", end="", flush=True)
        pose = pose_from_video(video, "mobiphysio", model=model)
        missing = float(np.isnan(pose["joints"][:, 0, 0]).mean())
        if missing > 0.2:
            log.warn(f"{video.name}: no person found in {missing:.0%} of frames")
        sc = scores.get(video.stem)
        if sc is None:
            log.warn(f"{video.name}: no score in the CSV")
```

- **56–59** — find and read the scores file (its name ends with a space before `.csv`).
- **60–61** — every downloaded video (or only the first `limit`).
- **62–66** — `E01_P02_AF_VFL_GM` → its 5 parts.
- **67–68** — progress line; MediaPipe (from the cache after the first run).
- **69–71** — warn if MediaPipe found nobody in more than 20 % of frames.
- **72–74** — the video's scores; none → warning (scores only exist for people P01–P24).

### Lines 75–90 — the Recording

```python
        yield Recording(
            rec_id=f"mobiphysio/{video.stem}", dataset="mobiphysio", subject=f"mobiphysio_{person}",
            exercise=EXERCISES.get(ex, ex), skeleton="mediapipe_33", joints=pose["joints"],
            units="normalized", fps=float(pose["fps"]), segmented=None,
            labels={"correct": None, "score": sc["score"] if sc else None, "score_max": 100,
                    "judges": sc["judges"] if sc else []},
            meta={"exercise_code": ex, "camera": ANGLES.get(angle, angle),
                  "variation": VARIATIONS.get(variation, variation), "gender": {"GM": "M", "GF": "F"}.get(gender),
                  "width": int(pose["width"]), "height": int(pose["height"]), "pose_model": f"mediapipe_{model}",
                  "test_only": True,
                  "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                  "source": f"videos/{video.name}"},
            extra={"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]},
        )
    if videos:
        print()
```

- **76–78** — subject `mobiphysio_P02`; MediaPipe skeleton; the video's real fps; segmented unknown.
- **79–80** — no correct/incorrect label, a score out of 100 and the three judges' numbers.
- **81–86** — exercise code, camera angle, condition, gender, video size, model, **test_only**, axes, source.
- **87** — visibility, world points, frame numbers.

---

## `readers/qevd.py` — QEVD-FIT-COACH (dataset 07)

**File:** [`data_pipeline/readers/qevd.py`](../../../data_pipeline/readers/qevd.py) — 47 lines

### Lines 1–6 — docstring

```python
"""QEVD-FIT-COACH reader (dataset 07, Kaggle copy): home workout videos + exercise start/end times.

No skeletons and no coach comments in this copy. We run MediaPipe ourselves (cached).
SLOW: 100 videos x ~3.7 min. Default stride=2 (every 2nd frame, ~11 fps) halves the time.
Not part of the default run: use   python -m data_pipeline.read qevd [--limit 2]
"""
```

- **3–5** — the Kaggle copy has videos and exercise times but **no coach comments**; slow (100 long
  videos), so it is not in the default run.

### Lines 7–15 — imports

```python
from __future__ import annotations

import json

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir
from .video_pose import pose_from_video
```

- **9** — `json` for the labels file.

### Lines 18–35 — `read()`: every workout video

```python
def read(limit: int | None = None, log: Log | None = None, model: str = "full", stride: int = 2):
    log = log or Log("qevd")
    root = raw_dir("07_QEVD-FIT-COACH") / "QEVD-FIT-COACH-Competition-CVPR2025"
    entries = json.loads((root / "feedbacks_long_range.json").read_text(encoding="utf-8"))
    entries = entries[:limit] if limit else entries
    for n, e in enumerate(entries, 1):
        video = root / e["long_range_video_file"]
        if not video.exists():
            log.warn(f"{video.name}: video missing")
            continue
        print(f"\r    MediaPipe {n}/{len(entries)}  {video.name}", end="", flush=True)
        pose = pose_from_video(video, "qevd", model=model, stride=stride)
        segments = [{"exercise": x, "start_s": float(a), "end_s": float(b)}
                    for x, a, b in zip(e["exercises"], e["exercise_start_timestamps"], e["exercise_end_timestamps"])]
        times = np.load(root / e["video_timestamps"]) if (root / e["video_timestamps"]).exists() else None
        extra = {"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]}
        if times is not None and len(times) > pose["frame_index"].max():
            extra["time_s"] = times[pose["frame_index"]].astype(np.float32)
```

- **18** — `stride=2` by default (~11 fps instead of 22: half the work).
- **20–22** — the dataset folder and its JSON list (one entry per video), cut to `limit`.
- **24–27** — the video file; missing → warning.
- **29** — MediaPipe (cached).
- **30–31** — the workout's exercises with their start and end seconds, zipped together.
- **32** — the per-frame time file, if present.
- **33–35** — extras; the real time of each frame we used (only if the time file covers all frames).

### Lines 36–47 — the Recording

```python
        yield Recording(
            rec_id=f"qevd/{video.stem}", dataset="qevd", subject=f"qevd_{video.stem}",
            exercise="workout", skeleton="mediapipe_33", joints=pose["joints"],
            units="normalized", fps=float(pose["fps"]), segmented=False,
            labels={"correct": None, "segments": segments},
            meta={"n_exercises": len(segments), "stride": stride, "pose_model": f"mediapipe_{model}",
                  "subject_note": "the person in each video is not identified; one subject per video",
                  "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                  "source": e["long_range_video_file"]},
            extra=extra,
        )
    print()
```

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

---

*Matches the code on 2026-10-17.*
