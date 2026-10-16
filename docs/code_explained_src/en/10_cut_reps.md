# 10 — Phase 4 (CUT REPS): one repetition per recording

The app counts and scores **one repetition at a time**, so the training data must be single repetitions
too. After phase 3 some recordings are whole **sets**:
- KIMORE has about 5 reps per recording;
- MobiPhysio has about 9;
- UI-PRMD's 200 full sets have 10 each.

Phase 4 finds where each repetition starts and ends, and writes one recording per repetition.

It does not guess blindly. Two **answer keys** measure the cutter:
- UI-PRMD's authors also published every set already cut into single reps, so we know the exact
  boundaries of 2000 reps;
- another research group marked every repetition of KIMORE by hand.

```
3_clean/<dataset>  --cut_recording()-->  4_reps/<dataset>   one Recording per REP and view
                                         (+ stats.csv, report.md, skeleton_check.png, cutting_check.png)
```

---

@file data_pipeline/cut_reps.py

## Lines 1–33 — docstring
@code data_pipeline/cut_reps.py 1-33

- **1** — the goal: one repetition per recording, because that is the unit the app counts and scores.
- **3–4** — the commands.
- **6–13** — what happens to each dataset:
  - KIMORE and MobiPhysio sets are **cut**.
  - Files that already are one repetition are kept whole, but the cutter still runs on them as a check.
  - KERAAL recordings are each one execution (we looked at the videos), so they are kept whole.
  - UI-PRMD's full sets are not written at all (their reps already exist); they are the answer key.
- **15–24** — the four steps of cutting a set; each is explained below at its code.
- **25–29** — every output says **what it is**:
  - `unit` — a real repetition, one execution, a repetition we cut, or a multi-rep file;
  - `label_scope` — what its labels belong to;
  - `cut_reliability` — how far the cut was checked.

  A file that should hold one repetition but holds several stays whole and is marked `multi_rep_file`,
  so nothing later takes it for one repetition.
- **31–32** — the output files.

## Lines 34–47 — imports
@code data_pipeline/cut_reps.py 34-47

- **38** — `defaultdict(list)`: a dictionary that creates an empty list the first time a key is used.
- **42** — `find_peaks` from SciPy finds the local maxima of a signal and measures how much each one
  stands out (its "prominence").
- **44–47** — the shared tools: the warning log, the folders (`DATA`, `INTERIM`), loading/saving, the
  report helpers and the 13 joint names.

## Lines 49–56 — the settings
@code data_pipeline/cut_reps.py 49-56

- **50** — two repetitions are never closer than 0.6 s (no exercise in our data is that fast).
- **51** — a peak must rise at least 20 % of what the big peaks rise. A patient's shallow rep still counts;
  a wiggle does not.
- **52** — the **return rule**: a repetition comes back down at least half as far as it went up.
- **53** — "near rest" = within 10 % of the movement from the valley.
- **54** — anything shorter than 0.5 s is noise, not a repetition.
- **55** — for the generic signal: the first 0.5 s show the starting pose.
- **56** — a cut rep with shoulders or hips missing in more than 20 % of its frames is not usable.

## Lines 57–77 — which signal for which exercise, and the dataset rules
@code data_pipeline/cut_reps.py 57-77

- **57–64** — `SIGNALS`: exercises whose movement is obvious get a simple signal:
  - `hips_down`: squats and lunges (the hips go down);
  - `wrist_up`: arm raises (the highest wrist goes up);
  - `ankle_up`: leg raises (the highest ankle goes up).

  Every other exercise uses the generic main direction of motion. Each name is written out exactly
  (a set of names): an unchecked exercise is never given a signal by accident.
- **65** — the datasets whose recordings are sets and get cut.
- **66** — KERAAL: one execution per recording.
- **67–69** — pelvis rotation agrees poorly with the hand annotations, so its reps get a warning flag and
  are **not valid repetitions** (they are never used as per-rep training rows in phase 5).
- **70–72** — `COUNTS_CHECKED`: the datasets whose rep **counts** were compared with hand annotations
  (KIMORE). Only the counts: the boundaries are not verified, because the annotators' video clock differs
  from ours.
