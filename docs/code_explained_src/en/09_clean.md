# 09 — Phase 3 (CLEAN): smooth, complete movements, seen like the app sees them

After phase 2 every recording has the same 13 joints and the same axes, but the recordings are still
very different from what the app sees:

- different speeds (7 to 60 frames per second);
- holes, glitches and sometimes a skeleton on the wrong thing (a chair, someone walking past);
- 3D points in metres, while the app only has a **2D picture** from one camera.

Phase 3 makes every recording look like the app's view:

- 30 frames per second;
- short holes filled, spikes removed, impossible bodies removed;
- hips at 0, sizes in **torso lengths**;
- smoothed with **the app's own filter**;
- turned into 2D camera views.

Nothing is deleted silently. Every recording keeps **flags**, and `meta["usable"]` says whether to
train on it.

```
2_mapped/<dataset>  --clean_recording()-->  3_clean/<dataset>   one Recording per VIEW
                                            (+ stats.csv, report.md, skeleton_check.png, cleaning_check.png)
```

---

@file data_pipeline/clean.py

## Lines 1–25 — docstring
@code data_pipeline/clean.py 1-25

- **1** — the goal: movements that are smooth, complete and comparable, **as the app sees them**.
- **3–4** — the commands: all datasets, or only the ones you name.
- **6–21** — the steps, in the order the code runs them. Each step is explained below where its code is.
  Step **1b** was added after step 1 had already been numbered: it removes whole frames whose skeleton
  cannot be a real body.
- **23–24** — what is written to `data/interim/3_clean/`.

## Lines 26–37 — imports
@code data_pipeline/clean.py 26-37

- **26** — lets us write type hints like `float | None` anywhere (they are kept as text, never run).
- **28–29** — `argparse` reads the command line; `time` measures how long each dataset takes.
- **31–32** — `numpy` for the arrays; `pandas` for the statistics table and the report.
- **34** — `Log` collects warnings instead of crashing (page 05).
- **35** — `INTERIM` = `data/interim/`; `load_dataset`/`save_dataset` read and write `recordings.pkl`.
- **36** — report helpers shared by all phases: `ORDER` (the dataset order 01…06), `TITLES`
  (`"03 KERAAL"`…), `draw_check` (the skeleton picture), `write_report` (the `report.md` page).
- **37** — the 13 common joint names.

## Lines 39–55 — the settings
@code data_pipeline/clean.py 39-55

All the numbers the phase uses are at the top, so they can be changed in one place.

- **40** — `TARGET_FPS`: every recording ends at 30 frames per second, about what the app's webcam gives.
- **41** — `MAX_GAP_S`: a hole of up to 0.5 s (15 frames at 30 fps) is filled; a longer one stays empty.
- **42** — `MIN_CONF`: a point the sensor is less than 50 % sure about is treated as missing. The app
  uses the same limit (`VISIBLE` in `pt_demo/landmarks.py`).
- **43–45** — what counts as a **spike**:
  - the point jumps more than ¼ torso away;
  - the jump lasts 1 to 3 samples;
  - the samples just before and after it are at most 0.6 s apart.
- **46–48** — a comment: shoulders and hips (the "core") decide trimming and "too many holes". A leg
  outside a phone picture during an arm exercise must not throw the recording away. Each joint's
  missing share is stored in `meta["missing_by_joint"]`, so later phases can decide per exercise.
- **49–52** — the One-Euro settings, converted from the app's units:
  - The app filters **pixels**, with `beta = 0.01` per pixel/second. We work in **torso lengths**,
    and in the app a torso is about 115 px tall.
  - A speed of 1 torso/s is therefore 115 px/s. To get the same smoothing, beta must be 115 times
    bigger: 0.01 × 115 ≈ **1.15**.
  - `min_cutoff` and `d_cutoff` do not depend on units, so they stay as in the app.
- **53** — ExeCheck's authors already smoothed their data, so we don't smooth it a second time.
- **54–55** — the left/right swap fix (step 0): a limb must jump more than 0.2 torso, and swapping the
  labels must make the jump at least 2 times smaller (0.5).

## Lines 56–67 — impossible bodies and the flags
@code data_pipeline/clean.py 56-67

