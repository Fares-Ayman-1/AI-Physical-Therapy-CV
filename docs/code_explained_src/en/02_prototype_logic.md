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

@file prototype/exercises/squat.json

@code prototype/exercises/squat.json 1-15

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

@code prototype/exercises/squat.json 16-25

- **16** — `errors`: the list of mistakes to check.
- **17–18** — `incomplete_rom` (type `rom`): not deep enough. `weight` 10 = how much it costs in the
  score. `dimension` = the FitAQA quality group. `message` in English and Arabic.
- **19–21** — `trunk_lean` (type `metric_max`): during the rep, the measurement `trunk_tilt` must stay
  below `threshold` 50°; above it = chest dropping forward. Weight 8.
- **22–23** — `too_fast` (type `too_fast`): a rep shorter than `min_seconds` 1.5 s. Weight 4.
- **24–25** — close the list and the object.

### `shoulder_abduction.json`

@file prototype/exercises/shoulder_abduction.json

@code prototype/exercises/shoulder_abduction.json 1-15

- Same keys as the squat. Differences:
- **5–6** — filmed from the **front**; the arm is raised to the side.
- **7** — the angle at the **shoulder** between hip–shoulder–elbow.
- **8** — `increase`: the angle grows from ~20° (arm down) to the target 150°.
- **9–12** — rest 20°, a rep starts above 60°, ends below 35°, target 150°.
- **15** — required points: shoulder, elbow and hip.

@code prototype/exercises/shoulder_abduction.json 16-28

- **17–18** — arm not high enough (weight 10).
- **19–21** — `trunk_lean` uses `trunk_tilt_change`: leaning **sideways more than 10° compared with the
  start of the rep** (patients lean to cheat the height). Weight 8.
- **22–24** — `shoulder_shrug`: `shoulder_elevation` above 0.35 = the shoulder moved 35 % closer to the
  ear. Weight 6.
- **25–26** — too fast (weight 4).

### `elbow_flexion.json`

@file prototype/exercises/elbow_flexion.json

@code prototype/exercises/elbow_flexion.json 1-15

- **5–6** — side view, working arm toward the camera.
- **7** — the angle at the **elbow**: shoulder–elbow–wrist.
- **8–12** — decreasing: rest 160° (arm straight), starts below 120°, ends above 145°, target 50°.
- **15** — the hip is also required (for the body-swing check).

@code prototype/exercises/elbow_flexion.json 16-28

- **17–18** — not bent enough (10).
- **19–21** — `upper_arm_drift`: the upper arm moves more than 25° away from its start position
  (the shoulder helps — a common cheat). Weight 8.
- **22–24** — `body_swing`: the trunk tilts more than 10° compared with the start (swinging). Weight 6.
- **25–26** — too fast (4).

---

## `pt_demo/exercise.py` — reading the JSON into Python objects

@file prototype/pt_demo/exercise.py

### Lines 1–6
@code prototype/pt_demo/exercise.py 1-6

- **2** — `json` reads JSON text into Python dicts and lists.
- **3** — `dataclass` (primer 4.3). **4** — `Path`.
- **6** — the folder `prototype/exercises/`.

### Lines 9–21 — `ErrorRule`: one error
@code prototype/pt_demo/exercise.py 9-21

- **11–14** — every error has an `id`, a `type` (`rom`, `too_fast` or `metric_max`), a `weight` and the
  `message` dict.
- **15–18** — optional fields with defaults; only some types use them (comments say which).
- **20–21** — `text(lang)`: the message in the wanted language; `or` falls back to English if that
  language is missing.

### Lines 24–40 — `Exercise`: the whole exercise
@code prototype/pt_demo/exercise.py 24-40

- **26–40** — one field per JSON key. The comments on 30, 32, 34 and 35 explain the important ones:
  the angle is at the middle point; `direction`; the **enter** line starts a rep; the **exit** line ends
  it ("hysteresis").

### Lines 42–56 — computed values
@code prototype/pt_demo/exercise.py 42-56

- **42–44** — `sign`: +1 for `increase`, −1 for `decrease`. Multiplying angles by `sign` lets the SAME
  code handle both kinds of exercise ("further into the movement" always means "bigger").
- **46–48** — `target_rom`: the full range wanted, e.g. squat |100 − 170| = 70°.
- **50–52** — `progress(angle)`: 0 at rest, 1 at the target (used by the progress bar).
  Squat at 135°: (−1 × (135 − 170)) / 70 = 35 / 70 = **0.5**.
- **54–56** — `total_weight`: the sum of all error weights (squat: 10 + 8 + 4 = 22).

### Lines 59–74 — `load_exercise(name)`
@code prototype/pt_demo/exercise.py 59-74

