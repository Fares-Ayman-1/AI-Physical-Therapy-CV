# 14 — Data pipeline: the tests

Seven test files protect the tricky parts of phases 1 to 7. Each test is a function named `test_...`
that runs real code on an input whose answer we know and checks it with `assert`.

Two kinds of tests:
- **Made-up inputs** (always run): tiny files or arrays written inside the test — e.g. a fake annotation
  in UTF-16, a Kinect frame with a visitor, a person placed facing the sensor, a body turned upside down, a signal with five bumps.
- **Real data** (skipped if a dataset is missing): read a few real recordings and check facts we
  discovered — feet stay still in squats, no zero padding, mirror copies keep the same person, the
  KERAAL chair recording is flagged, the cutter matches the authors' UI-PRMD cuts.

```bash
python data_pipeline/tests/test_readers.py
python data_pipeline/tests/test_map.py
python data_pipeline/tests/test_clean.py
python data_pipeline/tests/test_cut_reps.py
python data_pipeline/tests/test_labels.py
python data_pipeline/tests/test_features.py
python data_pipeline/tests/test_split.py
```

---

## `tests/test_readers.py` — phase 1

@file data_pipeline/tests/test_readers.py

### Lines 1–8 — docstring
@code data_pipeline/tests/test_readers.py 1-8

- **4** — run with pytest or with plain Python. **6–7** — the two parts.

### Lines 9–20 — imports
@code data_pipeline/tests/test_readers.py 9-20

- **10** — `tempfile`: make temporary files for the made-up inputs.
- **15** — add the project folder (`parents[2]`: tests → data_pipeline → project) so `import data_pipeline` works.
- **17–20** — the readers and helpers under test.

### Lines 23–27 — `_tmp()`: write a temporary file
@code data_pipeline/tests/test_readers.py 23-27

- **24–27** — create a temporary file with the given suffix, write text (as UTF-8) or raw bytes, close it,
  return its path. `delete=False` keeps it after closing so the reader can open it.

### Lines 30–34 — `read_table` accepts commas, spaces and blank lines
@code data_pipeline/tests/test_readers.py 30-34

- **32** — commas. **33** — spaces and a blank line. **34** — trailing commas and a blank line.
  All three must give the same 2×3 table.

### Lines 37–44 — the rotation order
@code data_pipeline/tests/test_readers.py 37-44

- **38–39** — a 90° turn around z turns the x direction into the y direction.
- **41–44** — with 90° around x and 90° around y, our result must equal `Rx @ Ry` and **not** `Ry @ Rx`:
  this proves the order Z·X·Y is really used.

### Lines 47–55 — forward kinematics with no rotation
@code data_pipeline/tests/test_readers.py 47-55

- **48–50** — the waist at height 100; every bone "10 up".
- **51** — rebuild with all angles 0.
- **53–55** — the head is 4 bones above the waist (140); the left hand is 4 bones above the chest
  (120 + 40 = 160); the right toes are 4 bones from the waist (140). This checks every chain's parents.

### Lines 58–65 — an IntelliRehabDS line
@code data_pipeline/tests/test_readers.py 58-65

- **59–60** — build two raw lines with the 25 joints in order and a header line.
- **61–63** — shapes, tracking state, times and one joint's values must be right.
- **64–65** — put `-∞` in a 2D value: it must become NaN (not crash).

### Lines 68–79 — KERAAL annotation in UTF-16 and UTF-8
@code data_pipeline/tests/test_readers.py 68-79

- **69–74** — a tiny annotation XML with one evaluation and one error.
- **75–76** — save it once as UTF-16 (like annotator A) and once as UTF-8 (like annotator B), read both.
- **77–79** — both must give the **same** result, with the right evaluation and error details.

### Lines 82–86 — annotators who disagree
@code data_pipeline/tests/test_readers.py 82-86

- **83–86** — A says Correct, B says Incorrect → `correct` must be None and `annotators_agree` False.

### Lines 89–93 — ExeCheck rep boundaries
@code data_pipeline/tests/test_readers.py 89-93

- **90** — a RepSeg line with 6 cut frames.
- **92–93** — rep 1 starts at 10 and lasts 30 frames; rep 5 starts at 140; there are 5 reps.

### Lines 96–103 — MobiPhysio scores
@code data_pipeline/tests/test_readers.py 96-103

- **97–100** — a CSV like the real one: 2 header rows and 3 judges for one video.
- **102** — the average is 79.52 and there are 3 judges.
- **103** — the judges' **names** must not be stored anywhere (privacy).

### Lines 106–116 — KIMORE with a visitor
@code data_pipeline/tests/test_readers.py 106-116

- **107–110** — `body(x, z)`: one Kinect body (25 joints) standing at floor position (x, z).
- **111** — the patient at (0, 2), a visitor at (−1.2, 3).
- **112** — 20 frames patient only, 5 frames both (visitor first!), 3 frames visitor only, 5 patient only;
  blank lines between them like the real files.
