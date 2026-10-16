# 02 — Demo app (part 2): the exercise logic

This page explains the "brain" of the demo app: how an exercise is described (JSON files), how
repetitions are counted, how errors are found, how reps and sessions are scored, and how one
feedback message is chosen. None of these files touch the camera or the screen — that is why they
can be tested with made-up poses (page 03).

```
tracker.py (one frame in):
   smooth points -> choose side -> angle -> counter.py (rep started / completed?)
                                          -> rules.py (errors during and at the end of a rep)
                                          -> session.py (score of the rep and of the session)
   -> messages -> feedback.py (choose ONE message, maybe speak it)
```

---

## `exercises/*.json` — the knowledge base

Each exercise is a small text file. Changing a number here changes the app's behaviour without
touching Python. **All thresholds and weights are examples** and must be confirmed by a physiotherapist.

### `squat.json`

**File:** [`prototype/exercises/squat.json`](../../../prototype/exercises/squat.json) — 25 lines

```json
{
  "_note": "All thresholds and weights are EXAMPLES. Confirm them with a physiotherapist before use with patients.",
  "id": "squat",
  "name": "Deep squat",
  "camera_view": "side",
  "setup_hint": "Stand sideways to the camera. Your whole body must be visible.",
  "angle": {"points": ["hip", "knee", "ankle"], "label": "Knee"},
  "direction": "decrease",
  "rest_angle": 170,
  "enter_angle": 140,
  "exit_angle": 160,
  "target_angle": 100,
  "rom_tolerance": 10,
  "min_rep_seconds": 0.8,
  "required": ["shoulder", "hip", "knee", "ankle"],
```

- **1** — `{` starts a JSON object (like a Python dict).
- **2** — `_note`: keys starting with `_` are comments for humans; the loader skips them.
- **3–4** — `id` (used in code and file names) and `name` (shown on screen).
- **5** — `camera_view`: the squat is filmed from the **side** (the knee angle is clear from the side).
- **6** — `setup_hint`: the first message the user sees.
- **7** — `angle`: the 3 points of the measured angle; the angle is at the **middle** one (knee).
  `label` is the word shown on screen.
- **8** — `direction`: in a squat the knee angle **decreases** (from ~170° standing to ~100°).
- **9** — `rest_angle` 170°: standing.
- **10** — `enter_angle` 140°: going below this line **starts** a rep.
- **11** — `exit_angle` 160°: coming back above this line **ends** the rep (see "hysteresis" below).
- **12** — `target_angle` 100°: the depth we want.
- **13** — `rom_tolerance` 10°: reaching 110° still counts as deep enough.
- **14** — `min_rep_seconds` 0.8: a "rep" shorter than this is noise, not a rep.
- **15** — `required`: these points must be visible, otherwise the app asks the user to step into view.

```json
  "errors": [
    {"id": "incomplete_rom", "type": "rom", "weight": 10, "dimension": "completeness",
     "message": {"en": "Go a little deeper.", "ar": "انزل أعمق قليلًا."}},
    {"id": "trunk_lean", "type": "metric_max", "metric": "trunk_tilt", "threshold": 50, "weight": 8,
     "dimension": "alignment",
     "message": {"en": "Keep your chest up.", "ar": "ارفع صدرك وحافظ على استقامة ظهرك."}},
    {"id": "too_fast", "type": "too_fast", "min_seconds": 1.5, "weight": 4, "dimension": "tempo",
     "message": {"en": "Move more slowly.", "ar": "تحرّك ببطء أكثر."}}
  ]
}
```

- **16** — `errors`: the list of mistakes to check.
- **17–18** — `incomplete_rom` (type `rom`): not deep enough. `weight` 10 = how much it costs in the
  score. `dimension` = the FitAQA quality group. `message` in English and Arabic.
- **19–21** — `trunk_lean` (type `metric_max`): during the rep, the measurement `trunk_tilt` must stay
  below `threshold` 50°; above it = chest dropping forward. Weight 8.
- **22–23** — `too_fast` (type `too_fast`): a rep shorter than `min_seconds` 1.5 s. Weight 4.
- **24–25** — close the list and the object.

### `shoulder_abduction.json`

**File:** [`prototype/exercises/shoulder_abduction.json`](../../../prototype/exercises/shoulder_abduction.json) — 28 lines

```json
{
  "_note": "All thresholds and weights are EXAMPLES. Confirm them with a physiotherapist before use with patients.",
  "id": "shoulder_abduction",
  "name": "Shoulder abduction",
  "camera_view": "front",
  "setup_hint": "Face the camera. Show your upper body and hips. Raise the arm to the side.",
  "angle": {"points": ["hip", "shoulder", "elbow"], "label": "Shoulder"},
  "direction": "increase",
  "rest_angle": 20,
  "enter_angle": 60,
  "exit_angle": 35,
  "target_angle": 150,
  "rom_tolerance": 10,
  "min_rep_seconds": 0.8,
  "required": ["shoulder", "elbow", "hip"],
```

- Same keys as the squat. Differences:
- **5–6** — filmed from the **front**; the arm is raised to the side.
- **7** — the angle at the **shoulder** between hip–shoulder–elbow.
- **8** — `increase`: the angle grows from ~20° (arm down) to the target 150°.
- **9–12** — rest 20°, a rep starts above 60°, ends below 35°, target 150°.
- **15** — required points: shoulder, elbow and hip.

