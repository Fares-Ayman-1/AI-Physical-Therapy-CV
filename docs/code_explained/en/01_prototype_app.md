# 01 — Demo app (part 1): camera, MediaPipe, angles, drawing

The demo app lives in `prototype/`. This page explains the files that **start** the app, **talk to
the camera and MediaPipe**, do the **maths** (angles, smoothing) and **draw** on the screen.
Page 02 explains the exercise logic (counting reps, finding errors, scoring, feedback).

How one video frame travels through the app:

```
run_demo.py -> app.run()
   loop:  camera frame --pose.py--> 33 points (pixels) + visibility
          --tracker.py (page 02)--> smoothing (filters.py), angle (geometry.py), reps, errors
          --feedback.py (page 02)--> one message
          --overlay.py--> skeleton, numbers, bar, banner drawn on the frame -> window
```

---

## `run_demo.py` — the command you type

**File:** [`prototype/run_demo.py`](../../../prototype/run_demo.py) — 31 lines

### Lines 1–7 — the docstring

```python
"""
AI Physical Therapy - live demo.

    python run_demo.py                               # squat, webcam
    python run_demo.py --exercise shoulder_abduction --side right --voice
    python run_demo.py --source my_squats.mp4        # analyse a recorded video
"""
```

- **1–7** — Text between `"""` at the top of a file is the *docstring*: a description for humans.
  It shows three example commands: a squat on the webcam, shoulder abduction with the right side and
  voice, and a recorded video file.

### Lines 8–11 — imports

```python
import argparse

from pt_demo.app import run
from pt_demo.exercise import list_exercises
```

- **8** — `argparse` reads the words typed after `python run_demo.py` (primer 4.9).
- **10** — `run` is the main loop of the app, in `pt_demo/app.py`.
- **11** — `list_exercises` returns the exercise names found in `exercises/*.json`
  (`squat`, `shoulder_abduction`, `elbow_flexion`).

### Lines 14–27 — `main()`: the options

```python
def main():
    p = argparse.ArgumentParser(description="Camera-based rehab exercise coach (prototype).")
    p.add_argument("--exercise", default="squat", choices=list_exercises())
    p.add_argument("--source", default="0", help="webcam number (0, 1, ...) or a video file path")
    p.add_argument("--side", default="auto", choices=["auto", "left", "right"],
                   help="body side to measure; auto = the side the camera sees best")
    p.add_argument("--model", default="full", choices=["lite", "full", "heavy"],
                   help="MediaPipe model size: lite is fastest, heavy is most accurate")
    p.add_argument("--voice", action="store_true", help="speak the feedback (Windows voice)")
    p.add_argument("--mirror", action=argparse.BooleanOptionalAction, default=None,
                   help="mirror the picture (default: on for webcam, off for files)")
    p.add_argument("--save-video", metavar="OUT.mp4", help="also save the annotated video")
    p.add_argument("--no-window", action="store_true", help="process without showing a window")
    run(p.parse_args())
```

- **14** — define the function `main`.
- **15** — create the command-line reader with a description (shown by `--help`).
- **16** — `--exercise`: which exercise; default `squat`; `choices=` refuses any name that has no
  JSON file, so a typing mistake is caught at once.
- **17** — `--source`: `"0"` = the first webcam; any other text is treated as a video file path.
- **18–19** — `--side`: which body side to measure; `auto` lets the app pick the side the camera sees
  best (useful for side-view exercises like the squat).
- **20–21** — `--model`: MediaPipe size. `lite` is fastest (weak laptops), `heavy` most accurate.
- **22** — `--voice`: `store_true` means "if the word is present, the value is True".
- **23–24** — `--mirror` / `--no-mirror`: `BooleanOptionalAction` creates both words. Default `None`
  = "decide automatically" (mirror the webcam so it feels like a mirror; do not mirror files).
- **25** — `--save-video OUT.mp4`: also write the annotated video to a file.
- **26** — `--no-window`: process without opening a window (used for tests).
- **27** — `p.parse_args()` turns the typed words into an object (`args.exercise`, `args.source`, ...)
  and gives it to `run()`.

### Lines 30–31 — run `main()` only when started directly

```python
if __name__ == "__main__":
    main()
```

- **30–31** — `__name__ == "__main__"` is True only when this file is the one you started
  (not when another file imports it). This line appears at the end of every script in the project.

---

## `download_model.py` — get the MediaPipe model file

**File:** [`prototype/download_model.py`](../../../prototype/download_model.py) — 25 lines

### Lines 1–7 — docstring, imports and the address

```python
"""Download a MediaPipe Pose Landmarker model into models/.   Usage: python download_model.py [lite|full|heavy]"""
import sys
import urllib.request
from pathlib import Path

URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
       "pose_landmarker_{m}/float16/latest/pose_landmarker_{m}.task")
```

- **1** — what the script does and how to call it.
- **2** — `sys` gives access to `sys.argv`, the list of words typed on the command line.
- **3** — `urllib.request` downloads files from the internet (part of standard Python).
- **4** — `Path` for file paths (primer 4.8).
- **6–7** — Google's address of the model. `{m}` is a placeholder filled later with
  `lite`, `full` or `heavy`. Two strings next to each other inside `( )` are joined into one.