- **113–116** — 33 frames; the 3 visitor-only frames are "lost" (NaN); when both are present, the
  **patient** is kept.

### Lines 119–122 — drawing bones use real names
@code data_pipeline/tests/test_readers.py 119-122

- **120–122** — every bone of every skeleton must name joints that exist (a typo would break the pictures).

### Lines 125–133 — helpers for the real-data tests
@code data_pipeline/tests/test_readers.py 125-133

- **126–127** — `_have()`: is this dataset downloaded?
- **130–133** — `_check()`: basic rules every Recording must follow (frames, joint count, ids, label values).

### Lines 136–144 — UI-PRMD: feet stay still in squats
@code data_pipeline/tests/test_readers.py 136-144

- **139** — read 10 recordings and keep the deep squats.
- **143–144** — the left ankle's movement (standard deviation over time, summed over x, y, z) must be
  under 15 cm. With the authors' rotation order it was ~42 cm — this test guards our fix.

### Lines 147–151 — IntelliRehabDS
@code data_pipeline/tests/test_readers.py 147-151

- **149–151** — fps near 30 and one tracking value per joint and frame.

### Lines 154–164 — KERAAL
@code data_pipeline/tests/test_readers.py 154-164

- **157–160** — the first recordings have a video width and the annotators' labels.
- **161–164** — group 3 file names contain an error label like `E1B2` in the 6th part.

### Lines 167–177 — ExeCheck: no padding, mirror = same person
@code data_pipeline/tests/test_readers.py 167-177

- **170** — read (almost) all reps.
- **171–173** — the last frame of a rep must not be all zeros (the padding was cut).
- **174–177** — `0-squat-correct-R1` and its mirror `m0-squat-correct-R1` must have the same subject, and
  the mirror must be marked as mirrored.

### Lines 180–182 — KIMORE: the last take wins
@code data_pipeline/tests/test_readers.py 180-182

- **181** — three made-up file names: two takes on 4 July 2016 (11:08:49 and 11:07:34) and one on
  31 December 2015. As plain text, "311215" would sort last, but it is the oldest.
- **182** — `pick_take()` must choose the latest real date and time: 4 July 2016, 11:08:49.

### Lines 185–189 — KIMORE scores
@code data_pipeline/tests/test_readers.py 185-189

- **187–189** — a score exists and the fps is near 30.

### Lines 192–197 — run without pytest
@code data_pipeline/tests/test_readers.py 192-197

- **193–197** — call every `test_` function and print PASS (same as page 03).

---

## `tests/test_map.py` — phase 2

@file data_pipeline/tests/test_map.py

### Lines 1–5 — docstring
@code data_pipeline/tests/test_map.py 1-5

- **4** — how to run it.

### Lines 6–17 — imports
@code data_pipeline/tests/test_map.py 6-17

- **13** — `map.py` imported as `mp` (`map` is also a built-in Python word, so a short name avoids confusion).
- **17** — joint name → column, as in map.py.

### Lines 20–22 — `_rec()`: a quick Recording for tests
@code data_pipeline/tests/test_map.py 20-22

- **21–22** — fills the required fields; extra named arguments go into `meta` (the exercise name is taken
  out of them first with `pop`).

### Lines 25–27 — rotations, never mirrors
@code data_pipeline/tests/test_map.py 25-27

- **26–27** — the product of each dataset's three signs must be +1 (an even number of −1s = a rotation).
  A product of −1 would be a mirror and would swap left and right.

### Lines 30–35 — the mappings
@code data_pipeline/tests/test_map.py 30-35

- **31–32** — every mapping has 13 names that exist in its skeleton.
- **34–35** — for MediaPipe, the 13 common joints are exactly MediaPipe numbers 0, 11–16, 23–28 (so the app
  can use them directly).

### Lines 38–47 — a made-up Kinect person
@code data_pipeline/tests/test_map.py 38-47

- **39** — a person 2 m from the Kinect, facing it: in Kinect axes the left side is at −x and the toes point
  to −z (toward the sensor).
- **42–44** — head, shoulders, hips, ankles and feet (the feet are 15 cm closer to the sensor than the ankles).
- **45–47** — put them in a 2-frame array.

### Lines 50–56 — after mapping, the Kinect person faces the camera
@code data_pipeline/tests/test_map.py 50-56

- **52** — map it.
- **53** — 13 joints.
- **54** — the left shoulder is on the image **right** (bigger x).
- **55** — the head is **above** the hips (y up).
- **56** — facing 100 % and the mirror test 100 %.

### Lines 59–62 — a mirror image is detected
@code data_pipeline/tests/test_map.py 59-62

- **60–62** — flip the x of every point (now the labels are on the wrong side): the mirror test must give 0 %.

### Lines 65–73 — MediaPipe units and aspect
@code data_pipeline/tests/test_map.py 65-73

- **66–68** — every point in the middle of the picture, the left shoulder at x = 0.6, y = 0.3.
- **69** — a 640×480 video.
- **72** — x becomes 0.6 × 640 / 480 = 0.8 image heights.
- **73** — y becomes −0.3 (flipped to point up).

