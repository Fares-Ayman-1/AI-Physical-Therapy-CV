# 13 — Phase 7 (SPLIT): train and test by person

A model must be judged on people it has **never seen**. If one rep of a person is in training and
another rep of the **same** person is in testing, the model can recognise the person's way of moving
instead of judging the movement. The test result then looks better than the model really is. This is
called **leakage**.

Phase 7 therefore splits **people**, not samples:
- every sample of a person goes into one split: every rep, camera view, KIMORE take, KERAAL trial and
  ExeCheck mirror copy;
- about 20 % of each dataset's people become test people, drawn inside each group (e.g. KIMORE's patient
  types), so train and test look alike;
- the training people are spread over 5 folds, for choosing models without touching the test people;
- it checks every rule, every time.

```
5_labels + 3_clean + 6_features  --assign() + check()-->  7_split/people.csv   (the source of truth)
                                                           7_split/samples.csv, sets.csv, scaler.json
```

---

@file data_pipeline/split.py

## Lines 1–25 — docstring
@code data_pipeline/split.py 1-25

- **3** — the command.
- **5–6** — the inputs: the label tables, phase 3 (to know every person and their group), and the
  features (for the scaler).
- **7–12** — the outputs. `people.csv` is the source of truth; the other two tables only copy each
  person's split to their samples and recordings.
- **14–24** — the agreed rules (explained at the code below):
  - the person is the unit; MobiPhysio is test-only;
  - about 20 % test people inside each group;
  - folds for the training people;
  - training-only fitting; a fixed seed.

## Lines 26–44 — imports and settings
@code data_pipeline/split.py 26-44

- **30** — `zlib.crc32` turns a text into a fixed number (used for the random seed, below).
- **35–36** — from earlier phases: grouping views by recording, and reading the label tables exactly.
- **40** — `SEED`: a fixed number, so the split is the same every time it is run.
- **41** — 20 % of each group's people are test people.
- **42** — 5 folds for the training people.
- **43** — MobiPhysio is only for testing.
- **44** — the output folder.

## Lines 47–63 — who is in which group
@code data_pipeline/split.py 47-63

- **47** — a separator comment.
- **50–51** — KIMORE and KERAAL: the group the reader stored (KIMORE: healthy expert, non-expert, back pain,
  Parkinson, stroke; KERAAL: group 1A, 2A, 3).
- **52–53** — IRDS: the first digit of the person's ID (1xx / 2xx / 3xx). Its meaning is not documented,
  so it is used only to spread people evenly, never as "patient" or "healthy".
- **54** — every other dataset: one group.
- **59–63** — one row per person, read from **phase 3**. Phase 3 has every recording, even those where
  phase 4 found no repetition, so no person is forgotten. Sorted by name so the order is always the same.

## Lines 66–69 — `rng_for()`: a random generator that never changes
@code data_pipeline/split.py 66-69

- **66** — a separator comment.
- **69** — the generator's seed is made of `SEED` plus a number computed from names such as
  `"kimore/stroke/test"`.
  - So the draw for KIMORE's stroke group is always the same, whatever order the datasets or groups are
    handled in, and whatever else changes.
  - Python's built-in `hash()` would not do: it changes between runs.

## Lines 72–94 — `assign()`: test people and folds for one dataset
@code data_pipeline/split.py 72-94

- **74** — sort by name: the same people always give the same result, in any input order (a test checks
  this).
- **76–77** — a test-only dataset: everybody is test, with no fold.
- **78** — everybody starts as train.
- **79–85** — inside each group:
  - pick 20 % of its people (rounded) as test;
  - a group of 3 or more always gives at least one test person, so every group appears in both splits;
  - a group of 1–2 people stays in train.
- **87–90** — the folds. List the training people group by group, each group in a random order. Giving
  folds 0, 1, 2, 3, 4, 0, 1, … down that list spreads every group over all the folds.
- **91–93** — test people have no fold (NA).

> **In numbers.** KIMORE's healthy non-expert group has 27 people → round(0.2 × 27) = 5 test people. Its
> stroke group has 10 → 2. KERAAL group 3 has 3 people → round(0.6) = 1 (the rule "at least one" agrees).
> The 63 KIMORE training people then get folds of 13, 13, 13, 12 and 12 people.