```json
  "errors": [
    {"id": "incomplete_rom", "type": "rom", "weight": 10, "dimension": "completeness",
     "message": {"en": "Raise your arm a little higher.", "ar": "ارفع ذراعك أعلى قليلًا."}},
    {"id": "trunk_lean", "type": "metric_max", "metric": "trunk_tilt_change", "threshold": 10, "weight": 8,
     "dimension": "alignment",
     "message": {"en": "Keep your body straight.", "ar": "حافظ على استقامة جسمك ولا تمِل للجانب."}},
    {"id": "shoulder_shrug", "type": "metric_max", "metric": "shoulder_elevation", "threshold": 0.35, "weight": 6,
     "dimension": "stability",
     "message": {"en": "Relax your shoulder down.", "ar": "أرخِ كتفك إلى الأسفل."}},
    {"id": "too_fast", "type": "too_fast", "min_seconds": 1.5, "weight": 4, "dimension": "tempo",
     "message": {"en": "Move more slowly.", "ar": "تحرّك ببطء أكثر."}}
  ]
}
```

- **17–18** — arm not high enough (weight 10).
- **19–21** — `trunk_lean` uses `trunk_tilt_change`: leaning **sideways more than 10° compared with the
  start of the rep** (patients lean to cheat the height). Weight 8.
- **22–24** — `shoulder_shrug`: `shoulder_elevation` above 0.35 = the shoulder moved 35 % closer to the
  ear. Weight 6.
- **25–26** — too fast (weight 4).

### `elbow_flexion.json`

**File:** [`prototype/exercises/elbow_flexion.json`](../../../prototype/exercises/elbow_flexion.json) — 28 lines

```json
{
  "_note": "All thresholds and weights are EXAMPLES. Confirm them with a physiotherapist before use with patients.",
  "id": "elbow_flexion",
  "name": "Elbow flexion",
  "camera_view": "side",
  "setup_hint": "Stand sideways with the working arm toward the camera.",
  "angle": {"points": ["shoulder", "elbow", "wrist"], "label": "Elbow"},
  "direction": "decrease",
  "rest_angle": 160,
  "enter_angle": 120,
  "exit_angle": 145,
  "target_angle": 50,
  "rom_tolerance": 10,
  "min_rep_seconds": 0.8,
  "required": ["shoulder", "elbow", "wrist", "hip"],
```

- **5–6** — side view, working arm toward the camera.
- **7** — the angle at the **elbow**: shoulder–elbow–wrist.
- **8–12** — decreasing: rest 160° (arm straight), starts below 120°, ends above 145°, target 50°.
- **15** — the hip is also required (for the body-swing check).

```json
  "errors": [
    {"id": "incomplete_rom", "type": "rom", "weight": 10, "dimension": "completeness",
     "message": {"en": "Bend your elbow a little more.", "ar": "اثنِ كوعك أكثر قليلًا."}},
    {"id": "upper_arm_drift", "type": "metric_max", "metric": "upper_arm_drift", "threshold": 25, "weight": 8,
     "dimension": "alignment",
     "message": {"en": "Keep your upper arm still at your side.", "ar": "ثبّت ذراعك العلوي بجانب جسمك."}},
    {"id": "body_swing", "type": "metric_max", "metric": "trunk_tilt_change", "threshold": 10, "weight": 6,
     "dimension": "stability",
     "message": {"en": "Don't swing your body.", "ar": "لا تهزّ جسمك."}},
    {"id": "too_fast", "type": "too_fast", "min_seconds": 1.5, "weight": 4, "dimension": "tempo",
     "message": {"en": "Move more slowly.", "ar": "تحرّك ببطء أكثر."}}
  ]
}
```

- **17–18** — not bent enough (10).
- **19–21** — `upper_arm_drift`: the upper arm moves more than 25° away from its start position
  (the shoulder helps — a common cheat). Weight 8.
- **22–24** — `body_swing`: the trunk tilts more than 10° compared with the start (swinging). Weight 6.
- **25–26** — too fast (4).

---

## `pt_demo/exercise.py` — reading the JSON into Python objects

**File:** [`prototype/pt_demo/exercise.py`](../../../prototype/pt_demo/exercise.py) — 78 lines

### Lines 1–6

```python
"""Exercise definitions (the knowledge base) loaded from exercises/*.json."""
import json
from dataclasses import dataclass
from pathlib import Path

EXERCISE_DIR = Path(__file__).resolve().parent.parent / "exercises"
```

- **2** — `json` reads JSON text into Python dicts and lists.
- **3** — `dataclass` (primer 4.3). **4** — `Path`.
- **6** — the folder `prototype/exercises/`.

### Lines 9–21 — `ErrorRule`: one error

```python
@dataclass
class ErrorRule:
    id: str
    type: str                 # "rom" | "too_fast" | "metric_max"
    weight: float
    message: dict
    dimension: str = ""
    metric: str = ""          # for metric_max
    threshold: float = 0.0    # for metric_max
    min_seconds: float = 0.0  # for too_fast

    def text(self, lang: str = "en") -> str:
        return self.message.get(lang) or self.message["en"]
```

- **11–14** — every error has an `id`, a `type` (`rom`, `too_fast` or `metric_max`), a `weight` and the
  `message` dict.
- **15–18** — optional fields with defaults; only some types use them (comments say which).
- **20–21** — `text(lang)`: the message in the wanted language; `or` falls back to English if that
  language is missing.

### Lines 24–40 — `Exercise`: the whole exercise

```python
@dataclass
class Exercise:
    id: str
    name: str
    camera_view: str
    setup_hint: str
    angle_points: tuple       # e.g. ("hip", "knee", "ankle"); the angle is measured at the middle point
    angle_label: str
    direction: str            # "decrease" (squat) or "increase" (arm raise)
    rest_angle: float
    enter_angle: float        # crossing this line starts a rep
    exit_angle: float         # crossing back over this line ends the rep (hysteresis)
    target_angle: float
    rom_tolerance: float
    min_rep_seconds: float
    required: list
    errors: list
```

- **26–40** — one field per JSON key. The comments on 30, 32, 34 and 35 explain the important ones:
  the angle is at the middle point; `direction`; the **enter** line starts a rep; the **exit** line ends
  it ("hysteresis").

