"""UI-PRMD reader (dataset 01): Kinect skeletons, correct + incorrect, segmented + full recordings.

TRAP: the Kinect "positions" files are RELATIVE: each joint is stored as an offset from its
parent joint, in the parent's rotated frame. Only joint 0 (Waist) is absolute. The real body
shape must be rebuilt with the joint angles (forward kinematics), following the chains of the
authors' MATLAB file  raw/UI-PRMD Visualize/Animation.m.
FIX: Animation.m combines the 3 angles as R = Rz*Ry*Rx and the authors say the lower body then
looks wrong (m03, m04, m05). We tested all 36 column/order combinations: R = Rz*Rx*Ry (the
usual Brekel/BVH "ZXY" order) keeps the feet still during deep squats (5.9 cm of movement
vs 41.9 cm with Rz*Ry*Rx) and gives the same arms. So we use ZXY.

Vicon files (39 markers) and "Reduced Data" (Vicon angles + quality scores) are not read here.
"""
from __future__ import annotations

import re

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir, read_table

MOVEMENTS = {
    1: "deep_squat", 2: "hurdle_step", 3: "inline_lunge", 4: "side_lunge", 5: "sit_to_stand",
    6: "standing_active_straight_leg_raise", 7: "standing_shoulder_abduction",
    8: "standing_shoulder_extension", 9: "standing_shoulder_internal_external_rotation",
    10: "standing_shoulder_scaption",
}
RIGHT_SIDE = {6, 7, 8, 9, 10}         # Animation.m: "Right leg raise", "Right arm raise", ...
LEFT_SIDE_SUBJECTS = {7, 10}          # measured in phase 2: s07 and s10 do m06-m10 with the LEFT side
                                      # (the README's "subject used a different arm/leg")

# (folder, one repetition per file?, correct?)
FOLDERS = [
    ("Segmented Movements", True, 1),
    ("Incorrect Segmented Movements", True, 0),
    ("Movements", False, 1),
    ("Incorrect Movements", False, 0),
]
FILE_RE = re.compile(r"^m(\d+)_s(\d+)(?:_e(\d+))?_positions(_inc)?\.txt$")
FPS = 30.0   # Kinect v2 (Brekel Pro Body); a full file of 10 deep squats has ~765 frames = ~2.5 s per rep


def euler_zxy(angles_deg: np.ndarray) -> np.ndarray:
    """[..., 3] angles (x, y, z) in degrees -> [..., 3, 3] rotation R = Rz * Rx * Ry (Brekel/BVH order;
    Animation.m uses Rz * Ry * Rx, which breaks the legs, see the note at the top)."""
    gx, by, az = np.moveaxis(np.radians(angles_deg), -1, 0)
    cx, sx, cy, sy, cz, sz = np.cos(gx), np.sin(gx), np.cos(by), np.sin(by), np.cos(az), np.sin(az)
    one, zero = np.ones_like(gx), np.zeros_like(gx)
    rx = np.stack([one, zero, zero, zero, cx, -sx, zero, sx, cx], -1).reshape(*gx.shape, 3, 3)
    ry = np.stack([cy, zero, sy, zero, one, zero, -sy, zero, cy], -1).reshape(*gx.shape, 3, 3)
    rz = np.stack([cz, -sz, zero, sz, cz, zero, zero, zero, one], -1).reshape(*gx.shape, 3, 3)
    return rz @ rx @ ry


def forward_kinematics(rel: np.ndarray, ang: np.ndarray) -> np.ndarray:
    """rel, ang: [frames, 22, 3] (relative offsets, Euler angles in degrees) -> absolute [frames, 22, 3]."""
    R = euler_zxy(ang)                       # rotation of every joint, [T, 22, 3, 3]
    out = np.zeros_like(rel)
    out[:, 0] = rel[:, 0]                    # Waist is absolute

    def place(j, parent, rot):
        out[:, j] = np.einsum("tij,tj->ti", rot, rel[:, j]) + out[:, parent]

    # chains exactly as in Animation.m (MATLAB joint k = index k-1 here)
    rot = R[:, 0]                                            # spine, chest, neck, head, head tip
    for j in range(1, 6):
        place(j, j - 1, rot)
        rot = rot @ R[:, j]
    for start in (6, 10):                                    # left arm 6-9, right arm 10-13 (from the chest)
        rot = R[:, 2]
        place(start, 2, rot)
        for j in range(start + 1, start + 4):
            rot = rot @ R[:, j - 1]
            place(j, j - 1, rot)
    for start in (14, 18):                                   # left leg 14-17, right leg 18-21 (from the waist)
        rot = R[:, 0]
        place(start, 0, rot)
        for j in range(start + 1, start + 4):
            rot = rot @ R[:, j - 1]
            place(j, j - 1, rot)
    return out


def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("uiprmd")
    root = raw_dir("01_UI-PRMD")
    count = 0
    for folder, segmented, correct in FOLDERS:
        pos_dir, ang_dir = root / folder / "Kinect" / "Positions", root / folder / "Kinect" / "Angles"
        for path in sorted(pos_dir.glob("*.txt")):
            m = FILE_RE.match(path.name)
            if not m:
                log.warn(f"unexpected file name: {folder}/{path.name}")
                continue
            mov, subj, ep = int(m.group(1)), int(m.group(2)), m.group(3)
            ang_path = ang_dir / path.name.replace("_positions", "_angles")
            if not ang_path.exists():
                log.warn(f"angles file missing for {folder}/{path.name}")
                continue
            rel, ang = read_table(path), read_table(ang_path)
            if rel.shape != ang.shape or rel.shape[1] != 66:
                log.warn(f"{folder}/{path.name}: positions {rel.shape} vs angles {ang.shape}, expected (*, 66)")
                continue
            frames = rel.shape[0]
            joints = forward_kinematics(rel.reshape(frames, 22, 3), ang.reshape(frames, 22, 3))
            name = path.name.replace("_positions", "").removesuffix(".txt") + ("" if segmented else "_full")
            yield Recording(
                rec_id=f"uiprmd/{name}", dataset="uiprmd", subject=f"uiprmd_s{subj:02d}",
                exercise=MOVEMENTS[mov], skeleton="uiprmd_kinect_22", joints=joints,
                units="cm", fps=FPS, segmented=segmented,
                labels={"correct": correct},
                meta={
                    "movement": f"m{mov:02d}", "episode": int(ep) if ep else None,
                    "side": (("left" if subj in LEFT_SIDE_SUBJECTS else "right") if mov in RIGHT_SIDE
                             else None),
                    "reps_in_file": 1 if segmented else 10,
                    "axes": "x right, y up, z toward the camera",
                    "source": f"{folder}/Kinect/Positions/{path.name}",
                },
                extra={"joint_angles_deg": ang.reshape(frames, 22, 3).astype(np.float32)},
            )
            count += 1
            if limit and count >= limit:
                return