- **56–60** — how the limits were found: they were **measured on all datasets** first (2026-10-16).
  - No Kinect frame in UI-PRMD, IRDS or ExeCheck has the torso more than 120° from "up". People lying
    down are at about 90–100°.
  - In video, MediaPipe's chair fits were 0.4–0.56 × the person's usual torso, and people walking past
    were above 1.5 ×. 90 % of all KERAAL frames are between 0.83 and 1.17 ×.
- **61** — `UPSIDE_DOWN_DEG = 120`: a torso pointing more than 120° away from up is upside down.
- **62** — `BODY_SIZE_RANGE`: in video, a frame's torso must be 0.6 to 1.5 times the person's usual
  torso (same person, same exercise).
- **63** — if more than 20 % of a recording's frames were impossible bodies, we don't trust the rest
  either.
- **64** — a recording shorter than 0.5 s is useless.
- **65** — if shoulders or hips are missing in more than 20 % of the frames after cleaning, the
  recording is not usable.
- **66** — `HARD_FLAGS` (a set): any one of these makes a recording **not usable**.
- **67** — `SOFT_FLAGS` (a list): only notes, written in the report.

## Lines 69–73 — joint numbers
@code data_pipeline/clean.py 69-73

- **69** — `J`: joint name → column (`J["left_hip"]` = 7).
- **70** — the four core joints: left/right shoulder (1, 2) and left/right hip (7, 8).
- **71** — `CORE`: the list of those four.
- **72–73** — `SWAP_GROUPS`: for the swap fix, each limb is a pair (left joints, right joints): the arms
  are elbow + wrist, the legs are knee + ankle.

## Lines 76–84 — `frame_times()`: the real time of every frame
@code data_pipeline/clean.py 76-84

- **76** — a separator comment: the step functions start here.
- **79–80** — if the reader stored real times (IRDS drops frames, KIMORE has timestamps), use them.
  Assuming "frame number ÷ fps" there would make the movement look faster or slower than it was.
- **81–83** — video: the frame's number in the video ÷ the video's fps. `rec.fps` is the pose fps. With
  `stride` = 2 (QEVD, every 2nd frame) the video itself runs 2 times faster.
- **84** — otherwise: frame number ÷ fps.

## Lines 87–91 — `torso_length()`
@code data_pipeline/clean.py 87-91

- **90** — for every frame: middle of the shoulders minus middle of the hips, keep the first `dims`
  coordinates, and take the length of that vector.
- **91** — the median over all frames (`nanmedian` ignores missing frames); NaN if no frame has a torso.
- `dims = 2` for video: MediaPipe's depth (z) is only a guess and would make the torso look longer.

## Lines 94–100 — `body_size()`: one recording's torso
@code data_pipeline/clean.py 94-100

- **97** — a float64 copy (the phase-2 data is never changed).
- **98** — the confidence of every point (all 1 if the dataset has none).
- **99** — hide low-confidence points, as in step 1.
- **100** — the torso length: 3D for Kinect, 2D for video.

## Lines 103–108 — `usual_torsos()`: each person's usual size
@code data_pipeline/clean.py 103-108

- **107** — a small table, one row per recording: person, exercise, torso size.
- **108** — group by (person, exercise), take the median of each group, and turn it into a dictionary:
  `{("keraal_G3_P1", "hiding_face"): 0.165, ...}`.

> **Why the person's other recordings?** In KERAAL recording `G3-CTK-P1T3-Unknown-E3B3-1`, MediaPipe
> followed an empty chair in more than half of the frames. That recording's own median torso is the
> **chair's** (0.09), but P1's other 59 recordings of the same exercise say 0.165. The median of all of
> them is still 0.165, so the chair frames stand out.

## Lines 111–124 — `wrong_body_frames()`: frames that cannot be a real body
@code data_pipeline/clean.py 111-124

- **116** — `v` = the torso vector (mid-hip → mid-shoulder) in every frame.
- **117** — its length.
- **118** — `seen` = frames that have a torso (shoulders and hips present, length > 0). Only these are
  judged.
