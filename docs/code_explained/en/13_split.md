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

**File:** [`data_pipeline/split.py`](../../../data_pipeline/split.py) — 245 lines

## Lines 1–25 — docstring

```python
"""Phase 7 (SPLIT): train / test by PERSON, with person-grouped folds for validation - no leakage.

    python -m data_pipeline.split

Input: data/interim/5_labels (samples.csv, sets.csv), 3_clean (who belongs to which group) and
6_features/rep_features.csv (to fit the training-only scaler).
Output (data/interim/7_split/):
  people.csv    one row per person: dataset, group, split (train / test), fold (0-4 for train people)
  samples.csv   one row per sample: its person's split and fold (join key: sample_id)
  sets.csv      one row per recording: its person's split and fold (join key: set_id)
  scaler.json   mean / std of every rep_features number, fitted on TRAIN rows only
  report.md

Rules (agreed with the team):
  - the unit is the PERSON: all samples of a person - every rep, view, take, trial and ExeCheck mirror
    copy - are in one split, so a model is always tested on people it has never seen
  - MobiPhysio is test-only (our external test set)
  - about 20 % of each dataset's people are test people, drawn inside each group (KIMORE: healthy expert /
    non-expert / back pain / Parkinson / stroke; KERAAL: group 1A / 2A / 3; IRDS: ID range 1xx / 2xx / 3xx,
    whose meaning is not documented - used only to spread the groups evenly), so every group is in both
  - the other people get a fold 0-4 (person-grouped cross-validation): choose models with the folds, and
    look at the test people only once, at the end. Small datasets (ExeCheck 7 people) need the folds most
  - anything fitted on numbers (scaling, thresholds, feature choices) uses train rows only: fit_scaler()
  - fixed seed: running it again gives the same split
"""
```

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

```python
from __future__ import annotations

import argparse
import json
import zlib

import numpy as np
import pandas as pd

from .cut_reps import by_recording
from .labels import read_tables
from .recording import INTERIM, load_dataset
from .report import ORDER, TITLES

SEED = 20261017
TEST_SHARE = 0.2
N_FOLDS = 5
TEST_ONLY = {"mobiphysio"}
OUT = INTERIM / "7_split"
```

- **30** — `zlib.crc32` turns a text into a fixed number (used for the random seed, below).
- **35–36** — from earlier phases: grouping views by recording, and reading the label tables exactly.
- **40** — `SEED`: a fixed number, so the split is the same every time it is run.
- **41** — 20 % of each group's people are test people.
- **42** — 5 folds for the training people.
- **43** — MobiPhysio is only for testing.
- **44** — the output folder.

## Lines 47–63 — who is in which group

```python
# ---------------------------------------------------------------- who is in which group
def person_group(dataset: str, meta: dict) -> str:
    """The group used to spread people evenly over the splits."""
    if dataset in ("kimore", "keraal"):
        return str(meta.get("group", "all"))
    if dataset == "irds":
        return f"id_{meta.get('subject_id_prefix', '?')}xx"
    return "all"


def people_of(dataset: str) -> pd.DataFrame:
    """One row per person of a dataset (from phase 3: every recording, also those without samples)."""
    rows = {}
    for _, views in by_recording(load_dataset(dataset, "3_clean")).items():
        r = views[0]
        rows.setdefault(r.subject, {"subject": r.subject, "dataset": dataset, "group": person_group(dataset, r.meta)})
    return pd.DataFrame(sorted(rows.values(), key=lambda x: x["subject"]))
```

- **47** — a separator comment.
- **50–51** — KIMORE and KERAAL: the group the reader stored (KIMORE: healthy expert, non-expert, back pain,
  Parkinson, stroke; KERAAL: group 1A, 2A, 3).
- **52–53** — IRDS: the first digit of the person's ID (1xx / 2xx / 3xx). Its meaning is not documented,
  so it is used only to spread people evenly, never as "patient" or "healthy".
- **54** — every other dataset: one group.
- **59–63** — one row per person, read from **phase 3**. Phase 3 has every recording, even those where
  phase 4 found no repetition, so no person is forgotten. Sorted by name so the order is always the same.

## Lines 66–69 — `rng_for()`: a random generator that never changes

```python
# ---------------------------------------------------------------- the split
def rng_for(*parts) -> np.random.Generator:
    """A random generator that depends only on SEED and the given names (not on run order)."""
    return np.random.default_rng([SEED, zlib.crc32("/".join(map(str, parts)).encode())])
```

- **66** — a separator comment.
- **69** — the generator's seed is made of `SEED` plus a number computed from names such as
  `"kimore/stroke/test"`.
  - So the draw for KIMORE's stroke group is always the same, whatever order the datasets or groups are
    handled in, and whatever else changes.
  - Python's built-in `hash()` would not do: it changes between runs.

## Lines 72–94 — `assign()`: test people and folds for one dataset

