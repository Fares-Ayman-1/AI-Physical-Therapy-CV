"""The shot list and the labelling sheet for the team's own phone recordings (models C2 and E on phone video).

    python -m models.own_recordings.shotlist --people 8        # writes the two CSV files (folder below)

Plan: docs/models/03_mistake_types.md, "C2 - your own recordings". Per person and exercise: one set of 10 CORRECT
reps and, for every mistake code of that exercise, one set of 8 reps with that mistake (4 mild, 4 clear). The
codes come from backend/app/seed/library.py, so C2 learns the app's own mistakes. Forward arm raise has no codes
in the app yet: only its correct set is recorded.

Output (in the git-ignored folder data/10_own_recordings/, never committed):
  shotlist.csv   one row per set to film: person, exercise, camera view, set number, what to do, reps, file name
  labels.csv     one row per set, to fill in while filming; the per-rep labels (second reviewer) come later
Nothing here stores a name: people are P01, P02, ...; the consent forms (consent.md) stay on paper or in a private
folder with the same ids.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.seed.library import EXERCISES  # noqa: E402

OUT = ROOT / "data" / "10_own_recordings"
CORRECT_REPS, MISTAKE_REPS = 10, 8
HOW = {  # how to do each mistake on purpose (what the second reviewer will look for)
    "incomplete_rom": "stop well short of the target angle",
    "too_fast": "do each rep much faster than the voice guide's pace",
    "trunk_lean": "lean the upper body forward or sideways during the rep",
    "shoulder_shrug": "lift the shoulder up towards the ear while raising the arm",
    "upper_arm_drift": "let the upper arm swing away from the body while bending the elbow",
    "body_swing": "swing the body to help the arm move",
}
SEVERITY = ("mild", "mild", "mild", "mild", "clear", "clear", "clear", "clear")


def sets_for(person: str) -> list[dict]:
    rows = []
    for e in EXERCISES:
        n = 1
        rows.append({"person": person, "exercise": e["code"], "camera_view": e["camera_view"], "set_no": n,
                     "intended_mistake": "none", "severity": "", "reps": CORRECT_REPS,
                     "what_to_do": "the exercise correctly, at the voice guide's pace"})
        for err in e["errors"]:
            n += 1
            rows.append({"person": person, "exercise": e["code"], "camera_view": e["camera_view"], "set_no": n,
                         "intended_mistake": err["code"], "severity": "4 mild then 4 clear", "reps": MISTAKE_REPS,
                         "what_to_do": HOW.get(err["code"], err["code"])})
    for r in rows:
        r["file"] = f"{r['person']}_{r['exercise']}_s{r['set_no']}_{r['intended_mistake']}.mp4"
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--people", type=int, default=8)
    args = ap.parse_args()
    rows = [r for i in range(1, args.people + 1) for r in sets_for(f"P{i:02d}")]
    OUT.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0])
    with open(OUT / "shotlist.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    label_cols = ["file", "person", "exercise", "intended_mistake", "reps_done", "room", "light", "phone_angle_deg",
                  "filmed_by", "date", "notes"]
    with open(OUT / "labels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=label_cols)
        w.writeheader()
        for r in rows:
            w.writerow({"file": r["file"], "person": r["person"], "exercise": r["exercise"],
                        "intended_mistake": r["intended_mistake"]})
    per_person = sum(r["reps"] for r in rows if r["person"] == "P01")
    print(f"{len(rows)} sets, {sum(r['reps'] for r in rows)} reps for {args.people} people "
          f"({per_person} reps per person) -> {OUT}")


if __name__ == "__main__":
    main()
