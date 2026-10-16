# 12 — Phase 6 (FEATURES): the numbers a model learns from

A model does not look at raw joint positions frame by frame the way we do. It learns better from a few
meaningful numbers: how far the knee bends, how much the trunk leans, how fast the arm rises. Phase 6
computes these numbers for every frame of every repetition, and a summary of each over the repetition.

The most important rule: **compute them the way the app does.** The app measures a squat by the
hip–knee–ankle angle, using `joint_angle()` in `prototype/pt_demo/geometry.py`. A model trained on a
differently computed angle would not work in the app. So the joint angle and trunk tilt here use the
app's formulas, and the tests prove they give the same numbers.

```
4_reps/<dataset>  --frame_features() + summarize()-->  6_features/<dataset>/frames.pkl   per frame
                                                       6_features/rep_features.csv      per sample and view
```

---

@file data_pipeline/features.py

## Lines 1–28 — docstring
@code data_pipeline/features.py 1-28

- **3** — the command.
- **5** — the input: phase 4's samples, as 2D views in torso units with y pointing up.
- **6–10** — the outputs: the per-frame numbers, the summary table, the list of feature names, a report
  and a picture.
- **12–21** — the 24 per-frame features (explained below at their code).
- **23–27** — the rules:
  - **no labels** in these files, so no feature can ever be computed from a label;
  - **no scaling across samples**: scaling uses all samples' numbers, so it must be fitted on the
    training people only, in phase 7;
  - **one app measure is missing**: `shoulder_elevation` needs the ear, which our 13 joints don't have.

## Lines 29–43 — imports
@code data_pipeline/features.py 29-43

- **33** — `pickle` saves the per-frame arrays.
- **40** — `movement_of` from phase 5: the shared movement name (e.g. `squat`), to find the app's camera
  view.
- **41** — `ROOT` = the project folder, to find the app's exercise files.

## Lines 45–57 — settings
@code data_pipeline/features.py 45-57

- **46** — `MIN_LIMB_RATIO = 0.4`: an angle is reliable when both of its limbs look at least 40 % of their
  real length (see the key idea below).
- **47** — for video: a limb's real length = its 95th-percentile 2D length in the recording.
- **48** — for the report: a step faster than 600 degrees per second counts as a jump.
- **49–54** — `ANGLES`: the app's four three-point angles, measured at the middle joint. For example,
  `"knee": ("hip", "knee", "ankle")` is the squat angle of `prototype/exercises/squat.json`.
- **55** — the summary numbers computed for every feature.
- **56** — where the app's exercise files are.
- **57** — joint name → column.

> **Key idea — why a "reliability".** A 2D angle only means something when its limbs lie roughly in the
> picture. When a forearm points at the camera it looks very short, and a tiny movement changes the angle
> a lot. We measured it on the Kinect data. When the shorter limb looks under 10 % of its real length,
> 30 % of frames show an impossible jump (faster than 600 deg/s). At 40–50 % it is 0.7 %, and above
> 80 % only 0.04 %. So an angle counts only when both limbs look at least 40 % of their real length,
> about 66° or less from the picture plane. The angle is still kept; only the summaries skip unreliable
> frames.

## Lines 60–68 — `joint_angles()`: the app's formula for whole arrays
@code data_pipeline/features.py 60-68

- **60** — a separator comment: the app's formulas start here.
- **64** — the two arms of the angle: from the middle joint b to a, and from b to c.
- **65** — the product of their lengths.
- **66–67** — cos(angle) = (dot product) ÷ (product of lengths). The app returns NaN when an arm has
  almost no length (< 1e-6), and so does this.
- **68** — `clip` keeps the value between −1 and 1 (rounding can give 1.0000001), then `arccos` gives the
  angle, turned into degrees.
- The app's `joint_angle()` does this for **one** frame; this does it for all frames at once (much faster).
  A test compares both on 200 random frames.

## Lines 71–78 — `tilt_from_vertical()`
@code data_pipeline/features.py 71-78