```python
def assign(people: pd.DataFrame) -> pd.DataFrame:
    """Add split and fold to one dataset's people."""
    people = people.sort_values("subject").reset_index(drop=True).copy()
    dataset = people.dataset.iloc[0]
    if dataset in TEST_ONLY:
        return people.assign(split="test", fold=pd.NA)
    split = pd.Series("train", index=people.index)
    for group, idx in people.groupby("group").groups.items():
        idx = list(idx)
        n_test = int(round(TEST_SHARE * len(idx)))
        if len(idx) >= 3:
            n_test = max(n_test, 1)                       # every group of 3+ people is in the test split too
        chosen = rng_for(dataset, group, "test").permutation(idx)[:n_test]
        split[chosen] = "test"
    people["split"] = split
    train = people[people.split == "train"]
    order = []                                            # spread every group over the folds
    for group, idx in sorted(train.groupby("group").groups.items()):
        order += list(rng_for(dataset, group, "folds").permutation(list(idx)))
    people["fold"] = pd.NA
    for i, k in enumerate(order):
        people.loc[k, "fold"] = i % N_FOLDS
    return people
```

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

```python
def build() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    samples, sets = read_tables()
    names = [d for d in ORDER if d in set(sets.dataset)]
    people = pd.concat([assign(people_of(d)) for d in names], ignore_index=True)
    keep = ["subject", "split", "fold"]
    s = samples[["sample_id", "set_id", "dataset", "subject"]].merge(people[keep], on="subject", how="left")
    t = sets[["set_id", "dataset", "subject"]].merge(people[keep], on="subject", how="left")
    people["n_sets"] = people.subject.map(t.subject.value_counts()).fillna(0).astype(int)
    people["n_samples"] = people.subject.map(s.subject.value_counts()).fillna(0).astype(int)
    return people, s, t
```

- **98–100** — the label tables, and the people of every dataset with their split and fold.
- **101–103** — copy each person's split and fold to all their samples and recordings (`merge` on
  `subject`). This is what makes "one person = one split" true by construction.
- **104–105** — how many recordings and samples each person has.

## Lines 109–131 — `check()`: every rule as a check

```python
# ---------------------------------------------------------------- leakage checks
def check(people: pd.DataFrame, samples: pd.DataFrame, sets: pd.DataFrame) -> list[str]:
    """Every rule as a check. An empty list = no problem."""
    problems = []
    if people.subject.duplicated().any():
        problems.append("a person appears twice in people.csv")
    for name, df in (("samples", samples), ("sets", sets)):
        if df.split.isna().any():
            problems.append(f"{int(df.split.isna().sum())} {name} without a split")
        if (df.groupby("subject").split.nunique() > 1).any():
            problems.append(f"a person's {name} are in two splits")
    if (sets.groupby("set_id").split.nunique() > 1).any() or (samples.groupby("set_id").split.nunique() > 1).any():
        problems.append("the samples of one recording are in two splits")
    if (people[people.dataset.isin(TEST_ONLY)].split != "test").any():
        problems.append("a test-only dataset has training people")
    if people[people.split == "test"].fold.notna().any():
        problems.append("a test person has a fold")
    if people[people.split == "train"].fold.isna().any():
        problems.append("a training person has no fold")
    for d, p in people[~people.dataset.isin(TEST_ONLY)].groupby("dataset"):
        if len(p) >= 3 and not (p.split == "test").any():
            problems.append(f"{d}: no test person")
    return problems
```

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

```python
# ---------------------------------------------------------------- training-only scaling
def fit_scaler(features: pd.DataFrame, split_of_sample: pd.Series) -> dict:
    """Mean and std of every numeric column, from TRAIN rows only (test rows never change it)."""
    train = features[features.sample_id.map(split_of_sample).eq("train")]
    num = train.select_dtypes("number")
    return {c: {"mean": float(num[c].mean()), "std": float(num[c].std()), "n": int(num[c].notna().sum())}
            for c in num.columns if num[c].notna().any()}


def apply_scaler(features: pd.DataFrame, scaler: dict) -> pd.DataFrame:
    """(value - train mean) / train std for every column the scaler knows (std 0 -> left unscaled)."""
    out = features.copy()
    for c, s in scaler.items():
        if c in out and s["std"] and np.isfinite(s["std"]):
            out[c] = (out[c] - s["mean"]) / s["std"]
    return out
```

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

```python
# ---------------------------------------------------------------- tables for training
def training_table(kind: str = "rep_labelled") -> pd.DataFrame:
    """Features + labels + split, already filtered by the phase 5 rules:
      rep_labelled    rep_features x samples, only rows with use_rep_labelled (verified per-rep labels)
      rep_unlabelled  rep_features x samples, only rows with use_rep_unlabelled (no label needed)
      set_score       sets with a verified set-level score (use_set_score); the model learns per SET
    The split and fold come from 7_split; nothing here is fitted."""
    split = pd.read_csv(OUT / "samples.csv")
    if kind == "set_score":
        _, sets = read_tables()
        sset = pd.read_csv(OUT / "sets.csv")[["set_id", "split", "fold"]]
        return sets[sets.use_set_score].merge(sset, on="set_id")
    samples, _ = read_tables()
    feats = pd.read_csv(INTERIM / "6_features" / "rep_features.csv", float_precision="round_trip")
    use = "use_rep_labelled" if kind == "rep_labelled" else "use_rep_unlabelled"
    lab = samples[samples[use]]
    lab = lab.drop(columns=[c for c in lab.columns if c in feats.columns and c != "sample_id"])
    return feats.merge(lab, on="sample_id").merge(split[["sample_id", "split", "fold"]], on="sample_id")
```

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