### Lines 76–84 — confidence values
@code data_pipeline/tests/test_map.py 76-84

- **78** — the left wrist missing in frame 1.
- **79–80** — all joints tracked (2), the left elbow only inferred (1) in frame 0.
- **83–84** — inferred → 0.5, tracked → 1.0, missing → 0.0.

### Lines 87–92 — which side should move
@code data_pipeline/tests/test_map.py 87-92

- **89–92** — `elbow_flexion_left` → left arm; `side_tap_right` → right leg; an ExeCheck squat → no side
  (both legs); an ExeCheck mirrored hip abduction → right leg.

### Lines 95–108 — the real mapped data passes the checks
@code data_pipeline/tests/test_map.py 95-108

- **97–100** — for the 4 Kinect datasets that phase 2 has mapped: load up to 300 recordings.
- **101–105** — the mirror test must be above 95 % and the side test above 90 % (before our fixes IRDS was
  at 2.5 % — this test would have failed).
- **106–108** — 13 joints with 3 values, and one confidence value per joint and frame.

### Lines 111–116 — run without pytest
@code data_pipeline/tests/test_map.py 111-116

- **112–116** — call every `test_` function and print PASS.

---

## `tests/test_clean.py` — phase 3

@file data_pipeline/tests/test_clean.py

### Lines 1–5 — docstring
@code data_pipeline/tests/test_clean.py 1-5

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–19 — imports
@code data_pipeline/tests/test_clean.py 6-19

- **11–12** — the project folder, put first on Python's search path so `data_pipeline` can be imported.
- **13** — the `prototype/` folder too, so the test can import **the app's own** One-Euro filter.
- **15** — `clean.py` imported as `cl`.
- **16–17** — the Recording tools and the 13 joint names.
- **19** — joint name → column.

### Lines 22–33 — `_body()`: a made-up person
@code data_pipeline/tests/test_clean.py 22-33

- **24** — `n` frames of 13 joints, all zeros at first.
- **25–29** — a person standing and facing the camera (left = +x). The hips are at height 1 and the
  shoulders at 1.5, so the torso is exactly **0.5** long. The knees are 5 cm forward.
- **30–31** — put every joint in every frame.
- **32** — the left wrist moves up and down (one sine wave), so the body is not frozen.
- **33** — the array `[n, 13, 3]`.

### Lines 36–40 — `_rec()`: wrap it in a Recording
@code data_pipeline/tests/test_clean.py 36-40

- **36** — `**meta` collects any extra named arguments (e.g. `side="left"`) into a dictionary.
- **37** — 3D (Kinect-like) unless the test says `depth_reliable=False` (video).
- **38–40** — a Recording with person `irds_1` and exercise `x`, in metres, at 30 fps, with confidence 1
  everywhere.

### Lines 43–51 — the One-Euro filter equals the app's
@code data_pipeline/tests/test_clean.py 43-51

- **45** — import the app's real filter class (`prototype/pt_demo/filters.py`).
- **46–47** — a random walk in pixels (90 frames, 4 points, x and y), like a moving body in the app.
- **48–49** — the app's filter, fed one frame at a time with times 0, 1/30, 2/30…
- **50** — our filter on the whole array at once, with the same settings.
- **51** — the numbers must be the same. This proves `one_euro()` copies the app correctly.

### Lines 54–59 — the filter restarts after a hole
@code data_pipeline/tests/test_clean.py 54-59

- **55–57** — value 5, a missing frame, then value 9.
- **58–59** — the missing frame stays missing, and the filter starts again **at 9**. It doesn't slide
  slowly from 5 to 9 across the hole, which would invent a movement.

### Lines 62–72 — spikes are removed, real movement is kept
@code data_pipeline/tests/test_clean.py 62-72

- **65** — joint 1 moves fast and smoothly from 0 to 2 (must be kept).
- **66** — joint 0 jumps up for 1 frame.
- **67** — joint 0 jumps up for 3 frames.
- **68–69** — a missing frame, and a glitch right after it.
- **70–71** — all 5 glitch samples must be removed, including the one next to the hole.
- **72** — the fast movement keeps all its values.

### Lines 75–79 — a turning point is not a spike
@code data_pipeline/tests/test_clean.py 75-79

- **78–79** — a smooth up-and-down movement: the top of the wave must not be taken for a spike.

### Lines 82–93 — resampling uses the real times and fills only short holes
@code data_pipeline/tests/test_clean.py 82-93

- **83** — uneven real times, with a 0.3 s hole (0.4 → 0.7) and a 1.3 s hole (0.7 → 2.0).
- **85** — x = the time itself, so the right answer after resampling is easy: x must equal the new time.
- **87** — the new times are exactly 1/30 s apart.
- **88–89** — every value that exists lies on the straight line (x = time).
- **90–92** — the 0.3 s hole is filled; the 1.3 s hole stays empty.
- **93** — before 0.4 s the samples are real neighbours, so nothing there is marked "filled".

