"""Phase 3 (CLEAN): smooth, complete and comparable movements, seen like the app sees them.

    python -m data_pipeline.clean                 # every dataset found in data/interim/2_mapped
    python -m data_pipeline.clean irds kimore     # only some

Steps for every recording (input: data/interim/2_mapped, 13 joints, common axes):
  0. left/right swaps (video only)      MediaPipe sometimes swaps the left and right arm (or leg)
                                         for a frame; if swapping back is much smoother, swap back
  1. low-confidence points -> missing   (Kinect "not tracked", MediaPipe visibility < 0.5)
 1b. impossible bodies -> missing       a whole frame whose skeleton cannot be a real body: upside down,
                                         or (video) far smaller/bigger than the person's usual torso
                                         (the model jumped to a chair or to someone walking past)
  2. remove spikes                     (a point that jumps away for 1-3 frames and comes back)
  3. trim the start/end                 (frames where a CORE joint - shoulders, hips - is missing)
  4. resample to 30 fps                 (using the REAL time of every frame) and fill holes
                                         up to 0.5 s; longer holes stay missing (never invented)
  5. centre and scale                   (median hip centre -> 0, median torso length -> 1)
  6. smooth                             (the app's One-Euro filter; not ExeCheck: already smoothed)
  7. 2D views like the app's camera     3D data -> a FRONT view and a SIDE view (virtual camera);
                                         video data -> its real camera view (x, y)
  8. quality flags                      nothing is deleted: meta["quality_flags"], meta["usable"]

Output (data/interim/3_clean/): <dataset>/recordings.pkl (+ index.csv, warnings.txt),
report.md, skeleton_check.png and cleaning_check.png (a joint before / after cleaning).
"""
from __future__ import annotations

import argparse
import time

import numpy as np
import pandas as pd

from .readers.common import Log
from .recording import INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13

# ---------------------------------------------------------------- settings (decided with the team)
TARGET_FPS = 30.0        # every dataset at the same speed
MAX_GAP_S = 0.5          # longest hole we fill
MIN_CONF = 0.5           # points with less confidence are treated as missing (same as the app's VISIBLE)
SPIKE_TORSO = 0.25       # a jump of more than 1/4 torso that comes straight back is a glitch
SPIKE_MAX_FRAMES = 3     # ... lasting 1-3 samples (MediaPipe glitches at 10 fps can last 2-3 frames)
SPIKE_MAX_SPAN_S = 0.6   # ... and the samples before/after it are at most 0.6 s apart
# Shoulders + hips: needed to centre and scale the body. They decide trimming and "many_holes".
# Other joints may be missing (e.g. legs outside a phone picture in an arm exercise): their own
# missing share is stored in meta["missing_by_joint"] so later phases decide per exercise.
# The app's One-Euro filter (prototype/pt_demo/filters.py) uses beta = 0.01 per pixel/s. In the app a
# torso is ~115 px (measured: 14-18 % of the picture height in real videos, 720p), so in torso
# units beta = 0.01 * 115 = ~1.15. Same smoothing as the app, in our units.
ONE_EURO = {"min_cutoff": 1.2, "beta": 1.15, "d_cutoff": 1.0}
NO_SMOOTHING = {"execheck"}   # the authors already low-pass filtered it (7.5 Hz)
SWAP_MIN_JUMP = 0.2      # a limb must jump more than 0.2 torso before we consider a left/right swap
SWAP_RATIO = 0.5         # ... and swapping must make the movement at least 2x smoother
# Impossible bodies. Limits measured on all datasets (2026-10-16): in UI-PRMD, IRDS and ExeCheck no frame
# has the torso (hips -> shoulders) more than 120 deg away from "up"; people lying down are at ~90-100 deg.
# In video, MediaPipe's chair fits were 0.4-0.56 x the person's usual torso, people walking past > 1.5 x,
# while 90 % of all KERAAL frames are 0.83-1.17 x. Kinect (3D) is not size-checked: a real body, and one IRDS
# wheelchair session has a steady but longer torso (noted as torso_size_unusual, not removed).
UPSIDE_DOWN_DEG = 120
BODY_SIZE_RANGE = (0.6, 1.5)     # video: torso / the person's usual torso (same person + exercise)
MAX_WRONG_BODY_SHARE = 0.2       # more wrong-body frames than this -> the rest is not trusted either
MIN_DURATION_S = 0.5
MAX_MISSING_SHARE = 0.2  # more missing points than this after cleaning -> not usable
HARD_FLAGS = {"too_short", "many_holes", "excluded_by_authors", "side_mismatch", "mirror_suspect", "wrong_body"}
SOFT_FLAGS = ["long_gap", "patient_not_visible", "not_facing_camera", "mirror_test_low_video", "torso_size_unusual"]

