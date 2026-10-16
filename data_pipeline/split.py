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


# ---------------------------------------------------------------- the split
def rng_for(*parts) -> np.random.Generator:
    """A random generator that depends only on SEED and the given names (not on run order)."""
    return np.random.default_rng([SEED, zlib.crc32("/".join(map(str, parts)).encode())])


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


if __name__ == "__main__":
    main()