### Lines 10–21 — `main()`

```python
def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "full"
    if model not in ("lite", "full", "heavy"):
        raise SystemExit("model must be lite, full or heavy")
    out = Path(__file__).resolve().parent / "models" / f"pose_landmarker_{model}.task"
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        print(f"Already downloaded: {out}")
        return
    print(f"Downloading {model} model ...")
    urllib.request.urlretrieve(URL.format(m=model), out)
    print(f"Saved {out} ({out.stat().st_size / 1e6:.1f} MB)")
```

- **11** — take the first word after the script name; if there is none, use `"full"`.
- **12–13** — refuse anything else; `raise SystemExit("...")` prints the message and stops.
- **14** — the target file: `prototype/models/pose_landmarker_full.task`.
  `Path(__file__).resolve().parent` = the folder that contains this script, wherever you run it from.
- **15** — create `models/` if missing (`exist_ok=True` = no error if it is already there).
- **16–18** — if the file is already there, say so and stop (do not download 9 MB again).
- **19–20** — download: `URL.format(m=model)` fills `{m}`, `urlretrieve` saves the file.
- **21** — print the size in MB (`st_size` is in bytes; `/ 1e6` → megabytes; `:.1f` → 1 decimal).

### Lines 24–25

```python
if __name__ == "__main__":
    main()
```

- **24–25** — start `main()` when the script is run directly.

---

## `pt_demo/__init__.py` — marks the folder as a package

**File:** [`prototype/pt_demo/__init__.py`](../../../prototype/pt_demo/__init__.py) — 1 lines

```python
"""AI Physical Therapy - prototype exercise tracker."""
```

- **1** — A file named `__init__.py` makes the folder `pt_demo` a *package*, so other files can write
  `from pt_demo.app import run` and the files inside can use `from .geometry import ...`.
  It only contains a description.

---

## `pt_demo/landmarks.py` — the names of MediaPipe's points

**File:** [`prototype/pt_demo/landmarks.py`](../../../prototype/pt_demo/landmarks.py) — 27 lines

MediaPipe returns **33 points** in a fixed order (0 = nose, 11 = left shoulder, ...). This file gives
names to the numbers we use.

### Lines 1–14 — `NAMES`: name → index

```python
"""MediaPipe Pose landmark indices and skeleton connections."""

NAMES = {
    "nose": 0,
    "left_ear": 7, "right_ear": 8,
    "left_shoulder": 11, "right_shoulder": 12,
    "left_elbow": 13, "right_elbow": 14,
    "left_wrist": 15, "right_wrist": 16,
    "left_hip": 23, "right_hip": 24,
    "left_knee": 25, "right_knee": 26,
    "left_ankle": 27, "right_ankle": 28,
    "left_heel": 29, "right_heel": 30,
    "left_foot": 31, "right_foot": 32,
}
```

- **1** — docstring.
- **3–14** — a dictionary (`{key: value}`): `NAMES["left_knee"]` → `25`. Only the points the app needs:
  nose, ears (used for the shoulder-shrug check), shoulders, elbows, wrists, hips, knees, ankles,
  heels and feet. "left" means the **person's own** left side.

### Lines 16–22 — `SKELETON`: which points are joined by a line

```python
# Bones drawn on screen (face and fingers are left out on purpose).
SKELETON = [
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (27, 29), (29, 31), (27, 31),
    (24, 26), (26, 28), (28, 30), (30, 32), (28, 32),
]
```

- **16** — comment: the face and fingers are not drawn, to keep the picture clean.
- **17–22** — a list of pairs `(a, b)`: draw a line from point `a` to point `b`.
  Line 18 = shoulders and arms, 19 = trunk, 20 = left leg and foot, 21 = right leg and foot.

### Lines 25–27 — `idx(joint, side)`

```python
def idx(joint: str, side: str) -> int:
    """'knee' + 'left' -> 25. Joints without a side (e.g. 'nose') are looked up directly."""
    return NAMES[joint] if joint in NAMES else NAMES[f"{side}_{joint}"]
```

- **25** — a function that takes a joint name and a side and returns MediaPipe's number.
- **26** — docstring with an example.
- **27** — `A if condition else B` (one-line if). If the name exists alone (e.g. `"nose"`), use it;
  otherwise glue the side in front: `"left" + "_" + "knee"` → `"left_knee"` → `25`.
  This lets the exercise files say `["hip", "knee", "ankle"]` once, for both sides.

---

## `pt_demo/geometry.py` — angles

**File:** [`prototype/pt_demo/geometry.py`](../../../prototype/pt_demo/geometry.py) — 30 lines

### Lines 1–4

```python
"""Angles and simple body measurements in image (pixel) coordinates."""
import numpy as np

from .landmarks import idx
```

- **1** — docstring: all measurements here are in **image pixels**.
- **2** — numpy for vector maths. **4** — `idx` from the file above.