J = {n: i for i, n in enumerate(COMMON_13)}
LS, RS, LH, RH = J["left_shoulder"], J["right_shoulder"], J["left_hip"], J["right_hip"]
CORE = [LS, RS, LH, RH]
SWAP_GROUPS = [([J["left_elbow"], J["left_wrist"]], [J["right_elbow"], J["right_wrist"]]),   # arms
               ([J["left_knee"], J["left_ankle"]], [J["right_knee"], J["right_ankle"]])]     # legs


# ---------------------------------------------------------------- the steps
def frame_times(rec: Recording) -> np.ndarray:
    """Real time (s) of every frame: recorded times if we have them, else frame number / fps."""
    if "time_s" in rec.extra and len(rec.extra["time_s"]) == rec.n_frames:
        return np.asarray(rec.extra["time_s"], dtype=np.float64)
    if "frame_index" in rec.extra:
        video_fps = rec.fps * rec.meta.get("stride", 1)
        return np.asarray(rec.extra["frame_index"], dtype=np.float64) / video_fps
    return np.arange(rec.n_frames, dtype=np.float64) / rec.fps


def torso_length(p: np.ndarray, dims: int = 3) -> float:
    """Median distance mid-shoulder -> mid-hip over the recording (in the recording's units).
    dims=2 for video data: MediaPipe's depth guess would make the torso look longer."""
    t = np.linalg.norm(((p[:, LS] + p[:, RS]) / 2 - (p[:, LH] + p[:, RH]) / 2)[:, :dims], axis=1)
    return float(np.nanmedian(t)) if np.isfinite(t).any() else float("nan")


def body_size(rec: Recording) -> float:
    """The recording's torso length once low-confidence points are removed (2D for video).
    usual_torsos() takes the median of these per person + exercise."""
    p = rec.joints.astype(np.float64).copy()
    conf = rec.extra.get("confidence", np.ones(p.shape[:2]))
    p[conf < MIN_CONF] = np.nan
    return torso_length(p, dims=3 if rec.meta.get("depth_reliable", True) else 2)


def usual_torsos(recs: list[Recording]) -> dict:
    """{(subject, exercise): median torso over that person's recordings of that exercise}. A recording
    where the pose model mostly followed a chair has a wrong median of its own; the person's other
    recordings still give the right size."""
    sizes = pd.DataFrame([(r.subject, r.exercise, body_size(r)) for r in recs], columns=["subject", "exercise", "size"])
    return sizes.groupby(["subject", "exercise"])["size"].median().to_dict()


def wrong_body_frames(p: np.ndarray, dims: int, usual_torso: float | None = None) -> np.ndarray:
    """True for frames whose skeleton cannot be a real body:
    - upside down: the torso (mid-hip -> mid-shoulder) points more than UPSIDE_DOWN_DEG away from up;
    - only if usual_torso is given (video): the torso is outside BODY_SIZE_RANGE x usual_torso.
    Frames without shoulders and hips are not judged (False)."""
    v = ((p[:, LS] + p[:, RS]) / 2 - (p[:, LH] + p[:, RH]) / 2)[:, :dims]
    length = np.linalg.norm(v, axis=1)
    seen = np.isfinite(length) & (length > 0)
    bad = np.zeros(len(p), dtype=bool)
    bad[seen] = v[seen, 1] / length[seen] < np.cos(np.radians(UPSIDE_DOWN_DEG))
    if usual_torso is not None and np.isfinite(usual_torso) and usual_torso > 0:
        ratio = length[seen] / usual_torso
        bad[seen] |= (ratio < BODY_SIZE_RANGE[0]) | (ratio > BODY_SIZE_RANGE[1])
    return bad