- **74–75** — the vector from bottom to top, and its length.
- **76–77** — cos(tilt) = its y part ÷ its length, i.e. the dot product with "up" = (0, 1).
- **78** — the angle in degrees: 0 = straight up, 90 = horizontal.
- The app works in **image** coordinates, where y grows **downward**, so its "up" is (0, −1). Ours is
  (0, +1). It is the same tilt, and a test proves it by flipping y.

## Lines 81–85 — `signed_angle()`
@code data_pipeline/features.py 81-85

- **85** — `arctan2` gives a signed angle:
  - from vertical (`ref="up"`): + means leaning toward the image right;
  - from horizontal (`ref="right"`): + means the line rises to the right.

  The app's tilt has no sign. These extras tell left from right, which helps the side-to-side exercises.

## Lines 88–103 — the limbs and their lengths
@code data_pipeline/features.py 88-103

- **88** — a separator comment.
- **91–95** — every limb an angle uses, on both sides. For the knee angle (hip, knee, ankle) these are
  `left_knee_hip` and `left_knee_ankle`: the two arms of the angle at the knee.
- **96–97** — plus the shoulder line and the hip line.
- **103** — the length of every limb in every frame.

## Lines 106–118 — a limb's real length
@code data_pipeline/features.py 106-118

- **109** — choose how:
  - 3D points → the **median** 3D length (a bone keeps its length);
  - 2D points → the **95th percentile** of the 2D length (the limb at its longest, i.e. lying in the
    picture).
- **110** — the real length of every limb (NaN if the limb is never seen).
- **116–117** — Kinect data has 3D points: use them.
- **118** — video: use all the 2D frames of the **whole recording** in this view. The camera does not move
  during a recording, so its longest look at a limb is the same for all its repetitions.

## Lines 121–146 — `frame_features()`: the 24 numbers of every frame
@code data_pipeline/features.py 121-146

- **123–124** — `g(name)` = that joint in every frame; `mid(a, b)` = the middle of two joints.
- **125–127** — how long each limb looks now ÷ its real length (NaN if the real length is unknown).
- **129–131** — the 8 joint angles (4 angles × 2 sides), with the app's formula.
- **132–135** — the reliability of each angle: the **smaller** of its two limbs' ratios. `np.minimum` (not
  `np.fmin`) keeps NaN, so if one limb is unknown, the reliability is unknown too.
- **136–137** — the app's `trunk_tilt` for each side: hip → shoulder against vertical.
- **138–139** — the same for the middle of the body.
- **140** — the signed sideways lean of the trunk.
- **141–142** — the signed tilt of the shoulder line and of the hip line (e.g. one shoulder higher).
- **143–144** — the shoulder and hip width as a ratio. When the body turns, the line is seen at an angle
  and looks shorter.
- **145–146** — the names in order, and one array `[frames, 24]` as float32 (half the memory of float64).

## Lines 149–165 — describing each feature
@code data_pipeline/features.py 149-165

- **149–157** — for each kind of feature: how it is computed, and whether the app uses it (the angles and
  `trunk_tilt` do).
- **160–165** — `describe(name)` finds the kind from the name. It is written into `feature_names.json` and
  the report, so whoever trains a model knows exactly what each column is.

## Lines 168–199 — `summarize()`: a few numbers per feature for the whole sample
@code data_pipeline/features.py 168-199

- **168** — a separator comment.
- **174** — each feature as its own column (float64 for exact summaries).
- **175** — the sample's duration.
- **177–178** — the reliabilities are not summarised themselves; they are used for their angle.
- **180–184** — for an angle: the share of reliable frames, and the unreliable frames are set to NaN, so
  they are skipped below.
- **185–188** — no usable frame → every summary is NaN.
- **189–190** — the usable values; start = the first, end = the last.
- **191–192** — the speed between neighbouring frames, in units per second. A step that touches a skipped
  frame is NaN and is left out.
- **193–198** — the summaries:
  - start, end, min, max, range, mean, standard deviation;
  - `max_change`: the largest distance from the start;
  - `speed_p95`: the 95th-percentile speed, so one leftover jump does not decide it;
  - `t_min`, `t_max`: when the minimum / maximum happens, from 0 (start) to 1 (end).