### Lines 7–15 — `joint_angle(a, b, c)`: the angle at point b

```python
def joint_angle(a, b, c) -> float:
    """Angle at point b (degrees) between the arrows b->a and b->c."""
    ba = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    bc = np.asarray(c, dtype=float) - np.asarray(b, dtype=float)
    denom = np.linalg.norm(ba) * np.linalg.norm(bc)
    if denom < 1e-6:
        return float("nan")
    cos = np.dot(ba, bc) / denom
    return float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))))
```

- **7–8** — The angle at the middle point `b` (e.g. the knee) between the arrows b→a (to the hip)
  and b→c (to the ankle).
- **9–10** — The two arrows: end point minus start point. `np.asarray(..., dtype=float)` makes sure
  we work with numpy numbers even if a tuple was given.
- **11** — `np.linalg.norm` = the length of an arrow. Multiply the two lengths.
- **12–13** — If one arrow has (almost) zero length (two points on top of each other) the angle is
  undefined: return `nan` ("not a number") instead of crashing with a division by zero.
- **14** — The **dot product** divided by the lengths = the cosine of the angle.
- **15** — `np.clip(cos, -1, 1)` protects against tiny rounding errors (e.g. 1.0000001, for which
  `arccos` fails); `arccos` gives the angle in radians; `np.degrees` converts to degrees;
  `float(...)` returns a plain Python number.

> **Key idea — the angle formula**
> θ = arccos( (BA · BC) / (|BA| · |BC|) )
> Example (used in the tests): hip A = (400, 400), knee B = (550, 600), ankle C = (450, 800).
> BA = (−150, −200), BC = (−100, 200). BA·BC = 15 000 − 40 000 = −25 000.
> |BA| = 250, |BC| = 223.6 → cos θ = −25 000 / 55 902 = −0.447 → θ = **116.6°**.
> Straight leg ≈ 180°, deep squat ≈ 90° or less.

### Lines 18–25 — `tilt_from_vertical(bottom, top)`

```python
def tilt_from_vertical(bottom, top) -> float:
    """Angle (degrees) between the line bottom->top and straight up in the image. 0 = perfectly upright."""
    v = np.asarray(top, dtype=float) - np.asarray(bottom, dtype=float)
    norm = np.linalg.norm(v)
    if norm < 1e-6:
        return float("nan")
    cos = np.dot(v, (0.0, -1.0)) / norm  # image y grows downward, so "up" is (0, -1)
    return float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))))
```

- **18–19** — How far the line bottom→top leans away from "straight up". 0° = perfectly upright.
- **20** — the arrow from bottom to top. **21–23** — zero length → `nan`.
- **24** — same cosine idea, but against the fixed direction `(0, −1)`. In images **y grows downward**,
  so "up" is negative y.
- **25** — clip, arccos, degrees, as above.

### Lines 28–30 — `trunk_tilt(xy, side)`

```python
def trunk_tilt(xy, side: str) -> float:
    """How far the trunk (hip -> shoulder on the visible side) leans away from vertical, in degrees."""
    return tilt_from_vertical(xy[idx("hip", side)], xy[idx("shoulder", side)])
```

- **28–30** — The trunk lean = the tilt of the line hip → shoulder **on the visible side**
  (`xy[idx("hip", side)]` is the pixel position of that hip). In a side-view squat, a big value
  means the chest drops forward.

---

## `pt_demo/filters.py` — removing the jitter

**File:** [`prototype/pt_demo/filters.py`](../../../prototype/pt_demo/filters.py) — 35 lines

MediaPipe's points shake a little from frame to frame even when you stand still. Raw points would
make the angle jump and the rep counter count fake reps. This filter smooths the points.

### Lines 1–15 — the class, its settings and `reset`

```python
"""One-Euro filter (Casiez et al., CHI 2012): smooths a lot when the body moves slowly, little when it moves fast."""
import numpy as np


class OneEuroFilter:
    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.01, d_cutoff: float = 1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.reset()

    def reset(self):
        self._x = None
        self._dx = None
        self._t = None
```

- **1** — the method's name and paper. Idea: smooth **a lot** when the body moves **slowly** (removes
  shaking), smooth **little** when it moves **fast** (no delay).
- **5** — a class = a "machine" that remembers values between calls.
- **6** — settings: `min_cutoff` (how much to smooth when still: lower = smoother),
  `beta` (how quickly smoothing drops when moving fast), `d_cutoff` (smoothing of the speed itself).
- **7–9** — store the settings on the object (`self.`).
- **10** — start empty.
- **12–15** — `reset()` forgets the last value, speed and time (used when the person leaves the picture).

### Lines 17–20 — `_alpha`: how much of the new value to keep

```python
    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
```

- **17** — `@staticmethod`: a function inside the class that does not need `self`.
- **19** — `tau` = time constant of a low-pass filter with that cut-off frequency.
- **20** — `alpha` between 0 and 1: the weight of the NEW measurement. Small cut-off → small alpha →
  heavy smoothing.

### Lines 22–35 — `__call__`: filter one new measurement