### Lines 42–56 — computed values

```python
    @property
    def sign(self) -> int:
        return 1 if self.direction == "increase" else -1

    @property
    def target_rom(self) -> float:
        return abs(self.target_angle - self.rest_angle)

    def progress(self, angle: float) -> float:
        """0 at rest, 1 at the target angle."""
        return (self.sign * (angle - self.rest_angle)) / self.target_rom

    @property
    def total_weight(self) -> float:
        return sum(e.weight for e in self.errors)
```

- **42–44** — `sign`: +1 for `increase`, −1 for `decrease`. Multiplying angles by `sign` lets the SAME
  code handle both kinds of exercise ("further into the movement" always means "bigger").
- **46–48** — `target_rom`: the full range wanted, e.g. squat |100 − 170| = 70°.
- **50–52** — `progress(angle)`: 0 at rest, 1 at the target (used by the progress bar).
  Squat at 135°: (−1 × (135 − 170)) / 70 = 35 / 70 = **0.5**.
- **54–56** — `total_weight`: the sum of all error weights (squat: 10 + 8 + 4 = 22).

### Lines 59–74 — `load_exercise(name)`

```python
def load_exercise(name_or_path: str) -> Exercise:
    path = Path(name_or_path)
    if path.suffix != ".json":
        path = EXERCISE_DIR / f"{name_or_path}.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    errors = [ErrorRule(**{k: v for k, v in e.items() if not k.startswith("_")}) for e in d["errors"]]
    ex = Exercise(
        id=d["id"], name=d["name"], camera_view=d["camera_view"], setup_hint=d["setup_hint"],
        angle_points=tuple(d["angle"]["points"]), angle_label=d["angle"]["label"],
        direction=d["direction"], rest_angle=d["rest_angle"], enter_angle=d["enter_angle"],
        exit_angle=d["exit_angle"], target_angle=d["target_angle"], rom_tolerance=d["rom_tolerance"],
        min_rep_seconds=d["min_rep_seconds"], required=d["required"], errors=errors,
    )
    if ex.sign * ex.enter_angle <= ex.sign * ex.exit_angle:
        raise ValueError(f"{path.name}: enter_angle must be further into the movement than exit_angle")
    return ex
```

- **60–62** — accept a full path to a `.json` file, or just a name like `"squat"` → `exercises/squat.json`.
- **63** — read and parse the file (UTF-8, because of the Arabic messages).
- **64** — build an `ErrorRule` for every error. `{k: v for ... if not k.startswith("_")}` drops comment
  keys; `**` passes the dict as named arguments (`ErrorRule(id=..., type=..., ...)`).
- **65–71** — build the `Exercise`. `tuple(...)` makes the points list unchangeable.
- **72–73** — a safety check: the enter line must be further into the movement than the exit line,
  otherwise hysteresis would not work. A wrong file stops at once with a clear message.
- **74** — return the exercise.

### Lines 77–78 — `list_exercises()`

```python
def list_exercises() -> list:
    return sorted(p.stem for p in EXERCISE_DIR.glob("*.json"))
```

- **77–78** — the names of all JSON files (`p.stem` = file name without `.json`), sorted.
  `run_demo.py` uses this list for `--exercise` choices.

---

## `pt_demo/counter.py` — counting repetitions

**File:** [`prototype/pt_demo/counter.py`](../../../prototype/pt_demo/counter.py) — 87 lines

### Lines 1–4

```python
"""Repetition counter: a two-state machine with two threshold lines (hysteresis)."""
from dataclasses import dataclass

REST, ACTIVE = "REST", "ACTIVE"
```

- **1** — a "two-state machine with two threshold lines".
- **4** — the two states as constants (avoids typing mistakes in strings).

### Lines 7–30 — `RepStats`: what we remember about one rep

```python
@dataclass
class RepStats:
    start_t: float
    start_angle: float
    peak_t: float
    peak_angle: float
    end_t: float = 0.0

    @property
    def duration(self) -> float:
        return self.end_t - self.start_t

    @property
    def rom(self) -> float:
        return abs(self.peak_angle - self.start_angle)

    @property
    def going_s(self) -> float:
        """Time from the start to the deepest/highest point (e.g. going down in a squat)."""
        return self.peak_t - self.start_t

    @property
    def returning_s(self) -> float:
        return self.end_t - self.peak_t
```

- **9–13** — start time and angle, the time and angle of the deepest (or highest) point, the end time.
- **15–17** — `duration` = end − start.
- **19–21** — `rom` (range of motion) = how far the angle travelled from the start to the peak.
- **23–26** — `going_s`: time to reach the peak (e.g. going down in a squat).
- **28–30** — `returning_s`: time to come back.

### Lines 33–36 — `RepEvent`

```python
@dataclass
class RepEvent:
    kind: str                 # "started" | "completed" | "ignored"
    rep: RepStats
```

- **35–36** — what just happened (`started`, `completed` or `ignored`) and the rep it concerns.

### Lines 39–53 — the counter and its settings

```python
class RepCounter:
    """
    REST --(angle passes the enter line)--> ACTIVE --(angle passes back over the exit line)--> REST (+1 rep)

    Between the two lines nothing changes, so jitter near one line cannot create fake reps.
    The rep's start time is the last moment the body was fully at rest, so the measured
    duration covers the whole movement, not just the part between the two lines.
    """

    def __init__(self, direction: str, enter_angle: float, exit_angle: float, min_rep_seconds: float):
        self.sign = 1 if direction == "increase" else -1
        self.enter = self.sign * enter_angle
        self.exit = self.sign * exit_angle
        self.min_rep_seconds = min_rep_seconds
        self.reset()
```

- **40–46** — the docstring draws the machine: REST → (passes the enter line) → ACTIVE → (passes back over
  the exit line) → REST and +1 rep. Between the lines nothing changes.