- **60–62** — accept a full path to a `.json` file, or just a name like `"squat"` → `exercises/squat.json`.
- **63** — read and parse the file (UTF-8, because of the Arabic messages).
- **64** — build an `ErrorRule` for every error. `{k: v for ... if not k.startswith("_")}` drops comment
  keys; `**` passes the dict as named arguments (`ErrorRule(id=..., type=..., ...)`).
- **65–71** — build the `Exercise`. `tuple(...)` makes the points list unchangeable.
- **72–73** — a safety check: the enter line must be further into the movement than the exit line,
  otherwise hysteresis would not work. A wrong file stops at once with a clear message.
- **74** — return the exercise.

### Lines 77–78 — `list_exercises()`
@code prototype/pt_demo/exercise.py 77-78

- **77–78** — the names of all JSON files (`p.stem` = file name without `.json`), sorted.
  `run_demo.py` uses this list for `--exercise` choices.

---

## `pt_demo/counter.py` — counting repetitions

@file prototype/pt_demo/counter.py

### Lines 1–4
@code prototype/pt_demo/counter.py 1-4

- **1** — a "two-state machine with two threshold lines".
- **4** — the two states as constants (avoids typing mistakes in strings).

### Lines 7–30 — `RepStats`: what we remember about one rep
@code prototype/pt_demo/counter.py 7-30

- **9–13** — start time and angle, the time and angle of the deepest (or highest) point, the end time.
- **15–17** — `duration` = end − start.
- **19–21** — `rom` (range of motion) = how far the angle travelled from the start to the peak.
- **23–26** — `going_s`: time to reach the peak (e.g. going down in a squat).
- **28–30** — `returning_s`: time to come back.

### Lines 33–36 — `RepEvent`
@code prototype/pt_demo/counter.py 33-36

- **35–36** — what just happened (`started`, `completed` or `ignored`) and the rep it concerns.

### Lines 39–53 — the counter and its settings
@code prototype/pt_demo/counter.py 39-53

- **40–46** — the docstring draws the machine: REST → (passes the enter line) → ACTIVE → (passes back over
  the exit line) → REST and +1 rep. Between the lines nothing changes.
- **49** — `sign` as in exercise.py.
- **50–51** — store both lines **multiplied by sign**, so the comparisons below are the same for squats
  (decrease) and arm raises (increase).
- **52** — shortest real rep. **53** — start empty.

### Lines 55–60 — `reset()`
@code prototype/pt_demo/counter.py 55-60

- **56–60** — state REST, count 0, no current rep, and no "last rest moment" yet.

### Lines 62–73 — `update()` while at REST
@code prototype/pt_demo/counter.py 62-73

- **63** — `x` = the angle times sign ("how far into the movement").
- **65–66** — while still behind the exit line (fully at rest), remember this moment and angle. The rep's
  start will be the **last moment at rest**, so the duration covers the whole movement.
- **67–72** — crossing the enter line → ACTIVE; create the rep's stats (start = last rest moment, or now
  if we never saw rest); report `started`.
- **73** — otherwise nothing happened.

### Lines 75–87 — `update()` while ACTIVE
@code prototype/pt_demo/counter.py 75-87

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

@file prototype/pt_demo/rules.py

### Lines 1–7
@code prototype/pt_demo/rules.py 1-7

- **1** — two kinds of checks: **live** (every frame during a rep → instant feedback) and **end-of-rep**.
- **2–7** — numpy and the app parts it needs.

### Lines 10–17 — trunk measurements
@code prototype/pt_demo/rules.py 10-17

- Every metric function gets the current points `xy`, the `side` and `base` = the points at the **start
  of the rep**, and returns a number (or `None`).
- **12–13** — `_trunk_tilt`: the absolute lean (used by the squat: chest forward).
- **16–17** — `_trunk_tilt_change`: the lean **compared with the start of the rep** (sideways lean,
  body swing). Comparing with the start removes the person's normal posture.

### Lines 20–27 — `_shoulder_elevation` (shrug)
@code prototype/pt_demo/rules.py 20-27

- **22** — the ear and shoulder points of that side.
- **23–24** — vertical gap shoulder → ear now and at the start (y grows downward, so shoulder y − ear y
  is positive when the ear is above).
- **25–26** — if the ear is not clearly above the shoulder (gap < 5 px), we cannot judge → `None`.
- **27** — how much the gap shrank, as a fraction. 0.35 = the shoulder rose 35 % of the way to the ear.

### Lines 30–33 — `_upper_arm_drift`
@code prototype/pt_demo/rules.py 30-33

