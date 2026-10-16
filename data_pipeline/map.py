"""Phase 2 (MAP): every skeleton -> our common 13 joints, in ONE set of axes.

    python -m data_pipeline.map                 # every dataset found in data/interim/1_read
    python -m data_pipeline.map irds kimore     # only some

Common axes (the camera's point of view, right-handed):
    x = to the RIGHT of the image,  y = UP,  z = TOWARD the camera
A person facing the camera then has the left shoulder on the image right and the toes toward +z.
Each dataset is turned into these axes with a ROTATION only (never a mirror flip), so a left arm
always stays a left arm. The rotations were measured on the data (see AXES below).

Output (data/interim/2_mapped/): <dataset>/recordings.pkl, index.csv, warnings.txt,
report.md (with the checks below) and skeleton_check.png.

Checks written to the report:
  mirror test  the body is not a mirror image: (left hip - right hip) x up must point where the toes point
  facing       share of frames where the left shoulder is on the image right (person faces the camera)
  side test    in one-side exercises (e.g. "elbow_flexion_left") the named side moves more
  proportions  bone lengths / torso length per dataset (shows how the skeletons differ)
"""
from __future__ import annotations

import argparse
import re
import time

import numpy as np
import pandas as pd

from .readers.common import Log
from .recording import INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13, SKELETONS, TO_COMMON_13

CANONICAL_AXES = "common: x right (image), y up, z toward the camera"

# (sign x, sign y, sign z) per dataset = a 180-degree turn (2 signs -1) or nothing.
# Measured in phase 2 on the raw data (person's left, up and toe directions):
AXES = {
    "uiprmd": (1, 1, 1),       # Brekel: left +x, up +y, toes +z            -> already the common axes
    "irds": (-1, 1, -1),       # Kinect: left -x, up +y, toes -z            -> turn 180 deg around y
    "kimore": (-1, 1, -1),     # Kinect, same as irds
    "execheck": (1, -1, -1),   # authors' frame: left +x, up -y, toes -z    -> turn 180 deg around x
    "keraal": (1, -1, -1),     # MediaPipe image: left +x, y down, toes -z  -> turn 180 deg around x
    "mobiphysio": (1, -1, -1),
    "qevd": (1, -1, -1),
}
UNITS = {"cm": ("m", 0.01), "m": ("m", 1.0), "spine_lengths": ("spine_lengths", 1.0),
         "normalized": ("image_heights", 1.0)}
TOES = {  # source points used only for the mirror test
    "uiprmd_kinect_22": ("LeftFoot", "RightFoot", "LeftLegToes", "RightLegToes"),
    "kinect_v2_25": ("AnkleLeft", "AnkleRight", "FootLeft", "FootRight"),
    "azure_21": ("ANKLE_LEFT", "ANKLE_RIGHT", "FOOT_LEFT", "FOOT_RIGHT"),
    "mediapipe_33": ("left_ankle", "right_ankle", "left_foot_index", "right_foot_index"),
}
J = {n: i for i, n in enumerate(COMMON_13)}


# ---------------------------------------------------------------- conversion
def to_common_axes(rec: Recording, points: np.ndarray) -> np.ndarray:
    """[T, K, 3] source coordinates -> common axes and units (metres where known)."""
    p = points.astype(np.float64).copy()
    if rec.units == "normalized":                       # fractions of width / height -> same unit
        w, h = rec.meta.get("width"), rec.meta.get("height")
        aspect = (w / h) if w and h else 1.0
        p[..., 0] *= aspect
        p[..., 2] *= aspect                             # MediaPipe z uses the scale of x
    p *= UNITS[rec.units][1]
    return p * np.array(AXES[rec.dataset], dtype=np.float64)


def confidence(rec: Recording, idx: list[int]) -> np.ndarray:
    """0..1 per joint and frame: Kinect tracking (2 -> 1, inferred -> 0.5), MediaPipe visibility,
    else 1. Always 0 where the joint is missing (NaN)."""
    T = rec.n_frames
    if "tracking" in rec.extra:
        c = np.select([rec.extra["tracking"] == 2, rec.extra["tracking"] == 1], [1.0, 0.5], 0.0)[:, idx]
    elif "visibility" in rec.extra:
        c = np.nan_to_num(rec.extra["visibility"][:, idx], nan=0.0)
    else:
        c = np.ones((T, len(idx)))
    c[~np.isfinite(rec.joints[:, idx]).all(axis=2)] = 0.0
    return c.astype(np.float32)