- **73** — the only hard rep flag.
- **74** — where the optional KIMORE annotations live (only on our computer).
- **76–77** — joint name → column, and the four core joints (shoulders, hips).

## Lines 80–90 — `fill_gaps()`
@code data_pipeline/cut_reps.py 80-90

- **80** — a separator comment: the signal functions start here.
- **84** — the joints as a 2D table: one row per frame, one column per coordinate (13 × 3 = 39).
- **85–89** — for every column with holes, draw straight lines between the known values (`np.interp`).
  A column that is never known becomes 0.
- **90** — back to `[frames, 13, dims]`.
- This copy is only used to **draw the signal**. The repetition itself keeps its holes (NaN): phase 4 never
  invents data.

## Lines 93–94 — `signal_kind()`
@code data_pipeline/cut_reps.py 93-94

- **94** — the first kind whose set of names contains the exercise; `"main_motion"` if none does.
  `next(..., default)` returns the first item of a generator, or the default when it is empty.

## Lines 97–112 — `movement_signal()`: one number per frame
@code data_pipeline/cut_reps.py 97-112

- **99** — fill the holes (for the signal only).
- **101** — the height of the middle of the hips in every frame (y is up).
- **102–103** — squats and lunges: **minus** the hip height, so going down makes the signal go **up**.
- **104–105** — arm raises: the higher of the two wrists, measured from the hips. Taking the higher wrist
  works for one arm and for both arms.
- **106–107** — leg raises: the higher ankle, from the hips.
- **108–112** — every other exercise: the **main direction of motion**.
  - **108** — each frame becomes one row of all its coordinates (39 numbers in 3D).
  - **109** — subtract the average pose and run SVD. Its third result lists directions in this 39-number
    space, the most important first; `[0]` takes the direction along which the poses spread the most.
    That is the movement repeated again and again.
  - **110** — project every frame onto it (`@`): one number per frame.
  - **111** — subtract the median of the first 0.5 s, so the starting pose is 0.
  - **112** — the direction from SVD has no sign. Flip the signal if it goes further down than up, so the
    repetitions point **up**.

> **Why a simple signal when we can?** The generic direction follows the **biggest** movement. In some
> KIMORE squats the person first raises the arms forward and holds them there. That one big arm movement
> is larger than the squats, so the generic signal sees one long bump. The hip height does not care
> about the arms. Measured on the answer keys:
> - side lunge: 80 % → **100 %** exact counts;
> - inline lunge: 75 % → 85 %;
> - KIMORE squat: 71 % → **84 %**.

## Lines 115–119 — `valleys()`
@code data_pipeline/cut_reps.py 115-119

- **118** — the edges: the start, every peak, and the end.
- **119** — between every two edges, the position of the lowest value (`argmin`). With 3 peaks you get 4
  valleys: before the first, between each pair, and after the last.

## Lines 122–147 — `find_reps()`: where each repetition starts, peaks and ends
@code data_pipeline/cut_reps.py 122-147

- **124** — every local maximum at least 0.6 s from the next, with its prominence.
- **125–126** — no peak → no repetition.
- **128** — the "typical" rise: the median prominence of the big peaks (those at least half the biggest).
  The median ignores one huge outlier.
- **129** — keep the peaks that rise at least 20 % of that.
- **130–136** — the **return rule**:
  - for every peak, `rise` = how far it went up from the valley before, and `drop` = how far it comes
    down to the valley after;
  - the smaller of the two must be at least half the bigger;
  - removing a peak changes the valleys, so check again until all peaks pass.
- **137–138** — nothing left → no repetition.
- **139** — the final valleys.
- **141–146** — for every repetition:
  - **142** — its valley before (`lo`) and after (`hi`).
  - **143** — **start** = the last frame between `lo` and the peak that is still within 10 % of the movement
    from the valley. That is the moment the body leaves rest. `[-1]` takes the last one.
  - **144** — **end** = the first frame after the peak that is back within 10 % of the valley after.
  - **145–146** — keep it if it lasts at least 0.5 s, together with its prominence (the smaller of the two
    drops).