### Lines 96–103 — a left/right swap is fixed
@code data_pipeline/tests/test_clean.py 96-103

- **100–101** — in frames 5, 6 and 12 the left arm (columns 3, 5) and the right arm (4, 6) trade places,
  like MediaPipe does.
- **102–103** — exactly 3 swaps are fixed, and the result equals the original body.

### Lines 106–110 — arms crossing slowly are not "fixed"
@code data_pipeline/tests/test_clean.py 106-110

- **108–109** — the left hand moves slowly to the right side and the right hand to the left (a real
  movement).
- **110** — no swap: each frame moves only a little, so `keep` never becomes a big jump.

### Lines 113–118 — `_turn()`: tilt the whole body
@code data_pipeline/tests/test_clean.py 113-118

- **115–116** — a rotation matrix around the z axis (in the picture plane).
- **117** — the middle of the hips in every frame (`[J[...]]` with brackets keeps the joint axis, so
  the shapes fit).
- **118** — move the hips to 0, rotate, and move back. 180° = upside down; 90° = lying down.

### Lines 121–128 — wrong-body frames are found
@code data_pipeline/tests/test_clean.py 121-128

- **124** — frames 10–12: upside down.
- **125** — frames 20–22: shrunk to 0.4 × around the hips (the torso is now 0.2 = like a chair fit).
- **126** — frame 30: 2 × bigger (someone walking past close to the camera).
- **127** — with the usual torso (0.5) given, exactly these 7 frames are found.
- **128** — without it (3D data), only the upside-down frames are found: the size test is off.

### Lines 131–134 — lying down is a real body
@code data_pipeline/tests/test_clean.py 131-134

- **132–133** — bodies tilted 90°, −100° and 115° (lying, or bent far forward) are **not** removed.
- **134** — tilted 130° → every frame is removed (more than the 120° limit).

### Lines 137–144 — many wrong frames make the recording unusable
@code data_pipeline/tests/test_clean.py 137-144

- **139** — 3 frames of 60 (5 %) upside down.
- **140** — 20 frames of 60 (33 %) upside down.
- **141–142** — clean both as video recordings, with the usual torso 0.5.
- **143** — 5 %: the 3 frames are removed, there is no `wrong_body` flag, and the recording stays usable.
- **144** — 33 % (more than 20 %): flagged `wrong_body`, not usable.

### Lines 147–149 — the usual torso is the median over the person's recordings
@code data_pipeline/tests/test_clean.py 147-149

- **148** — three recordings of one person: torsos 0.5, 0.52 and 0.2 (the last one "followed a chair").
- **149** — the usual torso is the median, **0.5**. The bad recording doesn't change it.

### Lines 152–162 — turning the body to face the camera, and the views
@code data_pipeline/tests/test_clean.py 152-162

- **154–156** — turn the body by 40° around the vertical axis, then let `face_forward()` turn it back.
- **157–158** — the hip line now points to +x with no z part, and the angle found is 40°.
- **159–161** — the views are `front` and `side_left`. The side view's left–right is −z; the front view
  is x and y.
- **162** — with the right side, the view is `side_right`.

### Lines 165–175 — `clean_recording()` from start to end
@code data_pipeline/tests/test_clean.py 165-175

- **167** — a Kinect glitch: the left knee jumps 0.8 up for one frame.
- **168** — clean it (3D, working side left).
- **169** — two views come out: front and left side.
- **171** — 2D, units "torso", 30 fps, and the glitch was removed.
- **172–173** — the median torso is exactly 1.
- **174** — the hips are centred at 0.
- **175** — usable, same person, and the name ends with `@front`.

### Lines 178–182 — the flags
@code data_pipeline/tests/test_clean.py 178-182

- **179–180** — 10 frames = 0.33 s → `too_short`, not usable.
- **181–182** — a recording the authors excluded gets `excluded_by_authors`.

### Lines 185–201 — the real cleaned data
@code data_pipeline/tests/test_clean.py 185-201

Each block runs only if that dataset has been cleaned.
- **188–192** — UI-PRMD, person 1's first squat, front view: no missing value, 30 fps, and a torso of
  about 1. It is a bit under 1 because the front view doesn't see the torso's forward lean.
- **193–196** — KERAAL: some left/right swaps were fixed, and the views are 2D at 30 fps.
- **197–198** — the recording where MediaPipe followed a chair must be flagged `wrong_body`.
- **199–201** — MobiPhysio `E07_P02` (a person lying down for hip flexion) must lose **no** frame as an
  impossible body.

### Lines 204–209 — run without pytest
@code data_pipeline/tests/test_clean.py 204-209

- **205–209** — call every `test_` function and print PASS.

## `tests/test_cut_reps.py` — phase 4

@file data_pipeline/tests/test_cut_reps.py

### Lines 1–5 — docstring
@code data_pipeline/tests/test_cut_reps.py 1-5

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–19 — imports and constants
@code data_pipeline/tests/test_cut_reps.py 6-19

