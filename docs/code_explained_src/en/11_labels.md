# 11 — Phase 5 (LABELS): every label says what it belongs to and how sure it is

The datasets label different things in different ways:
- UI-PRMD and ExeCheck mark each repetition correct or incorrect;
- IntelliRehabDS marks a whole file (sometimes holding several repetitions);
- KERAAL has two annotators who sometimes disagree;
- KIMORE and MobiPhysio give one score to a whole set.

A model trained on a mix of these must never confuse them, for example by taking a set's score for one
repetition's score.

Phase 5 builds **one label table** in which every label carries three things:
- its **scope**: what it belongs to (a rep, an execution, a file or a set);
- its **source**: where it comes from;
- its **status**: verified, disagreement, undocumented, … (why it is there or why it is empty).

The rules, agreed with the team:
- nothing is guessed;
- a set score stays a set score;
- the raw labels never change (checked against phase 1);
- uncertain samples are kept out of per-rep training rows.

```
4_reps/<dataset> (+ 3_clean, 1_read)  --build()-->  5_labels/samples.csv   one row per sample
                                                    5_labels/sets.csv      one row per recording
                                                    5_labels/report.md
```

---

@file data_pipeline/labels.py

## Lines 1–20 — docstring
@code data_pipeline/labels.py 1-20

- **3** — the command.
- **5** — the input: phase 4's samples, plus phase 1 to prove the raw labels were not changed.
- **6–12** — the three outputs. `samples.csv` has one row per sample: the camera views of a rep share a
  row, because a label belongs to the movement, not to a camera.
- **14–19** — the five rules. Each one is enforced below and tested (page 12).

## Lines 21–30 — imports
@code data_pipeline/labels.py 21-30

- **24** — `json`, to store and compare the raw labels as text.
- **28** — from phase 4: the sets that are cut, the uncertain exercise, the dataset whose counts were
  checked, and the function that groups views. One source for these rules, so the two phases cannot
  disagree.
- **29–30** — loading the stages, and the dataset order and titles.

## Lines 32–39 — the statuses
@code data_pipeline/labels.py 32-39

Every label has a status that says why it is there or why it is empty:
- **33** — `verified`: a documented label for exactly this unit.
- **34** — `disagreement`: the annotators gave different answers. The label stays empty; both answers are
  kept.
