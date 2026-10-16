"""ExeCheck reader (dataset 04): Azure Kinect skeletons, 10 exercises, correct/incorrect pairs.

We read the authors' processed arrays (raw videos are 48 GB). What gendata.py did to them:
  - kept 21 of the 32 Azure joints (skeletons.AZURE_21)
  - rotated each recording upright (right hip->left hip = +x; pelvis->neck ends up as -y in the
    saved arrays, i.e. y points DOWN, checked on the data)
    moved the pelvis of frame 0 to (0,0,0) and divided by the pelvis-neck length
  - smoothed with a low-pass filter (Butterworth 7.5 Hz at 30 fps)
  - cut into reps with RepSeg.csv and put each rep in a 160-frame slot
TRAP: a rep shorter than 160 frames is followed by ZEROS (padding), not stretched.
      We cut every rep back to its real length (from RepSeg.csv, checked against the zeros).
TRAP: names starting with "m" are MIRROR copies (left <-> right) of the same person.
      They keep the same subject id, so a person never ends up in both train and test.
"""
from __future__ import annotations

import csv
import pickle

import numpy as np

from ..recording import Recording
from ..skeletons import AZURE_21
from .common import Log, raw_dir

FPS = 30.0
EXERCISES = ["arm_circle", "forward_lunge", "high_knee_raise", "hip_abduction", "leg_extension",
             "shoulder_abduction", "shoulder_external_rotation", "shoulder_flexion",
             "side_step_squat", "squat"]                               # order of the 1st label number
SIDES = {0: "both", 1: "original_side", 2: "mirrored_side"}   # 3rd label number; our reading, not documented


def rep_lengths(repseg_path) -> dict:
    """RepSeg.csv -> {(person, exercise, correctness, rep): (start_frame, length)}."""
    out = {}
    with open(repseg_path, newline="") as f:
        for row in csv.reader(f):
            if not row or not row[0].startswith("file://"):
                continue
            person = row[0].split("/")[-2].lstrip("p")
            ex, cor = row[0].split("/")[-1].removesuffix(".mkv").rsplit("_", 1)
            cuts = [int(x) for x in row[1:] if x.strip()]
            for k, (a, b) in enumerate(zip(cuts[:-1], cuts[1:]), start=1):
                out[(person, ex, cor, k)] = (a, b - a)
    return out


def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("execheck")
    root = raw_dir("04_ExeCheck")
    names_file = root / "processing_scripts" / "joints21_handfoot.txt"
    listed = [ln.split("-", 1)[1].strip() for ln in names_file.read_text().splitlines()
              if "-" in ln and ln.split("-", 1)[0].strip().isdigit()]
    if listed[:21] != AZURE_21:
        log.warn(f"joint names in {names_file.name} differ from skeletons.AZURE_21: {listed[:21]}")
    lengths = rep_lengths(root / "processing_scripts" / "RepSeg.csv")
    base = root / "processed_dataset" / "execheck" / "xsub_v6"
    count = 0
    for split in ("train", "val"):
        data = np.load(base / f"seg_data_joint_{split}.npy", mmap_mode="r")      # [N, 3, 160, 21, 1]
        with open(base / f"seg_label_{split}.pkl", "rb") as f:
            names, tuples = pickle.load(f)
        for i, (name, tup) in enumerate(zip(names, tuples)):
            person_tag, ex, cor, rep = name.split("-")
            mirrored = person_tag.startswith("m")
            person = person_tag.lstrip("m")
            joints = np.asarray(data[i, :, :, :, 0]).transpose(1, 2, 0)          # -> [160, 21, 3]
            nonzero = np.flatnonzero(np.abs(joints).sum(axis=(1, 2)) > 0)
            used = int(nonzero[-1]) + 1 if len(nonzero) else 0
            start, length = lengths.get((person, ex, cor, int(rep[1:])), (None, None))
            if length is None:
                log.warn(f"{name}: not in RepSeg.csv, length taken from the zero padding ({used})")
                length = used
            elif abs(length - used) > 1:
                log.warn(f"{name}: RepSeg length {length} but {used} non-zero frames")
            joints = joints[:length]
            if tup[0] != EXERCISES.index(ex) or tup[1] != (cor == "correct"):
                log.warn(f"{name}: label numbers {tup} do not match the name")
            yield Recording(
                rec_id=f"execheck/{name}", dataset="execheck", subject=f"execheck_p{person}",
                exercise=ex, skeleton="azure_21", joints=joints,
                units="spine_lengths", fps=FPS, segmented=True,
                labels={"correct": 1 if cor == "correct" else 0, "label_tuple": list(tup)},
                meta={"mirrored": mirrored, "repetition": int(rep[1:]), "authors_split": split,
                      "side_code": SIDES.get(tup[2], tup[2]) if len(tup) > 2 else None,
                      "start_frame_in_video": start,
                      "preprocessed": "rotated upright, pelvis-centred, divided by pelvis-neck length, "
                                      "low-pass 7.5 Hz",
                      "axes": "x = right hip -> left hip, y DOWN (neck is at -y from the pelvis)",
                      "source": f"processed_dataset/execheck/xsub_v6/seg_data_joint_{split}.npy[{i}]"},
            )
            count += 1
            if limit and count >= limit:
                return