- **49** — `sign` as in exercise.py.
- **50–51** — store both lines **multiplied by sign**, so the comparisons below are the same for squats
  (decrease) and arm raises (increase).
- **52** — shortest real rep. **53** — start empty.

### Lines 55–60 — `reset()`

```python
    def reset(self):
        self.state = REST
        self.count = 0
        self.current: RepStats | None = None
        self._rest_t = None
        self._rest_angle = None
```

- **56–60** — state REST, count 0, no current rep, and no "last rest moment" yet.

### Lines 62–73 — `update()` while at REST

```python
    def update(self, angle: float, t: float) -> RepEvent | None:
        x = self.sign * angle
        if self.state == REST:
            if x <= self.exit:
                self._rest_t, self._rest_angle = t, angle
            if x > self.enter:
                self.state = ACTIVE
                start_t = self._rest_t if self._rest_t is not None else t
                start_angle = self._rest_angle if self._rest_angle is not None else angle
                self.current = RepStats(start_t, start_angle, t, angle)
                return RepEvent("started", self.current)
            return None
```

- **63** — `x` = the angle times sign ("how far into the movement").
- **65–66** — while still behind the exit line (fully at rest), remember this moment and angle. The rep's
  start will be the **last moment at rest**, so the duration covers the whole movement.
- **67–72** — crossing the enter line → ACTIVE; create the rep's stats (start = last rest moment, or now
  if we never saw rest); report `started`.
- **73** — otherwise nothing happened.

### Lines 75–87 — `update()` while ACTIVE

```python
        rep = self.current
        if x > self.sign * rep.peak_angle:
            rep.peak_angle, rep.peak_t = angle, t
        if x < self.exit:
            self.state = REST
            self.current = None
            rep.end_t = t
            self._rest_t, self._rest_angle = t, angle
            if rep.duration < self.min_rep_seconds:
                return RepEvent("ignored", rep)
            self.count += 1
            return RepEvent("completed", rep)
        return None
```

- **76–77** — a new deepest/highest point → remember it as the peak.
- **78** — crossing back over the exit line → the rep is over:
- **79–82** — back to REST, close the rep with its end time, and remember this rest moment.
- **83–84** — too short (e.g. a twitch) → `ignored`, not counted.
- **85–86** — otherwise +1 and `completed`.
- **87** — still in the middle of the rep.

> **Key idea — hysteresis (two lines instead of one).** Squat: enter 140°, exit 160°.
> With ONE line at 150°, an angle shaking 149°–151° would cross it again and again → fake reps.
> With two lines the rep only starts below 140° and only ends above 160°. Shaking between 140° and 160°
> changes nothing. The test `test_counter_ignores_jitter_near_one_line` checks exactly this.

---

## `pt_demo/rules.py` — finding errors

**File:** [`prototype/pt_demo/rules.py`](../../../prototype/pt_demo/rules.py) — 91 lines

### Lines 1–7

```python
"""Error detection: live checks while a rep is in progress, and end-of-rep checks."""
import numpy as np

from .counter import RepStats
from .exercise import Exercise
from .geometry import joint_angle, trunk_tilt
from .landmarks import idx
```

- **1** — two kinds of checks: **live** (every frame during a rep → instant feedback) and **end-of-rep**.
- **2–7** — numpy and the app parts it needs.

### Lines 10–17 — trunk measurements

```python
# ---- metrics: each returns a number (or None when it cannot be measured) ----

def _trunk_tilt(xy, side, base):
    return trunk_tilt(xy, side)


def _trunk_tilt_change(xy, side, base):
    return abs(trunk_tilt(xy, side) - trunk_tilt(base, side))
```

- Every metric function gets the current points `xy`, the `side` and `base` = the points at the **start
  of the rep**, and returns a number (or `None`).
- **12–13** — `_trunk_tilt`: the absolute lean (used by the squat: chest forward).
- **16–17** — `_trunk_tilt_change`: the lean **compared with the start of the rep** (sideways lean,
  body swing). Comparing with the start removes the person's normal posture.

### Lines 20–27 — `_shoulder_elevation` (shrug)

```python
def _shoulder_elevation(xy, side, base):
    """How much the shoulder moved up toward the ear since the rep started (0.3 = 30% closer)."""
    ear, sh = idx("ear", side), idx("shoulder", side)
    gap_now = xy[sh][1] - xy[ear][1]
    gap_base = base[sh][1] - base[ear][1]
    if gap_base < 5:  # ear not clearly above the shoulder: cannot judge
        return None
    return (gap_base - gap_now) / gap_base
```

- **22** — the ear and shoulder points of that side.
- **23–24** — vertical gap shoulder → ear now and at the start (y grows downward, so shoulder y − ear y
  is positive when the ear is above).
- **25–26** — if the ear is not clearly above the shoulder (gap < 5 px), we cannot judge → `None`.
- **27** — how much the gap shrank, as a fraction. 0.35 = the shoulder rose 35 % of the way to the ear.

### Lines 30–33 — `_upper_arm_drift`

```python
def _upper_arm_drift(xy, side, base):
    """How much the upper arm moved away from its starting position (degrees)."""
    pts = [idx(j, side) for j in ("hip", "shoulder", "elbow")]
    return abs(joint_angle(*xy[pts]) - joint_angle(*base[pts]))
```

- **32** — the points hip, shoulder, elbow.
- **33** — the angle at the shoulder now minus at the start. `*xy[pts]` passes the 3 points as 3
  arguments. In elbow flexion the upper arm should stay still.

### Lines 36–41 — `METRICS`: name → function

```python
METRICS = {
    "trunk_tilt": _trunk_tilt,
    "trunk_tilt_change": _trunk_tilt_change,
    "shoulder_elevation": _shoulder_elevation,
    "upper_arm_drift": _upper_arm_drift,
}
```