- **119** — start with "no frame is bad".
- **120** — the **upside-down test**. `v[:, 1] / length` is the cosine of the angle between the torso
  and "up" (0, 1, 0). cos(120°) = −0.5, so a value below −0.5 means more than 120° from up.
- **121–123** — the **size test**, only when the person's usual torso is given (video):
  ratio = torso ÷ usual torso, and outside 0.6–1.5 is bad. `|=` means "also bad if this is true".
- **124** — True/False for every frame.

> **Key idea — the angle test in numbers.** Standing: v = (0, 0.5) → cos = 1 → 0° ✓. Lying down
> (MobiPhysio hip flexion): v = (0.5, −0.04) → cos = −0.08 → 95° ✓ (kept). Fitted upside down
> (KERAAL P3): v = (0.02, −0.5) → cos = −1.0 → 178° ✗ (removed). The size test: P1's usual torso is
> 0.165; a chair frame with torso 0.07 gives 0.07 ÷ 0.165 = 0.42 < 0.6 ✗. Someone walking past with
> torso 0.40 gives 2.4 > 1.5 ✗.

## Lines 127–148 — `fix_left_right_swaps()` (step 0, video only)
@code data_pipeline/clean.py 127-148

- **132** — copies, so the input is not changed.
- **133** — how many swaps we fixed.
- **134** — `last` = the last known position of every joint.
- **135** — every frame from the second one.
- **136** — first the arms, then the legs.
- **137** — `cl`, `cr` = the current left and right points; `pl`, `pr` = the last known left and right.
  Only x and y (`:2`): in video z is a guess.
- **138–139** — if any of them is missing, we can't compare, so skip.
- **140** — `keep`: how far the points moved if the labels are right (left → left, right → right).
- **141** — `swap`: how far they moved if the labels are wrong (left → right, right → left).
- **142** — a swap only when keeping means a **big** jump (more than `min_jump`) **and** swapping is at
  least 2 times smaller.
- **143–144** — swap the points back, and their confidence too. `.copy()` is needed: without it both
  sides would point to the same numbers while swapping.
- **145** — count it.
- **146–147** — update the last known position of every joint that is present in this frame.
- **148** — the fixed points, confidences and count.

> **Key idea — the swap test in numbers (wrist only).** Last frame: left wrist (0.3, 1.0), right wrist
> (−0.3, 1.0). This frame MediaPipe says left (−0.3, 1.0), right (0.3, 1.0). keep = 0.6 + 0.6 = 1.2;
> swap = 0 + 0 = 0. 1.2 is big and 0 < 0.5 × 1.2, so we swap back. A real slow arm crossing moves a few
> hundredths per frame: `keep` stays small, so nothing happens (a test checks this).

## Lines 151–176 — `remove_spikes()` (step 2)
@code data_pipeline/clean.py 151-176

- **157–158** — a copy and a counter.
- **159** — one joint at a time.
- **160** — `ok` = the frame numbers where this joint has a value. We work on these **valid samples
  only**, so a glitch right next to a missing frame is still found.
- **161** — `q` = its points, `tq` = their times, `n` = how many.
- **162** — `bad` marks the samples to remove.
- **163** — try runs of 1, 2 and 3 samples.
- **164–165** — too few samples for a run of this width, so stop.
- **166** — for a run of `width` samples starting at sample i+1: `before` = sample i and `after` =
  sample i+width+1. The two slices line up every possible run at once (no inner loop over frames).
- **167–168** — condition 1: the samples before and after the run **agree** (closer than half the
  limit) and are at most 0.6 s apart.
- **169–171** — condition 2: **every** sample inside the run is more than the limit away from both
  `before` and `after`. `&=` means "and also".
- **172–173** — mark the samples of each run that passed.
- **174** — `ok[bad]` turns sample numbers back into frame numbers; those points become NaN.
- **175–176** — count and return.

> **Key idea — spike or real movement?** limit = 0.25 torso. A knee's height over 4 samples: 0.55,
> 0.55, **1.35**, 0.55 → before = after = 0.55 (they agree), and 1.35 is 0.8 away from both → a spike,
> removed. A fast arm raise: 0.0, 0.5, 1.0 → before (0.0) and after (1.0) are 1.0 apart → they don't
> agree → kept. A real movement doesn't come straight back.