> **Key idea — prominence in numbers.** A peak at 1.0 with the valley before it at 0.1 and the valley after
> it at 0.3: its prominence is 1.0 − 0.3 = **0.7**, how far it stands out above the higher of its two
> valleys. Two bumps of one slow movement, separated by a dip of 0.05, have a tiny prominence, so they
> are not counted as two reps.

> **Key idea — the return rule in numbers.** Ten arm raises, then the person lifts the arm once more and
> the recording ends with the arm up. The last peak rose 2.0 but only drops 0.1 before the end:
> 0.1 < 0.5 × 2.0, so **not a repetition**. The same happens to a recording that starts in the middle of a
> movement (a drop with no rise).

> **Key idea — where a repetition starts.** The valley is 0 and the peak 2.0, so "near rest" means up to
> 0.2. The rep starts at the last frame at or below 0.2 before the peak, which is when the movement really
> begins. The app's counter (page 02) does the same: a rep starts at the last moment at rest.

## Lines 150–152 — `signal_of()`
@code data_pipeline/cut_reps.py 150-152

- **152** — the signal of a cleaned recording: from the 3D points if it has them (more exact), otherwise
  from its 2D camera view.

## Lines 155–168 — `rep_views()`: cut every view at the same frames
@code data_pipeline/cut_reps.py 155-168

- **155** — a separator comment: one recording (all its views) from here on.
- **156–157** — `segmented` is True unless the caller says otherwise (a multi-rep file passes False).
- **158–159** — the labels are copied **unchanged**. They still belong to what `label_scope` says: a set's
  score is not this rep's score.
- **161–162** — for every view, split its name `"kimore/E_ID1_Es1@front"` into the recording and the view.
- **163** — cut every per-frame array in `extra` (time, confidence, filled marks, 3D points) to frames
  a..b. Only arrays as long as the recording are per-frame, so only those are cut.
- **164–167** — the new Recording:
  - its name puts the rep number before the view, `kimore/E_ID1_Es1#r03@front` (`:02d` = two digits);
  - frames a..b (`b + 1` because a slice stops before its end);
  - `segmented` as given, the same labels;
  - meta = the recording's meta + the set's name, the rep number, how many reps, and the extra
    information `info`.

## Lines 171–225 — `cut_recording()`: one recording → its repetitions
@code data_pipeline/cut_reps.py 171-180

- **172–173** — all views share frames and times, so the first view is enough to find the reps.
- **174–176** — the signal, the repetitions and the frame times.
- **177** — was the whole recording usable in phase 3?
- **178–180** — statistics for the report, and empty lists for the output and the flags seen.

@code data_pipeline/cut_reps.py 181-205

The recording is a **set** (KIMORE, MobiPhysio):
- **182** — note it as cut, with unit `cut_rep`.
- **183–184** — no repetition found → a warning; nothing is written.
- **185–186** — every rep's duration and prominence, to compare each rep with the others of the same set.
- **187** — `enumerate(found, 1)` numbers the reps from 1.
- **189–190** — `small_rep`: less than half the set's usual size (a note).
- **191–192** — `long_rep`: more than twice the usual duration (a note; maybe two reps stuck together).
- **193–194** — `cut_uncertain`: an exercise whose cutting was checked as weak (pelvis rotation).
- **195–196** — `many_holes` (hard): shoulders or hips missing in more than 20 % of the rep's frames.
- **198–199** — how far this cut can be trusted:
  - `uncertain` for pelvis rotation;
  - `counts_checked` for KIMORE (counts compared with hand annotations);
  - otherwise `not_checked` (MobiPhysio: no annotations).
- **200–204** — the rep's information:
  - how it was made: unit `cut_rep`, and `label_scope = set`, because its labels belong to the whole set;
  - the reliability and the signal;
  - start / peak / end in seconds on the recording's time line;
  - its flags, whether the whole set was usable, and usable = the set was usable and no hard flag.
- **205** — one Recording per view for this rep.

@code data_pipeline/cut_reps.py 206-225