```python
# ---------------------------------------------------------------- report
def report(people: pd.DataFrame, samples: pd.DataFrame, sets: pd.DataFrame, problems: list[str]) -> str:
    labels, set_labels = read_tables()
    lab = samples.merge(labels[["sample_id", "correct", "use_rep_labelled"]], on="sample_id")
    rows, groups = [], []
    for d in [x for x in ORDER if x in set(people.dataset)]:
        p, s = people[people.dataset == d], lab[lab.dataset == d]
        row = {"Dataset": TITLES[d]}
        for sp in ("train", "test"):
            row[f"People {sp}"] = int((p.split == sp).sum())
            row[f"Samples {sp}"] = int((s.split == sp).sum())
            ok = s[(s.split == sp) & s.use_rep_labelled]
            row[f"Correct share {sp}"] = f"{ok.correct.mean():.0%} of {len(ok)}" if len(ok) else "-"
        tr = p[p.split == "train"]
        row["Train people per fold"] = "/".join(str(int((tr.fold == k).sum())) for k in range(N_FOLDS))
        rows.append(row)
        for g, q in p.groupby("group"):
            groups.append({"Dataset": TITLES[d], "Group": g, "People": len(q), "Test people": int((q.split == "test").sum())})
    sc = set_labels[set_labels.use_set_score].merge(sets[["set_id", "split"]], on="set_id")
    score = sc.groupby(["dataset", "split"]).score.agg(["size", "mean"]).round(1)
    md = ["# Phase 7 (SPLIT) report", "", "Made by `python -m data_pipeline.split`.", "",
          "## Checks", "",
          "**All leakage checks passed.**" if not problems else "**Problems:** " + "; ".join(problems), "",
          "- every person is in one split only; every recording's samples are in one split",
          "- MobiPhysio is test-only; test people have no fold; every training person has one",
          "- every dataset with 3+ people has test people; every group of 3+ people too", "",
          "## Split", "", pd.DataFrame(rows).to_markdown(index=False), "",
          "- **Correct share**: among the per-rep labelled rows (`use_rep_labelled`), how many are correct - the "
          "train and test splits should look alike.",
          f"- **Folds**: training people are spread over {N_FOLDS} person-grouped folds (choose models with "
          "them); test people are looked at only once, at the end.", "",
          "### Groups", "", pd.DataFrame(groups).to_markdown(index=False), "",
          "IRDS groups are the ID ranges 1xx / 2xx / 3xx; their meaning is not documented, they only spread "
          "people evenly.", "",
          "### Set-level scores (learned per set)", "", score.to_markdown(), "",
          "## Known limits", "",
          "- KERAAL groups 2A and 3 are both healthy volunteers and may include the same people; the dataset "
          "gives no way to link them, so a person could be in train under one id and in test under the other.",
          "- Phase 3 and 4 settings (cleaning limits, rep cutter) were chosen on all data - but never with a "
          "quality label, so they cannot leak correct / incorrect or scores; the cutter's accuracy numbers are "
          "in-sample.",
          f"- Small datasets give few test people (ExeCheck {int((people[people.dataset == 'execheck'].split == 'test').sum())}, "
          f"UI-PRMD {int((people[people.dataset == 'uiprmd'].split == 'test').sum())}): report test results per "
          "dataset, and use the folds for model choices.", ""]
    out = OUT / "report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return str(out)
```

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

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    people, samples, sets = build()
    problems = check(people, samples, sets)
    people.to_csv(OUT / "people.csv", index=False)
    samples.to_csv(OUT / "samples.csv", index=False)
    sets.to_csv(OUT / "sets.csv", index=False)
    feats_path = INTERIM / "6_features" / "rep_features.csv"
    if feats_path.exists():
        feats = pd.read_csv(feats_path, float_precision="round_trip")
        scaler = fit_scaler(feats, samples.set_index("sample_id").split)
        (OUT / "scaler.json").write_text(json.dumps(scaler, indent=1), encoding="utf-8")
    for d in [x for x in ORDER if x in set(people.dataset)]:
        q = people[people.dataset == d]
        print(f"=== {d}: {int((q.split == 'train').sum())} train people, {int((q.split == 'test').sum())} test people")
    print("checks:", "all passed" if not problems else problems)
    print("report:", report(people, samples, sets, problems))
    if problems:
        raise SystemExit(1)
```

- **225–226** — build the split and check it.
- **227–229** — save the three tables.
- **230–234** — fit the scaler on the training rows of `rep_features.csv` and save it.
- **235–239** — print one line per dataset, the check result and the report.
- **240–241** — any problem → exit with an error, so a broken split can never pass silently.

## Lines 244–245

```python
if __name__ == "__main__":
    main()
```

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

---

*Matches the code on 2026-10-17.*