def fix_left_right_swaps(p: np.ndarray, conf: np.ndarray, min_jump: float) -> tuple[np.ndarray, np.ndarray, int]:
    """MediaPipe sometimes gives the left arm's points to the right arm for a frame (seen in KERAAL:
    both wrists swap places, then swap back). For every frame and limb (elbow+wrist, knee+ankle):
    compare the jump from the last known position when keeping the labels vs. when swapping them.
    If keeping means a big jump (> min_jump) and swapping is at least 2x smoother, swap back."""
    p, conf = p.copy(), conf.copy()
    swaps = 0
    last = p[0].copy()
    for i in range(1, len(p)):
        for left, right in SWAP_GROUPS:
            cl, cr, pl, pr = p[i, left, :2], p[i, right, :2], last[left, :2], last[right, :2]
            if not (np.isfinite(cl).all() and np.isfinite(cr).all() and np.isfinite(pl).all() and np.isfinite(pr).all()):
                continue
            keep = np.linalg.norm(cl - pl, axis=1).sum() + np.linalg.norm(cr - pr, axis=1).sum()
            swap = np.linalg.norm(cl - pr, axis=1).sum() + np.linalg.norm(cr - pl, axis=1).sum()
            if keep > min_jump and swap < SWAP_RATIO * keep:
                p[i, left], p[i, right] = p[i, right].copy(), p[i, left].copy()
                conf[i, left], conf[i, right] = conf[i, right].copy(), conf[i, left].copy()
                swaps += 1
        ok = np.isfinite(p[i]).all(axis=1)
        last[ok] = p[i, ok]
    return p, conf, swaps


def remove_spikes(p: np.ndarray, t: np.ndarray, limit: float, dims: int = 3) -> tuple[np.ndarray, int]:
    """Mark as missing a point that jumps more than `limit` away for 1 to SPIKE_MAX_FRAMES frames
    while the samples just before and after agree with each other (closer than limit/2) and are
    at most SPIKE_MAX_SPAN_S apart. Works per joint on its VALID samples only, so a glitch next
    to a missing frame is still found. Smooth fast movements are not touched: there the samples
    before and after are far apart (the joint does not come straight back)."""
    p = p.copy()
    removed = 0
    for j in range(p.shape[1]):
        ok = np.flatnonzero(np.isfinite(p[:, j, :dims]).all(axis=1))
        q, tq, n = p[ok, j, :dims], t[ok], len(ok)
        bad = np.zeros(n, dtype=bool)
        for width in range(1, SPIKE_MAX_FRAMES + 1):
            if n < width + 2:
                break
            before, after = q[:n - width - 1], q[width + 1:]
            spike = ((np.linalg.norm(before - after, axis=1) < limit / 2)
                     & (tq[width + 1:] - tq[:n - width - 1] <= SPIKE_MAX_SPAN_S))
            for k in range(1, width + 1):
                c = q[k:n - width - 1 + k]
                spike &= (np.linalg.norm(c - before, axis=1) > limit) & (np.linalg.norm(c - after, axis=1) > limit)
            for k in range(1, width + 1):
                bad[np.flatnonzero(spike) + k] = True
        p[ok[bad], j] = np.nan
        removed += int(bad.sum())
    return p, removed


def trim(p: np.ndarray, t: np.ndarray, extra: dict) -> tuple[np.ndarray, np.ndarray, dict] | None:
    """Cut start/end frames where a core joint (shoulders, hips) is missing."""
    good = np.flatnonzero(np.isfinite(p[:, CORE]).all(axis=(1, 2)))
    if len(good) < 2:
        return None
    a, b = good[0], good[-1] + 1
    return p[a:b], t[a:b], {k: v[a:b] for k, v in extra.items()}


def resample(p: np.ndarray, t: np.ndarray, fps: float = TARGET_FPS, max_gap: float = MAX_GAP_S):
    """Linear interpolation of every joint onto a regular time grid, using only real samples.
    Between two real samples more than `max_gap` apart the result stays NaN.
    -> (values [T', J, C], new times [T'], filled [T', J] = True where a hole was filled)."""
    t_new = np.arange(t[0], t[-1] + 1e-9, 1.0 / fps)
    out = np.full((len(t_new),) + p.shape[1:], np.nan)
    filled = np.zeros((len(t_new), p.shape[1]), dtype=bool)
    for j in range(p.shape[1]):
        idx = np.flatnonzero(np.isfinite(p[:, j]).all(axis=1))
        if len(idx) < 2:
            continue
        tv = t[idx]
        k = np.clip(np.searchsorted(tv, t_new, side="right"), 1, len(tv) - 1)
        t0, t1 = tv[k - 1], tv[k]
        gap = t1 - t0
        good = (t_new >= tv[0]) & (t_new <= tv[-1]) & (gap <= max_gap + 1e-9)
        w = np.where(gap > 0, (t_new - t0) / np.where(gap > 0, gap, 1), 0.0)[:, None]
        val = p[idx[k - 1], j] * (1 - w) + p[idx[k], j] * w
        out[good, j] = val[good]
        filled[good, j] = (idx[k] - idx[k - 1] > 1)[good]
    return out, t_new, filled