The recording already is **one repetition** (or one KERAAL execution):
- **207–208** — `one_execution` for KERAAL, otherwise `single_rep_file`.
- **210–211** — the check: a single-rep file should give exactly 1. Otherwise it gets `several_reps_inside`
  or `no_rep_found` (notes). KERAAL is not checked, because one execution has two sides, so 2 bumps are
  normal.
- **213** — `multi` = the check found several repetitions in a file that should hold one.
- **214** — its unit: `execution` (KERAAL), `multi_rep_file` (several inside), or `rep`.
- **215–220** — the information:
  - the unit, and what its labels belong to (`execution`, `file` or `rep`);
  - `not_cut`;
  - the whole recording, with the highest point of the signal as the "peak";
  - how many reps the check found, its flags, and usable.
- **221** — the whole recording (frames 0 to the last) as rep 1 of 1. A multi-rep file gets
  `segmented = False`, so it is **never** taken for one repetition.
- **222** — the unit, for the report.
- **223–225** — statistics per recording (outputs ÷ views = reps), and the flags seen.

## Lines 228–233 — `by_recording()`
@code data_pipeline/cut_reps.py 228-233

- **229–233** — phase 3 wrote one Recording per view. Group them back by the part of the name before `@`.

## Lines 236–246 — `run_dataset()`
@code data_pipeline/cut_reps.py 236-246

- **239** — every recording (all its views).
- **240–241** — UI-PRMD full sets are skipped: they are the same frames as the authors' single reps,
  and keeping both would put the same movement twice into training.
- **242–244** — cut, and collect the reps and statistics.
- **245** — save to `4_reps/`.

## Lines 249–266 — `uiprmd_answer_key()`: the true boundaries
@code data_pipeline/cut_reps.py 249-266

- **249** — a separator comment: the checks against known answers start here.
- **253** — the **phase-1** data, still exactly as in the files (cleaning would change the set and the reps
  differently).
- **254–257** — group the single reps by person, exercise and correct/incorrect.
- **259–260** — every full set as a table: one row per frame, all its numbers.
- **262–264** — for each of its reps: how far each frame of the set is from the rep's **first** frame
  (the biggest difference over all numbers). The frame where this is 0 is where the rep starts. Its end
  = the start + the rep's length. Frame numbers ÷ fps = seconds.
- **265** — the 10 spans of the set, in time order.

> **Why this works.** We checked it first: every single rep of UI-PRMD equals a piece of its full set to the
> last digit (difference 0.0). So the authors' cut points can be found exactly; no human guess is involved.

## Lines 269–301 — `check_uiprmd()`: the cutter vs the authors
@code data_pipeline/cut_reps.py 269-301

- **271–273** — every full set that has an answer.
- **274–277** — the true spans, our signal and our repetitions.
- **278** — `hit` = the true reps that contain one of our peaks (a set, so each true rep is counted once).
- **279–280** — for every match: how far our start and end are from the authors'.
- **281–284** — one row per set: true count, found count, matched, extra (found but matching nothing),
  and the median offsets.
- **285–291** — per exercise: the signal used, the share of sets with the exact count, within 1 rep, the
  share of true reps found, and the extra reps. `include_groups=False` tells pandas not to pass the
  grouping column itself to the function.
- **292–301** — the Markdown text. The offsets are explained: the authors cut back to back (pauses
  included), while we cut from the start of the movement to the return to rest, like the app.

## Lines 304–316 — `kimore_annotations()`
@code data_pipeline/cut_reps.py 304-316

- **307–309** — the two files are optional: if they are missing, return `None` (the check is skipped).
- **310–311** — read the reps file and the file that maps their video numbers to KIMORE people.
- **312** — `"0:00:05.22"` → 5.22 seconds (hours × 3600 + minutes × 60 + seconds).
- **313** — their exercises are numbered 0–4; the last character of `"Exercise_0"` gives the number.
- **314** — start and end in seconds.
- **315** — join the two tables: each rep now knows its person (e.g. `E_ID12`).
- **316** — for each (person, KIMORE exercise 1–5): the number of reps, the first start and the last end.

## Lines 319–348 — `check_kimore()`: counts vs the hand annotations
@code data_pipeline/cut_reps.py 319-348