- **11–12** — the project folder first on Python's search path, so `data_pipeline` can be imported.
- **14** — `cut_reps.py` imported as `cr`.
- **15–16** — the Recording tools and the 13 joint names.
- **18–19** — joint name → column, and 30 frames per second for every made-up recording.

### Lines 22–28 — `_bumps()`: a made-up movement signal
@code data_pipeline/tests/test_cut_reps.py 22-28

- **24** — start with a rest of 1 s (zeros).
- **25–26** — for every height: one smooth bump of 2 s (`sin²` goes 0 → 1 → 0 without corners), then 1 s
  of rest.
- **27–28** — a rest at the end, and everything joined into one array.
- So `_bumps([1, 1, 1])` = three equal repetitions with pauses: we know the right answer is 3.

### Lines 31–46 — `_body()`: a made-up person
@code data_pipeline/tests/test_cut_reps.py 31-46

- **33–39** — a person standing in torso units with the hips at 0 (as after phase 3): shoulders at
  height 1, ankles at −2.
- **40–43** — if `hips_y` is given, the hips and everything above them go down and up with it (a squat).
- **44–45** — if `wrists_y` is given, both wrists move too (`[:, None]` adds the joint axis, so the same
  number is added to both wrists).

### Lines 49–58 — `_views()`: what phase 3 would write
@code data_pipeline/tests/test_cut_reps.py 49-58

- **51–53** — the per-frame extras: times, confidence, filled marks and the 3D points.
- **54** — usable, no flags.
- **55–58** — two Recordings, the front view (x, y) and the side view (z, y), with the same frames and
  times and a score of 40: exactly the shape `cut_recording()` receives.

### Lines 61–70 — five bumps are five repetitions
@code data_pipeline/tests/test_cut_reps.py 61-70

- **63–65** — five equal bumps → exactly 5 reps.
- **66–69** — each rep: start before the peak before the end; start and end at rest (within 10 % of the
  height of 1); the start is where the movement begins.
- **70** — the reps do not overlap: each one ends before the next starts (the pauses are left out).

### Lines 73–75 — a shallow rep counts, a wiggle does not
@code data_pipeline/tests/test_cut_reps.py 73-75

- **74–75** — bumps of 1, 0.3, 1, 0.03 and 1. The shallow 0.3 (30 % of the others) is a real repetition, as a
  weak patient might do; the 0.03 (3 %) is a wiggle. So **4**.

### Lines 78–83 — a movement that never comes back is not a repetition
@code data_pipeline/tests/test_cut_reps.py 78-83

- **79–81** — three reps, then the signal rises at the end and stays up (the arm goes up as the recording
  ends) → still 3.
- **82–83** — the recording starts in the middle of a movement (a fall from 1 to 0), then 2 reps → 2. The
  half movement at the start is not counted.

### Lines 86–92 — squats are cut by the hips, even after a big arm setup
@code data_pipeline/tests/test_cut_reps.py 86-92

- **87** — 4 squats (the hips go down 0.5 torso) after 3 s of rest.
- **88** — before the squats the arms rise forward by 1.5 torso and stay up: a big movement, bigger than
  the squats.
- **89–91** — the exercise is `squatting`, so the signal is the hip height (`hips_down`), and it finds
  exactly the 4 squats. This is the KIMORE case that the generic signal got wrong.
- **92** — an exercise without a simple signal uses the generic one.

### Lines 95–110 — a set is cut at the same frames in every view
@code data_pipeline/tests/test_cut_reps.py 95-110

- **97–99** — 3 squats in a KIMORE-like set with two views; cut it.
- **100** — 3 reps, written once per view = 6 Recordings.
- **101–103** — the names are `kimore/X_Es5#r01@front`, `#r02`, `#r03`.
- **104–108** — for each rep, the front and side pieces have the same frames and times. Each piece also:
  - is marked as one repetition, keeps the set's (unchanged) labels, and knows its set;
  - keeps its 3D points and is usable;
  - has its start before its peak, and its peak before its end.
- **109–110** — the rep says what it is:
  - unit `cut_rep`, with `label_scope = set`: the score of 40 belongs to the **set**, not to this rep;
  - KIMORE cuts are `counts_checked`;
  - the whole set was usable.

### Lines 113–120 — pelvis cuts are uncertain; MobiPhysio cuts are not checked
@code data_pipeline/tests/test_cut_reps.py 113-120

- **114–118** — the same movement as a KIMORE pelvis rotation. Every rep must say `uncertain` and carry the
  flag `cut_uncertain`, so phase 5 never uses it as a per-rep training row.
- **119–120** — the same movement as a MobiPhysio video: `not_checked`, because there are no annotations
  to check MobiPhysio cuts against.

### Lines 123–133 — single-rep files stay whole; hidden sets are flagged
@code data_pipeline/tests/test_cut_reps.py 123-133

- **124–128** — an IRDS file (one label, so it must stay whole) that really holds 3 squats. It stays whole (all
  its frames, both views), gets `several_reps_inside`, and the check counted 3.