def one_euro(p: np.ndarray, fps: float, min_cutoff: float, beta: float, d_cutoff: float) -> np.ndarray:
    """The app's One-Euro filter (same formulas as prototype/pt_demo/filters.py), for every
    coordinate at once, at a fixed fps. A missing value stays missing and restarts the filter."""
    dt = 1.0 / fps
    alpha = lambda cutoff: 1.0 / (1.0 + (1.0 / (2 * np.pi * cutoff)) / dt)
    out = np.full_like(p, np.nan)
    x_prev, dx_prev = p[0].copy(), np.zeros_like(p[0])
    out[0] = p[0]
    a_d = alpha(d_cutoff)
    for i in range(1, len(p)):
        x = p[i]
        ok = np.isfinite(x) & np.isfinite(x_prev)
        dx = np.where(ok, (x - x_prev) / dt, 0.0)
        dx_hat = a_d * dx + (1 - a_d) * dx_prev
        a = alpha(min_cutoff + beta * np.abs(dx_hat))
        x_hat = np.where(ok, a * x + (1 - a) * x_prev, x)     # no previous value -> start from x
        out[i] = x_hat
        x_prev, dx_prev = x_hat, np.where(ok, dx_hat, 0.0)
    return out


def face_forward(p: np.ndarray) -> tuple[np.ndarray, float]:
    """Turn the 3D body around the vertical axis so the hip line (right -> left) points to +x.
    The person then faces +z. One turn for the whole recording (rotation exercises keep their
    rotation). -> (turned points, angle in degrees)."""
    v = np.nanmedian(p[:, LH] - p[:, RH], axis=0)
    theta = float(np.arctan2(v[2], v[0]))
    c, s = np.cos(theta), np.sin(theta)
    ry = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])
    return p @ ry.T, float(np.degrees(theta))


def views(p3: np.ndarray, side: str | None) -> dict:
    """Virtual cameras for a body facing +z (left = +x): front, and the side camera on the
    working side (left if not known). In the left-side view the person faces the image left."""
    side = side if side in ("left", "right") else "left"
    sign = -1.0 if side == "left" else 1.0
    return {"front": p3[..., [0, 1]],
            f"side_{side}": np.stack([sign * p3[..., 2], p3[..., 1]], axis=-1)}


def longest_gap_s(p2: np.ndarray, fps: float) -> float:
    """Longest run of frames with a core joint missing, inside the recording, in seconds."""
    miss = np.isnan(p2[:, CORE]).any(axis=(1, 2)).astype(int)
    if not miss.any():
        return 0.0
    edges = np.diff(np.r_[0, miss, 0])
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    return float((ends - starts).max() / fps)


