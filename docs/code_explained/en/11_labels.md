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

**File:** [`data_pipeline/labels.py`](../../../data_pipeline/labels.py) — 309 lines

## Lines 1–20 — docstring

```python
"""Phase 5 (LABELS): one label table for every dataset, saying what each label belongs to and how sure it is.

    python -m data_pipeline.labels                # every dataset in data/interim/4_reps

Input: data/interim/4_reps (+ data/interim/1_read, to prove the raw labels were not changed).
Output (data/interim/5_labels/):
  samples.csv   one row per sample (a repetition, an execution or a whole file; its camera views share
                the row): the rep-level labels, each with its scope, source and status, and the columns
                that say which training rows may use it (use_rep_labelled, use_rep_unlabelled)
  sets.csv      one row per original recording: set-level labels (KIMORE / MobiPhysio scores, with their
                scope) and an untouched copy of the original labels (raw_labels)
  report.md     counts per dataset, status and training use; the KERAAL code meanings

Rules (agreed with the team):
  - nothing is guessed: an unknown, undocumented or conflicting label stays EMPTY and its status says why
  - a set's score stays a SET score: no repetition gets a score (rep_score is empty everywhere)
  - the raw labels are never changed: sets.csv keeps them exactly as phase 1 read them (checked)
  - per-rep training rows exclude multi-rep files and uncertain cuts (pelvis rotation)
  - KERAAL error codes are decoded only where the authors' guide clearly says what they mean
"""
```

- **3** — the command.
- **5** — the input: phase 4's samples, plus phase 1 to prove the raw labels were not changed.
- **6–12** — the three outputs. `samples.csv` has one row per sample: the camera views of a rep share a
  row, because a label belongs to the movement, not to a camera.
- **14–19** — the five rules. Each one is enforced below and tested (page 12).

## Lines 21–30 — imports

```python
from __future__ import annotations

import argparse
import json

import pandas as pd

from .cut_reps import COUNTS_CHECKED, CUT_SETS, UNCERTAIN, by_recording
from .recording import INTERIM, load_dataset
from .report import ORDER, TITLES
```

- **24** — `json`, to store and compare the raw labels as text.
- **28** — from phase 4: the sets that are cut, the uncertain exercise, the dataset whose counts were
  checked, and the function that groups views. One source for these rules, so the two phases cannot
  disagree.
- **29–30** — loading the stages, and the dataset order and titles.

## Lines 32–39 — the statuses

```python
# ---------------------------------------------------------------- statuses (why a label is or is not there)
VERIFIED = "verified"                # a documented label for exactly this unit
DISAGREEMENT = "disagreement"        # the annotators gave different answers -> empty
UNDOCUMENTED = "undocumented"        # a code whose meaning the dataset does not document -> empty
OTHER_CLASS = "other_class"          # the annotators agree on a class that is neither correct nor incorrect
SET_LEVEL_ONLY = "set_level_only"    # the label exists only for the whole set (see sets.csv) -> empty here
NOT_APPLICABLE = "not_applicable"    # e.g. no error type for a correct execution
NOT_AVAILABLE = "not_available"      # the dataset has no such label
```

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

```python
# Shared movement names, only where the dataset's own name says it clearly (MobiPhysio E01 "abduction"
# is a shoulder abduction: see data/06_MobiPhysio/README.md). Every other exercise keeps movement empty.
MOVEMENTS = {
    "squat": {("uiprmd", "deep_squat"), ("kimore", "squatting"), ("execheck", "squat")},
    "shoulder_abduction": {("uiprmd", "standing_shoulder_abduction"), ("irds", "shoulder_abduction_left"),
                           ("irds", "shoulder_abduction_right"), ("execheck", "shoulder_abduction"),
                           ("mobiphysio", "abduction")},
    "shoulder_flexion": {("irds", "shoulder_flexion_left"), ("irds", "shoulder_flexion_right"),
                         ("execheck", "shoulder_flexion")},
    "elbow_flexion": {("irds", "elbow_flexion_left"), ("irds", "elbow_flexion_right")},
}
IRDS_CORRECT = {"1": 1, "2": 0}      # the authors' CorrectLabel; "3" is not documented
```