```python
    def __call__(self, x, t: float):
        """Filter a value or array `x` observed at time `t` (seconds)."""
        x = np.asarray(x, dtype=float)
        if self._x is None:
            self._x, self._dx, self._t = x, np.zeros_like(x), t
            return x
        dt = max(t - self._t, 1e-3)
        dx = (x - self._x) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * self._dx
        a = self._alpha(self.min_cutoff + self.beta * np.abs(dx_hat), dt)
        x_hat = a * x + (1 - a) * self._x
        self._x, self._dx, self._t = x_hat, dx_hat, t
        return x_hat
```

- **22** — `__call__` lets us use the object like a function: `smooth(xy, t)`.
- **24** — accept a single number or a whole array (all 33 points at once — this is "vectorized").
- **25–27** — first call: nothing to smooth against; remember the value, speed 0, time; return it.
- **28** — time since the last frame (at least 1 ms, never 0, to avoid dividing by zero).
- **29** — the speed of every value (pixels per second).
- **30–31** — smooth the speed a bit too (it is noisy).
- **32** — the key line: the cut-off **grows with the speed**: `min_cutoff + beta * |speed|`.
  Fast movement → higher cut-off → bigger alpha → follows the movement quickly.
- **33** — mix: `alpha * new + (1 − alpha) * old`.
- **34** — remember the result, the speed and the time for next time. **35** — return it.

> **Key idea — numbers.** At 30 fps (dt = 0.033 s) and standing still: cut-off 1.2 Hz →
> tau = 0.133 → alpha ≈ **0.20** (only 20 % of the new shaky value is used).
> Moving at 300 px/s: cut-off = 1.2 + 0.01×300 = 4.2 Hz → alpha ≈ **0.47** (follows faster).

---

## `pt_demo/pose.py` — MediaPipe: picture → 33 points

**File:** [`prototype/pt_demo/pose.py`](../../../prototype/pt_demo/pose.py) — 52 lines

### Lines 1–12 — imports, quiet logs, model folder

```python
"""Thin wrapper around the MediaPipe Pose Landmarker (Tasks API, VIDEO mode)."""
import os
from pathlib import Path

import cv2
import numpy as np

# Keep the console readable: hide MediaPipe / TensorFlow start-up logs.
for var, value in (("TF_CPP_MIN_LOG_LEVEL", "2"), ("GLOG_minloglevel", "2"), ("TF_ENABLE_ONEDNN_OPTS", "0")):
    os.environ.setdefault(var, value)

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
```

- **1** — docstring: "Tasks API" is MediaPipe's new interface; VIDEO mode uses the previous frame to
  find the person faster and more steadily.
- **2–6** — `os` (environment variables), `Path`, `cv2` (OpenCV: video and drawing), numpy.
- **8–10** — MediaPipe uses TensorFlow Lite, which prints many technical messages. Setting these
  environment variables *before* MediaPipe starts hides them. `setdefault` does not overwrite a value
  the user already set.
- **12** — the `models/` folder next to `pt_demo/` (where `download_model.py` saves the file).

### Lines 15–34 — create the pose landmarker

```python
class PoseEstimator:
    def __init__(self, model: str = "full"):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_tasks
        from mediapipe.tasks.python import vision

        path = MODEL_DIR / f"pose_landmarker_{model}.task"
        if not path.exists():
            raise FileNotFoundError(f"{path} not found. Run first:  python download_model.py {model}")
        options = vision.PoseLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(path)),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._mp = mp
        self._landmarker = vision.PoseLandmarker.create_from_options(options)
        self._last_ts = -1
```

- **15–16** — the class; `model` = `lite` / `full` / `heavy`.
- **17–19** — import MediaPipe **inside** the function: the tests can import this file without
  MediaPipe installed, and MediaPipe only loads when a camera is really used.
- **21–23** — the model file path; a clear message if it was not downloaded yet.
- **24–31** — the options:
  `base_options` = which model file; `running_mode=VIDEO` = frames come in time order;
  `num_poses=1` = follow one person; the three `0.5` values = how sure MediaPipe must be to say
  "a person is here" (detection), "still here" (presence) and to keep tracking.
- **32** — keep a reference to the `mediapipe` module for later (`self._mp.Image`).
- **33** — build the landmarker from the options. **34** — last timestamp used: none yet (−1).

### Lines 36–49 — `detect(frame, timestamp)`

```python
    def detect(self, frame_bgr, timestamp_ms: int):
        """Returns (xy, visibility): (33, 2) pixel coordinates and (33,) scores, or (None, None)."""
        ts = max(int(timestamp_ms), self._last_ts + 1)  # MediaPipe needs strictly increasing timestamps
        self._last_ts = ts
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, ts)
        if not result.pose_landmarks:
            return None, None
        h, w = frame_bgr.shape[:2]
        lms = result.pose_landmarks[0]
        xy = np.array([[lm.x * w, lm.y * h] for lm in lms], dtype=float)   # fractions -> pixels
        vis = np.array([lm.visibility if lm.visibility is not None else 0.0 for lm in lms], dtype=float)
        return xy, vis
```