- **129–130** — it becomes `multi_rep_file`, with `label_scope = file` and `segmented = False`: it is never
  taken for one repetition.
- **131–133** — the same movement as a KERAAL recording: kept whole as `one_execution`, with no flag (one
  execution may have two sides). Its unit and label scope are `execution`, and it counts as one repetition.

### Lines 136–141 — a real single-rep file stays a repetition
@code data_pipeline/tests/test_cut_reps.py 136-141

- **137–139** — an IRDS file with **one** squat.
- **140–141** — unit `rep`, `label_scope = rep`, segmented, no flag, `not_cut`: a normal single repetition.

### Lines 144–161 — the real repetitions
@code data_pipeline/tests/test_cut_reps.py 144-161

Each block runs only if that dataset went through phase 4.
- **147–151** — UI-PRMD:
  - no full set was written (they are only the answer key);
  - against the authors' cuts, more than 90 % of the sets get the exact count and more than 98 % of the
    true reps are found.
- **152–155** — KIMORE: count the reps of each set (`np.unique(..., return_inverse=True)` gives each rep the
  number of its set, `np.bincount` counts them). The median must be 4–6, matching the protocol of about
  5 repetitions.
- **156–158** — MobiPhysio `E01_P01`: exactly the 8 arm raises seen on the plot.
- **159–161** — IRDS: every real file in which the check found several repetitions is `multi_rep_file`
  and not segmented.

### Lines 164–169 — run without pytest
@code data_pipeline/tests/test_cut_reps.py 164-169

- **165–169** — call every `test_` function and print PASS.

---

## `tests/test_labels.py` — phase 5

@file data_pipeline/tests/test_labels.py

### Lines 1–5 — docstring
@code data_pipeline/tests/test_labels.py 1-5

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–14 — imports
@code data_pipeline/tests/test_labels.py 6-14

- **10–11** — the project folder first on Python's search path.
- **13** — `labels.py` imported as `lb`.
- **14** — the stage folder and the loader (for the real-data test).

### Lines 17–26 — made-up KERAAL annotations
@code data_pipeline/tests/test_labels.py 17-26

- **17–22** — `_keraal(a, b, ...)` builds the raw labels of a doctor-annotated recording **in the same shape
  phase 1 reads them**: annotator A answered `a`, annotator B answered `b`, each with an optional worst
  error.
- **25–26** — `_err()` = one error: type, body part, severity.

### Lines 29–33 — annotators who disagree give no label, but both answers are kept
@code data_pipeline/tests/test_labels.py 29-33

- **31–33** — A says Correct, B says Incorrect: `correct` must be empty with status `disagreement`, and
  both original answers must be in `annotator_a` / `annotator_b`.

### Lines 36–40 — "Incomplete" is its own class, not "incorrect"
@code data_pipeline/tests/test_labels.py 36-40

- **37–38** — both say Incomplete: `correct` is empty, the status is `other_class`, and the class is kept
  in `evaluation`.
- **39–40** — Incomplete + Incorrect: a **disagreement**. Phase 1 read this as "agree, incorrect"; phase 5
  must not.

### Lines 43–46 — IRDS's undocumented code stays empty
@code data_pipeline/tests/test_labels.py 43-46

- **44–45** — raw code "3" → no label, status `undocumented`. The whole answer is compared, so no other
  field can sneak in.
- **46** — raw code "2" → 0 (incorrect), as documented.

### Lines 49–60 — KERAAL codes are decoded only where the guide is clear
@code data_pipeline/tests/test_labels.py 49-60

- **51–54** — torso rotation (RTK), both annotators name (Error2, Spine): the raw code is kept **and** the
  guide's meaning is added ("the torso not turned enough", "spine").
- **55–57** — hiding face (CTK), the same kind of agreement: the raw code is kept, but the meaning stays
  empty, because the guide does not describe CTK.
- **58–60** — group 3 (`E2B3` in the file name): the raw codes are kept, and no meaning is given for the
  error or the body part.

### Lines 63–66 — annotators naming different errors give no error label
@code data_pipeline/tests/test_labels.py 63-66

- **64–66** — both say Incorrect (so `correct` = 0), but one blames the spine and the other both arms:
  the error is `disagreement`, and no error code is chosen.

### Lines 69–75 — set scores keep their scope
@code data_pipeline/tests/test_labels.py 69-75

- **71–72** — a KIMORE set score of 40 stays 40, with `score_scope = set` and status `verified`.
- **73** — `score_max` stays empty: the maximum is not documented in our files, so it is not guessed.
- **74–75** — a MobiPhysio video without a score: empty, `not_available` (nothing is made up).

### Lines 78–84 — which samples may be per-rep training rows
@code data_pipeline/tests/test_labels.py 78-84

Each line is one case of `training_use()` → (labelled row?, unlabelled row?):