def map_recording(rec: Recording) -> Recording:
    src = SKELETONS[rec.skeleton]
    idx = [src.index(n) for n in TO_COMMON_13[rec.skeleton]]
    joints = to_common_axes(rec, rec.joints[:, idx]).astype(np.float32)
    extra = {"confidence": confidence(rec, idx)}
    for key in ("time_s", "frame_index"):
        if key in rec.extra:
            extra[key] = rec.extra[key]
    if "world" in rec.extra:                            # MediaPipe 3D in metres (hip-centred)
        extra["world"] = (rec.extra["world"][:, idx] * np.array([1, -1, -1])).astype(np.float32)
    meta = dict(rec.meta)
    meta.update(axes=CANONICAL_AXES, source_skeleton=rec.skeleton, source_units=rec.units,
                depth_reliable=rec.units != "normalized")
    return Recording(rec_id=rec.rec_id, dataset=rec.dataset, subject=rec.subject, exercise=rec.exercise,
                     skeleton="common_13", joints=joints, units=UNITS[rec.units][0], fps=rec.fps,
                     segmented=rec.segmented, labels=rec.labels, meta=meta, extra=extra)


# ---------------------------------------------------------------- checks
def mirror_test(rec: Recording) -> float | None:
    """Share of frames where the body is NOT a mirror image (should be ~1)."""
    names = SKELETONS[rec.skeleton]
    if rec.skeleton not in TOES:
        return None
    pts = to_common_axes(rec, rec.joints)
    g = lambda n: pts[:, names.index(n)]
    m = TO_COMMON_13[rec.skeleton]
    lh, rh, ls, rs = g(m[J["left_hip"]]), g(m[J["right_hip"]]), g(m[J["left_shoulder"]]), g(m[J["right_shoulder"]])
    la, ra, lt, rt = (g(n) for n in TOES[rec.skeleton])
    up = (ls + rs) / 2 - (lh + rh) / 2
    hand = np.einsum("ti,ti->t", np.cross(lh - rh, up), (lt - la + rt - ra) / 2)
    ok = np.isfinite(hand)
    return float((hand[ok] > 0).mean()) if ok.any() else None


def facing_share(m: Recording) -> float | None:
    """Share of frames with the left shoulder on the image right (= facing the camera)."""
    d = m.joints[:, J["left_shoulder"], 0] - m.joints[:, J["right_shoulder"], 0]
    ok = np.isfinite(d)
    return float((d[ok] > 0).mean()) if ok.any() else None


ARM_WORDS = ("elbow", "shoulder", "arm", "abduction", "scaption", "extension", "rotation", "flexion")
LEG_WORDS = ("leg", "knee", "hip", "tap", "step")
EXECHECK_ONE_SIDE = {"high_knee_raise", "hip_abduction", "leg_extension", "shoulder_external_rotation"}


def stated_side(m: Recording) -> tuple[str, str] | None:
    """(side, limb) the exercise says should move, e.g. ('left', 'arm'); None if not one-sided."""
    ex = m.exercise
    side = m.meta.get("side")
    if m.dataset == "execheck":
        if ex not in EXECHECK_ONE_SIDE:
            return None                                  # both sides move (squat, lunge, both arms, ...)
        side = "right" if m.meta.get("mirrored") else "left"   # [L] in the authors' table; mirror = right
    m_side = re.search(r"(left|right)$", ex)
    side = m_side.group(1) if m_side else side
    if side not in ("left", "right"):
        return None
    if any(w in ex for w in LEG_WORDS) and not any(w in ex for w in ("shoulder", "elbow")):
        return side, "leg"
    if any(w in ex for w in ARM_WORDS):
        return side, "arm"
    return None


def side_test(m: Recording) -> bool | None:
    """True if the named side moves more than the other side (wrist for arms, ankle for legs)."""
    s = stated_side(m)
    if s is None:
        return None
    side, limb = s
    end = "wrist" if limb == "arm" else "ankle"
    hip = (m.joints[:, J["left_hip"]] + m.joints[:, J["right_hip"]]) / 2
    move = {k: np.nanstd(m.joints[:, J[f"{k}_{end}"]] - hip, axis=0).sum() for k in ("left", "right")}
    if not all(np.isfinite(v) for v in move.values()):
        return None
    other = "right" if side == "left" else "left"
    return bool(move[side] > move[other])