- **37** — returns the 33 points in **pixels** and a visibility score per point, or `(None, None)`.
- **38–39** — VIDEO mode refuses a timestamp that is not larger than the previous one; if two frames
  arrive in the same millisecond we add 1 ms. Remember it.
- **40** — OpenCV gives colours as BGR; MediaPipe wants RGB.
- **41** — wrap the picture in MediaPipe's `Image` object.
- **42** — run the model on this frame.
- **43–44** — no person found → `None, None`.
- **45** — picture height and width.
- **46** — the first (only) person's 33 landmarks.
- **47** — MediaPipe gives x and y as **fractions** of the width and height (0–1); multiply to get
  pixels. A list comprehension builds a `(33, 2)` array.
- **48** — visibility (0–1: how sure the point is really visible); 0 if MediaPipe gives none.
- **49** — return both.

### Lines 51–52 — `close()`

```python
    def close(self):
        self._landmarker.close()
```

- **51–52** — free the model's memory when the app ends.

---

## `pt_demo/app.py` — the main loop

**File:** [`prototype/pt_demo/app.py`](../../../prototype/pt_demo/app.py) — 128 lines

### Lines 1–15 — imports and two constants

```python
"""Live demo loop: camera or video -> pose -> angle -> reps -> errors -> feedback on screen (and voice)."""
import sys
import time
from pathlib import Path

import cv2

from .exercise import load_exercise
from .feedback import Feedback
from .overlay import render
from .pose import PoseEstimator
from .tracker import ExerciseTracker

REPORT_DIR = Path(__file__).resolve().parent.parent / "reports"
WINDOW = "AI Physical Therapy - demo"
```

- **2–4** — `sys` (which operating system), `time` (clock), `Path`.
- **6** — OpenCV.
- **8–12** — the app's own parts: load an exercise file, the feedback manager, the drawing function,
  the pose estimator and the tracker (pages 01 and 02).
- **14** — where session reports are saved: `prototype/reports/`.
- **15** — the window title.

### Lines 18–26 — `open_source`: webcam or video file

```python
def open_source(source: str):
    """Returns (capture, is_live). A number means a webcam index; anything else is a video file."""
    if source.isdigit():
        backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
        cap = cv2.VideoCapture(int(source), backend)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        return cap, True
    return cv2.VideoCapture(source), False
```

- **19** — returns the video "capture" and whether it is a live camera.
- **20** — `"0".isdigit()` is True → it is a webcam number.
- **21** — on Windows use the DirectShow driver (`CAP_DSHOW`), which opens webcams faster and more
  reliably; on other systems let OpenCV choose.
- **22–24** — open the webcam and ask for 1280×720 (HD).
- **25** — return it, live = True.
- **26** — otherwise open a video file, live = False.

### Lines 29–32 — `print_rep`: one line per finished rep

```python
def print_rep(rep):
    verdict = "OK" if rep.correct else "errors: " + ", ".join(rep.errors)
    print(f"  Rep {rep.number}: peak {rep.peak_angle:.0f} deg | ROM {rep.rom:.0f} deg | "
          f"{rep.duration_s:.1f} s | score {rep.score:.0f} | {verdict}")
```

- **30** — "OK" or the list of errors joined with commas.
- **31–32** — e.g. `Rep 3: peak 98 deg | ROM 72 deg | 2.4 s | score 100 | OK`.
  `:.0f` = no decimals. ROM = range of motion (how far the joint moved).

### Lines 35–47 — `print_summary`: the end-of-session text

```python
def print_summary(s: dict):
    print("\nSession summary")
    if not s.get("reps"):
        print("  No complete reps were counted.")
        return
    print(f"  Reps: {s['reps']} ({s['correct']} correct, {s['incorrect']} incorrect)")
    print(f"  Best ROM: {s['best_rom_deg']:.0f} deg (peak angle {s['best_peak_angle_deg']:.0f}, "
          f"target {s['target_angle_deg']:.0f})")
    if s["errors"]:
        print("  Errors: " + ", ".join(f"{k} x{v}" for k, v in s["errors"].items()))
    p = s["parts"]
    print(f"  Score: {s['session_score']:.0f}/100  (ROM {p['rom_achievement']:.0%}, correct {p['correct_ratio']:.0%}, "
          f"tempo {p['tempo_consistency']:.0%}, stability {p['stability']:.0%})")
```

- **37–39** — no rep counted → say so and stop. `s.get("reps")` returns `None` if the key is missing.
- **40** — reps, correct, incorrect.
- **41–42** — best range of motion and the deepest angle reached, against the target.
- **43–44** — each error with how many times it happened, e.g. `trunk_lean x2`.
- **45–47** — the session score and its four parts as percentages (`:.0%`); explained on page 02.

### Lines 50–68 — `run(args)`: preparing everything