- **41–51** — `MOVEMENTS`: the same movement under different dataset names, e.g. `deep_squat` (UI-PRMD),
  `squatting` (KIMORE) and `squat` (ExeCheck) are all `squat`.
  - Only names that say it clearly are mapped; every other exercise keeps `movement` empty.
  - The pairs include the dataset, because the same word can mean different things in two datasets.
- **52** — IRDS's `CorrectLabel`: "1" = correct, "2" = incorrect. "3" is missing on purpose: the authors do
  not say what it means.

## Lines 54–68 — what the KERAAL guide says

```python
# KERAAL: the authors' annotation guide (annotate_videos/LabellisationDesVideos_fr.pdf, page 2) explains
# Error 1-3 for "Rotation du tronc" (= RTK, torso rotation) and "Etirements lateraux" (= ELK, flank
# stretch). Its third exercise is "Respiration", not "hiding face" (CTK): CTK is NOT decoded. The guide
# does not number body parts either, so group 3's Bodypart1-3 stay undecoded.
KERAAL_ERRORS = {
    ("RTK", "Error1"): "the arm(s) not raised to horizontal",
    ("RTK", "Error2"): "the torso not turned enough",
    ("RTK", "Error3"): "lifts the buttocks off the chair and leans to the side during the rotation",
    ("ELK", "Error1"): "the arm that is not raised is not kept along the body",
    ("ELK", "Error2"): "no lean to the side to stretch the flank",
    ("ELK", "Error3"): "lifts the buttocks off the chair and leans too far",
}
KERAAL_OTHER = "another error (not one of the three listed)"          # the guide's "Autre"
KERAAL_BODY_PARTS = {"LeftArm": "left arm", "RightArm": "right arm", "BothArms": "both arms", "Spine": "spine"}
KERAAL_EVALUATIONS = {"Correct": 1, "Incorrect": 0}                    # "Incomplete", "Motionless": other classes
```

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

```python
def raw_json(labels: dict) -> str:
    """The labels as one text, the same way every time (to store them and to compare them)."""
    return json.dumps(labels, sort_keys=True, ensure_ascii=False, default=str)
```

- **73** — the labels as one text: keys sorted (the same order every time), accents kept, and anything
  unusual turned into text. Two identical label sets therefore give identical texts, which is how we
  prove nothing changed.

## Lines 76–89 — `correct_label()`: correct / incorrect per dataset

```python
# ---------------------------------------------------------------- rep-level labels per dataset
def correct_label(dataset: str, rec_id: str, raw: dict) -> dict:
    """-> correct (1 / 0 / None) with its source and status, from the RAW labels only."""
    empty = {"correct": None, "correct_source": None}
    if dataset in ("uiprmd", "execheck"):
        return {"correct": raw.get("correct"), "correct_source": "authors", "correct_status": VERIFIED}
    if dataset == "irds":
        code = str(raw.get("correct_label_raw"))
        if code in IRDS_CORRECT:
            return {"correct": IRDS_CORRECT[code], "correct_source": "authors", "correct_status": VERIFIED}
        return {**empty, "correct_status": UNDOCUMENTED}
    if dataset == "keraal":
        return keraal_labels(rec_id, raw)
    return {**empty, "correct_status": NOT_AVAILABLE}                 # KIMORE, MobiPhysio: no such label
```

- **76** — a separator comment: the rep-level labels start here.
- **79** — the "empty" answer.
- **80–81** — UI-PRMD and ExeCheck: the authors' label for each repetition.
- **82–86** — IRDS: read the **raw** code. 1 or 2 → the label; anything else ("3") → empty, `undocumented`.
- **87–88** — KERAAL has its own function (below).
- **89** — KIMORE and MobiPhysio have no correct/incorrect label at all.

## Lines 92–133 — `keraal_labels()`: from the annotators' original answers

