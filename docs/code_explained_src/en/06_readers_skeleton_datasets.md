# 06 — Readers for the skeleton datasets

A **reader** opens one dataset's raw files and `yield`s one `Recording` (page 05) per recording, with the
joints, labels and meta filled in. This page covers the four datasets recorded with a depth camera
(Kinect), which already contain 3D skeletons: UI-PRMD, IntelliRehabDS, ExeCheck and KIMORE.

All four readers have the same shape:

```python
def read(limit=None, log=None):
    log = log or Log("<dataset>")          # collect data problems
    for <each raw file>:
        <parse it, fix its traps, log.warn(...) on problems>
        yield Recording(...)
        if limit and count >= limit: return  # --limit for quick tries
```

---

## `readers/uiprmd.py` — UI-PRMD (dataset 01)

@file data_pipeline/readers/uiprmd.py

### Lines 1–13 — docstring: the trap and the fix
@code data_pipeline/readers/uiprmd.py 1-13

- **3–6** — **The trap**: UI-PRMD's Kinect positions are **relative**. Each joint is stored as an offset from
  its parent joint, turned by the parent's rotation; only the waist is absolute. The real body must be
  rebuilt joint by joint from the angles ("forward kinematics").
- **7–10** — **The fix**: the authors' MATLAB combines the 3 angles in the order Z·Y·X, which breaks the
  legs. We tried all 36 combinations; Z·X·Y keeps the feet still in deep squats (5.9 cm instead of 41.9 cm).
- **12** — the Vicon data and the "Reduced Data" are not read (yet).

### Lines 14–21 — imports
@code data_pipeline/readers/uiprmd.py 14-21

- **16** — `re` for the file-name pattern. **20–21** — `Recording`, and the helpers from page 05.

### Lines 23–31 — movement names and sides
@code data_pipeline/readers/uiprmd.py 23-31

