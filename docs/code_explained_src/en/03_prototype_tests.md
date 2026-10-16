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

@file prototype/tests/test_logic.py

### Lines 1–17 — docstring and imports
@code prototype/tests/test_logic.py 1-17

- **1–5** — what the file tests and the two ways to run it (pytest or plain Python).
- **6–7** — `sys` and `Path`.
- **9** — numpy.
- **11** — the tests are in `prototype/tests/`; this line adds `prototype/` to the places Python looks for
  modules, so `import pt_demo` works. (`parents` of this file: `.parent` = tests, `.parent.parent` = prototype.)
- **13–17** — import the real parts we test. `# noqa: E402` tells the style checker "yes, the import
  comes after other code on purpose".

### Lines 19–30 — shared helpers
@code prototype/tests/test_logic.py 19-30

- **19** — the simulated camera runs at 30 frames per second.
- **20** — a random generator with a fixed **seed** (0): the "random" noise is the same at every run,
  so a test never passes one day and fails the next.
- **23–25** — `bump(u)`: goes smoothly 0 → 1 → 0 while `u` goes 0 → 1 (a cosine curve). It shapes one
  repetition: down and back up.
- **28–30** — `put()`: put the same position for the left AND right version of a point (in a side view
  both sides are on top of each other).

### Lines 33–53 — a simulated person doing a squat (side view)
@code prototype/tests/test_logic.py 33-53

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
@code prototype/tests/test_logic.py 56-75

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
@code prototype/tests/test_logic.py 78-81

- **79** — the example from the guide must give 116.57° (±0.1).
- **80** — a line straight up has 0° tilt; `1e-6` = "practically zero".
- **81** — a 45° line gives 45°.

### Lines 84–86 — every exercise file loads
@code prototype/tests/test_logic.py 84-86

- **85–86** — load every JSON file; a broken file (e.g. enter/exit lines in the wrong order) would raise
  an error here.

### Lines 89–93 — jitter does not make reps
@code prototype/tests/test_logic.py 89-93

- **90** — a counter with the squat's lines (enter 140°, exit 160°).
- **91–92** — 300 frames (10 s) of an angle shaking around 160° (random, ±4° typical).
- **93** — the count must still be **0** (hysteresis, page 02).

### Lines 96–108 — a full squat session with known mistakes
@code prototype/tests/test_logic.py 96-108

- **97–101** — 5 reps: good; not deep enough (122°); too fast (1.4 s); leaning too much (62°); good.
- **102** — play them.
- **103–104** — the errors found for each rep must be exactly `[]`, `["incomplete_rom"]`, `["too_fast"]`,
  `["trunk_lean"]`, `[]`. The `, got` part prints what was found if the test fails.
- **105** — the tracker must have chosen the visible (left) side.
- **106–107** — 5 reps, 2 correct.
- **108** — a rep with an error scores below 100; a good rep scores 100.

### Lines 111–127 — a simulated person raising the arm (front view)
@code prototype/tests/test_logic.py 111-127

- **112** — pose for a given arm angle and a shrug (shoulder raised by `shrug_px` pixels).
- **114** — in a front view the person's left appears on the image **right**: x position and direction
  (+1 / −1) for each side.
- **115–125** — for each side: the shoulder (the left one raised by the shrug), the arm angle (the left
  arm moves, the right stays at 20°), the elbow and wrist along the arm, and hip, ear, knee and ankle
  below and above.
- **126–127** — the nose, and 0.8-px noise.

### Lines 130–147 — shoulder abduction session
@code prototype/tests/test_logic.py 130-147

- **131** — tracker with the side fixed to "left".
- **132** — all points visible (front view).
- **133** — 3 reps: good (150°), too low (120°), good height but with a 25-px shrug.
- **134–137** — build the segments: 1 s rest, then for each rep a 2.6-s movement and 0.7 s rest.
- **138–145** — play every frame through the tracker, as in `run_squats`.
- **146–147** — expected errors: none, `incomplete_rom`, `shoulder_shrug`.

### Lines 150–161 — the feedback timing rules
@code prototype/tests/test_logic.py 150-161

- **151–152** — a feedback manager (import inside the test: only this test needs it).
- **153** — t=0: "Good rep!" (priority 0) is shown.
- **154–155** — t=1: an error (priority 8) is more important → it replaces the message at once.
- **156–157** — t=2: a priority-0 message must wait; the error stays on screen.
- **158–159** — t=3.6: the cool-down is over → the waiting message appears.
- **160–161** — t=7: the same sentence again, less than 6 s later → not shown.

### Lines 164–169 — run all tests without pytest
@code prototype/tests/test_logic.py 164-169

- **165** — `globals()` = everything defined in this file; go through it.
- **166–168** — every function whose name starts with `test_` is called; if no `assert` failed, print PASS.
- **169** — reaching this line means every test passed.

---

## Summary
- Tests build fake people with **known** angles, so the right answer is known in advance.
- A fixed random seed makes the tests repeat exactly.
- They check the maths, the files, the counter (no fake reps), the errors per rep, the side choice, the
  scores and the feedback timing — all without a camera.