```python
def keraal_labels(rec_id: str, raw: dict) -> dict:
    """KERAAL correct + error, from the annotators' ORIGINAL answers (groups 1A/2A) or the file name
    (group 3). Phase 1 counted "Incomplete" as incorrect; here only the guide's two classes count."""
    code = rec_id.split("/")[1].split("-")[1]                          # "keraal/G1A-RTK-R1-Brest-022" -> RTK
    out = {"correct": None, "correct_source": None, "evaluation": None, "annotator_a": None, "annotator_b": None,
           "error_type_raw": None, "body_part_raw": None, "error_status": NOT_AVAILABLE,
           "error_meaning": None, "body_part_meaning": None,
           "error_spans_raw": raw_json(raw["error_spans"]) if "error_spans" in raw else None}
    if "label_raw" in raw:                                             # group 3: the label is in the file name
        out.update(correct=raw.get("correct"), correct_source="file_name_code", correct_status=VERIFIED)
        if raw.get("correct") == 0:
            out.update(error_type_raw=raw.get("error_type"), body_part_raw=raw.get("body_part"), error_status=VERIFIED)
        else:
            out["error_status"] = NOT_APPLICABLE
        return out                                                     # group 3 codes: not in the guide
```

- **95** — the exercise code from the name: `"keraal/G1A-RTK-R1-Brest-022"` → `RTK`.
- **96–99** — everything empty to start with. `error_spans_raw` keeps the error times exactly as phase 1
  read them.
- **100–106** — **group 3**: the label is in the file name (`C` or e.g. `E2B3`).
  - Correct / incorrect is `verified` (the people made these errors on purpose).
  - For an incorrect one, the raw error and body-part codes are kept.
  - They are **not** decoded: the guide does not cover group 3's codes.

```python
    ann = raw.get("annotators") or {}
    if not ann:
        return {**out, "correct_status": NOT_AVAILABLE}
    evals = {name: a.get("evaluation") for name, a in ann.items()}
    out.update(annotator_a=evals.get("A"), annotator_b=evals.get("B"))
    if len(set(evals.values())) > 1:
        return {**out, "correct_status": DISAGREEMENT}                 # both answers kept, nothing chosen
    evaluation = next(iter(evals.values()))
    out["evaluation"] = evaluation
    if evaluation not in KERAAL_EVALUATIONS:
        status = OTHER_CLASS if evaluation in ("Incomplete", "Motionless") else UNDOCUMENTED
        return {**out, "correct_status": status}
    out.update(correct=KERAAL_EVALUATIONS[evaluation], correct_status=VERIFIED,
               correct_source="annotators_agree" if len(evals) > 1 else "one_annotator")
    if out["correct"] == 1:
        return {**out, "error_status": NOT_APPLICABLE}
```

**Groups 1A / 2A** (a doctor annotated them twice, as "A" and "B"):
- **107–109** — no annotation → not available.
- **110–111** — each annotator's original answer, kept in `annotator_a` / `annotator_b`.
- **112–113** — different answers → `disagreement`, and the label stays empty. Phase 1 counted
  "Incomplete" as incorrect, so it called "Incomplete + Incorrect" an agreement; here it is not one.
- **114–115** — they agree: keep their class in `evaluation`.
- **116–118** — Incomplete or Motionless → `other_class` (empty); an unknown word → `undocumented`.
- **119–120** — Correct → 1, Incorrect → 0, `verified`, source "both annotators agree".
- **121–122** — a correct execution has no error: `not_applicable`.

```python
    worst = [a["global_errors"][0] if a.get("global_errors") else None for a in ann.values()]   # the guide's label 2
    if any(w is None for w in worst):
        return out                                                     # an annotator gave no error: not_available
    pairs = {(w.get("error_type"), w.get("body_part")) for w in worst}
    if len(pairs) > 1:
        return {**out, "error_status": DISAGREEMENT}
    etype, part = pairs.pop()
    out.update(error_type_raw=etype, body_part_raw=part, error_status=VERIFIED,
               error_meaning=KERAAL_OTHER if etype == "Other" else KERAAL_ERRORS.get((code, etype)),
               body_part_meaning=KERAAL_BODY_PARTS.get(part))
    return out
```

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

```python
def training_use(usable: bool, unit: str, correct_status: str, cut_reliability: str) -> tuple[bool, bool]:
    """-> (use_rep_labelled, use_rep_unlabelled): may this sample be a per-rep training row?
    Labelled: a real repetition or execution (not a cut rep, whose labels belong to its set, and not a
    multi-rep file) with a verified label. Unlabelled (tasks without a label, e.g. rep counting): any
    usable repetition except multi-rep files. Uncertain cuts (pelvis rotation) are never used."""
    ok = usable and cut_reliability != "uncertain"
    return (ok and unit in ("rep", "execution") and correct_status == VERIFIED,
            ok and unit != "multi_rep_file")
```