- **321–323** — no annotation files → say so in the report.
- **325** — the duration of every cleaned KIMORE recording.
- **326–329** — every KIMORE recording that was annotated (`"kimore/E_ID1_Es3"` → person `E_ID1`,
  exercise 3).
- **330–333** — skip a recording whose skeleton file is much shorter than the annotated video (some KIMORE
  files stop early; the annotators saw the whole video).
- **334** — one row: exercise, signal, annotated count, our count.
- **335–340** — per exercise: medians, and the share with the exact count and within 1 rep.
- **341–348** — the Markdown text. Only **counts** are compared: the annotators' video clock is up to
  ~10 s away from the skeleton clock, so their times cannot be compared directly.

## Lines 351–365 — `check_single_files()`
@code data_pipeline/cut_reps.py 351-365

- **352–354** — only the files that should hold one repetition.
- **356–359** — per dataset: how many files, the share where exactly 1 was found, how many gave 0, and how
  many gave 2 or more.
- **360–365** — the Markdown text. IRDS files that hide several repetitions are explained: they are kept
  whole but marked `multi_rep_file`, `segmented = False`, `label_scope = file`.

## Lines 368–404 — `stats_markdown()`: the cutting table
@code data_pipeline/cut_reps.py 368-404

- **368** — a separator comment: the report starts here.
- **371–373** — every dataset in the usual order, and its flag counts (`"a;b"` → `a`, `b`).
- **374** — the recordings that were cut.
- **375–383** — one table row:
  - recordings in, how they were handled, reps out, usable reps;
  - reps per set (median and range);
  - the units (how many `rep`, `execution`, `cut_rep`, `multi_rep_file`);
  - the signals used, and the flags.
- **385–404** — the Markdown text:
  - the table, and the settings (built from the constants, so the report always shows the numbers really
    used);
  - the flag meanings, the units and the `cut_reliability` values;
  - the title of the checks section.

## Lines 407–444 — `draw_cutting_check()`: the picture
@code data_pipeline/cut_reps.py 407-444

- **409–411** — matplotlib, drawing into a file without a window.
- **413–420** — one usable example per exercise from KIMORE and MobiPhysio (up to 5 each).
- **421–423** — two UI-PRMD full sets: one with a simple signal (side lunge) and one with the generic
  signal (shoulder extension).
- **424–438** — for each example:
  - the signal as a grey line;
  - every repetition found as a blue band, with an × at its peak;
  - for UI-PRMD, the authors' start of each rep as a red line.
- **439–444** — label, save into `4_reps/`, close.

## Lines 447–477 — `main()`
@code data_pipeline/cut_reps.py 447-477

- **448–451** — the command line; no names → every dataset that has a phase-3 result.
- **453–460** — cut each dataset, time it, and print one line (recordings → reps, with all views,
  warnings, seconds).
- **461–466** — save `stats.csv`, keeping the rows of datasets not re-run this time.
- **467** — the cutting table.
- **468–471** — the UI-PRMD check (needs phase 1 and phase 3 of UI-PRMD).
- **472–473** — the KIMORE check.
- **474** — the single-file check.
- **475–477** — the report, the skeleton picture and the cutting picture.

## Lines 480–481
@code data_pipeline/cut_reps.py 480-481

- **480–481** — run `main()` when the file is started directly.

---

## Summary
- Sets (KIMORE, MobiPhysio) are cut into repetitions. Single-rep files and KERAAL executions are kept
  whole, with a check. UI-PRMD's full sets serve only as the answer key.
- Each recording becomes one signal that rises in every repetition:
  - a simple one where the movement is clear (hips down, wrist up, ankle up);
  - otherwise the main direction of motion.
- A repetition is a peak that stands out (prominence) and comes back down. It runs from the last moment at
  rest to the first moment back at rest, like the app's counter.
- Measured against known answers:
  - UI-PRMD: 93.5 % exact counts, 99 % of the true reps found;
  - KIMORE hand counts: 85–89 % exact for squats and arm lifts;
  - pelvis rotation is weak and marked.