- **32** — the points hip, shoulder, elbow.
- **33** — the angle at the shoulder now minus at the start. `*xy[pts]` passes the 3 points as 3
  arguments. In elbow flexion the upper arm should stay still.

### Lines 36–41 — `METRICS`: name → function
@code prototype/pt_demo/rules.py 36-41

- **36–41** — the JSON says `"metric": "trunk_tilt"`; this dict finds the function from that text.
  Adding a new metric = write the function + add one line here.

### Lines 44–59 — `RepJudge`: set up and start a rep
@code prototype/pt_demo/rules.py 44-59

- **49** — keep only the live rules (`metric_max`).
- **50–52** — stop at once if a JSON file names a metric that does not exist.
- **53** — start empty.
- **55–59** — `start()` is called when a rep starts: copy the points as the **baseline**, remember the
  side, clear the maxima and the set of errors already flagged in this rep.

### Lines 61–74 — `update()`: live checks every frame
@code prototype/pt_demo/rules.py 61-74

- **64–65** — no rep started → nothing to check.
- **66–67** — compute every live metric.
- **68–69** — cannot measure now (`None` or `nan`) → skip.
- **70** — remember the biggest value seen in this rep.
- **71–73** — above the threshold and not yet reported in this rep → flag it and add it to `fired`
  (each error is announced **once** per rep, not every frame).
- **74** — the errors that **just** appeared, for instant feedback.

### Lines 76–85 — `finish()`: end-of-rep checks
@code prototype/pt_demo/rules.py 76-85

- **78** — start with the live errors flagged during the rep.
- **81–82** — `rom` rule: the peak did not reach the target minus the tolerance (with `sign`, so it works
  for both directions). Squat: peak 125° → −125 < −100 − 10 = −110 → error.
- **83–84** — `too_fast` rule: duration shorter than the rule's `min_seconds`.
- **85** — sort by weight, most important first (`key=lambda r: -r.weight` = biggest weight first).

### Lines 88–91 — `rep_score()`
@code prototype/pt_demo/rules.py 88-91

- **90** — the total weight of the errors found.
- **91** — score = 100 × (1 − lost / total weight), rounded to 1 decimal.

> **Key idea — penalty score.** Squat weights: ROM 10, trunk 8, tempo 4 → total 22.
> A rep with only `trunk_lean` → 100 × (1 − 8/22) = **63.6**. No error → **100**. All three → **0**.

---

## `pt_demo/session.py` — results and the session report

@file prototype/pt_demo/session.py

### Lines 1–11
@code prototype/pt_demo/session.py 1-11

- **2–5** — `json` (save the report), `time` (dates), dataclass tools (`asdict` turns a dataclass into a
  dict), `Path`. **7** — numpy. **9–11** — the app's parts.

### Lines 14–26 — `RepResult`: one finished rep
@code prototype/pt_demo/session.py 14-26

- **16–22** — number, start angle, peak angle, ROM, duration, the error ids, the score.
- **24–26** — `correct` = no errors (`not []` is True).

### Lines 29–47 — `Session` and `add()`
@code prototype/pt_demo/session.py 29-47

- **30–34** — the exercise, the side, the list of reps, the start time (`time.time()` = seconds since 1970).
- **36–47** — `add()` turns the counter's `RepStats` + the errors into a rounded `RepResult` with its
  score, stores it and returns it.

### Lines 49–51 — `correct_count`
@code prototype/pt_demo/session.py 49-51

- **51** — `sum` of True/False counts the Trues (True = 1).

### Lines 53–68 — `summary()`: the four parts of the session score
@code prototype/pt_demo/session.py 53-68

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
@code prototype/pt_demo/session.py 69-87

- **69–87** — everything in one dict: exercise, side, session length, counts, best ROM and peak, target,
  error counts, the four parts (rounded to 3 decimals) and the session score.

### Lines 89–94 — `save()`: write the JSON report
@code prototype/pt_demo/session.py 89-94

- **90** — create the folder (`parents=True` also creates missing parent folders).
- **91** — file name with the date and time, e.g. `session_squat_20261006_201530.json`.
- **92** — the summary + every rep (`asdict`).
- **93** — write it nicely indented; `ensure_ascii=False` keeps Arabic readable.

---

## `pt_demo/tracker.py` — joins everything for one frame

@file prototype/pt_demo/tracker.py

### Lines 1–20 — docstring, imports, two settings
@code prototype/pt_demo/tracker.py 1-20

- **1–6** — the chain of steps; no camera or drawing code here, so tests can feed made-up poses.
- **7–17** — imports.
- **19** — points with visibility below 0.5 are not trusted.
- **20** — the key joints may be hidden for 1 s before we warn the patient (short hiding is normal).

### Lines 23–34 — `FrameResult`: what one frame produces
@code prototype/pt_demo/tracker.py 23-34