- **141** — never: an unusable sample, or an uncertain cut (pelvis rotation).
- **142** — `use_rep_labelled`: a real repetition or execution with a verified label. A cut rep is
  excluded (its labels belong to its set), and so is a multi-rep file (its label covers several reps).
- **143** — `use_rep_unlabelled`: for tasks that need no label (e.g. counting reps). Any usable sample
  except multi-rep files.

## Lines 146–154 — `movement_of()` and `side_of()`

```python
def movement_of(dataset: str, exercise: str) -> str | None:
    return next((m for m, pairs in MOVEMENTS.items() if (dataset, exercise) in pairs), None)


def side_of(exercise: str, meta: dict) -> str | None:
    for side in ("left", "right"):
        if exercise.endswith("_" + side):
            return side
    return meta.get("side") if meta.get("side") in ("left", "right") else None
```

- **147** — the shared movement name, or None.
- **151–154** — the side: from the exercise name (`..._left`) or from the reader's `meta["side"]`;
  otherwise None (not guessed).

## Lines 157–169 — `set_score()`: a set's score, with its scope

```python
def set_score(dataset: str, raw: dict) -> dict:
    """The set-level score with its scope (KIMORE, MobiPhysio). It is never a repetition's score."""
    if dataset not in ("kimore", "mobiphysio"):
        return {"score_status": NOT_AVAILABLE}
    score = raw.get("score")
    out = {"score": score, "score_scope": "set", "score_status": VERIFIED if score is not None else NOT_AVAILABLE}
    if dataset == "kimore":
        out.update(score_po=raw.get("score_po"), score_cf=raw.get("score_cf"), score_max=None,
                   score_source="KIMORE clinical assessment (TS = PO + CF); the maximum is not in our files")
    else:
        out.update(score_max=raw.get("score_max"),
                   score_source="MobiPhysio: average of the physiotherapists' scores (0-100)")
    return out
```

- **159–160** — only KIMORE and MobiPhysio have scores.
- **161–162** — the raw score, `score_scope = set`, `verified` if it exists.
- **163–165** — KIMORE: also its two parts (PO, CF). `score_max` stays empty, because the maximum is not
  written in our files and we do not guess it.
- **166–168** — MobiPhysio: the maximum is 100, and the source is the physiotherapists' average.

## Lines 172–189 — `set_rows()`: one row per recording

```python
# ---------------------------------------------------------------- the tables
def set_rows(dataset: str) -> dict[str, dict]:
    """One row per recording that reached phase 3 - also the sets in which no repetition was found, so
    their set-level score is kept. UI-PRMD full sets are left out: they are the answer key of phase 4,
    not training data (their reps are recordings of their own)."""
    rows = {}
    for set_id, views in by_recording(load_dataset(dataset, "3_clean")).items():
        r = views[0]
        if dataset == "uiprmd" and not r.segmented:
            continue
        reliability = ("not_cut" if dataset not in CUT_SETS else "uncertain" if r.exercise in UNCERTAIN
                       else "counts_checked" if dataset in COUNTS_CHECKED else "not_checked")
        score = set_score(dataset, r.labels)
        rows[set_id] = {"set_id": set_id, "dataset": dataset, "subject": r.subject, "exercise": r.exercise,
                        "movement": movement_of(dataset, r.exercise), "set_usable": bool(r.meta.get("usable", True)),
                        "cut_reliability": reliability, **score, "raw_labels": raw_json(r.labels),
                        "use_set_score": bool(r.meta.get("usable", True) and score.get("score_status") == VERIFIED)}
    return rows
```

- **172** — a separator comment: the tables start here.
- **178** — every recording that reached phase 3. This includes sets in which phase 4 found no repetition,
  so their score is not lost (9 KIMORE sets, 3 MobiPhysio videos).
- **180–181** — UI-PRMD full sets are left out: they were phase 4's answer key, not training data.
- **182–183** — how far the cut can be trusted (the same rule as phase 4).
- **184–188** — the row:
  - the score (with its scope), and the raw labels as text;
  - `use_set_score` = a usable set with a verified score.

## Lines 192–221 — `build()`: the two tables of one dataset