```python
def run(args):
    ex = load_exercise(args.exercise)
    cap, live = open_source(args.source)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video source: {args.source}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    mirror = live if args.mirror is None else args.mirror
    show = not args.no_window

    estimator = PoseEstimator(args.model)
    tracker = ExerciseTracker(ex, side=args.side)
    feedback = Feedback(voice=args.voice)
    writer = None

    print(f"\n{ex.name}  ({ex.camera_view} view)\n  {ex.setup_hint}")
    if show:
        print("  Keys: q = quit, r = reset, v = voice on/off, space = pause\n")
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    feedback.offer([(1, "info", ex.setup_hint)], 0.0)
```

- **51** — read the exercise JSON (angles, thresholds, errors, messages).
- **52–54** — open the camera / file; stop with a clear message if it fails.
- **55** — the file's frames per second (`or 30.0` if the file does not say).
- **56** — mirror decision: if the user did not choose, mirror only live webcams.
- **57** — show a window unless `--no-window`.
- **59–62** — create the pose estimator, the tracker (for the chosen side), the feedback manager;
  no video writer yet.
- **64** — print the exercise name, the camera view (side/front) and how to stand.
- **65–67** — print the keys and open a resizable window.
- **68** — the first message on screen: how to stand (priority 1, kind "info", at time 0).

### Lines 70–98 — the loop: one frame each turn

```python
    t0 = time.monotonic()
    frame_i, fps, last_tick = 0, 0.0, time.monotonic()
    display, paused = None, False
    try:
        while True:
            if not paused:
                ok, frame = cap.read()
                if not ok:
                    break
                t = (time.monotonic() - t0) if live else frame_i / src_fps
                frame_i += 1

                xy, vis = estimator.detect(frame, t * 1000)
                res = tracker.process(xy, vis, t)
                feedback.offer(res.messages, t)
                if res.rep:
                    print_rep(res.rep)

                tick = time.monotonic()
                fps = 0.9 * fps + 0.1 / max(tick - last_tick, 1e-3)
                last_tick = tick

                display = cv2.flip(frame, 1) if mirror else frame.copy()
                render(display, ex, res, tracker.session, feedback.current(t), fps, feedback.voice, mirror)
                if args.save_video:
                    if writer is None:
                        h, w = display.shape[:2]
                        writer = cv2.VideoWriter(args.save_video, cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (w, h))
                    writer.write(display)
```

- **70** — `t0` = start time. `monotonic()` is a clock that never jumps backwards.
- **71** — frame counter, measured FPS, time of the previous frame.
- **72** — the last drawn picture; paused or not.
- **73–74** — `try:` (with `finally` at line 116) + endless loop until we `break`.
- **75–78** — when not paused, read the next frame; `ok` is False at the end of a file → leave the loop.
- **79** — the time of this frame in seconds: real clock for a webcam; frame number ÷ fps for a file
  (so a file gives the same result however fast the computer is).
- **80** — count the frame.
- **82** — MediaPipe: points + visibility (time in milliseconds).
- **83** — the tracker does smoothing, angle, reps and errors (page 02); returns a result object.
- **84** — give the result's messages to the feedback manager (it chooses one to show / say).
- **85–86** — a rep just finished → print its line.
- **88–90** — measured FPS, smoothed: 90 % old value + 10 % new value, so the number is steady.
- **92** — the picture to draw on: flipped left-right if mirrored, otherwise a copy.
- **93** — draw everything (overlay.py).
- **94–98** — if `--save-video`: create the writer at the first frame (size of the picture, `mp4v`
  codec, same fps) and write every frame.

### Lines 100–115 — show the window and read the keys

```python
            if show and display is not None:
                cv2.imshow(WINDOW, display)
                wait = 1
                if not live and not paused:  # play files at their real speed
                    ahead = frame_i / src_fps - (time.monotonic() - t0)
                    wait = max(1, int(ahead * 1000))
                key = cv2.waitKey(30 if paused else wait) & 0xFF
                if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
                if key == ord("r"):
                    tracker.reset()
                    print("  (reset)")
                elif key == ord("v"):
                    feedback.voice = not feedback.voice
                elif key == ord(" "):
                    paused = not paused
```

- **100–101** — show the latest picture.
- **102–105** — how long to wait for a key: 1 ms for a webcam; for a file, wait until the frame's real
  time, so a video plays at normal speed instead of as fast as possible.
- **106** — `waitKey` waits and returns the key pressed; `& 0xFF` keeps the key code only.
- **107–108** — `q`, `Esc` (27) or closing the window → leave the loop.
- **109–111** — `r` → reset the counter and the session.
- **112–113** — `v` → switch the voice on/off.
- **114–115** — space → pause / continue.

### Lines 116–128 — always clean up, then the summary

```python
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        estimator.close()
        if show:
            cv2.destroyAllWindows()

    summary = tracker.session.summary()
    print_summary(summary)
    if summary.get("reps"):
        print(f"  Report saved: {tracker.session.save(REPORT_DIR)}")
    return summary
```

- **116** — `finally:` runs even if an error happened or the user pressed `q`: the camera is always
  released (otherwise it can stay locked for other programs).
