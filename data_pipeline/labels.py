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
from __future__ import annotations

import argparse
import json

import pandas as pd

from .cut_reps import COUNTS_CHECKED, CUT_SETS, UNCERTAIN, by_recording
from .recording import INTERIM, load_dataset
from .report import ORDER, TITLES

# ---------------------------------------------------------------- statuses (why a label is or is not there)
VERIFIED = "verified"                # a documented label for exactly this unit
DISAGREEMENT = "disagreement"        # the annotators gave different answers -> empty
UNDOCUMENTED = "undocumented"        # a code whose meaning the dataset does not document -> empty
OTHER_CLASS = "other_class"          # the annotators agree on a class that is neither correct nor incorrect
SET_LEVEL_ONLY = "set_level_only"    # the label exists only for the whole set (see sets.csv) -> empty here
NOT_APPLICABLE = "not_applicable"    # e.g. no error type for a correct execution
NOT_AVAILABLE = "not_available"      # the dataset has no such label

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


def raw_json(labels: dict) -> str:
    """The labels as one text, the same way every time (to store them and to compare them)."""
    return json.dumps(labels, sort_keys=True, ensure_ascii=False, default=str)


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


def training_use(usable: bool, unit: str, correct_status: str, cut_reliability: str) -> tuple[bool, bool]:
    """-> (use_rep_labelled, use_rep_unlabelled): may this sample be a per-rep training row?
    Labelled: a real repetition or execution (not a cut rep, whose labels belong to its set, and not a
    multi-rep file) with a verified label. Unlabelled (tasks without a label, e.g. rep counting): any
    usable repetition except multi-rep files. Uncertain cuts (pelvis rotation) are never used."""
    ok = usable and cut_reliability != "uncertain"
    return (ok and unit in ("rep", "execution") and correct_status == VERIFIED,
            ok and unit != "multi_rep_file")


def movement_of(dataset: str, exercise: str) -> str | None:
    return next((m for m, pairs in MOVEMENTS.items() if (dataset, exercise) in pairs), None)


def side_of(exercise: str, meta: dict) -> str | None:
    for side in ("left", "right"):
        if exercise.endswith("_" + side):
            return side
    return meta.get("side") if meta.get("side") in ("left", "right") else None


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


def read_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(samples, sets) as written. "round_trip" reads every number back exactly: pandas' default reader can
    lose the last digit (40.666666666666664 -> 40.66666666666666)."""
    folder = INTERIM / "5_labels"
    return (pd.read_csv(folder / "samples.csv", float_precision="round_trip"),
            pd.read_csv(folder / "sets.csv", float_precision="round_trip"))


def raw_labels_unchanged(dataset: str, sets: pd.DataFrame) -> tuple[int, list[str]]:
    """Compare every set's raw labels with phase 1 -> (compared, ids that differ)."""
    first = {r.rec_id: raw_json(r.labels) for r in load_dataset(dataset, "1_read")}
    s = sets[sets.dataset == dataset]
    changed = [i for i, raw in zip(s.set_id, s.raw_labels) if first.get(i) != raw]
    return len(s), changed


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


if __name__ == "__main__":
    main()