- **36–41** — the JSON says `"metric": "trunk_tilt"`; this dict finds the function from that text.
  Adding a new metric = write the function + add one line here.

### Lines 44–59 — `RepJudge`: set up and start a rep

```python
class RepJudge:
    """Collects measurements during one rep and decides which errors happened."""

    def __init__(self, exercise: Exercise):
        self.ex = exercise
        self.live_rules = [e for e in exercise.errors if e.type == "metric_max"]
        for e in self.live_rules:
            if e.metric not in METRICS:
                raise ValueError(f"unknown metric '{e.metric}' in {exercise.id}")
        self.start(None, "left")

    def start(self, xy, side: str):
        self.baseline = None if xy is None else np.array(xy, copy=True)
        self.side = side
        self.maxima: dict = {}
        self.flagged: set = set()
```

- **49** — keep only the live rules (`metric_max`).
- **50–52** — stop at once if a JSON file names a metric that does not exist.
- **53** — start empty.
- **55–59** — `start()` is called when a rep starts: copy the points as the **baseline**, remember the
  side, clear the maxima and the set of errors already flagged in this rep.

### Lines 61–74 — `update()`: live checks every frame

```python
    def update(self, xy) -> list:
        """Call every frame during a rep. Returns errors that just appeared (for instant feedback)."""
        fired = []
        if self.baseline is None:
            return fired
        for rule in self.live_rules:
            value = METRICS[rule.metric](xy, self.side, self.baseline)
            if value is None or np.isnan(value):
                continue
            self.maxima[rule.metric] = max(self.maxima.get(rule.metric, value), value)
            if value > rule.threshold and rule.id not in self.flagged:
                self.flagged.add(rule.id)
                fired.append(rule)
        return fired
```

- **64–65** — no rep started → nothing to check.
- **66–67** — compute every live metric.
- **68–69** — cannot measure now (`None` or `nan`) → skip.
- **70** — remember the biggest value seen in this rep.
- **71–73** — above the threshold and not yet reported in this rep → flag it and add it to `fired`
  (each error is announced **once** per rep, not every frame).
- **74** — the errors that **just** appeared, for instant feedback.

### Lines 76–85 — `finish()`: end-of-rep checks

```python
    def finish(self, rep: RepStats) -> list:
        """Call when a rep ends. Returns all errors of the rep, most important first."""
        errors = [r for r in self.ex.errors if r.id in self.flagged]
        s = self.ex.sign
        for rule in self.ex.errors:
            if rule.type == "rom" and s * rep.peak_angle < s * self.ex.target_angle - self.ex.rom_tolerance:
                errors.append(rule)
            elif rule.type == "too_fast" and rep.duration < rule.min_seconds:
                errors.append(rule)
        return sorted(errors, key=lambda r: -r.weight)
```

- **78** — start with the live errors flagged during the rep.
- **81–82** — `rom` rule: the peak did not reach the target minus the tolerance (with `sign`, so it works
  for both directions). Squat: peak 125° → −125 < −100 − 10 = −110 → error.
- **83–84** — `too_fast` rule: duration shorter than the rule's `min_seconds`.
- **85** — sort by weight, most important first (`key=lambda r: -r.weight` = biggest weight first).

### Lines 88–91 — `rep_score()`

```python
def rep_score(exercise: Exercise, errors: list) -> float:
    """Penalty score (from the MyoMechanix idea): 100 minus the weight of the errors found."""
    lost = sum(e.weight for e in errors)
    return round(100.0 * (1 - lost / exercise.total_weight), 1)
```

- **90** — the total weight of the errors found.
- **91** — score = 100 × (1 − lost / total weight), rounded to 1 decimal.

> **Key idea — penalty score.** Squat weights: ROM 10, trunk 8, tempo 4 → total 22.
> A rep with only `trunk_lean` → 100 × (1 − 8/22) = **63.6**. No error → **100**. All three → **0**.

---

## `pt_demo/session.py` — results and the session report

**File:** [`prototype/pt_demo/session.py`](../../../prototype/pt_demo/session.py) — 94 lines

### Lines 1–11

```python
"""Per-rep results, the session score, and the saved session report."""
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .counter import RepStats
from .exercise import Exercise
from .rules import rep_score
```

- **2–5** — `json` (save the report), `time` (dates), dataclass tools (`asdict` turns a dataclass into a
  dict), `Path`. **7** — numpy. **9–11** — the app's parts.

### Lines 14–26 — `RepResult`: one finished rep

```python
@dataclass
class RepResult:
    number: int
    start_angle: float
    peak_angle: float
    rom: float
    duration_s: float
    errors: list = field(default_factory=list)
    score: float = 100.0

    @property
    def correct(self) -> bool:
        return not self.errors
```

- **16–22** — number, start angle, peak angle, ROM, duration, the error ids, the score.
- **24–26** — `correct` = no errors (`not []` is True).

### Lines 29–47 — `Session` and `add()`

```python
class Session:
    def __init__(self, exercise: Exercise, side: str = ""):
        self.ex = exercise
        self.side = side
        self.reps: list = []
        self.started = time.time()

    def add(self, rep: RepStats, errors: list) -> RepResult:
        result = RepResult(
            number=len(self.reps) + 1,
            start_angle=round(rep.start_angle, 1),
            peak_angle=round(rep.peak_angle, 1),
            rom=round(rep.rom, 1),
            duration_s=round(rep.duration, 2),
            errors=[e.id for e in errors],
            score=rep_score(self.ex, errors),
        )
        self.reps.append(result)
        return result
```

- **30–34** — the exercise, the side, the list of reps, the start time (`time.time()` = seconds since 1970).
- **36–47** — `add()` turns the counter's `RepStats` + the errors into a rounded `RepResult` with its
  score, stores it and returns it.

### Lines 49–51 — `correct_count`