- **35** — `undocumented`: a code whose meaning the dataset does not explain (IRDS's "3").
- **36** — `other_class`: the annotators agree, but on a class that is neither correct nor incorrect
  (KERAAL's Incomplete, Motionless).
- **37** — `set_level_only`: the label exists only for the whole set; it is in `sets.csv`, empty here.
- **38–39** — `not_applicable` (e.g. no error type for a correct execution) and `not_available`.

## Lines 41–52 — shared movement names, and IRDS's codes
@code data_pipeline/labels.py 41-52

- **41–51** — `MOVEMENTS`: the same movement under different dataset names, e.g. `deep_squat` (UI-PRMD),
  `squatting` (KIMORE) and `squat` (ExeCheck) are all `squat`.
  - Only names that say it clearly are mapped; every other exercise keeps `movement` empty.
  - The pairs include the dataset, because the same word can mean different things in two datasets.
- **52** — IRDS's `CorrectLabel`: "1" = correct, "2" = incorrect. "3" is missing on purpose: the authors do
  not say what it means.

## Lines 54–68 — what the KERAAL guide says
@code data_pipeline/labels.py 54-68

- **54–57** — where the meanings come from: the authors' annotation guide.
  - It explains Error 1–3 for torso rotation (RTK) and flank stretch (ELK): their French names match.
  - Its third exercise is called "Respiration", not "hiding face" (CTK), so CTK is not decoded.
  - It does not number body parts, so group 3's `Bodypart1–3` are not decoded either.
- **58–65** — the six decoded meanings: (exercise code, error code) → what the patient did wrong.
- **66** — the guide's "Autre" (other) error.
- **67** — the four body parts the guide names.
- **68** — only "Correct" and "Incorrect" become 1 / 0. "Incomplete" and "Motionless" are classes of their
  own in the guide.

## Lines 71–73 — `raw_json()`
@code data_pipeline/labels.py 71-73

- **73** — the labels as one text: keys sorted (the same order every time), accents kept, and anything
  unusual turned into text. Two identical label sets therefore give identical texts, which is how we
  prove nothing changed.

## Lines 76–89 — `correct_label()`: correct / incorrect per dataset
@code data_pipeline/labels.py 76-89

- **76** — a separator comment: the rep-level labels start here.
- **79** — the "empty" answer.
- **80–81** — UI-PRMD and ExeCheck: the authors' label for each repetition.
- **82–86** — IRDS: read the **raw** code. 1 or 2 → the label; anything else ("3") → empty, `undocumented`.
- **87–88** — KERAAL has its own function (below).
- **89** — KIMORE and MobiPhysio have no correct/incorrect label at all.

## Lines 92–133 — `keraal_labels()`: from the annotators' original answers
@code data_pipeline/labels.py 92-106

- **95** — the exercise code from the name: `"keraal/G1A-RTK-R1-Brest-022"` → `RTK`.
- **96–99** — everything empty to start with. `error_spans_raw` keeps the error times exactly as phase 1
  read them.
- **100–106** — **group 3**: the label is in the file name (`C` or e.g. `E2B3`).
  - Correct / incorrect is `verified` (the people made these errors on purpose).
  - For an incorrect one, the raw error and body-part codes are kept.
  - They are **not** decoded: the guide does not cover group 3's codes.

@code data_pipeline/labels.py 107-122

**Groups 1A / 2A** (a doctor annotated them twice, as "A" and "B"):
- **107–109** — no annotation → not available.
- **110–111** — each annotator's original answer, kept in `annotator_a` / `annotator_b`.
- **112–113** — different answers → `disagreement`, and the label stays empty. Phase 1 counted
  "Incomplete" as incorrect, so it called "Incomplete + Incorrect" an agreement; here it is not one.
- **114–115** — they agree: keep their class in `evaluation`.
- **116–118** — Incomplete or Motionless → `other_class` (empty); an unknown word → `undocumented`.
- **119–120** — Correct → 1, Incorrect → 0, `verified`, source "both annotators agree".
- **121–122** — a correct execution has no error: `not_applicable`.

@code data_pipeline/labels.py 123-133

The error of an incorrect execution:
- **123** — each annotator's **worst** error (the guide's label 2 = the first global error).
- **124–125** — if one of them named none, the error stays `not_available`.
- **126–128** — the (type, body part) pairs differ → `disagreement`.
- **129–132** — they agree: keep the raw codes, and add the meaning **only** if the guide gives one
  (`.get` returns None otherwise).

> **In practice.** RTK, both annotators "Incorrect" with (Error2, Spine) → correct 0, error "the torso not
> turned enough", body part "spine". CTK with (Error1, BothArms) → correct 0, raw codes kept, meaning empty.
> One annotator "Correct", the other "Incorrect" → correct empty, status `disagreement`, both answers in
> `annotator_a` / `annotator_b`.

## Lines 136–143 — `training_use()`: which samples may be per-rep training rows
@code data_pipeline/labels.py 136-143

- **141** — never: an unusable sample, or an uncertain cut (pelvis rotation).
- **142** — `use_rep_labelled`: a real repetition or execution with a verified label. A cut rep is
  excluded (its labels belong to its set), and so is a multi-rep file (its label covers several reps).
- **143** — `use_rep_unlabelled`: for tasks that need no label (e.g. counting reps). Any usable sample
  except multi-rep files.

## Lines 146–154 — `movement_of()` and `side_of()`
@code data_pipeline/labels.py 146-154

- **147** — the shared movement name, or None.
- **151–154** — the side: from the exercise name (`..._left`) or from the reader's `meta["side"]`;
  otherwise None (not guessed).

## Lines 157–169 — `set_score()`: a set's score, with its scope
@code data_pipeline/labels.py 157-169

- **159–160** — only KIMORE and MobiPhysio have scores.
- **161–162** — the raw score, `score_scope = set`, `verified` if it exists.
- **163–165** — KIMORE: also its two parts (PO, CF). `score_max` stays empty, because the maximum is not
  written in our files and we do not guess it.
- **166–168** — MobiPhysio: the maximum is 100, and the source is the physiotherapists' average.

## Lines 172–189 — `set_rows()`: one row per recording
@code data_pipeline/labels.py 172-189

- **172** — a separator comment: the tables start here.
- **178** — every recording that reached phase 3. This includes sets in which phase 4 found no repetition,
  so their score is not lost (9 KIMORE sets, 3 MobiPhysio videos).
- **180–181** — UI-PRMD full sets are left out: they were phase 4's answer key, not training data.
- **182–183** — how far the cut can be trusted (the same rule as phase 4).
- **184–188** — the row:
  - the score (with its scope), and the raw labels as text;
  - `use_set_score` = a usable set with a verified score.

## Lines 192–221 — `build()`: the two tables of one dataset
@code data_pipeline/labels.py 192-221

- **194–198** — every phase-4 recording; the views of one sample add their name to `views` instead of a
  new row.
- **202–208** — who and what:
  - person, exercise, shared movement, side;
  - unit, label scope, usability, cut reliability, flags;
  - the rep's place and time in its recording.
- **209–210** — correct / incorrect from the raw labels. `correct_scope` copies the label scope only when
  there is a label.
- **211–213** — `rep_score` is **always** empty. Its status says `set_level_only` when the set has a score
  (then it is in `sets.csv`).
- **214–215** — the two training-row columns.
- **217** — the set's unit: `set` (cut), `file`, `rep` or `execution`.
- **218–220** — how many samples each set has; a set with none (no repetition found) is still a `set`.

## Lines 224–229 — `read_tables()`
@code data_pipeline/labels.py 224-229

- **228–229** — read both tables with `float_precision="round_trip"`. pandas' default reader can lose the
  last digit of a number (40.666666666666664 → 40.66666666666666); with this option every score comes back
  exactly as written.

## Lines 232–237 — `raw_labels_unchanged()`
@code data_pipeline/labels.py 232-237

- **234** — phase 1's labels of every recording, as text.
- **235–237** — compare each set's stored raw labels with them; return how many were compared and which
  ones differ. The answer has always been "none".

## Lines 240–283 — `report()`
@code data_pipeline/labels.py 240-283

- **240** — a separator comment: the report starts here.
- **243–251** — one row per dataset:
  - samples and units;
  - the `correct` statuses;
  - the training rows;
  - the sets with a verified score;
  - the raw-label check.
- **252–257** — the KERAAL code table: group, exercise code and raw error code, how many samples, and the
  meaning or "(not decoded)".
- **258–280** — the Markdown text: the summary, what each status means, the training-row rules, the
  KERAAL table with why some codes are not decoded, and the raw-label result.
- **281–283** — write `report.md`.

## Lines 286–305 — `main()`
@code data_pipeline/labels.py 286-305

- **290** — no names given → every dataset with a phase-4 result.
- **292–296** — build the tables of each dataset.
- **297–298** — join them, and check the raw labels of every dataset.
- **299–302** — save both CSV files.
- **303–305** — print the check and write the report.

## Lines 308–309
@code data_pipeline/labels.py 308-309

- **308–309** — run `main()` when the file is started directly.

---

## Summary
- `samples.csv`:
  - one row per sample, carrying rep-level labels;
  - every label has a scope, a source and a status;
  - `use_rep_labelled` / `use_rep_unlabelled` say which per-rep training rows may use it.
- `sets.csv`:
  - one row per recording, with set-level scores (`score_scope = set`);
  - the original labels, unchanged and checked against phase 1.
- Nothing is guessed:
  - disagreements, undocumented codes and other classes stay empty, with both annotators' answers kept;
  - KERAAL codes are decoded only where the guide is clear.
- No repetition gets a score. Multi-rep files and uncertain cuts never become per-rep training rows.
