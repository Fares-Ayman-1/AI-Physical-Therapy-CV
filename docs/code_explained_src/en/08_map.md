# 08 — Phase 2 (MAP): one skeleton, one set of axes

After phase 1 every dataset is a list of `Recording`s, but each still has its own skeleton (22, 25, 21 or
33 joints), its own units (cm, m, fractions of the picture…) and its own **axes** (which way is up,
left, toward the camera). Phase 2 converts all of them to:

- **13 common joints** (head, shoulders, elbows, wrists, hips, knees, ankles) in MediaPipe order, and
- **one set of axes**: x = right of the image, y = up, z = toward the camera.

It also **checks** the result (mirror test, facing test, side test, body proportions). Those checks found
three real problems in the raw data (IRDS sides reversed, UI-PRMD s07/s10 left-sided, KERAAL's
misaligned BlazePose files), which were then fixed in the readers.

```
1_read/<dataset>  --map_recording()-->  2_mapped/<dataset>   (+ checks.csv, report.md, skeleton_check.png)
```

---

@file data_pipeline/map.py

## Lines 1–20 — docstring
@code data_pipeline/map.py 1-20

- **3–4** — the commands.
- **6–8** — the common axes, and what a person facing the camera looks like in them.
- **9–10** — **rotation only, never a mirror flip**: a mirror would turn a left arm into a right arm.
- **12–13** — the outputs.
- **15–19** — the four checks.

## Lines 21–33 — imports
@code data_pipeline/map.py 21-33

- **24** — `re` (find "left"/"right" at the end of an exercise name).
- **30–33** — `Log`, the Recording tools, the report functions and lists, and the skeleton tables.

## Lines 35–56 — the settings measured on the data
@code data_pipeline/map.py 35-56

- **35** — the axes text stored in every mapped recording.
- **37–47** — `AXES`: for each dataset, the sign to multiply x, y and z by. Two `-1`s = a 180° turn (a real
  rotation); one or three `-1`s would be a mirror — the test file checks that never happens. The comments
  say what we **measured** in each dataset: where the person's left, the "up" direction and the toes point.
  - UI-PRMD already matches the common axes.
  - Kinect (IRDS, KIMORE): left is −x and the toes point −z → turn 180° around the vertical axis.
  - ExeCheck and MediaPipe images: y points down → turn 180° around the left–right axis.
- **48–49** — `UNITS`: the new unit and the factor (cm × 0.01 → m; MediaPipe fractions → "image heights").
- **50–55** — `TOES`: ankle and toe points of each skeleton, used only by the mirror test (they are not part
  of the 13 joints).
- **56** — `J`: common joint name → column (`J["left_hip"]` = 7).

## Lines 59–69 — `to_common_axes()`
@code data_pipeline/map.py 59-69