```python
def build(dataset: str) -> tuple[list[dict], list[dict]]:
    samples, sets = {}, set_rows(dataset)
    for r in load_dataset(dataset, "4_reps"):
        sample_id = r.rec_id.split("@")[0]
        if sample_id in samples:
            samples[sample_id]["views"] += ";" + r.meta.get("view", "")
            continue
        m, raw = r.meta, r.labels
        set_id = m["set_rec_id"]
        unit = m["unit"]
        row = {"sample_id": sample_id, "set_id": set_id, "dataset": dataset, "subject": r.subject,
               "exercise": r.exercise, "movement": movement_of(dataset, r.exercise), "side": side_of(r.exercise, m),
               "views": m.get("view", ""), "unit": unit, "label_scope": m["label_scope"],
               "usable": bool(m["usable"]), "set_usable": bool(m["set_usable"]),
               "cut_reliability": m["cut_reliability"], "rep_flags": m.get("rep_quality", ""),
               "rep_index": m["rep_index"], "reps_in_set": m["reps_in_set"],
               "start_s": m["rep_start_s"], "end_s": m["rep_end_s"], "duration_s": round(r.duration_s, 3)}
        lab = correct_label(dataset, r.rec_id, raw)
        lab["correct_scope"] = m["label_scope"] if lab.get("correct") is not None else None
        score = set_score(dataset, raw)
        row.update(lab, rep_score=None,
                   rep_score_status=SET_LEVEL_ONLY if score.get("score_status") == VERIFIED else NOT_AVAILABLE)
        row["use_rep_labelled"], row["use_rep_unlabelled"] = training_use(
            row["usable"], unit, row["correct_status"], row["cut_reliability"])
        samples[sample_id] = row
        sets[set_id]["set_unit"] = "set" if unit == "cut_rep" else {"multi_rep_file": "file"}.get(unit, unit)
    for s in sets.values():
        s["n_samples"] = sum(1 for x in samples.values() if x["set_id"] == s["set_id"])
        s.setdefault("set_unit", "set" if dataset in CUT_SETS else None)   # a set with no repetition found
    return list(samples.values()), list(sets.values())
```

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

```python
def read_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(samples, sets) as written. "round_trip" reads every number back exactly: pandas' default reader can
    lose the last digit (40.666666666666664 -> 40.66666666666666)."""
    folder = INTERIM / "5_labels"
    return (pd.read_csv(folder / "samples.csv", float_precision="round_trip"),
            pd.read_csv(folder / "sets.csv", float_precision="round_trip"))
```

- **228–229** — read both tables with `float_precision="round_trip"`. pandas' default reader can lose the
  last digit of a number (40.666666666666664 → 40.66666666666666); with this option every score comes back
  exactly as written.

## Lines 232–237 — `raw_labels_unchanged()`

```python
def raw_labels_unchanged(dataset: str, sets: pd.DataFrame) -> tuple[int, list[str]]:
    """Compare every set's raw labels with phase 1 -> (compared, ids that differ)."""
    first = {r.rec_id: raw_json(r.labels) for r in load_dataset(dataset, "1_read")}
    s = sets[sets.dataset == dataset]
    changed = [i for i, raw in zip(s.set_id, s.raw_labels) if first.get(i) != raw]
    return len(s), changed
```

- **234** — phase 1's labels of every recording, as text.
- **235–237** — compare each set's stored raw labels with them; return how many were compared and which
  ones differ. The answer has always been "none".

## Lines 240–283 — `report()`