- **117–122** — release the camera, the video writer, MediaPipe, and close the windows.
- **124–125** — compute and print the summary.
- **126–127** — if at least one rep was counted, save the JSON report and print where.
- **128** — return the summary (used by the tests).

---

## `pt_demo/overlay.py` — everything drawn on the video

**File:** [`prototype/pt_demo/overlay.py`](../../../prototype/pt_demo/overlay.py) — 106 lines

### Lines 1–14 — imports and colours

```python
"""Everything drawn on the video: skeleton, angle, rep counter, progress bar, feedback banner."""
import cv2
import numpy as np

from .landmarks import SKELETON, idx

FONT = cv2.FONT_HERSHEY_SIMPLEX
WHITE = (255, 255, 255)
GREY = (190, 190, 190)
GREEN = (90, 200, 90)
RED = (70, 70, 235)
ORANGE = (40, 160, 245)
NAVY = (100, 56, 31)
BANNER = {"error": (40, 40, 200), "good": (60, 150, 60), "info": (100, 56, 31)}
```

- **5** — the bones list and `idx` from landmarks.py.
- **7** — the font.
- **8–13** — colours. **OpenCV uses (Blue, Green, Red)**, not RGB: `RED = (70, 70, 235)` has a big
  third number.
- **14** — the banner colour for each kind of message: error = red, good = green, info = navy.

### Lines 17–26 — `_pt` and `put`

```python
def _pt(p):
    return int(round(p[0])), int(round(p[1]))


def put(img, text, org, scale=0.6, color=WHITE, thick=1):
    """Text with a dark drop shadow so it is readable on any background.
    (Same thickness for both layers: newer OpenCV versions draw thicker text with wider letters.)"""
    x, y = org
    cv2.putText(img, text, (x + 2, y + 2), FONT, scale, (0, 0, 0), thick, cv2.LINE_AA)
    cv2.putText(img, text, (x, y), FONT, scale, color, thick, cv2.LINE_AA)
```

- **17–18** — OpenCV needs whole-number pixel positions: round x and y.
- **21–23** — `put` writes text with a shadow so it is readable on light and dark backgrounds. The note
  explains a bug we fixed: a thicker shadow layer looked misaligned with OpenCV 5, so both layers now
  use the same thickness.
- **24** — the text position.
- **25** — first the black shadow, 2 pixels right and down.
- **26** — then the coloured text on top. `LINE_AA` = smooth edges.

### Lines 29–36 — `shade`: a see-through dark box

```python
def shade(img, x1, y1, x2, y2, color=(25, 25, 25), alpha=0.6):
    h, w = img.shape[:2]
    x1, x2 = max(0, x1), min(w, x2)
    y1, y2 = max(0, y1), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return
    roi = img[y1:y2, x1:x2]
    cv2.addWeighted(np.full_like(roi, color), alpha, roi, 1 - alpha, 0, roi)
```

- **30–32** — keep the box inside the picture.
- **33–34** — nothing left to draw → stop.
- **35** — `roi` ("region of interest") = that part of the picture. It is a *view*: changing `roi`
  changes the picture itself.
- **36** — blend a box of solid colour with the picture: `alpha` of colour + `1 − alpha` of picture,
  written back into `roi`.

### Lines 39–48 — `draw_skeleton`

```python
def draw_skeleton(img, xy, vis, chain, ok):
    for a, b in SKELETON:
        if vis[a] > 0.5 and vis[b] > 0.5:
            cv2.line(img, _pt(xy[a]), _pt(xy[b]), GREY, 2, cv2.LINE_AA)
    color = GREEN if ok else RED
    for a, b in zip(chain, chain[1:]):
        cv2.line(img, _pt(xy[a]), _pt(xy[b]), color, 5, cv2.LINE_AA)
    for i in chain:
        cv2.circle(img, _pt(xy[i]), 8, color, -1, cv2.LINE_AA)
        cv2.circle(img, _pt(xy[i]), 8, WHITE, 1, cv2.LINE_AA)
```

- **40–42** — every bone in grey, but only if both its points are visible (> 0.5).
- **43** — the measured chain (e.g. hip–knee–ankle) is green when no error, red when there is one.
- **44–45** — `zip(chain, chain[1:])` pairs neighbours: (hip, knee), (knee, ankle). Thick lines.
- **46–48** — a filled circle on each point of the chain with a thin white ring.

### Lines 51–64 — `render` starts: scale and skeleton

```python
def render(img, ex, res, session, feedback, fps, voice_on, mirror):
    """Draw the whole user interface on `img` (already mirrored if `mirror`)."""
    h, w = img.shape[:2]
    s = max(0.5, min(w, 1280) / 1280 * 1.0 + 0.15)  # text scale that suits 640px and 1280px wide video

    if res.xy is not None and res.visible:
        xy = res.xy.copy()
        if mirror:
            xy[:, 0] = w - 1 - xy[:, 0]
        chain = [idx(j, res.side) for j in ex.angle_points]
        draw_skeleton(img, xy, res.vis, chain, ok=not res.live_errors)
        if res.angle is not None:
            jx, jy = _pt(xy[chain[1]])
            put(img, f"{res.angle:.0f} deg", (jx + 14, jy - 14), 0.75 * s, WHITE, 2)
```