| Line | Case | Labelled? | Unlabelled? |
|---|---|---|---|
| **79** | a normal single rep with a verified label | yes | yes |
| **80** | an IRDS **multi-rep file** | no | no |
| **81** | a **pelvis-rotation** cut (uncertain) | no | no |
| **82** | a KIMORE cut rep (the labels belong to the set) | no | yes |
| **83** | a KERAAL execution where the annotators disagree | no | yes |
| **84** | an unusable rep | no | no |

### Lines 87–109 — the real labels
@code data_pipeline/tests/test_labels.py 87-109

Runs only if phase 5 has been run.
- **91** — read both tables exactly (`read_tables()`).
- **92–94** — for every dataset, the raw labels are **identical** to phase 1.
- **95** — no repetition anywhere has a score.
- **96–99** — every KIMORE / MobiPhysio score has `score_scope = set` and equals the raw score.
- **100** — no uncertain (pelvis) sample is a per-rep training row of either kind.
- **101–103** — multi-rep files exist, are never per-rep training rows, and their label's scope is `file`.
- **104–108** — every KERAAL disagreement:
  - has an empty `correct` and both annotators' answers;
  - those answers are exactly the ones in the raw labels.
- **109** — every KIMORE recording of phase 3 has a row in `sets.csv`, including the sets where no
  repetition was found.

### Lines 112–117 — run without pytest
@code data_pipeline/tests/test_labels.py 112-117

- **113–117** — call every `test_` function and print PASS.

---

## `tests/test_features.py` — phase 6

@file data_pipeline/tests/test_features.py

### Lines 1–5 — docstring
@code data_pipeline/tests/test_features.py 1-5

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–19 — imports
@code data_pipeline/tests/test_features.py 6-19

- **11–13** — the project folder **and** `prototype/` on Python's search path, so the tests can import the
  app's own geometry code.
- **15** — `features.py` imported as `ft`.
- **19** — joint name → column.

### Lines 22–36 — a made-up person, and its limb lengths
@code data_pipeline/tests/test_features.py 22-36

- **24–31** — a person facing the camera, in torso units with y up: arms hanging, legs straight.
- **34–36** — `_ref(p)` = the real limb lengths of a made-up 2D pose, computed the way phase 6 does it for
  video.

### Lines 39–47 — the joint angle equals the app's
@code data_pipeline/tests/test_features.py 39-47

- **41** — import the app's real `joint_angle()`.
- **42–44** — 200 random triangles; in the first 5, one arm has length 0.
- **45–47** — our vectorised angles equal the app's angle on every frame (NaN included), and the
  zero-length cases are NaN.

### Lines 50–56 — the trunk tilt equals the app's, with y flipped
@code data_pipeline/tests/test_features.py 50-56

- **51** — the app's `tilt_from_vertical()`.
- **53–55** — 100 random pairs of points. The app gets them with y flipped, because its image y points
  down.
- **56** — same numbers: the flip is the only difference between the two coordinate systems.

### Lines 59–70 — known poses give known angles
@code data_pipeline/tests/test_features.py 59-70

- **60–63** — straight legs → knee 180°, upright body → trunk tilt 0°.
- **64–66** — upper arm straight down, forearm straight out → elbow 90°.
- **67–70** — shoulders moved sideways by tan(30°) → the trunk tilts 30°, and the signed lean is positive
  (toward the image right).

### Lines 73–83 — a limb pointing at the camera makes its angle unreliable
@code data_pipeline/tests/test_features.py 73-83

- **77** — from frame 10 the forearm is seen end-on: it looks only ~10 % of its real length.
- **79–80** — reliability above 0.9 before, below 0.4 after.
- **81–83** — the summary counts half the frames as reliable, and min = max: the jumpy end-on frames were
  left out.

### Lines 86–90 — an unknown limb means an unknown reliability
@code data_pipeline/tests/test_features.py 86-90

- **88–90** — no wrist at all → the elbow angle's reliability is NaN, not the other limb's value. This is
  why the code uses `np.minimum`, not `np.fmin`.

### Lines 93–101 — summaries are the app's kind of measure
@code data_pipeline/tests/test_features.py 93-101

- **95–98** — a knee angle going 170 → 100 → 165 over 5 frames.
- **99–101** — start 170, end 165, min 100, range 70, and `max_change` 70 (like the app's range of
  motion). The minimum happens halfway (0.5), and every frame is reliable.

### Lines 104–110 — views like the app's camera
@code data_pipeline/tests/test_features.py 104-110

- **106–107** — the app's exercise files say: squat and elbow flexion from the side, shoulder abduction
  from the front.
- **108–110** — the matching rules:
  - `side_left` matches a side view; `front` does not;
  - `camera_front` matches front;
  - a video of unknown position, or a movement the app does not have, gives None.

### Lines 113–133 — the real features
@code data_pipeline/tests/test_features.py 113-133

Runs only if phase 6 has been run.
- **120–121** — **no label column** (correct, score, error, evaluation, annotator, label) in the features
  table.