- **62** — a float64 copy (we never change the phase-1 data).
- **63–67** — MediaPipe gives x as a fraction of the **width** and y as a fraction of the **height**. On a
  640×480 video a step of 0.1 in x is 64 px but 0.1 in y is 48 px. Multiplying x (and MediaPipe's z, which
  uses x's scale) by width ÷ height puts everything in "image heights", so angles are correct.
- **68** — unit factor (cm → m).
- **69** — multiply by the dataset's signs (the rotation).

## Lines 72–83 — `confidence()`: how much to trust each point
@code data_pipeline/map.py 72-83

- **76–77** — Kinect tracking state: 2 (tracked) → 1.0, 1 (inferred, a guess) → 0.5, 0 → 0. `np.select`
  picks a value by the first true condition; `[:, idx]` keeps the 13 joints.
- **78–79** — MediaPipe visibility (0–1), NaN → 0.
- **80–81** — other datasets have no quality value → 1.
- **82** — where a point is missing, the confidence is always 0.

## Lines 86–101 — `map_recording()`: one recording → common skeleton
@code data_pipeline/map.py 86-101

- **87–88** — the source joint list and the 13 column numbers to take.
- **89** — take those 13 joints and convert their axes and units.
- **90** — the confidence.
- **91–93** — keep the frame times and frame numbers (phase 3 needs them).
- **94–95** — MediaPipe's world points: the same 13 joints, same rotation (no aspect correction: already in metres).
- **96–98** — copy the meta and add: the common axes, the original skeleton and units, and
  `depth_reliable` (False for MediaPipe image data, whose z is only a rough guess).
- **99–101** — a new Recording with skeleton `common_13`; labels unchanged.

## Lines 104–118 — `mirror_test()`
@code data_pipeline/map.py 104-118

- **107–109** — needs the toe points, so it works on the **source** skeleton.
- **110** — convert all source points to the common axes.
- **111** — `g(name)` = that joint in all frames.
- **113** — left/right hip and shoulder.
- **114** — ankles and toes.
- **115** — "up" = from the middle of the hips to the middle of the shoulders.
- **116** — per frame: `cross(left hip − right hip, up)` · `(toe direction)`. Positive = a real body.
- **117–118** — the share of frames with a positive value.

> **Key idea — the mirror test.** For a real person (right-handed axes): the line from the right hip to the
> left hip, crossed with "up", points **forward** — where the toes point. In a mirror image it points
> backward. Example, person facing the camera: right→left hip = (1, 0, 0), up = (0, 1, 0),
> cross = (0, 0, 1) = toward the camera; the toes also point to +z → dot product > 0 ✓.
> Swapping the left/right labels (or flipping one axis) makes it negative.

## Lines 121–125 — `facing_share()`
@code data_pipeline/map.py 121-125

- **123–125** — the share of frames where the left shoulder's x is larger than the right shoulder's x
  (left shoulder on the image right = the person faces the camera).

## Lines 128–130 — words that tell arm or leg
@code data_pipeline/map.py 128-130

- **128–129** — words in exercise names that mean an arm or a leg exercise.
- **130** — the ExeCheck exercises done with one side only (marked [L] in the authors' table).

## Lines 133–149 — `stated_side()`: which side should move
@code data_pipeline/map.py 133-149

- **136** — the side written by the reader in `meta` (if any).
- **137–140** — ExeCheck: only the one-side exercises; originals use the left side, mirror copies the right.
- **141–142** — a name ending in `left`/`right` wins (e.g. `elbow_flexion_right`).
- **143–144** — no side → no test.
- **145–148** — decide leg or arm from the words ("shoulder"/"elbow" mean arm even if "extension" appears).
- **149** — cannot tell → no test.

## Lines 152–164 — `side_test()`
@code data_pipeline/map.py 152-164

- **158** — measure the wrist for arm exercises, the ankle for leg exercises.
- **159** — the middle of the hips (subtracting it removes walking or swaying of the whole body).
- **160** — how much each side's end point moves: standard deviation over time, summed over x, y, z.
- **161–162** — cannot measure → no answer.
- **163–164** — True if the named side moves more than the other.

> This test caught two labelling problems: IntelliRehabDS's "left" gestures moved the **right** arm in
> 97.5 % of files (the names were reversed), and UI-PRMD's subjects s07 and s10 used the left side.
> After fixing the readers: 97.5 % and 98.5 % pass.

## Lines 167–181 — `proportions()`
@code data_pipeline/map.py 167-181

- **170** — `seg(a, b)` = the length of the bone a–b in every frame.
- **171–172** — the torso length: middle of the shoulders to middle of the hips.
- **173** — hide warnings for frames where something is missing (division by NaN).
- **174–181** — the median of each length ÷ torso: shoulder width, hip width, upper arm, forearm, thigh,
  shin (left and right averaged). Dividing by the torso makes tall and short people comparable.

## Lines 184–206 — `run_dataset()`: map one dataset
@code data_pipeline/map.py 184-206

- **187** — load the dataset from `1_read`.
- **189–192** — a skeleton without a mapping → warning.
- **193** — map it.
- **194–195** — run the checks.
- **196–198** — store the results in the recording's meta (so later phases can filter, e.g. drop recordings
  that fail the side test).
- **199–202** — warnings for failed checks.
- **205** — save to `2_mapped/`.

## Lines 209–235 — `checks_markdown()`: the checks part of the report
@code data_pipeline/map.py 209-235

- **211–220** — one row per dataset: mirror test share, facing share (front-camera recordings only), side
  test share and how many recordings had a side.
- **221–223** — the proportions table: the median per dataset, in the usual order, rounded.
- **224–235** — the Markdown text: both tables and their explanations.

## Lines 238–258 — `main()`
@code data_pipeline/map.py 238-258

- **242** — no names given → every dataset that has a phase-1 result.
- **244–250** — map each dataset and print a line.
- **251–256** — save every check row in `checks.csv`; rows of datasets not re-run this time are kept from
  the previous file (so running only `map keraal` still gives a full report).
- **257–258** — the report and the check picture of `2_mapped`.

## Lines 261–262
@code data_pipeline/map.py 261-262

- **261–262** — run `main()` when started directly.

---

## Summary
- Pick 13 joints, convert units, and **rotate** (never mirror) each dataset into x right / y up / z toward camera.
- MediaPipe fractions are scaled by width ÷ height so angles are correct.
- Every mapped recording gets a per-joint **confidence** and keeps its times.
- Checks (mirror, facing, side, proportions) prove left/right and axes are right — and found 3 real data problems.
