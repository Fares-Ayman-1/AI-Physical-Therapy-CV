# 03 — Demo app: the tests

A **test** is a small program that runs the real code on a known input and checks the answer with
`assert` (if the condition is False, the test stops with an error). These tests need **no camera**:
they build fake skeletons with known angles ("simulated people") and feed them to the real tracker,
so we know exactly how many reps and which errors must be found.

Run them with:

```bash
python prototype/tests/test_logic.py
```

---

## `tests/test_logic.py`

**File:** [`prototype/tests/test_logic.py`](../../../prototype/tests/test_logic.py) — 169 lines

### Lines 1–17 — docstring and imports

```python
"""
Tests that need no camera: simulated people doing reps (good and bad) go through the real tracker.

    python -m pytest tests          (or)          python tests/test_logic.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pt_demo.counter import RepCounter                    # noqa: E402
from pt_demo.exercise import list_exercises, load_exercise  # noqa: E402
from pt_demo.geometry import joint_angle, tilt_from_vertical  # noqa: E402
from pt_demo.landmarks import NAMES                       # noqa: E402
from pt_demo.tracker import ExerciseTracker               # noqa: E402
```

- **1–5** — what the file tests and the two ways to run it (pytest or plain Python).
- **6–7** — `sys` and `Path`.
- **9** — numpy.
- **11** — the tests are in `prototype/tests/`; this line adds `prototype/` to the places Python looks for
  modules, so `import pt_demo` works. (`parents` of this file: `.parent` = tests, `.parent.parent` = prototype.)
- **13–17** — import the real parts we test. `# noqa: E402` tells the style checker "yes, the import
  comes after other code on purpose".

### Lines 19–30 — shared helpers

```python
FPS = 30
rng = np.random.default_rng(0)


def bump(u):
    """0 -> 1 -> 0 smoothly for u in [0, 1]."""
    return 0.5 - 0.5 * np.cos(2 * np.pi * u)


def put(xy, name, p):
    for side in ("left", "right"):
        xy[NAMES[f"{side}_{name}"]] = p
```

- **19** — the simulated camera runs at 30 frames per second.
- **20** — a random generator with a fixed **seed** (0): the "random" noise is the same at every run,
  so a test never passes one day and fails the next.
- **23–25** — `bump(u)`: goes smoothly 0 → 1 → 0 while `u` goes 0 → 1 (a cosine curve). It shapes one
  repetition: down and back up.
- **28–30** — `put()`: put the same position for the left AND right version of a point (in a side view
  both sides are on top of each other).

### Lines 33–53 — a simulated person doing a squat (side view)

```python
# ---------------------------------------------------------------- simulated squat (side view)
def squat_pose(knee_deg, lean_deg):
    xy = np.zeros((33, 2))
    ankle = np.array([320.0, 420.0])
    knee = ankle + (0, -110)
    th = np.radians(knee_deg)
    hip = knee + 110 * np.array([-np.sin(th), np.cos(th)])       # hip moves back as the knee bends
    ph = np.radians(lean_deg)
    shoulder = hip + 130 * np.array([np.sin(ph), -np.cos(ph)])  # trunk leans forward
    for name, p in [("ankle", ankle), ("knee", knee), ("hip", hip), ("shoulder", shoulder),
                    ("ear", shoulder + (5, -45)), ("elbow", shoulder + (20, 60)), ("wrist", shoulder + (45, 100)),
                    ("heel", ankle + (-10, 10)), ("foot", ankle + (25, 12))]:
        put(xy, name, p)
    xy[0] = shoulder + (20, -40)
    return xy + rng.normal(0, 1.0, xy.shape)


def side_view_visibility():
    vis = np.full(33, 0.3)                     # the far (right) side is hidden
    vis[[0, 7, 11, 13, 15, 23, 25, 27, 29, 31]] = 0.95
    return vis
```

- **34** — build a pose for a given knee angle and trunk lean (degrees).
- **35** — 33 points, all at (0, 0) to start.
- **36–37** — the ankle at a fixed place; the knee 110 px straight above it.
- **38–39** — the hip: 110 px from the knee, in the direction that makes exactly `knee_deg` at the knee
  (trigonometry: `sin`/`cos` of the angle). As the knee bends, the hip moves back and down.
- **40–41** — the shoulder: 130 px from the hip, leaning forward by `lean_deg`.
- **42–45** — place the ear, elbow, wrist, heel and foot relative to those points (both sides).
- **46** — the nose. **47** — add 1-px random noise, like a real camera.
- **50–53** — visibility in a side view: the near side (left) points 0.95, the hidden side 0.3. The
  tracker should therefore pick the **left** side.

### Lines 56–75 — `run_squats`: play a whole session

