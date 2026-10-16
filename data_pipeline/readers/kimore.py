"""KIMORE reader (dataset 05): Kinect v2 skeletons + clinical scores, 78 people, 5 exercises.

Folder: raw/<CG|GPP>/<group>/<person>/Es<1-5>/Raw/JointPosition*.csv, TimeStamp*.csv
                                            /Label/ClinicalAssessment_*.xlsx, SuppInfo_*.xlsx
JointPosition: per frame, 25 joints x (x, y, z, tracking state) = 100 numbers.
TimeStamp: Kinect time in 100-nanosecond ticks -> about 30 fps.
Problems handled: blank lines inside the CSV files, 5 Es folders without data,
an extra "Es6" folder for 2 people (ignored), and 4 files where some frames hold 2-3 BODIES
(someone else walked into the picture: 200 or 300 numbers on the line). We keep the patient
= the body on the floor spot where someone stands most often (see read_positions).
Score: TS = total, PO = primary outcome, CF = control factor (TS = PO + CF), per exercise.
"""
from __future__ import annotations

import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from ..recording import Recording
from .common import Log, raw_dir

BODY = 100          # 25 joints x (x, y, z, state)

EXERCISES = {1: "lifting_of_the_arms", 2: "lateral_tilt_of_the_trunk", 3: "trunk_rotation",
             4: "pelvis_rotation", 5: "squatting"}
GROUPS = {("CG", "Expert"): "healthy_expert", ("CG", "NotExpert"): "healthy_non_expert",
          ("GPP", "BackPain"): "back_pain", ("GPP", "Parkinson"): "parkinson", ("GPP", "Stroke"): "stroke"}


def read_excel_row(path) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")            # openpyxl: "Unknown extension is not supported"
        df = pd.read_excel(path)
    return {str(k).strip(): v for k, v in df.iloc[0].items()}


def read_positions(path, log: Log) -> tuple[np.ndarray, int] | None:
    """JointPosition CSV -> ([frames, 25, 4], frames without the patient).
    When Kinect tracked several people, keep the patient: the person standing on the floor spot
    (hip x, z) where a body is found most often. Frames where nobody is within 50 cm of that
    spot become NaN instead of following the wrong person."""
    rows = []
    for line in path.read_text().splitlines():
        vals = [float(v) for v in line.replace(",", " ").split()]
        if vals:
            rows.append(vals)
    if not rows:
        return None
    if any(len(r) % BODY for r in rows):
        log.warn(f"{path.name}: a row length is not a multiple of {BODY}, file skipped")
        return None
    bodies = [np.array(r).reshape(-1, 25, 4) for r in rows]
    floor = np.concatenate([b[:, 0, [0, 2]] for b in bodies])            # hip (x, z) of every body seen
    cells = np.round(floor / 0.3)                                          # 30 cm grid
    uniq, counts = np.unique(cells, axis=0, return_counts=True)
    spot = np.median(floor[(cells == uniq[counts.argmax()]).all(axis=1)], axis=0)
    out = np.full((len(rows), 25, 4), np.nan)
    multi = lost = 0
    for i, b in enumerate(bodies):
        dist = np.linalg.norm(b[:, 0, [0, 2]] - spot, axis=1)
        multi += len(b) > 1
        if dist.min() <= 0.5:
            out[i] = b[dist.argmin()]
        else:
            lost += 1
    if multi or lost:
        log.warn(f"{path.name}: {multi} frames had 2-3 people; kept the patient; "
                 f"{lost} frames without the patient set to NaN")
    return out, lost


def pick_take(pos_files: list[Path]) -> Path:
    """9 exercise folders hold more than one take (file names end in date_time). The earlier ones are
    false starts or retakes (e.g. S_ID5 Es1: 2 s, then 41 s); where the hand-made rep annotations can
    tell, they belong to the LAST take. So we keep the last one (the longest would be wrong: P_ID3
    Es1's first file runs 4 minutes)."""
    def when(f: Path):                                  # "JointPosition040716_110849" -> 4 Jul 2016 11:08:49
        try:
            return datetime.strptime(f.stem[len("JointPosition"):], "%d%m%y_%H%M%S")
        except ValueError:
            return datetime.min
    return max(pos_files, key=lambda f: (when(f), f.name))


def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("kimore")
    root = raw_dir("05_KIMORE")
    count = 0
    for (top, grp), group_name in GROUPS.items():
        for person_dir in sorted((root / top / grp).glob("*")):
            person = person_dir.name                                   # e.g. S_ID1
            info = None
            for es in range(1, 6):
                es_dir = person_dir / f"Es{es}"
                pos_files = sorted((es_dir / "Raw").glob("JointPosition*.csv"))
                if not pos_files:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: no JointPosition file (missing in the source)")
                    continue
                take = pick_take(pos_files)
                if len(pos_files) > 1:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: {len(pos_files)} takes, kept the last "
                             f"({take.name}), skipped {', '.join(f.name for f in pos_files[:-1])}")
                got = read_positions(take, log)
                if got is None:
                    continue
                pos, lost = got
                ts_files = sorted((es_dir / "Raw").glob("TimeStamp" + take.name[len("JointPosition"):]))
                time_s = fps = None
                if ts_files:
                    ticks = np.array([float(ln.replace(",", " ").split()[0])          # 1st value: extra
                                      for ln in ts_files[0].read_text().splitlines() if ln.strip()])  # bodies repeat it
                    if len(ticks) == len(pos):
                        time_s = ((ticks - ticks[0]) / 1e7).astype(np.float32)
                        fps = round(1.0 / float(np.median(np.diff(time_s))), 1)
                    else:
                        log.warn(f"{ts_files[0].name}: {len(ticks)} times for {len(pos)} frames")
                if fps is None:
                    fps = 30.0
                labels, meta_person = {"correct": None}, {}
                label_dir = es_dir / "Label"
                clin = sorted(label_dir.glob("ClinicalAssessment_*.xlsx"))
                if clin:
                    row = read_excel_row(clin[0])
                    ts, po, cf = (row.get(f"clinical {k} Ex#{es}") for k in ("TS", "PO", "CF"))
                    labels.update(score=None if pd.isna(ts) else float(ts),
                                  score_po=None if pd.isna(po) else float(po),
                                  score_cf=None if pd.isna(cf) else float(cf))
                else:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: no ClinicalAssessment file")
                if info is None:
                    supp = sorted(label_dir.glob("SuppInfo_*.xlsx"))
                    info = read_excel_row(supp[0]) if supp else {}
                if info:
                    age = info.get("Age")
                    meta_person = {"age": None if pd.isna(age) else int(age), "gender": info.get("Gender")}
                yield Recording(
                    rec_id=f"kimore/{person}_Es{es}", dataset="kimore", subject=f"kimore_{person}",
                    exercise=EXERCISES[es], skeleton="kinect_v2_25", joints=pos[:, :, :3],
                    units="m", fps=fps, segmented=False, labels=labels,
                    meta={"group": group_name, "patient": top == "GPP", "exercise_no": es, **meta_person,
                          "frames_without_patient": lost,
                          "axes": "Kinect camera space (m): x to the sensor's left, y up, z away from the sensor",
                          "source": f"{top}/{grp}/{person}/Es{es}/Raw/{take.name}"},
                    extra={"tracking": np.nan_to_num(pos[:, :, 3], nan=0).astype(np.int8),
                           **({"time_s": time_s} if time_s is not None else {})},
                )
                count += 1
                if limit and count >= limit:
                    return