# ---------------------------------------------------------------- one recording
def clean_recording(rec: Recording, log: Log, usual_torso: float | None = None) -> tuple[list[Recording], dict]:
    """usual_torso: the person's usual torso (from usual_torsos); used for video to find frames
    where the pose model followed something else. None = no size check."""
    depth_ok = bool(rec.meta.get("depth_reliable", True))
    dims = 3 if depth_ok else 2
    p = rec.joints.astype(np.float64).copy()
    conf = rec.extra.get("confidence", np.ones(p.shape[:2], dtype=np.float32)).astype(np.float64)
    stats = {"rec_id": rec.rec_id, "dataset": rec.dataset, "fps_in": rec.fps,
             "points_in": int(np.isfinite(p).all(axis=2).sum())}

    # 0. left/right swaps (video data only: Kinect does not swap labels like this)
    stats["swaps_fixed"] = 0
    if not depth_ok:
        raw_torso = torso_length(p, dims=2)
        if np.isfinite(raw_torso) and raw_torso > 0:
            p, conf, stats["swaps_fixed"] = fix_left_right_swaps(p, conf, SWAP_MIN_JUMP * raw_torso)

    # 1. low confidence -> missing
    low = conf < MIN_CONF
    stats["low_conf_points"] = int((low & np.isfinite(p).all(axis=2)).sum())
    p[low] = np.nan

    # 1b. impossible bodies -> missing (the whole frame: if the torso is wrong, nothing in it is right)
    own_torso = torso_length(p, dims=dims)
    size_ratio = own_torso / usual_torso if usual_torso and np.isfinite(usual_torso) else None
    body = np.isfinite(p[:, CORE, :dims]).all(axis=(1, 2))
    wrong = wrong_body_frames(p, dims, None if depth_ok else usual_torso)
    p[wrong] = np.nan
    stats.update(body_frames=int(body.sum()), wrong_body_frames=int(wrong.sum()),
                 wrong_body_share=float(wrong.sum() / max(body.sum(), 1)))

    def skip(why: str):
        if wrong.any():
            why += f" ({int(wrong.sum())} of {int(body.sum())} frames were an impossible body)"
        log.warn(f"{rec.rec_id}: {why}, skipped")
        stats.update(usable=False, flags="wrong_body" if stats["wrong_body_share"] > MAX_WRONG_BODY_SHARE else "")
        return [], stats

    # 2. spikes
    torso = torso_length(p, dims=dims)
    if not np.isfinite(torso) or torso <= 0:
        return skip("no frame with shoulders and hips")
    t = frame_times(rec)
    order = np.r_[True, np.diff(t) > 0]
    if not order.all():
        log.warn(f"{rec.rec_id}: {int((~order).sum())} frames with repeated/backward times dropped")
        p, t, conf = p[order], t[order], conf[order]
    p, stats["spikes_removed"] = remove_spikes(p, t, SPIKE_TORSO * torso, dims=dims)

    # 3. trim, 4. resample + fill
    cut = trim(p, t, {"conf": conf})
    if cut is None:
        return skip("fewer than 2 frames with shoulders and hips")
    p, t, rest = cut
    both = np.concatenate([p, rest["conf"][..., None]], axis=2)       # resample conf with the points
    both, t_new, filled = resample(both, t)
    p, conf = both[..., :3], np.nan_to_num(both[..., 3], nan=0.0)
    if not np.isfinite(p[:, CORE]).all(axis=(1, 2)).any():
        return skip("frames with shoulders and hips are too far apart to fill")

    # 5. centre + scale, 6. smooth
    center = np.nanmedian((p[:, LH] + p[:, RH]) / 2, axis=0)
    p = (p - center) / torso
    if rec.dataset not in NO_SMOOTHING:
        p = one_euro(p, TARGET_FPS, **ONE_EURO)

    # 7. views
    meta = dict(rec.meta)
    if depth_ok:
        p, yaw = face_forward(p)
        meta["yaw_turned_deg"] = round(yaw, 1)
        cams = views(p, meta.get("side"))
        extra_3d = {"joints_3d": p.astype(np.float32)}
    else:
        cam = meta.get("camera")
        cams = {f"camera_{cam}" if cam else "camera": p[..., [0, 1]]}
        extra_3d = {}

    # 8. quality
    duration = len(t_new) / TARGET_FPS
    missing = float(np.isnan(p[:, CORE]).any(axis=2).mean())         # core joints decide
    by_joint = {n: round(float(np.isnan(p[:, j]).any(axis=1).mean()), 3) for n, j in J.items()}
    gap = longest_gap_s(p, TARGET_FPS)
    flags = []
    if duration < MIN_DURATION_S:
        flags.append("too_short")
    if missing > MAX_MISSING_SHARE:
        flags.append("many_holes")
    if gap > 0:
        flags.append("long_gap")
    if "exclude_reason" in meta:
        flags.append("excluded_by_authors")
    if meta.get("side_test") is False:
        flags.append("side_mismatch")
    if meta.get("mirror_test") is not None and meta["mirror_test"] < 0.5:
        flags.append("mirror_suspect" if depth_ok else "mirror_test_low_video")
    facing = meta.get("facing_camera")
    if not depth_ok and meta.get("camera", "front") == "front" and facing is not None and facing < 0.5:
        flags.append("not_facing_camera")
    if meta.get("frames_without_patient"):
        flags.append("patient_not_visible")
    if stats["wrong_body_share"] > MAX_WRONG_BODY_SHARE:
        flags.append("wrong_body")
    if size_ratio is not None and not BODY_SIZE_RANGE[0] <= size_ratio <= BODY_SIZE_RANGE[1]:
        flags.append("torso_size_unusual")
    usable = not (set(flags) & HARD_FLAGS)
    stats.update(points_filled=int(filled.sum()), points_out=int(filled.size), missing_share=missing, longest_gap_s=gap,
                 limbs_missing=float(np.isnan(p).any(axis=2).mean()),
                 duration_s=duration, usable=usable, flags=";".join(flags), views=len(cams))

    meta.update(cleaned={"swaps_fixed": stats["swaps_fixed"], "spikes_removed": stats["spikes_removed"],
                         "low_conf_points": stats["low_conf_points"], "wrong_body_frames": stats["wrong_body_frames"],
                         "points_filled": stats["points_filled"], "fps_in": rec.fps,
                         "norm_center": [round(float(c), 4) for c in center], "norm_scale": round(torso, 5),
                         "smoothed": rec.dataset not in NO_SMOOTHING},
                quality_flags=flags, quality=";".join(flags), usable=usable,
                missing_share=round(missing, 4), missing_by_joint=by_joint, longest_gap_s=round(gap, 2),
                wrong_body_share=round(stats["wrong_body_share"], 4),
                torso_size_ratio=None if size_ratio is None else round(float(size_ratio), 3),
                axes="2D view: x right, y up; hips centred, 1 = torso length")
    out = []
    for view, p2 in cams.items():
        m = dict(meta, view=view, view_type="virtual" if depth_ok else "camera")
        out.append(Recording(
            rec_id=f"{rec.rec_id}@{view}", dataset=rec.dataset, subject=rec.subject, exercise=rec.exercise,
            skeleton="common_13", joints=p2.astype(np.float32), units="torso", fps=TARGET_FPS,
            segmented=rec.segmented, labels=rec.labels, meta=m,
            extra={"time_s": t_new.astype(np.float32), "confidence": conf.astype(np.float32),
                   "filled": filled, **extra_3d},
        ))
    return out, stats