## Lines 97–106 — `build()`
@code data_pipeline/split.py 97-106

- **98–100** — the label tables, and the people of every dataset with their split and fold.
- **101–103** — copy each person's split and fold to all their samples and recordings (`merge` on
  `subject`). This is what makes "one person = one split" true by construction.
- **104–105** — how many recordings and samples each person has.

## Lines 109–131 — `check()`: every rule as a check
@code data_pipeline/split.py 109-131

- **109** — a separator comment.
- **113–114** — a person appears once in `people.csv`.
- **115–119** — every sample and recording has a split, and **no person's samples are in two splits**.
- **120–121** — no recording is cut across two splits.
- **122–123** — MobiPhysio has no training people.
- **124–127** — test people have no fold; training people all have one.
- **128–130** — every dataset with 3 or more people has test people.
- The command stops with an error if any check fails. The tests also build broken splits on purpose, to
  prove the checks catch them.

## Lines 134–149 — scaling with training rows only
@code data_pipeline/split.py 134-149

- **134** — a separator comment.
- **137** — keep only the rows whose sample belongs to a **training** person.
- **138–140** — the mean and standard deviation of every numeric column, from those rows only.
- **146–148** — `apply_scaler`: (value − train mean) ÷ train std. A column whose std is 0 or unknown is left
  as it is (dividing by 0 is impossible).

> **Why only training rows?** Scaling uses the numbers of all the rows it is fitted on. If test rows were
> included, the training data would "know" something about the test people (for example their average
> knee angle). A test changes a test row to an extreme value and checks that the scaler stays exactly
> the same.

## Lines 152–169 — `training_table()`: ready tables for phase 8
@code data_pipeline/split.py 152-169

- **152** — a separator comment.
- **154–158** — three kinds of table, each already filtered by the phase 5 rules:
  - `rep_labelled`: verified per-rep labels;
  - `rep_unlabelled`: no label needed;
  - `set_score`: verified set scores, to be learned per **set**.
- **159** — the split of every sample.
- **160–163** — `set_score`: only sets with `use_set_score`, plus their split and fold.
- **164–167** — the labels and the per-sample features; keep only the samples the chosen rule allows
  (`use_rep_labelled` or `use_rep_unlabelled`). Multi-rep files and pelvis-rotation cuts never get in.
- **168** — drop label-table columns that the features already have (`dataset`, `exercise`, …), so the
  join has no duplicate columns.
- **169** — features + labels + split, joined on `sample_id`.

## Lines 172–218 — `report()`
@code data_pipeline/split.py 172-218

- **172** — a separator comment.
- **174–175** — the labels of every sample, to compare train and test.
- **177–187** — one row per dataset, for train and test:
  - people and samples;
  - the share of correct samples among the per-rep labelled rows (train and test should look alike);
  - how many training people are in each fold.
- **188–189** — the groups: people and test people per group.
- **190–191** — the set scores: how many sets and their mean, per dataset and split.
- **192–215** — the Markdown text:
  - the check result and what was checked;
  - the tables;
  - the known limits, including the KERAAL 2A / 3 risk, the in-sample cutter numbers and the few test
    people in small datasets.
- **216–218** — write `report.md`.

## Lines 221–241 — `main()`
@code data_pipeline/split.py 221-241

- **225–226** — build the split and check it.
- **227–229** — save the three tables.
- **230–234** — fit the scaler on the training rows of `rep_features.csv` and save it.
- **235–239** — print one line per dataset, the check result and the report.
- **240–241** — any problem → exit with an error, so a broken split can never pass silently.

## Lines 244–245
@code data_pipeline/split.py 244-245

- **244–245** — run `main()` when the file is started directly.

---

## Summary
- The split is made by **person**, so a model is always tested on people it has never seen. About 20 %
  of each group are test people, and MobiPhysio is test-only.
- The training people get 5 person-grouped folds for choosing models. The test people are used once, at
  the end.
- Every rule is checked every run, and the tests break the rules on purpose to prove the checks work.
- Scaling is fitted on training rows only. `training_table()` gives phase 8 tables that already follow
  the phase 5 label rules.