def proportions(m: Recording) -> dict:
    """Median bone lengths divided by the torso length (mid-shoulder to mid-hip)."""
    p = m.joints
    seg = lambda a, b: np.linalg.norm(p[:, J[a]] - p[:, J[b]], axis=1)
    torso = np.linalg.norm((p[:, J["left_shoulder"]] + p[:, J["right_shoulder"]]) / 2
                           - (p[:, J["left_hip"]] + p[:, J["right_hip"]]) / 2, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return {
            "shoulder width": np.nanmedian(seg("left_shoulder", "right_shoulder") / torso),
            "hip width": np.nanmedian(seg("left_hip", "right_hip") / torso),
            "upper arm": np.nanmedian((seg("left_shoulder", "left_elbow") + seg("right_shoulder", "right_elbow")) / 2 / torso),
            "forearm": np.nanmedian((seg("left_elbow", "left_wrist") + seg("right_elbow", "right_wrist")) / 2 / torso),
            "thigh": np.nanmedian((seg("left_hip", "left_knee") + seg("right_hip", "right_knee")) / 2 / torso),
            "shin": np.nanmedian((seg("left_knee", "left_ankle") + seg("right_knee", "right_ankle")) / 2 / torso),
        }


# ---------------------------------------------------------------- run
def run_dataset(name: str):
    log = Log(name)
    src = load_dataset(name, "1_read")
    out, checks = [], []
    for rec in src:
        if rec.skeleton not in TO_COMMON_13:
            log.warn(f"{rec.rec_id}: no mapping for skeleton {rec.skeleton}")
            continue
        m = map_recording(rec)
        c = {"mirror_ok": mirror_test(rec), "facing": facing_share(m), "side_ok": side_test(m),
             **proportions(m)}
        m.meta.update(mirror_test=round(c["mirror_ok"], 3) if c["mirror_ok"] is not None else None,
                      facing_camera=round(c["facing"], 3) if c["facing"] is not None else None,
                      side_test=c["side_ok"])
        if c["mirror_ok"] is not None and c["mirror_ok"] < 0.5:
            log.warn(f"{rec.rec_id}: mirror test failed in {1 - c['mirror_ok']:.0%} of frames")
        if c["side_ok"] is False:
            log.warn(f"{rec.rec_id}: '{rec.exercise}' but the other side moves more")
        out.append(m)
        checks.append({"dataset": name, "camera": rec.meta.get("camera", "front"), **c})
    save_dataset(name, out, log.items, stage="2_mapped")
    return out, checks, log


def checks_markdown(checks: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(checks["dataset"])]:
        c = checks[checks.dataset == d]
        front = c[c.camera == "front"]
        side = c["side_ok"].dropna().astype(bool)
        rows.append({
            "Dataset": TITLES[d],
            "Mirror test (frames OK)": f"{c['mirror_ok'].mean():.1%}",
            "Faces camera (front views)": f"{front['facing'].mean():.1%}" if len(front) else "-",
            "Side test (one-side exercises)": f"{side.mean():.1%} of {len(side)}" if len(side) else "-",
        })
    props = (checks.groupby("dataset")[["shoulder width", "hip width", "upper arm", "forearm", "thigh", "shin"]]
             .median().reindex([d for d in ORDER if d in set(checks["dataset"])]).round(2))
    props.index = [TITLES[d] for d in props.index]
    return [
        "## Checks", "",
        pd.DataFrame(rows).to_markdown(index=False), "",
        "- **Mirror test**: (left hip - right hip) x up must point where the toes point. "
        "100% = the body is a real body, not a mirror image (left/right correct).",
        "- **Faces camera**: left shoulder on the image right. Expected ~100% for front views.",
        "- **Side test**: in exercises named left/right, that side's wrist (arms) or ankle (legs) moves more.", "",
        "## Body proportions (median length / torso length)", "",
        props.to_markdown(), "",
        "Big differences between rows come from how each skeleton defines its points "
        "(e.g. Kinect puts the hips close together). Phase 3 must not assume one body shape.", "",
    ]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/1_read")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "1_read" / d / "recordings.pkl").exists()]
    all_checks, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, checks, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_checks += checks
        print(f"    {len(out)} recordings mapped, {len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_checks)
    path = INTERIM / "2_mapped" / "checks.csv"
    if path.exists():                                   # keep the checks of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    print("report:", write_report("2_mapped", "Phase 2 (MAP) report", "map", timings, checks_markdown(df)))
    print("check picture:", draw_check("2_mapped", "Phase 2 check (common 13 joints, common axes)"))


if __name__ == "__main__":
    main()