# ---------------------------------------------------------------- run + report
def run_dataset(name: str):
    log = Log(name)
    out, stats = [], []
    recordings = load_dataset(name, "2_mapped")
    usual = usual_torsos(recordings)
    for rec in recordings:
        recs, st = clean_recording(rec, log, usual.get((rec.subject, rec.exercise)))
        out += recs
        stats.append(st)
    save_dataset(name, out, log.items, stage="3_clean")
    return out, stats, log


def stats_markdown(df: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(df["dataset"])]:
        s = df[df.dataset == d]
        pts = s["points_in"].sum()
        flags = pd.Series([f for x in s["flags"].dropna() for f in str(x).split(";") if f]).value_counts()
        rows.append({
            "Dataset": TITLES[d], "Recordings in": len(s), "Usable": f"{int(s['usable'].sum())} ({s['usable'].mean():.0%})",
            "Views out": int(s["views"].sum()),
            "FPS in": f"{s['fps_in'].median():.0f}" + (f" ({s['fps_in'].min():.0f}-{s['fps_in'].max():.0f})"
                                                     if s['fps_in'].max() - s['fps_in'].min() > 1 else ""),
            "L/R swaps fixed": f"{int(s['swaps_fixed'].sum()):,}",
            "Low-confidence points": f"{s['low_conf_points'].sum() / max(pts, 1):.2%}",
            "Wrong-body frames": f"{int(s['wrong_body_frames'].sum()):,} "
                                 f"({s['wrong_body_frames'].sum() / max(s['body_frames'].sum(), 1):.2%})",
            "Spikes removed": f"{s['spikes_removed'].sum() / max(pts, 1):.3%}",
            "Points filled": f"{int(s['points_filled'].sum()):,} ({s['points_filled'].sum() / max(s['points_out'].sum(), 1):.2%})",
            "Still missing": f"{s['missing_share'].mean():.2%}",
            "Flags": ", ".join(f"{k} {v}" for k, v in flags.items()) or "-",
        })
    return [
        "## Cleaning", "",
        pd.DataFrame(rows).to_markdown(index=False), "",
        f"- Settings: {TARGET_FPS:.0f} fps, holes filled up to {MAX_GAP_S} s, confidence < {MIN_CONF} = missing, "
        f"left/right swap fixed if a limb jumps > {SWAP_MIN_JUMP} torso and swapping is {1 / SWAP_RATIO:.0f}x smoother (video only), "
        f"wrong-body frame = torso more than {UPSIDE_DOWN_DEG} deg from up, or (video) torso outside "
        f"{BODY_SIZE_RANGE[0]}-{BODY_SIZE_RANGE[1]} x the person's usual torso; "
        f"spike = jump > {SPIKE_TORSO} torso that comes straight back, One-Euro {ONE_EURO} "
        f"(not for {', '.join(sorted(NO_SMOOTHING))}).",
        "- **Views out**: 3D datasets give 2 views each (front + side, virtual camera); video datasets give 1 (their camera).",
        "- **Wrong-body frames**: the pose model fitted the skeleton upside down, or (video) jumped to a chair "
        "or to someone walking past. These frames are removed; above "
        f"{MAX_WRONG_BODY_SHARE:.0%} of the frames the recording gets the hard flag wrong_body.",
        "- **Usable** = no hard flag (" + ", ".join(sorted(HARD_FLAGS)) + "). Soft flags ("
        + ", ".join(SOFT_FLAGS) + ") are only notes.",
        "- See `cleaning_check.png`: a joint before (grey) and after (blue) cleaning.", "",
    ]