- **53** — picture size.
- **54** — one text-size factor `s` so the layout looks right on 640-px and 1280-px video.
- **56** — only draw the skeleton when a person is found and the needed points are visible.
- **57–59** — the points were found on the original picture; if the picture shown is mirrored, flip
  x too (`w − 1 − x`), otherwise the skeleton would be on the wrong side.
- **60** — the chain of the exercise (`angle_points` such as `["hip", "knee", "ankle"]`) as indices
  for the side being measured.
- **61** — draw it; `ok` = no live errors right now.
- **62–64** — write the angle next to the middle joint (`chain[1]`, e.g. the knee).

### Lines 66–78 — the top-left panel

```python
    # ---- top-left panel ----
    shade(img, 0, 0, int(330 * s), int(128 * s))
    y = int(28 * s)
    put(img, ex.name, (12, y), 0.75 * s, WHITE, 2)
    put(img, f"Reps: {res.count}    Correct: {session.correct_count}", (12, y + int(30 * s)), 0.65 * s, GREEN, 2)
    angle_txt = "--" if res.angle is None else f"{res.angle:.0f}"
    put(img, f"{ex.angle_label} angle: {angle_txt}   target: {ex.target_angle:.0f}",
        (12, y + int(58 * s)), 0.55 * s)
    if session.reps:
        last = session.reps[-1]
        note = "OK" if last.correct else ", ".join(e.replace("_", " ") for e in last.errors)
        put(img, f"Last rep: {last.score:.0f}/100  {note}", (12, y + int(86 * s)), 0.5 * s,
            GREEN if last.correct else ORANGE)
```

- **67** — dark box. **68** — first text line height.
- **69** — exercise name. **70** — reps and correct reps.
- **71–73** — the current angle (or `--`) and the target angle.
- **74–78** — the last rep's score and "OK" or its errors (underscores replaced by spaces), green if
  correct, orange if not.

### Lines 80–95 — top-right status and the progress bar

```python
    # ---- top-right status ----
    status = f"{fps:4.1f} FPS | side: {res.side} | voice: {'on' if voice_on else 'off'}"
    (tw, _), _ = cv2.getTextSize(status, FONT, 0.5 * s, 1)
    put(img, status, (w - tw - 12, int(24 * s)), 0.5 * s, GREY)

    # ---- progress bar toward the target angle (right edge) ----
    bx1, bx2 = w - int(44 * s), w - int(20 * s)
    by1, by2 = int(60 * s), h - int(90 * s)
    shade(img, bx1, by1, bx2, by2, alpha=0.5)
    frac = 0.0 if res.angle is None else float(np.clip(ex.progress(res.angle), 0, 1.15))
    full = by2 - by1
    fill_top = by2 - int(full * frac / 1.15)
    cv2.rectangle(img, (bx1, fill_top), (bx2, by2), GREEN if frac >= 0.93 else ORANGE, -1)
    ty = by2 - int(full * 1.0 / 1.15)
    cv2.line(img, (bx1 - 6, ty), (bx2 + 6, ty), WHITE, 2)
    put(img, "target", (bx1 - int(62 * s), ty + 5), 0.45 * s)
```

- **81–83** — FPS, the measured side and voice on/off, right-aligned (`getTextSize` measures the text
  width first).
- **86–88** — the bar's rectangle on the right edge, with a dark background.
- **89** — progress 0 → 1 (1 = target reached; may go a little beyond, up to 1.15). `progress()` is
  defined in exercise.py (page 02).
- **90–92** — fill the bar from the bottom; green when ≥ 93 % of the target, orange below.
- **93–95** — a white line at the target level with the word "target".

### Lines 97–106 — the feedback banner

```python
    # ---- feedback banner (bottom) ----
    text, kind = feedback
    if text:
        bh = int(52 * s)
        shade(img, 0, h - bh, w, h, BANNER.get(kind, BANNER["info"]), alpha=0.85)
        (tw, th), _ = cv2.getTextSize(text, FONT, 0.85 * s, 2)
        put(img, text, ((w - tw) // 2, h - (bh - th) // 2), 0.85 * s, WHITE, 2)
    else:
        put(img, "q quit   r reset   v voice   space pause", (12, h - 14), 0.45 * s, GREY)
    return img
```

- **98** — the message and its kind from the feedback manager.
- **99–103** — if there is a message: a coloured strip at the bottom and the text centred in it.
- **104–105** — otherwise, show the keys.
- **106** — return the picture.

---

## Summary
- `run_demo.py` reads options; `app.run()` loops: frame → MediaPipe → tracker → feedback → drawing.
- MediaPipe gives 33 points as fractions; `pose.py` converts them to pixels.
- The angle at a joint = arccos of the dot product; the One-Euro filter removes shaking without delay.
- `overlay.py` draws in **BGR** colours; the measured chain turns red when an error is happening.
- Clean-up in `finally` always releases the camera.

---

*Matches the code on 2026-10-17.*