```python
    @property
    def correct_count(self) -> int:
        return sum(r.correct for r in self.reps)
```

- **51** — `sum` of True/False counts the Trues (True = 1).

### Lines 53–68 — `summary()`: the four parts of the session score

```python
    def summary(self) -> dict:
        n = len(self.reps)
        if n == 0:
            return {"exercise": self.ex.id, "reps": 0}
        rom_achievement = float(np.mean([min(1.0, r.rom / self.ex.target_rom) for r in self.reps]))
        correct_ratio = self.correct_count / n
        durations = np.array([r.duration_s for r in self.reps])
        tempo = float(np.clip(1 - durations.std() / durations.mean(), 0, 1)) if n > 1 else 1.0
        live_ids = {e.id for e in self.ex.errors if e.type == "metric_max"}
        stability = sum(not (set(r.errors) & live_ids) for r in self.reps) / n
        score = 100 * (0.35 * rom_achievement + 0.35 * correct_ratio + 0.15 * tempo + 0.15 * stability)
        best = max(self.reps, key=lambda r: r.rom)
        error_counts: dict = {}
        for r in self.reps:
            for e in r.errors:
                error_counts[e] = error_counts.get(e, 0) + 1
```

- **55–56** — no reps → a tiny summary.
- **57** — **ROM achievement**: for each rep its ROM ÷ the target ROM (max 1), averaged.
- **58** — **correct ratio**: correct reps ÷ all reps.
- **59–60** — **tempo consistency**: 1 − (standard deviation ÷ mean) of the durations. Reps of equal length
  → 1; very uneven → near 0. With one rep it is 1.
- **61–62** — **stability**: the share of reps without any **live** error (lean, shrug, drift, swing).
  `set(r.errors) & live_ids` = the errors that are in both sets.
- **63** — the weighted session score: 35 % ROM + 35 % correct + 15 % tempo + 15 % stability.
- **64** — the rep with the biggest ROM.
- **65–68** — count how often each error happened.

> **Example.** 5 squats, ROM achievement 0.9, 3 of 5 correct (0.6), tempo 0.85, stability 0.8 →
> 100 × (0.35×0.9 + 0.35×0.6 + 0.15×0.85 + 0.15×0.8) = **77.3**.

### Lines 69–87 — the summary dict

```python
        return {
            "exercise": self.ex.id,
            "side": self.side,
            "duration_s": round(time.time() - self.started, 1),
            "reps": n,
            "correct": self.correct_count,
            "incorrect": n - self.correct_count,
            "best_rom_deg": best.rom,
            "best_peak_angle_deg": best.peak_angle,
            "target_angle_deg": self.ex.target_angle,
            "errors": error_counts,
            "parts": {
                "rom_achievement": round(rom_achievement, 3),
                "correct_ratio": round(correct_ratio, 3),
                "tempo_consistency": round(tempo, 3),
                "stability": round(stability, 3),
            },
            "session_score": round(score, 1),
        }
```

- **69–87** — everything in one dict: exercise, side, session length, counts, best ROM and peak, target,
  error counts, the four parts (rounded to 3 decimals) and the session score.

### Lines 89–94 — `save()`: write the JSON report

```python
    def save(self, folder: Path) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"session_{self.ex.id}_{time.strftime('%Y%m%d_%H%M%S')}.json"
        data = {"summary": self.summary(), "reps": [asdict(r) for r in self.reps]}
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path
```

- **90** — create the folder (`parents=True` also creates missing parent folders).
- **91** — file name with the date and time, e.g. `session_squat_20261006_201530.json`.
- **92** — the summary + every rep (`asdict`).
- **93** — write it nicely indented; `ensure_ascii=False` keeps Arabic readable.

---

## `pt_demo/tracker.py` — joins everything for one frame

**File:** [`prototype/pt_demo/tracker.py`](../../../prototype/pt_demo/tracker.py) — 135 lines

### Lines 1–20 — docstring, imports, two settings

```python
"""
ExerciseTracker: everything between the pose model and the screen.

pose landmarks -> smoothing -> side choice -> joint angle -> rep counter -> error rules -> results
It has no camera or drawing code, so it can be tested with synthetic poses (see tests/).
"""
from dataclasses import dataclass, field

import numpy as np

from .counter import ACTIVE, RepCounter
from .exercise import Exercise
from .filters import OneEuroFilter
from .geometry import joint_angle
from .landmarks import idx
from .rules import RepJudge
from .session import RepResult, Session

VISIBLE = 0.5            # landmarks below this visibility are not trusted
MISSING_GRACE_S = 1.0    # how long key joints may be hidden before we warn the patient
```

- **1–6** — the chain of steps; no camera or drawing code here, so tests can feed made-up poses.
- **7–17** — imports.
- **19** — points with visibility below 0.5 are not trusted.
- **20** — the key joints may be hidden for 1 s before we warn the patient (short hiding is normal).

### Lines 23–34 — `FrameResult`: what one frame produces

```python
@dataclass
class FrameResult:
    xy: np.ndarray | None = None
    vis: np.ndarray | None = None
    visible: bool = False
    side: str = "left"
    angle: float | None = None
    state: str = "REST"
    count: int = 0
    live_errors: set = field(default_factory=set)
    messages: list = field(default_factory=list)   # (priority, kind, text) candidates for the feedback manager
    rep: RepResult | None = None
```

- **25–34** — the points, visibility, whether the needed joints are visible, the side, the angle, the
  counter state and count, the live errors, the candidate messages `(priority, kind, text)`, and the
  finished rep (only on the frame where a rep ends).

### Lines 37–55 — `SidePicker`: which side to measure