- **25–34** — the points, visibility, whether the needed joints are visible, the side, the angle, the
  counter state and count, the live errors, the candidate messages `(priority, kind, text)`, and the
  finished rep (only on the frame where a rep ends).

### Lines 37–55 — `SidePicker`: which side to measure
@code prototype/pt_demo/tracker.py 37-55

- **40–44** — the joints of the exercise, a fixed side (or `auto`), a running score per side, the
  current side.
- **47–48** — side forced by the user → always that side.
- **49–51** — each side's score = smoothed average visibility of its joints (90 % old + 10 % new).
- **52–54** — switch only if the other side is clearly better (+0.15). Without this margin the side
  could flip back and forth when both are similar.
- **55** — return the chosen side.

### Lines 58–78 — create the tracker, reset, smoothing
@code prototype/pt_demo/tracker.py 58-78

- **59–69** — the exercise, the language, the One-Euro filter (unless turned off), the side picker, the
  counter (with the exercise's lines), the judge, a new session, "missing since" and the streak of
  correct reps.
- **71–74** — `reset()`: new counter state and a new session (keeps the side).
- **76–78** — `_smooth()`: filter the points if the filter is on.

### Lines 80–97 — `process()`: first steps
@code prototype/pt_demo/tracker.py 80-97

- **82–83** — prepare the result with the current side/state/count; show the flagged errors only while
  a rep is active.
- **84–85** — no person → handle "missing".
- **87–89** — choose the side from the visibility; store it in the session.
- **90–91** — smooth the points; store them in the result.
- **93–95** — if one of the required joints is not visible enough → "missing".
- **96–97** — visible again → clear the missing timer.

### Lines 99–109 — angle, counter, live errors
@code prototype/pt_demo/tracker.py 99-109

- **99** — the 3 points of the angle for this side (a generator unpacked into a, b, c).
- **100–101** — the angle (geometry.py).
- **102** — give it to the counter; maybe an event comes back.
- **104–105** — a rep started → the judge takes the current pose as the baseline.
- **106–109** — during a rep → live checks; each new error becomes a message with its **weight as
  priority**; update the live errors.

### Lines 111–128 — a rep just finished
@code prototype/pt_demo/tracker.py 111-128

- **112–113** — the final error list; store the rep in the session (with its score).
- **114–118** — errors → reset the streak; say the most important error **unless** it was a live error
  that was already announced during the rep.
- **119–124** — no error → count the streak; every 3rd correct rep "Great, keep going!", otherwise
  "Good rep!" (priority 0 = lowest; Arabic text if `lang` is not English).
- **125** — the rep's errors (the skeleton turns red if any).
- **127–128** — copy the counter's state and count; return the result.

### Lines 130–135 — `_missing()`
@code prototype/pt_demo/tracker.py 130-135

- **131–132** — remember when the joints first went missing.
- **133–134** — missing for more than 1 s → ask the patient to show the whole body.

---

## `pt_demo/feedback.py` — one message at a time (and voice)

@file prototype/pt_demo/feedback.py

### Lines 1–8 — timing settings
@code prototype/pt_demo/feedback.py 1-8

- **2–3** — `subprocess` (start PowerShell for the voice), `sys` (which system).
- **5** — a shown message stays at least 2.5 s unless a more important one comes.
- **6** — a message stays on screen 2.5 s.
- **7** — the same sentence is not repeated within 6 s (nagging).
- **8** — a waiting message older than 2 s is dropped (it would be out of date).

### Lines 11–27 — `Speaker`: the Windows voice
@code prototype/pt_demo/feedback.py 11-27

- **15** — only on Windows. **16** — the running speech process, if any.
- **19–20** — do not start a new sentence while the previous one is still being spoken
  (`poll()` returns `None` while the process is running).
- **21** — double the `'` characters so a sentence like "Don't swing" cannot break the PowerShell command.
- **22–24** — the PowerShell command: load the speech library, create a voice, speak the text.
- **25–27** — start PowerShell **in the background** (`Popen` does not wait), hide its output and its
  window, so the video never freezes while speaking.

### Lines 30–43 — `Feedback`: state
@code prototype/pt_demo/feedback.py 30-43

- **31–35** — the rules in words.
- **38–39** — voice on/off and the speaker.
- **40** — the message on screen, its kind and priority (none yet: −1).
- **41** — when it was shown (long ago).
- **42** — the waiting message and when it was offered.
- **43** — when each sentence was last shown (for the repeat gap).

### Lines 45–64 — `offer()`: choose what to show
@code prototype/pt_demo/feedback.py 45-64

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
@code prototype/pt_demo/feedback.py 66-69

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