```python
def run_squats(reps):
    """reps: list of (bottom knee angle, seconds, peak trunk lean)."""
    tracker = ExerciseTracker(load_exercise("squat"))
    vis, t, results = side_view_visibility(), 0.0, []

    def frames(seconds, knee_fn, lean_fn):
        nonlocal t
        n = int(seconds * FPS)
        for i in range(n):
            u = i / max(n - 1, 1)
            res = tracker.process(squat_pose(knee_fn(u), lean_fn(u)), vis, t)
            if res.rep:
                results.append(res.rep)
            t += 1 / FPS

    frames(1.0, lambda u: 170, lambda u: 15)
    for bottom, seconds, lean in reps:
        frames(seconds, lambda u, b=bottom: 170 - (170 - b) * bump(u), lambda u, l=lean: 15 + (l - 15) * bump(u))
        frames(0.7, lambda u: 170, lambda u: 15)
    return tracker, results
```

- **57** — each rep is described by (deepest knee angle, duration in seconds, biggest trunk lean).
- **58** — a real tracker with the real `squat.json`.
- **59** — visibility, the clock `t`, and the list of finished reps.
- **61–69** — `frames(...)`: produce `seconds × 30` frames; `u` goes 0 → 1 over them; the knee angle and
  lean come from the given functions; feed each frame to the tracker; keep every finished rep; advance
  the clock. `nonlocal t` lets this inner function change `t` of the outer function.
- **71** — 1 second of standing still (knee 170°, lean 15°).
- **72–74** — for every rep: one movement shaped by `bump` (170° → bottom → 170°, lean 15° → peak → 15°),
  then 0.7 s standing. `b=bottom` and `l=lean` "freeze" the current values inside the lambda (otherwise
  every lambda would see the last loop values — a classic Python trap).
- **75** — return the tracker and the reps.

### Lines 78–81 — the angle maths

```python
def test_geometry():
    assert abs(joint_angle((400, 400), (550, 600), (450, 800)) - 116.57) < 0.1   # example from the guide
    assert abs(tilt_from_vertical((0, 100), (0, 0))) < 1e-6                      # straight up
    assert abs(tilt_from_vertical((0, 100), (100, 0)) - 45) < 1e-6
```

- **79** — the example from the guide must give 116.57° (±0.1).
- **80** — a line straight up has 0° tilt; `1e-6` = "practically zero".
- **81** — a 45° line gives 45°.

### Lines 84–86 — every exercise file loads

```python
def test_all_exercise_files_load():
    for name in list_exercises():
        load_exercise(name)
```

- **85–86** — load every JSON file; a broken file (e.g. enter/exit lines in the wrong order) would raise
  an error here.

### Lines 89–93 — jitter does not make reps

```python
def test_counter_ignores_jitter_near_one_line():
    counter = RepCounter("decrease", enter_angle=140, exit_angle=160, min_rep_seconds=0.8)
    for i in range(300):            # standing still, shaking around 160 deg
        counter.update(160 + rng.normal(0, 4), i / FPS)
    assert counter.count == 0
```

- **90** — a counter with the squat's lines (enter 140°, exit 160°).
- **91–92** — 300 frames (10 s) of an angle shaking around 160° (random, ±4° typical).
- **93** — the count must still be **0** (hysteresis, page 02).

### Lines 96–108 — a full squat session with known mistakes

```python
def test_squat_session():
    reps = [(95, 2.4, 30),    # good
            (122, 2.4, 25),   # not deep enough
            (95, 1.4, 30),    # too fast
            (95, 2.4, 62),    # leans forward too much
            (95, 2.4, 30)]    # good
    tracker, results = run_squats(reps)
    got = [sorted(r.errors) for r in results]
    assert got == [[], ["incomplete_rom"], ["too_fast"], ["trunk_lean"], []], got
    assert tracker.sides.side == "left"
    s = tracker.session.summary()
    assert s["reps"] == 5 and s["correct"] == 2
    assert results[1].score < 100 and results[0].score == 100
```

- **97–101** — 5 reps: good; not deep enough (122°); too fast (1.4 s); leaning too much (62°); good.
- **102** — play them.
- **103–104** — the errors found for each rep must be exactly `[]`, `["incomplete_rom"]`, `["too_fast"]`,
  `["trunk_lean"]`, `[]`. The `, got` part prints what was found if the test fails.
- **105** — the tracker must have chosen the visible (left) side.
- **106–107** — 5 reps, 2 correct.
- **108** — a rep with an error scores below 100; a good rep scores 100.

### Lines 111–127 — a simulated person raising the arm (front view)