```python
class SidePicker:
    """Picks the body side the camera sees best, and avoids flipping back and forth."""

    def __init__(self, joints: list, fixed: str = "auto"):
        self.joints = joints
        self.fixed = fixed
        self.score = {"left": 0.0, "right": 0.0}
        self.side = "left" if fixed == "auto" else fixed

    def update(self, vis: np.ndarray) -> str:
        if self.fixed != "auto":
            return self.fixed
        for s in ("left", "right"):
            v = float(np.mean([vis[idx(j, s)] for j in self.joints]))
            self.score[s] = 0.9 * self.score[s] + 0.1 * v
        other = "right" if self.side == "left" else "left"
        if self.score[other] > self.score[self.side] + 0.15:
            self.side = other
        return self.side
```

- **40–44** — the joints of the exercise, a fixed side (or `auto`), a running score per side, the
  current side.
- **47–48** — side forced by the user → always that side.
- **49–51** — each side's score = smoothed average visibility of its joints (90 % old + 10 % new).
- **52–54** — switch only if the other side is clearly better (+0.15). Without this margin the side
  could flip back and forth when both are similar.
- **55** — return the chosen side.

### Lines 58–78 — create the tracker, reset, smoothing

```python
class ExerciseTracker:
    def __init__(self, exercise: Exercise, side: str = "auto", lang: str = "en", smooth: bool = True):
        self.ex = exercise
        self.lang = lang
        self.filter = OneEuroFilter() if smooth else None
        self.sides = SidePicker(list(exercise.angle_points), side)
        self.counter = RepCounter(exercise.direction, exercise.enter_angle, exercise.exit_angle,
                                  exercise.min_rep_seconds)
        self.judge = RepJudge(exercise)
        self.session = Session(exercise)
        self._missing_since = None
        self._correct_streak = 0

    def reset(self):
        self.counter.reset()
        self.session = Session(self.ex, self.sides.side)
        self._correct_streak = 0

    def _smooth(self, xy, t):
        xy = np.array(xy, dtype=float)
        return self.filter(xy, t) if self.filter is not None else xy
```