```python
# ---------------------------------------------------------------- report
def report(samples: pd.DataFrame, sets: pd.DataFrame, checks: dict) -> str:
    rows = []
    for d in [x for x in ORDER if x in set(samples.dataset)]:
        s, t = samples[samples.dataset == d], sets[sets.dataset == d]
        rows.append({"Dataset": TITLES[d], "Samples": len(s),
                     "Units": ", ".join(f"{k} {v}" for k, v in s.unit.value_counts().items()),
                     "correct (status)": ", ".join(f"{k} {v}" for k, v in s.correct_status.value_counts().items()),
                     "Per-rep labelled rows": int(s.use_rep_labelled.sum()),
                     "Per-rep unlabelled rows": int(s.use_rep_unlabelled.sum()),
                     "Sets with a verified score": int((t.score_status == VERIFIED).sum()),
                     "Raw labels = phase 1": f"{checks[d][0] - len(checks[d][1])}/{checks[d][0]}"})
    k = samples[(samples.dataset == "keraal") & samples.error_type_raw.notna()].copy()
    k["code"] = k.sample_id.str.split("/").str[1].str.split("-").str[1]
    k["group"] = k.sample_id.str.split("/").str[1].str.split("-").str[0]
    dec = (k.groupby(["group", "code", "error_type_raw"], dropna=False)
           .agg(samples=("sample_id", "size"), meaning=("error_meaning", "first")).reset_index())
    dec["meaning"] = dec.meaning.fillna("(not decoded)")
    md = ["# Phase 5 (LABELS) report", "", "Made by `python -m data_pipeline.labels`.", "",
          "## Summary", "", pd.DataFrame(rows).to_markdown(index=False), "",
          "- **One row per sample** in `samples.csv` (camera views share a row); set-level labels in `sets.csv`.",
          f"- **Statuses**: `{VERIFIED}` (a documented label for exactly this unit), `{DISAGREEMENT}` (the "
          f"annotators differ: empty, both answers kept), `{UNDOCUMENTED}` (a code without documented meaning: "
          f"empty), `{OTHER_CLASS}` (the annotators agree on Incomplete / Motionless: neither correct nor "
          f"incorrect), `{NOT_AVAILABLE}`. Nothing is guessed.",
          "- **Per-rep labelled rows** (`use_rep_labelled`): usable, a real repetition or execution (not a cut "
          "rep, not a multi-rep file), `correct` verified, cut not uncertain.",
          "- **Per-rep unlabelled rows** (`use_rep_unlabelled`): usable, not a multi-rep file, cut not uncertain "
          "(pelvis rotation excluded). For tasks that need no label (rep counting, movement features).",
          f"- **Scores** stay in `sets.csv` with `score_scope = set`. Every sample has `rep_score` empty "
          f"(`{SET_LEVEL_ONLY}` when its set has a score).", "",
          "## KERAAL error codes", "",
          "Decoded only where the authors' guide (`LabellisationDesVideos_fr.pdf`) clearly says what they mean: "
          "Error 1-3 of torso rotation (RTK) and flank stretch (ELK) in the doctor-annotated groups 1A/2A. "
          "The guide's third exercise is \"Respiration\", not hiding face (CTK), and it does not number body "
          "parts, so CTK errors and group 3's `Bodypart1-3` stay undecoded. Raw codes are never changed.", "",
          dec.to_markdown(index=False), "",
          "## Raw labels", "",
          "Every set's labels in `sets.csv` (`raw_labels`) were compared with what phase 1 read: "
          + ("**all identical**." if all(not c[1] for c in checks.values()) else
             "**differences found:** " + ", ".join(i for c in checks.values() for i in c[1][:5])), ""]
    out = INTERIM / "5_labels" / "report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return str(out)
```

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

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/4_reps")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "4_reps" / d / "recordings.pkl").exists()]
    all_samples, all_sets = [], []
    for name in names:
        s, t = build(name)
        all_samples += s
        all_sets += t
        print(f"=== {name}: {len(s)} samples, {len(t)} sets")
    samples, sets = pd.DataFrame(all_samples), pd.DataFrame(all_sets)
    checks = {d: raw_labels_unchanged(d, sets) for d in names}
    out = INTERIM / "5_labels"
    out.mkdir(parents=True, exist_ok=True)
    samples.to_csv(out / "samples.csv", index=False, encoding="utf-8")
    sets.to_csv(out / "sets.csv", index=False, encoding="utf-8")
    for d, (n, changed) in checks.items():
        print(f"    raw labels {d}: {n - len(changed)}/{n} identical to phase 1")
    print("report:", report(samples, sets, checks))
```

- **290** — no names given → every dataset with a phase-4 result.
- **292–296** — build the tables of each dataset.
- **297–298** — join them, and check the raw labels of every dataset.
- **299–302** — save both CSV files.
- **303–305** — print the check and write the report.

## Lines 308–309

```python
if __name__ == "__main__":
    main()
```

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

---

*Matches the code on 2026-10-17.*