## Lines 179–185 — `trim()` (step 3)
@code data_pipeline/clean.py 179-185

- **181** — the frames where all four core joints are present.
- **182–183** — fewer than 2 such frames: nothing to keep (`None`).
- **184** — from the first good frame to the last one (+1, because a slice stops **before** its end).
- **185** — cut the points, the times and every extra array (the confidence) the same way.

## Lines 188–208 — `resample()` (step 4): 30 fps on the real time line
@code data_pipeline/clean.py 188-208

- **192** — the new times: from the first to the last real time, every 1/30 s. `+ 1e-9` makes sure
  the last time is included even with rounding.
- **193** — the output, full of NaN: (new frames, joints, coordinates).
- **194** — `filled` = True where we filled a hole.
- **195** — one joint at a time.
- **196** — `idx` = the frames where this joint has a real value.
- **197–198** — fewer than 2 real values: nothing to draw a line between, so it stays NaN.
- **199** — `tv` = the times of those real values.
- **200** — `searchsorted(..., side="right")` gives, for every new time, the position of the first real
  time **after** it. `clip` keeps it between 1 and the last one, so `k − 1` and `k` always exist.
- **201** — `t0`, `t1` = the real times just before and just after each new time.
- **202** — the gap between them.
- **203** — a new time gets a value only if it is inside the real time range **and** the gap is at most
  0.5 s. A long hole stays empty: we never invent a movement.
- **204** — `w` = how far the new time is between `t0` (0) and `t1` (1). The inner `np.where` avoids
  dividing by zero.
- **205** — a straight line: value = (1 − w) × before + w × after.
- **206** — write only the good ones.
- **207** — "filled" if the two real samples were **not** neighbours (a missing frame was between them).
- **208** — the values, the new times and the filled marks.

> **Key idea — in numbers.** Real times 0.0, 0.1, 0.2, 0.7 s (frames 3–6 were missing). New time
> 0.45 s: the first real time after it is 0.7 (k = 3), so t0 = 0.2, t1 = 0.7, gap = 0.5 s ≤ 0.5 → filled.
> w = (0.45 − 0.2) ÷ 0.5 = 0.5 → exactly halfway between the two real values. If the gap had been 1.3 s,
> every new time inside it would stay NaN.

## Lines 211–229 — `one_euro()` (step 6): the app's filter
@code data_pipeline/clean.py 211-229

The same formulas as the app's `OneEuroFilter` (page 01, `filters.py`). The app filters one frame at a
time; here we filter a whole recording, all joints and coordinates at once. A test proves both give
the same numbers.