def draw_cleaning_check(df: pd.DataFrame) -> str:
    """Examples: the recording with the most spikes removed, and the usable ones with the most holes
    filled and the most wrong-body frames removed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    picks = []
    s = df[df.spikes_removed > 0].sort_values("spikes_removed", ascending=False)
    if len(s):
        picks.append(("Spikes removed", s.iloc[0]))
    f = df[df.usable & (df.points_filled > 0)].sort_values("points_filled", ascending=False)
    if len(f):
        picks.append(("Holes filled", f.iloc[0]))
    w = df[df.usable & (df.wrong_body_frames > 0)].sort_values("wrong_body_frames", ascending=False)
    if len(w):
        picks.append(("Wrong-body frames removed", w.iloc[0]))
    fig, axes = plt.subplots(len(picks), 1, figsize=(10, 3.2 * len(picks)), squeeze=False)
    for ax, (title, row) in zip(axes[:, 0], picks):
        raw = next(r for r in load_dataset(row.dataset, "2_mapped") if r.rec_id == row.rec_id)
        clean = next(r for r in load_dataset(row.dataset, "3_clean") if r.rec_id.startswith(row.rec_id + "@"))
        c = clean.meta["cleaned"]
        j = int(np.nanargmax(np.nanstd(raw.joints[:, :, 1], axis=0)))          # the joint that moves most up/down
        t_raw = frame_times(raw)
        y_raw = (raw.joints[:, j, 1] - c["norm_center"][1]) / c["norm_scale"]  # same centre/scale as the clean data
        ax.plot(t_raw, y_raw, ".", color="#999999", ms=3, label="before (2_mapped)")
        ax.plot(clean.extra["time_s"], clean.joints[:, j, 1], "-", color="#1f6feb", lw=1.5, label="after (3_clean)")
        filled = clean.extra["filled"][:, j]
        if filled.any():
            ax.plot(clean.extra["time_s"][filled], clean.joints[filled, j, 1], ".", color="#e8710a", ms=3,
                    label="filled hole")
        ax.set_title(f"{title}: {row.rec_id} — {COMMON_13[j]} (height)", fontsize=9)
        ax.set_xlabel("time (s)")
        ax.set_ylabel("height (torso lengths)")
        ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    out = INTERIM / "3_clean" / "cleaning_check.png"
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return str(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/2_mapped")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "2_mapped" / d / "recordings.pkl").exists()]
    all_stats, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, stats, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_stats += stats
        usable = sum(s.get("usable", False) for s in stats)
        print(f"    {len(stats)} recordings -> {len(out)} views, {usable} usable, "
              f"{len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_stats)
    path = INTERIM / "3_clean" / "stats.csv"
    if path.exists():                                   # keep the stats of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    df["usable"] = df["usable"].eq(True)                 # recordings that were skipped count as not usable
    print("report:", write_report("3_clean", "Phase 3 (CLEAN) report", "clean", timings, stats_markdown(df)))
    print("check picture:", draw_check("3_clean", "Phase 3 check (2D views, centred, 1 = torso)"))
    print("cleaning picture:", draw_cleaning_check(df))


if __name__ == "__main__":
    main()