> **Key idea — `max_change` is the app's kind of measure.** The app checks "how much did the trunk tilt
> **change** since the rep started" (`trunk_tilt_change`) and "how much did the upper arm **drift**"
> (`upper_arm_drift`). Its range of motion is also |peak − start|. All three are the largest distance from
> the starting value. Example knee angles 170, 150, 100, 140, 165 → start 170, min 100, `max_change` 70,
> `t_min` 0.5 (halfway).

## Lines 202–219 — the app's camera view
@code data_pipeline/features.py 202-219

- **202** — a separator comment.
- **206–208** — read every app exercise file and keep its `camera_view`: squat and elbow flexion `side`,
  shoulder abduction `front`.
- **214–215** — no app exercise for this movement → cannot tell (None).
- **216–218** — `camera_front` → `front`. A video whose camera position is not known (`camera`) → None.
- **219** — `side_left` starts with `side`, so it matches a side-view exercise.

## Lines 222–255 — `run_dataset()`
@code data_pipeline/features.py 222-255

- **222** — a separator comment.
- **225–228** — group the samples by (recording, view), and find the real limb lengths once per group.
- **230–235** — for every sample and view: its 24 features per frame, kept with its times.
- **236–242** — the summary row's first columns:
  - who and what, the view, and the app's camera view;
  - whether this view matches the app's;
  - frames and duration. **No label column.**
- **243–244** — add the summaries.
- **245–250** — for the report: count steps between two reliable frames, and how many of them are faster
  than 600 deg/s. These are pose errors that are still left.
- **251–255** — save `frames.pkl` for the dataset.

## Lines 258–293 — `report()`
@code data_pipeline/features.py 258-293

- **258** — a separator comment.
- **262–272** — one row per dataset:
  - sample-views, samples and frames;
  - the median reliable share of the least and most reliable angle;
  - the remaining jump rate;
  - how many views match the app's camera;
  - the time taken.
- **273** — the feature table from `describe()`.
- **274–290** — the Markdown text: the tables, what each column means, the summaries, and the missing
  `shoulder_elevation`.
- **291–293** — write `report.md`.

## Lines 296–332 — `draw_features_check()`
@code data_pipeline/features.py 296-332

- **302–307** — up to two examples for each app movement (squat knee, abduction shoulder, elbow flexion
  elbow), in the view the app uses.
- **311–316** — load each dataset's per-frame file once, and find the sample.
- **317–322** — both sides' angle over time. A line is drawn where it is reliable, grey dots where it is
  not.
- **323** — the title. `row['view']` with brackets: `row.view` would give a pandas method (a bug we hit),
  not the column.
- **327–332** — label, save, close.

## Lines 335–359 — `main()`
@code data_pipeline/features.py 335-359

- **339** — no names given → every dataset with a phase-4 result.
- **340** — the app's camera views, read once.
- **342–349** — compute each dataset, time it, and print one line. `names` = the feature names, read from
  a dummy frame.
- **350–355** — save `rep_features.csv`, keeping the rows of datasets not re-run this time.
- **356–357** — save `feature_names.json`.
- **358–359** — the report and the picture.

## Lines 362–363
@code data_pipeline/features.py 362-363

- **362–363** — run `main()` when the file is started directly.

---

## Summary
- Per frame there are 24 numbers:
  - 8 joint angles and the trunk tilt, computed **with the app's formulas** (tested equal);
  - a reliability for every angle;
  - a few pipeline extras (signed lean, shoulder/hip line tilt, body turn).
- An angle whose limb points at the camera is kept but marked unreliable (both limbs must look ≥ 40 % of
  their real length, a limit we measured). The summaries skip such frames.
- Per sample and view there are summaries such as range, `max_change` (the app's kind of measure) and
  speed, plus whether the view matches the app's camera.
- No labels and no cross-sample scaling are in these files, so they can't leak into training.