- **214** — `dt` = time between frames (1/30 s).
- **215** — `alpha(cutoff)`: how much of the new value to take. A `lambda` is a one-line function.
- **216** — the output, NaN at first.
- **217** — the last filtered value and the last speed.
- **218** — the first frame stays as it is.
- **219** — the alpha used to smooth the speed.
- **220–221** — every following frame.
- **222** — `ok` = places where both this value and the previous one exist.
- **223** — the raw speed (0 where we can't compute it).
- **224** — the smoothed speed.
- **225** — the cutoff grows with the speed. Fast movement → bigger alpha → the filter follows quickly
  (no lag). Slow movement → small alpha → strong smoothing (no jitter).
- **226** — the blend. Where there was no previous value (after a hole), start again from the new value.
- **227–228** — store, and remember for the next frame. The speed restarts at 0 after a hole.
- **229** — the smoothed recording.

> **Key idea — alpha in numbers.** dt = 1/30. Standing still: cutoff = 1.2 → alpha = 1 ÷ (1 + 30 ÷
> (2π × 1.2)) ≈ 0.20, so each frame moves only 20 % toward the new value (smooth). Moving at 2 torso/s:
> cutoff = 1.2 + 1.15 × 2 = 3.5 → alpha ≈ 0.42 (follows faster).

## Lines 232–240 — `face_forward()`: turn the 3D body to face the camera
@code data_pipeline/clean.py 232-240

- **236** — the median hip line (left hip − right hip) over the recording.
- **237** — its angle on the floor (in the x–z plane). `arctan2(z, x)` gives the angle of the
  point (x, z) with the correct sign in all four quarters.
- **238–239** — a rotation matrix around the vertical axis (y stays the same).
- **240** — turn every point (`@` = matrix multiplication), and return the angle in degrees.
- **One** angle for the whole recording: in a trunk-rotation exercise the person must still be seen
  turning.

> **In numbers.** Hip line (0.7, 0, 0.7): the person stands turned by 45°. θ = arctan2(0.7, 0.7) = 45°.
> After the turn the hip line is (0.99, 0, 0): pointing to +x, so the person faces +z (the camera).

## Lines 243–249 — `views()`: virtual cameras
@code data_pipeline/clean.py 243-249

- **246** — the side camera is on the working side; if it is not known, use the left.
- **247** — the sign that makes the side picture a real view (not a mirror).
- **248** — the **front** camera sees x (left–right) and y (up).
- **249** — the **side** camera sees z (forward–back) as its left–right, and y as up. The app's user
  may stand facing the camera **or** sideways, so the model learns both.

## Lines 252–259 — `longest_gap_s()`
@code data_pipeline/clean.py 252-259

- **254** — 1 for a frame with a core joint missing, else 0.
- **255–256** — nothing missing → 0 s.
- **257** — put a 0 at both ends and take the difference between neighbours: +1 where a missing run
  starts, −1 just after it ends.
- **258** — the positions of the starts and the ends.
- **259** — the longest run ÷ fps = seconds.

> **In numbers.** miss = [0, 1, 1, 0, 1] → with zeros added [0, 0, 1, 1, 0, 1, 0] → differences
> [0, +1, 0, −1, +1, −1] → starts 1, 4; ends 3, 5 → runs of 2 and 1 frames → 2 ÷ 30 = 0.07 s.

## Lines 262–271 — `clean_recording()`: the start
@code data_pipeline/clean.py 262-271

- **262** — a separator comment: one recording from here on.
- **263** — the input is one recording, the logger and the person's usual torso. It returns a **list**
  of cleaned Recordings (one per view; empty if skipped) and a dictionary of statistics.
- **266** — `depth_ok` is False for video (MediaPipe's z is a guess).
- **267** — `dims`: measure in 3D for Kinect, 2D for video.
- **268** — a float64 copy of the points.
- **269** — the confidence of every point (all 1 if the dataset has none).
- **270–271** — the statistics start: name, dataset, input fps and how many points had a value.

## Lines 273–283 — step 0 (left/right swaps) and step 1 (low confidence)
@code data_pipeline/clean.py 273-283

- **274** — 0 swaps unless we try.
- **275** — video only: Kinect does not swap labels like this.
- **276** — the torso before anything is removed (2D), to turn 0.2 torso into a real distance.
- **277–278** — if there is a torso, run the swap fix with `min_jump` = 0.2 × torso.
- **281** — `low` = points with confidence below 0.5.
- **282** — count the ones that had a value (for the report).
- **283** — they become NaN. `p[low]` uses the True/False table (frames × joints) and empties all 3
  coordinates of each such point.

## Lines 285–299 — step 1b (impossible bodies) and `skip()`
@code data_pipeline/clean.py 285-299

- **286** — the recording's own torso, before removing anything (for the soft note).
- **287** — the size ratio to the person's usual torso; `None` if there is no usual torso.
- **288** — `body` = frames that show shoulders and hips (the frames that can be judged).
- **289** — find the impossible frames. The size test only runs for video: for 3D the usual torso is
  replaced by `None`.
- **290** — the **whole frame** becomes NaN. If the torso is wrong, nothing in that frame is right.
- **291–292** — statistics: frames with a body, wrong frames, and their share.
- **294–299** — `skip()` is a function **inside** the function. It can use the outer variables (`rec`,
  `log`, `wrong`, `body`, `stats`).
  - It adds how many frames were impossible to the reason and writes the warning.
  - It marks the recording not usable, with the `wrong_body` flag if more than 20 % were impossible.
  - It returns "no recordings + statistics".
  - Every skip below uses it, so all of them report the same way.

## Lines 301–310 — step 2 (spikes)
@code data_pipeline/clean.py 301-310

- **302** — the torso after removing the impossible frames. This is the recording's **scale**.
- **303–304** — no torso left → skip.
- **305** — the real times.
- **306** — `order` = True where the time went forward (the first frame always counts).
- **307–309** — drop frames with a repeated or backward time, and warn. Interpolation needs times that
  only go forward.
- **310** — remove spikes; the limit is 0.25 × torso, in the units of this recording.

## Lines 312–321 — step 3 (trim) and step 4 (resample)
@code data_pipeline/clean.py 312-321

- **313** — trim, and cut the confidence the same way.
- **314–315** — fewer than 2 good frames → skip.
- **316** — the trimmed points, times and confidence.
- **317** — the confidence is added as a 4th "coordinate" (`[..., None]` adds an axis), so it is
  resampled together with the points.
- **318** — resample to 30 fps.
- **319** — split again: points and confidence (missing confidence → 0).
- **320–321** — if no new frame has all four core joints (the real frames were too far apart to fill),
  skip.

## Lines 323–327 — step 5 (centre + scale) and step 6 (smooth)
@code data_pipeline/clean.py 323-327

- **324** — the centre = the median middle of the hips (x, y, z).
- **325** — subtract it and divide by the torso: the hips are now at 0 and the torso is 1 long. A tall
  adult and a small patient become comparable.
- **326–327** — smooth, except ExeCheck. `**ONE_EURO` passes the dictionary's keys as named arguments
  (`min_cutoff=1.2, beta=1.15, d_cutoff=1.0`).

## Lines 329–339 — step 7 (views)
@code data_pipeline/clean.py 329-339

- **330** — a copy of the meta to add to.
- **331–335** — 3D data: turn it to face the camera, remember the angle, make the front and side views,
  and keep the 3D points too (`joints_3d`).
- **336–339** — video data: one view, its real camera. If the reader knows the camera position
  (MobiPhysio: `front`), the view is called `camera_front`; otherwise just `camera`. Only x and y are
  kept.

## Lines 341–371 — step 8 (quality flags)
@code data_pipeline/clean.py 341-371

- **342** — the duration in seconds.
- **343** — the share of frames with a core joint still missing.
- **344** — the missing share of every joint, by name.
- **345** — the longest hole left.
- **346–367** — the flags, one `if` each:
  - **347–348** `too_short`: under 0.5 s.
  - **349–350** `many_holes`: core joints missing in more than 20 % of the frames.
  - **351–352** `long_gap`: a hole longer than 0.5 s was left empty (a note).
  - **353–354** `excluded_by_authors`: the IRDS reader stored the authors' reason.
  - **355–356** `side_mismatch`: the phase-2 side test **failed**. `is False` matters: `None` (no test)
    doesn't count.
  - **357–358** mirror test below 50 %: for 3D it is a real problem (`mirror_suspect`). For video it
    depends on MediaPipe's depth guess, so it is only a note (`mirror_test_low_video`).
  - **359–361** `not_facing_camera`: a front-camera video where the person mostly doesn't face the
    camera.
  - **362–363** `patient_not_visible`: KIMORE frames where only another person was tracked.
  - **364–365** `wrong_body`: more than 20 % impossible frames.
  - **366–367** `torso_size_unusual`: the recording's torso is outside 0.6–1.5 × the person's usual one
    (a note; e.g. the IRDS wheelchair session).
- **368** — usable = **no** hard flag. `&` between two sets keeps what they have in common.
- **369–371** — add everything to the statistics.

## Lines 373–393 — the meta, and one Recording per view
@code data_pipeline/clean.py 373-393

- **373–377** — `cleaned` = what this phase changed: swaps, spikes, low-confidence points, wrong-body
  frames and filled points. It also stores the centre and the scale, so anyone can turn the numbers back
  into metres or image heights.
- **378–382** — the quality results, and the new meaning of the axes.
- **383–392** — one new Recording **per view**:
  - `rec_id` gets `@front`, `@side_left`, `@camera_front`…;
  - the joints are 2D float32 (half the memory), units `"torso"`, 30 fps;
  - same person, exercise and labels as before;
  - `extra` holds the new times, the confidence, the filled marks and (3D data) the 3D points;
  - `dict(meta, view=...)` copies the meta and adds the view's name.
- **393** — the list and the statistics.

## Lines 396–407 — `run_dataset()`
@code data_pipeline/clean.py 396-407

- **398** — a warning collector for this dataset.
- **400** — load the phase-2 result.
- **401** — a **first pass**: every person's usual torso (it needs all recordings before cleaning any).
- **402–405** — clean every recording with its person's usual torso. `.get` gives `None` if there is
  none.
- **406** — save to `3_clean/` (with `index.csv` and `warnings.txt`).
- **407** — the results, statistics and warnings.

## Lines 410–446 — `stats_markdown()`: the cleaning table of the report
@code data_pipeline/clean.py 410-446

- **412–413** — every dataset in the usual order, and its rows.
- **414** — how many points came in (the base for the percentages).
- **415** — count the flags: each recording's flags are one text like `"long_gap;wrong_body"`; split
  it at `;` and count each word.
- **416–429** — one row of the table:
  - usable count and share;
  - views out;
  - input fps (with the range if it varies);
  - swaps fixed, low-confidence points, wrong-body frames, spikes removed, points filled;
  - what is still missing, and the flags.
- **430–446** — the Markdown text: the table, then a line with every setting and the explanations.
  Because the settings line is built from the constants, the report always shows the numbers that
  were really used.

## Lines 449–488 — `draw_cleaning_check()`: a joint before / after
@code data_pipeline/clean.py 449-488

- **452–454** — matplotlib is imported here (only needed for the picture). `"Agg"` draws into a file,
  without opening a window.
- **456–465** — up to three examples:
  - the recording with the most spikes;
  - the usable one with the most filled points;
  - the usable one with the most wrong-body frames removed.
- **466** — one panel per example. `squeeze=False` keeps a 2D grid of axes even with one panel.
- **468–469** — the same recording before (`2_mapped`) and after (`3_clean`, its first view).
- **470** — what the cleaning changed (the centre and scale used).
- **471** — the joint that moves up and down the most (the clearest to look at).
- **472–473** — the raw height with the **same** centre and scale, so both curves share one scale.
- **474–475** — grey dots = before, blue line = after.
- **476–479** — orange dots where a hole was filled.
- **480–483** — title and labels.
- **484–488** — save the picture into `3_clean/` and close it (frees memory).

## Lines 491–515 — `main()`
@code data_pipeline/clean.py 491-515

- **492–494** — the command line. `RawDescriptionHelpFormatter` keeps the docstring's line breaks
  in `--help`.
- **495** — no names given → every dataset that has a phase-2 result, in the usual order.
- **496–505** — clean each dataset, time it, and print one line (recordings → views, usable,
  warnings, seconds).
- **506** — all statistics in one table.
- **507–510** — keep the rows of datasets **not** re-run this time from the old `stats.csv` (so
  `clean keraal` alone still gives a full report).
- **511** — save `stats.csv`.
- **512** — skipped recordings have no `usable` value; `.eq(True)` counts them as not usable.
- **513–515** — the report, the skeleton picture and the cleaning picture.

## Lines 518–519
@code data_pipeline/clean.py 518-519

- **518–519** — run `main()` when the file is started directly.

---

## Summary
- Every recording is cleaned in steps:
  - swaps fixed;
  - low-confidence points, impossible bodies and spikes removed;
  - trimmed, then resampled to 30 fps on its **real** time line (holes up to 0.5 s filled, never longer);
  - centred on the hips and scaled to torso = 1;
  - smoothed with the app's own One-Euro filter;
  - turned into the 2D views the app's camera would see.
- Impossible bodies (upside down, or in video a torso far from the person's usual size) are removed
  frame by frame. The limits were **measured** on all datasets first.
- Nothing is deleted silently: hard flags make a recording not usable, soft flags are notes, and
  `meta["cleaned"]` records every change.
- Usable now: UI-PRMD 2183/2200, IRDS 2465/2589, KERAAL 612/841, ExeCheck 1400/1400, KIMORE 383/385,
  MobiPhysio 52/53.
