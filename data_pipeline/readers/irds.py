"""IntelliRehabDS reader (dataset 02): Kinect v2 skeletons of patients + healthy people, one rep per file.

We read RawData/ (not Simplified/) because it also has the time of every frame, the 2D image
position of every joint, and the tracking quality (Tracked / Inferred / NotTracked).
Line format:  frame_no, ?, time_ms, (JointName, State, x, y, z, u, v), ... 25 joints

Problems handled:
  - CorrectLabel "3" is not documented (12 files): stored as correct=None, raw value kept.
  - The position is written 5 ways (stand, Stand-frame, sit, chair, wheelchair): normalised.
  - Subject 217 stopped mid-recording (authors excluded it): flagged in meta["exclude_reason"].
  - Some 2D image positions are written as "-∞" / "∞" (joint outside the picture): stored as NaN.
  - SIDES: we name every one-side gesture by the side of the person's body that MOVES (checked in
    phase 2 with elbow / shoulder angles and ankle movement, which do not depend on the axes):
    gesture 0 bends the RIGHT elbow (119 deg vs 3 deg), 1 the left, 2/4/7 the right side, 3/5/8 the
    left. This is the opposite of the left/right we first took from the paper's list, so the
    paper's names are from the camera's point of view. meta["gesture_id"] keeps the original number.
"""
from __future__ import annotations

import numpy as np

from ..recording import Recording
from ..skeletons import KINECT_V2_25
from .common import Log, raw_dir

# Gesture labels 0-8, named by the side of the person's body that moves (measured, see above)
GESTURES = {
    0: "elbow_flexion_right", 1: "elbow_flexion_left",
    2: "shoulder_flexion_right", 3: "shoulder_flexion_left",
    4: "shoulder_abduction_right", 5: "shoulder_abduction_left",
    6: "shoulder_forward_elevation", 7: "side_tap_right", 8: "side_tap_left",
}
POSITIONS = {"stand": "standing", "Stand-frame": "standing_with_frame", "sit": "seated",
             "chair": "seated", "wheelchair": "wheelchair"}
STATES = {"Tracked": 2, "Inferred": 1, "NotTracked": 0}
CORRECT = {"1": 1, "2": 0}


def _num(text: str) -> float:
    """float, or NaN for values like '-∞' that Kinect writes when a joint is outside the picture."""
    try:
        return float(text)
    except ValueError:
        return float("nan")


def parse_raw(text: str):
    """-> joints [T,25,3] (m), image_2d [T,25,2] (px), tracking [T,25], time_ms [T]."""
    joints, image, track, times = [], [], [], []
    for line in text.splitlines():
        if not line.startswith(tuple("0123456789")):
            continue                                   # "Version0.1" header
        head, *items = line.rstrip().rstrip(",").split(",(")
        times.append(float(head.split(",")[2]))
        names, j3, j2, st = [], [], [], []
        for item in items:
            name, state, x, y, z, u, v = item.rstrip(")").split(",")
            names.append(name)
            j3.append((_num(x), _num(y), _num(z)))
            j2.append((_num(u), _num(v)))
            st.append(STATES.get(state, -1))
        if names != KINECT_V2_25:
            order = [names.index(n) for n in KINECT_V2_25]
            j3, j2, st = [j3[i] for i in order], [j2[i] for i in order], [st[i] for i in order]
        joints.append(j3)
        image.append(j2)
        track.append(st)
    return (np.array(joints), np.array(image, dtype=np.float32),
            np.array(track, dtype=np.int8), np.array(times))


def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("irds")
    folder = raw_dir("02_IntelliRehabDS") / "SkeletonData" / "RawData"
    count = 0
    for path in sorted(folder.glob("*.txt")):
        parts = path.stem.split("_")
        if len(parts) != 6:
            log.warn(f"unexpected file name: {path.name}")
            continue
        subject, date_id, gesture, rep, correct_raw, position_raw = parts
        joints, image, track, times = parse_raw(path.read_bytes().decode("utf-8", errors="replace"))
        bad_2d = int(np.isnan(image).any(axis=2).sum())
        if bad_2d:
            log.warn(f"{path.name}: {bad_2d} 2D image points are not numbers (e.g. '-inf'), stored as NaN")
        if len(joints) < 2:
            log.warn(f"{path.name}: only {len(joints)} frame(s), skipped")
            continue
        fps = round(1000.0 / float(np.median(np.diff(times))), 1)
        if correct_raw not in CORRECT:
            log.warn(f"{path.name}: undocumented CorrectLabel '{correct_raw}' -> correct=None")
        if position_raw not in POSITIONS:
            log.warn(f"{path.name}: unknown position '{position_raw}'")
        meta = {
            "gesture_id": int(gesture), "session": date_id, "repetition": int(rep),
            "position": POSITIONS.get(position_raw, position_raw), "position_raw": position_raw,
            "side": "right" if gesture in "0247" else "left" if gesture in "1358" else "both",
            "subject_id_prefix": subject[0],     # 1xx / 2xx / 3xx groups; meaning not documented
            "axes": "Kinect camera space (m): x to the sensor's left, y up, z away from the sensor",
            "source": f"SkeletonData/RawData/{path.name}",
        }
        if subject == "217":
            meta["exclude_reason"] = "stopped in the middle of the recording (excluded by the authors)"
        yield Recording(
            rec_id=f"irds/{path.stem}", dataset="irds", subject=f"irds_{subject}",
            exercise=GESTURES[int(gesture)], skeleton="kinect_v2_25", joints=joints,
            units="m", fps=fps, segmented=True,
            labels={"correct": CORRECT.get(correct_raw), "correct_label_raw": correct_raw},
            meta=meta,
            extra={"time_s": ((times - times[0]) / 1000.0).astype(np.float32),
                   "image_2d": image, "tracking": track},
        )
        count += 1
        if limit and count >= limit:
            return