- **59–69** — the exercise, the language, the One-Euro filter (unless turned off), the side picker, the
  counter (with the exercise's lines), the judge, a new session, "missing since" and the streak of
  correct reps.
- **71–74** — `reset()`: new counter state and a new session (keeps the side).
- **76–78** — `_smooth()`: filter the points if the filter is on.

### Lines 80–97 — `process()`: first steps

```python
    def process(self, xy, vis, t: float) -> FrameResult:
        """Process one frame. `xy` is (33, 2) pixels or None when no person was found."""
        res = FrameResult(side=self.sides.side, state=self.counter.state, count=self.counter.count,
                          live_errors=set(self.judge.flagged) if self.counter.state == ACTIVE else set())
        if xy is None:
            return self._missing(res, t)

        vis = np.asarray(vis, dtype=float)
        side = self.sides.update(vis)
        self.session.side = side
        xy = self._smooth(xy, t)
        res.xy, res.vis, res.side = xy, vis, side

        needed = [idx(j, side) for j in self.ex.required]
        if np.min(vis[needed]) < VISIBLE:
            return self._missing(res, t)
        self._missing_since = None
        res.visible = True
```

- **82–83** — prepare the result with the current side/state/count; show the flagged errors only while
  a rep is active.
- **84–85** — no person → handle "missing".
- **87–89** — choose the side from the visibility; store it in the session.
- **90–91** — smooth the points; store them in the result.
- **93–95** — if one of the required joints is not visible enough → "missing".
- **96–97** — visible again → clear the missing timer.

### Lines 99–109 — angle, counter, live errors

```python
        a, b, c = (xy[idx(j, side)] for j in self.ex.angle_points)
        angle = joint_angle(a, b, c)
        res.angle = angle
        event = self.counter.update(angle, t)

        if event and event.kind == "started":
            self.judge.start(xy, side)
        if self.counter.state == ACTIVE:
            for rule in self.judge.update(xy):
                res.messages.append((rule.weight, "error", rule.text(self.lang)))
            res.live_errors = set(self.judge.flagged)
```

- **99** — the 3 points of the angle for this side (a generator unpacked into a, b, c).
- **100–101** — the angle (geometry.py).
- **102** — give it to the counter; maybe an event comes back.
- **104–105** — a rep started → the judge takes the current pose as the baseline.
- **106–109** — during a rep → live checks; each new error becomes a message with its **weight as
  priority**; update the live errors.

### Lines 111–128 — a rep just finished

```python
        if event and event.kind == "completed":
            errors = self.judge.finish(event.rep)
            res.rep = self.session.add(event.rep, errors)
            if errors:
                self._correct_streak = 0
                top = errors[0]
                if top.id not in self.judge.flagged:   # live errors were already announced
                    res.messages.append((top.weight, "error", top.text(self.lang)))
            else:
                self._correct_streak += 1
                if self._correct_streak % 3 == 0:
                    res.messages.append((0, "good", "Great, keep going!" if self.lang == "en" else "رائع، استمر!"))
                else:
                    res.messages.append((0, "good", "Good rep!" if self.lang == "en" else "تكرار ممتاز!"))
            res.live_errors = set(r.id for r in errors)

        res.state, res.count = self.counter.state, self.counter.count
        return res
```

- **112–113** — the final error list; store the rep in the session (with its score).
- **114–118** — errors → reset the streak; say the most important error **unless** it was a live error
  that was already announced during the rep.
- **119–124** — no error → count the streak; every 3rd correct rep "Great, keep going!", otherwise
  "Good rep!" (priority 0 = lowest; Arabic text if `lang` is not English).
- **125** — the rep's errors (the skeleton turns red if any).
- **127–128** — copy the counter's state and count; return the result.

### Lines 130–135 — `_missing()`

```python
    def _missing(self, res: FrameResult, t: float) -> FrameResult:
        if self._missing_since is None:
            self._missing_since = t
        if t - self._missing_since > MISSING_GRACE_S:
            res.messages.append((1, "info", "Make sure your whole body is visible."))
        return res
```

- **131–132** — remember when the joints first went missing.
- **133–134** — missing for more than 1 s → ask the patient to show the whole body.

---

## `pt_demo/feedback.py` — one message at a time (and voice)

**File:** [`prototype/pt_demo/feedback.py`](../../../prototype/pt_demo/feedback.py) — 69 lines

### Lines 1–8 — timing settings

```python
"""Feedback manager: one message at a time, most important first, with a cool-down. Optional voice."""
import subprocess
import sys

COOLDOWN_S = 2.5        # a message stays at least this long unless something more important comes
SHOW_S = 2.5            # how long a message stays on screen
REPEAT_GAP_S = 6.0      # the same sentence is not repeated within 6 seconds
PENDING_MAX_S = 2.0     # a waiting message is dropped if it could not be shown within 2 seconds
```

- **2–3** — `subprocess` (start PowerShell for the voice), `sys` (which system).
- **5** — a shown message stays at least 2.5 s unless a more important one comes.
- **6** — a message stays on screen 2.5 s.
- **7** — the same sentence is not repeated within 6 s (nagging).
- **8** — a waiting message older than 2 s is dropped (it would be out of date).

### Lines 11–27 — `Speaker`: the Windows voice

```python
class Speaker:
    """Speaks English text with the Windows built-in voice (System.Speech) without blocking the video."""

    def __init__(self):
        self.enabled = sys.platform == "win32"
        self._proc = None

    def say(self, text: str):
        if not self.enabled or (self._proc is not None and self._proc.poll() is None):
            return  # still speaking the previous message
        safe = text.replace("'", "''")
        cmd = ("Add-Type -AssemblyName System.Speech; "
               "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 1; "
               f"$s.Speak('{safe}')")
        self._proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", cmd],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
```

- **15** — only on Windows. **16** — the running speech process, if any.
- **19–20** — do not start a new sentence while the previous one is still being spoken
  (`poll()` returns `None` while the process is running).
- **21** — double the `'` characters so a sentence like "Don't swing" cannot break the PowerShell command.
- **22–24** — the PowerShell command: load the speech library, create a voice, speak the text.
- **25–27** — start PowerShell **in the background** (`Popen` does not wait), hide its output and its
  window, so the video never freezes while speaking.

### Lines 30–43 — `Feedback`: state

```python
class Feedback:
    """
    Call offer() every frame with the new candidate messages: (priority, kind, text).
    - During the cool-down only a MORE important message can replace the one on screen.
    - Otherwise the best candidate waits (up to 2 s) and is shown when the cool-down ends.
    """

    def __init__(self, voice: bool = False):
        self.voice = voice
        self.speaker = Speaker()
        self.text, self.kind, self.priority = "", "info", -1
        self._shown_at = -1e9
        self._pending = None          # ((priority, kind, text), time offered)
        self._history: dict = {}
```

- **31–35** — the rules in words.
- **38–39** — voice on/off and the speaker.
- **40** — the message on screen, its kind and priority (none yet: −1).
- **41** — when it was shown (long ago).
- **42** — the waiting message and when it was offered.
- **43** — when each sentence was last shown (for the repeat gap).

### Lines 45–64 — `offer()`: choose what to show

```python
    def offer(self, candidates: list, now: float):
        if candidates:
            best = max(candidates, key=lambda c: c[0])
            if self._pending is None or best[0] > self._pending[0][0]:
                self._pending = (best, now)
        if self._pending is None:
            return
        (priority, kind, text), since = self._pending
        if now - since > PENDING_MAX_S:
            self._pending = None
            return
        if now - self._shown_at < COOLDOWN_S and priority <= self.priority:
            return  # wait: what is on screen is at least as important
        self._pending = None
        if now - self._history.get(text, -1e9) < REPEAT_GAP_S:
            return
        self.text, self.kind, self.priority, self._shown_at = text, kind, priority, now
        self._history[text] = now
        if self.voice:
            self.speaker.say(text)
```

- **46–49** — take the most important new candidate; it becomes the waiting message if nothing is
  waiting or it is more important than what is waiting.
- **50–51** — nothing waiting → nothing to do.
- **52** — unpack the waiting message.
- **53–55** — waited too long (> 2 s) → drop it.
- **56–57** — during the cool-down, a message that is **not more important** than the one on screen
  waits.
- **58** — it will be handled now: remove it from the waiting place.
- **59–60** — same sentence shown less than 6 s ago → skip.
- **61–62** — show it: text, kind, priority, time; remember it in the history.
- **63–64** — speak it if the voice is on.

### Lines 66–69 — `current()`

```python
    def current(self, now: float):
        if now - self._shown_at <= SHOW_S:
            return self.text, self.kind
        return None, None
```

- **67–69** — the message if it was shown less than 2.5 s ago, otherwise nothing (the banner disappears).

> **Example (the test):** t=0 "Good rep!" (priority 0) is shown. t=1 "Keep your chest up." (priority 8)
> → more important → replaces it at once. t=2 "Great, keep going!" (0) → waits. t=3.6 the cool-down is
> over → the waiting message appears. t=7 the same sentence again → not repeated (6-s gap).

---

## Summary
- Exercises are data (JSON): angle points, direction, rest/enter/exit/target angles, errors with weights.
- `sign` (+1/−1) lets one piece of code handle exercises where the angle grows or shrinks.
- Two threshold lines (hysteresis) stop jitter from creating fake reps; the rep starts at the last rest moment.
- Errors: live (`metric_max`, once per rep) and end-of-rep (`rom`, `too_fast`); score = 100 × (1 − lost weight / total).
- Feedback shows one message at a time: priority, cool-down, waiting queue, no repeats within 6 s.

---

*Matches the code on 2026-10-17.*