- **23–28** — movement number → name (`m01` = deep squat, `m07` = shoulder abduction, …).
- **29** — movements 6–10 are done with one side (the authors' code says "right").
- **30–31** — but subjects **s07 and s10 use the LEFT side** — we measured it in phase 2 (page 08): their
  left wrist/ankle moves, not the right one.

### Lines 33–41 — folders, file names, frame rate
@code data_pipeline/readers/uiprmd.py 33-41

- **34–39** — the four folders: (name, one rep per file?, correct?). "Segmented" = one rep per file; the
  full "Movements" have 10 reps per file (useful later to test the rep counter).
- **40** — a regular expression for names like `m01_s05_e03_positions_inc.txt`: `(\d+)` captures the
  movement, the subject and the optional episode (`(?:_e(\d+))?` = "maybe"); `(_inc)?` = maybe incorrect.
- **41** — Kinect v2 records 30 frames per second.

### Lines 44–53 — `euler_zxy()`: 3 angles → a rotation matrix
@code data_pipeline/readers/uiprmd.py 44-53

- **47** — split the last dimension into the 3 angles (x, y, z), in radians.
  `moveaxis(..., -1, 0)` puts the "3" first so we can unpack it.
- **48–49** — cosines and sines; arrays of ones and zeros of the right shape.
- **50–52** — the three basic rotation matrices (around x, around y, around z), built for every frame and
  joint at once, each reshaped to `3 × 3`.
- **53** — **the order matters**: `Rz @ Rx @ Ry` (Z·X·Y). `@` is matrix multiplication.

> **Key idea — rotation order.** Turning 90° around x and then 90° around y does **not** give the same
> result as y then x. If the order is wrong, small errors at the hip grow down the leg (hip → knee → ankle →
> toes), which is why the authors' Z·Y·X order made the feet "fly" up to 60 cm while the arms looked fine.

### Lines 56–63 — `forward_kinematics()`: start
@code data_pipeline/readers/uiprmd.py 56-63

- **58** — one rotation matrix per joint and frame: shape `[T, 22, 3, 3]`.
- **59–60** — an empty result; the waist (joint 0) is copied as it is (it is absolute).
- **62–63** — `place(j, parent, rot)`: position of joint j = its offset turned by `rot` + the parent's
  position. `einsum("tij,tj->ti")` = "matrix × vector" for every frame (primer 4.5).

### Lines 65–82 — `forward_kinematics()`: the chains
@code data_pipeline/readers/uiprmd.py 65-82

- **66–69** — the spine chain: waist → spine → chest → neck → head → head tip. After placing each joint,
  its own rotation is added to the running rotation (`rot = rot @ R[:, j]`).
- **70–75** — the two arms start at the chest (joint 2): collar → shoulder → elbow → wrist.
- **76–81** — the two legs start at the waist (joint 0): hip → knee → ankle → toes.
- **82** — the absolute positions.

> **Example with no rotation** (the test does this): waist at height 100, every bone 10 "up". Then
> head = 100 + 4×10 = 140, left hand = chest (120) + 4×10 = 160.

### Lines 85–104 — `read()`: find and check each file
@code data_pipeline/readers/uiprmd.py 85-104

- **89–91** — every folder, every positions file in it (sorted, so the order is always the same).
- **92–95** — the name must match the pattern; otherwise a warning.
- **96** — movement, subject and episode numbers from the name.
- **97–100** — the matching angles file (same name with `_angles`); missing → warning.
- **101** — read both tables (commas or spaces — `read_table`, page 05).
- **102–104** — both must have the same shape and 66 columns (22 joints × 3).

### Lines 105–125 — rebuild the body and yield the Recording
@code data_pipeline/readers/uiprmd.py 105-125

- **105–106** — rebuild the absolute body from offsets + angles.
- **107** — the id: the file name without `_positions` and `.txt`; full files get `_full`.
- **109–112** — the person is `uiprmd_s05`; units cm; 30 fps; correct 1/0 from the folder.
- **114–116** — the movement code, the episode, and the side (left for s07/s10, right for the others, only
  for movements 6–10).
- **117** — 1 rep per segmented file, 10 per full file.
- **118** — the axes: x right, y up, z toward the camera (measured in phase 2).
- **121** — the original angles are kept too (`extra`).
- **123–125** — stop early if `--limit` is reached.

---

## `readers/irds.py` — IntelliRehabDS (dataset 02)

@file data_pipeline/readers/irds.py

### Lines 1–17 — docstring
@code data_pipeline/readers/irds.py 1-17

- **3–5** — we read `RawData/` because each line also has the frame time, the 2D image position and the
  tracking quality of every joint. **5** shows the line format.
- **7–16** — the five problems this reader handles, including the **side names**: the gesture list we
  first used named the sides the wrong way round; measured on the data (page 08), gesture 0 bends the
  **right** elbow.

### Lines 18–24 — imports
@code data_pipeline/readers/irds.py 18-24

- **23** — the Kinect joint order (to check / fix the order of each line).

### Lines 26–36 — tables
@code data_pipeline/readers/irds.py 26-36

- **27–32** — gesture number → name, with the side that really moves.
- **33–34** — five spellings of the position → a few clean words.
- **35** — tracking quality: Tracked 2, Inferred 1 (Kinect guessed the joint), NotTracked 0.
- **36** — the correct label: "1" → 1, "2" → 0 ("3" is not in the table → None).

### Lines 39–44 — `_num()`
@code data_pipeline/readers/irds.py 39-44

- **39–44** — a number, or NaN if the text is not a number. Kinect writes `-∞` when a joint is outside the
  picture; `float("-∞")` fails, so we store NaN instead of crashing.

### Lines 47–69 — `parse_raw()`: one text file → arrays
@code data_pipeline/readers/irds.py 47-69

- **48** — returns 3D joints, 2D image points, tracking quality and times.
- **50–52** — skip lines that do not start with a digit (the `Version0.1` header).
- **53** — split `35578,4,4113,(SpineBase,...),(SpineMid,...)` at every `,(`: the first part is the
  header, the rest are the 25 joints.
- **54** — the 3rd header number is the time in milliseconds.
- **56–61** — each joint: name, state, x, y, z (metres), u, v (image pixels).
- **62–64** — if the joints are not in the standard order, reorder them by name.
- **65–67** — add this frame.
- **68–69** — turn the lists into numpy arrays.

### Lines 72–93 — `read()`: name, parse, check
@code data_pipeline/readers/irds.py 72-93

- **76–81** — the file name has 6 parts: subject, session, gesture, repetition, correct label, position.
- **82** — read the bytes and decode as UTF-8 (`errors="replace"` never crashes on a strange character).
- **83–85** — count image points that are not numbers and record a warning.
- **86–88** — fewer than 2 frames → skip.
- **89** — real frame rate from the times: 1000 ÷ median gap in ms (most files ≈ 30 fps; 161 files dropped
  frames and are slower, so later phases use `time_s`).
- **90–93** — warnings for the unknown label "3" and unknown positions.

### Lines 94–115 — meta and the Recording
@code data_pipeline/readers/irds.py 94-115

- **95–98** — gesture number, session, repetition, clean and raw position, the side that moves, and the
  first digit of the subject id (1xx/2xx/3xx — its meaning is not documented).
- **99** — Kinect's axes: x to the **sensor's** left, y up, z away from the sensor.
- **102–103** — subject 217 stopped mid-recording: flagged (not removed — later phases decide).
- **104–112** — the Recording: person `irds_<id>`, metres, real fps, one rep per file, the label (and the
  raw label), and extras: time in seconds from the start, the 2D points, the tracking quality.

---

## `readers/execheck.py` — ExeCheck (dataset 04)

@file data_pipeline/readers/execheck.py

### Lines 1–14 — docstring
@code data_pipeline/readers/execheck.py 1-14

- **3–9** — what the authors' `gendata.py` already did to the arrays: kept 21 joints, rotated upright,
  centred on the pelvis, scaled by the pelvis–neck length, smoothed, cut into reps.
- **10–11** — **Trap 1**: each rep sits in a 160-frame slot **followed by zeros**. Keeping the zeros would
  teach a model that every rep ends with the body collapsing to one point.
- **12–13** — **Trap 2**: names starting with `m` are mirror copies of the same person → same subject id.

### Lines 15–24 — imports
@code data_pipeline/readers/execheck.py 15-24

- **17–18** — `csv` (RepSeg.csv) and `pickle` (the label files).

### Lines 26–30 — constants
@code data_pipeline/readers/execheck.py 26-30

- **26** — Azure Kinect at 30 fps.
- **27–29** — the exercise list in the order of the label numbers.
- **30** — the 3rd label number: our reading (0 both sides, 1 original side, 2 mirrored side).

### Lines 33–45 — `rep_lengths()`: where each rep starts and how long it is
@code data_pipeline/readers/execheck.py 33-45

- **38–39** — only lines that start with a `file://` path.
- **40** — `.../p3/squat_correct.mkv` → person `"3"`.
- **41** — `squat_correct` → `("squat", "correct")` (`rsplit("_", 1)` splits at the LAST underscore, so
  `side_step_squat_correct` works too).
- **42** — the 6 cut frames: boundaries of 5 reps.
- **43–44** — rep k goes from cut k to cut k+1: store (start, length).

### Lines 48–62 — `read()`: check the joint list, open the arrays
@code data_pipeline/readers/execheck.py 48-62

- **51–55** — read `joints21_handfoot.txt` (lines like `0-PELVIS`) and warn if it differs from our list.
- **56** — the rep lengths.
- **57** — the folder of the cross-subject split.
- **59–62** — for train and val: the array `[N, 3, 160, 21, 1]` (opened with `mmap_mode="r"` = read from
  disk only what is needed) and the names + label numbers.

### Lines 63–78 — one rep: cut the padding, check the labels
@code data_pipeline/readers/execheck.py 63-78

- **64–66** — `"m3-squat-correct-R2"` → mirrored, person `"3"`, exercise, correctness, rep.
- **67** — the rep's array, re-ordered from `[3, 160, 21]` to `[160, 21, 3]` (frames, joints, xyz).
- **68–69** — the last frame that is not all zeros → how many frames are really used.
- **70** — the real length from RepSeg.csv.
- **71–75** — not in RepSeg → use the zero test; both known but different by more than 1 → warning.
- **76** — **cut the zeros**.
- **77–78** — check that the label numbers agree with the name.

### Lines 79–94 — the Recording
@code data_pipeline/readers/execheck.py 79-94

- **80** — the subject `execheck_p3` is the **same** for the person's mirror copies.
- **82** — units: "spine lengths" (the authors divided by the pelvis–neck length).
- **83** — correct 1/0 and the raw label numbers.
- **84–90** — mirrored or not, the rep number, the authors' split, side code, where the rep starts in the
  original video, what the authors did to the data, the axes (y points down — measured), the source.

---

## `readers/kimore.py` — KIMORE (dataset 05)

@file data_pipeline/readers/kimore.py

### Lines 1–12 — docstring
@code data_pipeline/readers/kimore.py 1-12

- **3–6** — the folder layout and the file formats (100 numbers per frame; time in 100-ns ticks).
- **7–10** — the problems handled, including frames with **2–3 people** (someone walked in).
- **11** — the clinical score: TS = PO + CF.

### Lines 13–23 — imports
@code data_pipeline/readers/kimore.py 13-23

- **15** — `warnings` (to silence a harmless Excel-library message).
- **16** — `datetime` reads the date and time written in a file name.
- **17** — `Path`, for the type hint of `pick_take()`.
- **20** — pandas reads Excel files.

### Lines 25–30 — constants
@code data_pipeline/readers/kimore.py 25-30

- **25** — one body = 25 joints × 4 numbers.
- **27–28** — the 5 exercises. **29–30** — the folder pairs → group names.

### Lines 33–37 — `read_excel_row()`
@code data_pipeline/readers/kimore.py 33-37

- **34–36** — read the Excel file, hiding openpyxl's "Unknown extension" message.
- **37** — the first row as a dict: column name → value.

### Lines 40–54 — `read_positions()`: read every body of every frame
@code data_pipeline/readers/kimore.py 40-54

- **41–44** — the rule: keep the person on the floor spot used most often; frames with nobody near it become NaN.
- **45–49** — read every non-empty line as a list of numbers (blank lines are skipped).
- **50–51** — empty file → None.
- **52–54** — a line whose length is not a multiple of 100 cannot be split into bodies → skip the file.

### Lines 55–72 — find the patient's spot and keep the patient
@code data_pipeline/readers/kimore.py 55-72

- **55** — each line → an array `[bodies, 25, 4]` (1, 2 or 3 bodies).
- **56** — the floor position (x, z of the spine base) of **every** body ever seen.
- **57–58** — put them on a 30-cm grid and count how often each cell is used.
- **59** — the patient's spot = the middle (median) of the positions in the busiest cell. The patient
  exercises in one place, while a visitor walks around.
- **60** — the output, NaN by default.
- **62–68** — for every frame: the distance of each body from the spot; keep the closest body if it is
  within 50 cm, otherwise the patient is not visible in this frame → stays NaN.
- **69–72** — one warning with the counts; return the positions and the number of frames without the patient.

> **Key idea — follow a place, not the previous frame.** Our first version followed "the body closest to
> the previous frame". When only the visitor was visible, it jumped to the visitor and then followed them
> (hip jumps of 3.5 m between two frames). Anchoring to the patient's floor spot fixed it.

### Lines 75–85 — `pick_take()`: which take to keep
@code data_pipeline/readers/kimore.py 75-85

- **76–79** — why this exists:
  - 9 exercise folders hold 2–4 position files (takes). The earlier ones are false starts or retakes
    (S_ID5 Es1: a 2-second take, then a 41-second one).
  - Where the hand-made rep annotations can tell (phase 4), they belong to the **last** take.
  - "The longest take" would be wrong: P_ID3 Es1's first file runs 4 minutes.
  - We found this in phase 4: the first version of the reader took the first file.
- **80–84** — `when(f)` reads the date and time in the file name. In `JointPosition040716_110849`, the
  part after "JointPosition" is day 04, month 07, year 16, then 11:08:49. The pattern `%d%m%y_%H%M%S`
  says exactly that. A name that does not fit gets the earliest possible date (`datetime.min`), so it
  never wins.
- **85** — the file with the latest date and time; the name decides if two are equal.

> **Why not just sort the names?** The names start with the day, not the year. As text, "311215"
> (31 Dec 2015) comes after "040716" (4 Jul 2016), but it is earlier. Reading the real date avoids that trap.

### Lines 88–109 — `read()`: every person, every exercise
@code data_pipeline/readers/kimore.py 88-109

- **92–94** — every group folder and every person in it (e.g. `S_ID1`).
- **95** — the person's info is read once.
- **96–101** — exercises 1–5 (Es6 is ignored); no position file → warning.
- **102** — choose the take.
- **103–105** — more than one take → a warning that names the take kept and the ones skipped.
- **106–109** — read the positions; skip if impossible.

### Lines 110–121 — the time of every frame
@code data_pipeline/readers/kimore.py 110-121

- **110** — the time file **of the same take**: `JointPosition040716_110849.csv` → `TimeStamp040716_110849.csv`.
- **113–114** — the first value of each non-empty line (lines with several bodies repeat the time).
- **115–117** — same number of times as frames → seconds from the start (ticks ÷ 10,000,000) and the fps.
- **118–119** — otherwise a warning.
- **120–121** — default 30 fps.

### Lines 122–138 — scores and personal info
@code data_pipeline/readers/kimore.py 122-138

- **122** — KIMORE has no correct/incorrect label (`None`), only scores.
- **124–130** — read the columns `clinical TS Ex#<n>`, `PO` and `CF` for this exercise
  (`pd.isna` turns empty cells into None).
- **131–132** — no score file → warning.
- **133–135** — the person's info (age, gender) from `SuppInfo_*.xlsx`, read only once.
- **136–138** — age as a whole number, gender.

### Lines 139–152 — the Recording
@code data_pipeline/readers/kimore.py 139-152

- **141** — keep only x, y, z (`pos[:, :, :3]`); the 4th number is the tracking state.
- **142** — metres; the whole set of repetitions (phase 4 cuts it into single reps).
- **143–146** — group, patient or not, exercise number, age, gender, frames without the patient, axes,
  and the source = the take that was kept.
- **147–148** — tracking state (NaN → 0) and the time, if known.
- **150–152** — count, and stop early when `limit` is reached.

---

## Summary
- UI-PRMD: rebuild the body from relative offsets with the **Z·X·Y** rotation order; s07/s10 are left-sided.
- IntelliRehabDS: parse 3D + 2D + tracking per joint; `-∞` → NaN; sides named by the limb that moves.
- ExeCheck: cut the **zero padding**; mirror copies keep the **same person id**.
- KIMORE: several people in a frame → keep the person on the **most-used floor spot**; scores TS = PO + CF;
  several takes in one folder → keep the **last** one (by the date and time in the file name).