```python
# ---------------------------------------------------------------- simulated shoulder abduction (front view)
def abduction_pose(arm_deg, shrug_px):
    xy = np.zeros((33, 2))
    pts = {"left": (360.0, 1), "right": (280.0, -1)}   # the person's left appears on the image right
    for side, (x, d) in pts.items():
        sh = np.array([x, 200.0 - (shrug_px if side == "left" else 0)])
        a = np.radians(arm_deg if side == "left" else 20)
        elbow = sh + 90 * np.array([d * np.sin(a), np.cos(a)])
        xy[NAMES[f"{side}_shoulder"]] = sh
        xy[NAMES[f"{side}_elbow"]] = elbow
        xy[NAMES[f"{side}_wrist"]] = elbow + 80 * np.array([d * np.sin(a), np.cos(a)])
        xy[NAMES[f"{side}_hip"]] = (x - 10 * d, 380.0)
        xy[NAMES[f"{side}_ear"]] = (x - 15 * d, 150.0)
        xy[NAMES[f"{side}_knee"]] = (x - 10 * d, 500.0)
        xy[NAMES[f"{side}_ankle"]] = (x - 10 * d, 610.0)
    xy[0] = (320.0, 140.0)
    return xy + rng.normal(0, 0.8, xy.shape)
```

- **112** — pose for a given arm angle and a shrug (shoulder raised by `shrug_px` pixels).
- **114** — in a front view the person's left appears on the image **right**: x position and direction
  (+1 / −1) for each side.
- **115–125** — for each side: the shoulder (the left one raised by the shrug), the arm angle (the left
  arm moves, the right stays at 20°), the elbow and wrist along the arm, and hip, ear, knee and ankle
  below and above.
- **126–127** — the nose, and 0.8-px noise.

### Lines 130–147 — shoulder abduction session

```python
def test_shoulder_abduction_session():
    tracker = ExerciseTracker(load_exercise("shoulder_abduction"), side="left")
    vis, t, results = np.full(33, 0.95), 0.0, []
    plan = [(150, 0), (120, 0), (150, 25)]     # good, too low, shrugging
    segments = [(1.0, lambda u: 20, lambda u: 0)]
    for top, shrug in plan:
        segments.append((2.6, lambda u, a=top: 20 + (a - 20) * bump(u), lambda u, s=shrug: s * bump(u)))
        segments.append((0.7, lambda u: 20, lambda u: 0))
    for seconds, arm, shrug in segments:
        n = int(seconds * FPS)
        for i in range(n):
            u = i / max(n - 1, 1)
            res = tracker.process(abduction_pose(arm(u), shrug(u)), vis, t)
            if res.rep:
                results.append(res.rep)
            t += 1 / FPS
    got = [sorted(r.errors) for r in results]
    assert got == [[], ["incomplete_rom"], ["shoulder_shrug"]], got
```

- **131** — tracker with the side fixed to "left".
- **132** — all points visible (front view).
- **133** — 3 reps: good (150°), too low (120°), good height but with a 25-px shrug.
- **134–137** — build the segments: 1 s rest, then for each rep a 2.6-s movement and 0.7 s rest.
- **138–145** — play every frame through the tracker, as in `run_squats`.
- **146–147** — expected errors: none, `incomplete_rom`, `shoulder_shrug`.

### Lines 150–161 — the feedback timing rules

```python
def test_feedback_priority_and_cooldown():
    from pt_demo.feedback import Feedback
    fb = Feedback()
    fb.offer([(0, "good", "Good rep!")], 0.0)
    fb.offer([(8, "error", "Keep your chest up.")], 1.0)     # more important: replaces at once
    assert fb.current(1.0)[0] == "Keep your chest up."
    fb.offer([(0, "good", "Great, keep going!")], 2.0)       # less important: waits for the cool-down
    assert fb.current(2.0)[0] == "Keep your chest up."
    fb.offer([], 3.6)                                         # cool-down over -> the waiting message appears
    assert fb.current(3.6)[0] == "Great, keep going!"
    fb.offer([(0, "good", "Great, keep going!")], 7.0)       # same sentence within 6 s is not repeated
    assert fb.current(7.0)[0] is None
```

- **151–152** — a feedback manager (import inside the test: only this test needs it).
- **153** — t=0: "Good rep!" (priority 0) is shown.
- **154–155** — t=1: an error (priority 8) is more important → it replaces the message at once.
- **156–157** — t=2: a priority-0 message must wait; the error stays on screen.
- **158–159** — t=3.6: the cool-down is over → the waiting message appears.
- **160–161** — t=7: the same sentence again, less than 6 s later → not shown.

### Lines 164–169 — run all tests without pytest

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

- **165** — `globals()` = everything defined in this file; go through it.
- **166–168** — every function whose name starts with `test_` is called; if no `assert` failed, print PASS.
- **169** — reaching this line means every test passed.

---

## Summary
- Tests build fake people with **known** angles, so the right answer is known in advance.
- A fixed random seed makes the tests repeat exactly.
- They check the maths, the files, the counter (no fake reps), the errors per rep, the side choice, the
  scores and the feedback timing — all without a camera.

---

*Matches the code on 2026-10-17.*