- **122–124** — every UI-PRMD sample and view of phase 4 has a row.
- **125–127** — every angle summary lies between 0° and 180°.
- **128–129** — every reliable share lies between 0 and 1.
- **130–133** — UI-PRMD deep squats seen from the side (like the app): the knee bends below 100° and starts
  near straight (above 150°).

### Lines 136–141 — run without pytest
@code data_pipeline/tests/test_features.py 136-141

- **137–141** — call every `test_` function and print PASS.

---

## `tests/test_split.py` — phase 7

@file data_pipeline/tests/test_split.py

### Lines 1–5 — docstring
@code data_pipeline/tests/test_split.py 1-5

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–16 — imports
@code data_pipeline/tests/test_split.py 6-16

- **12–13** — the project folder first on Python's search path.
- **15** — `split.py` imported as `sp`.
- **16** — the label tables, to check that every sample got a split.

### Lines 19–21 — made-up people
@code data_pipeline/tests/test_split.py 19-21

- **19–21** — people in groups. By default: group `a` with 10 people, `b` with 5 and `c` with 2.

### Lines 24–31 — about a fifth of every group is test; the rest get folds
@code data_pipeline/tests/test_split.py 24-31

- **26–28** — 10 people → 2 test, 5 → 1, and the group of 2 stays fully in train.
- **29** — test people have no fold.
- **30–31** — the training people use all 5 folds, and no fold has more than one person more than another.

### Lines 34–37 — the same split every time, in any order
@code data_pipeline/tests/test_split.py 34-37

- **35–37** — the same people, once in order and once shuffled, give exactly the same split. Nothing
  depends on the order the people are read in.

### Lines 40–42 — MobiPhysio is test-only
@code data_pipeline/tests/test_split.py 40-42

- **41–42** — every MobiPhysio person is test, with no fold.

### Lines 45–58 — the checks catch leaks
@code data_pipeline/tests/test_split.py 45-58

- **47–51** — a correct split, with one sample and one recording per person: no problem.
- **52–53** — add one extra sample of the first person in the **other** split. The check must report a
  person in two splits.
- **54–56** — give the test people a fold: reported.
- **57–58** — pretend the people are MobiPhysio, which still has training people: reported.

### Lines 61–69 — the scaler never sees test rows
@code data_pipeline/tests/test_split.py 61-69

- **63–65** — 3 training rows (10, 20, 30) and 1 test row (1000). Fit the scaler.
- **66–67** — change only the test row to a crazy value: the scaler must stay exactly the same, and its mean
  is 20, the training rows' mean.
- **68–69** — scaling: 20 → 0 (the mean) and 30 → 1 (one standard deviation above).

### Lines 72–92 — the real split
@code data_pipeline/tests/test_split.py 72-92

Runs only if phase 7 has been run.
- **78** — the real split passes every leakage check.
- **79–80** — every sample and every recording of phase 5 has a split.
- **81** — MobiPhysio is test-only.
- **82–87** — every ExeCheck mirror copy (`m0-squat-…`) is in the same split as its original
  (`0-squat-…`). More than 100 pairs are checked.
- **88–90** — the per-rep training table:
  - has only rows with verified per-rep labels;
  - every row has a split;
  - no multi-rep file and no uncertain pelvis cut.
- **91–92** — the set-score table has only verified set scores, with scope `set`.

### Lines 95–100 — run without pytest
@code data_pipeline/tests/test_split.py 95-100

- **96–100** — call every `test_` function and print PASS.

---

## Summary
- Every trap we found in the data has a small test: commas/spaces, rotation order, `-∞`, UTF-16/UTF-8,
  annotator disagreement, zero padding, mirror copies, visitors in KIMORE, judges' names.
- Phase 2 tests prove the axes are rotations (never mirrors), the mapping order matches MediaPipe, a mirror
  image is detected, units and aspect are right, and the real data passes the mirror and side tests.
- Phase 3 tests prove the filter equals the app's and that real movement survives cleaning (fast moves,
  turning points, arms crossing, people lying down). They also check that glitches, swaps, holes and
  impossible bodies are handled, and that the real KERAAL chair recording is flagged.
- Phase 4 tests prove a repetition is counted only when it stands out and comes back. Shallow reps are
  kept and wiggles are not; squats are cut by the hips despite an arm setup, and every view is cut at
  the same frames. On real data, the cutter must match the authors' UI-PRMD cuts.
- Phase 5 tests prove nothing is guessed:
  - disagreements and undocumented codes stay empty, with both answers kept;
  - Incomplete is not incorrect;
  - KERAAL codes are decoded only where the guide is clear;
  - set scores keep scope `set` and no rep gets a score;
  - multi-rep files and uncertain cuts are never per-rep training rows;
  - the raw labels equal phase 1.
- Phase 6 tests prove the angle and trunk tilt equal the app's own functions. They also check that a
  limb pointing at the camera makes its angle unreliable, and that the features hold no label.
- Phase 7 tests prove that people are split, never samples:
  - about a fifth of every group is test, and the split is the same every time;
  - the checks catch a person in two splits, and the scaler never sees test rows;
  - the real split passes every check.
