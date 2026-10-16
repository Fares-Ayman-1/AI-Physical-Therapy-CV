"""Phase 6 (FEATURES): the numbers a model learns from, computed the way the app computes them.

    python -m data_pipeline.features                # every dataset in data/interim/4_reps

Input: data/interim/4_reps (one Recording per sample and view: 2D, torso units, y up, 30 fps).
Output (data/interim/6_features/):
  <dataset>/frames.pkl   per sample and view: time_s [T] and features [T, F] (float32)
  rep_features.csv       one row per sample and view: summary numbers of every feature over the sample
  feature_names.json     the per-frame features: name, how it is computed, whether the app uses it
  report.md, features_check.png

Per frame (F = 24):
  - 8 joint angles, both sides: elbow, shoulder, hip, knee - the app's joint_angle()
    (prototype/pt_demo/geometry.py; same formula, tested equal)
  - 8 reliabilities, one per angle: how long its two limbs look in the picture compared with their real
    length (the shorter of the two). A limb pointing at the camera looks short and its 2D angle jumps
    (measured: 30 % of frames jump below 0.1, 0.7 % at 0.4-0.5, 0.04 % above 0.8). The angle is kept;
    summaries use only frames where the reliability is at least MIN_LIMB_RATIO.
  - trunk tilt from vertical: the app's trunk_tilt() for each side, and the middle of the body
  - pipeline extras (not in the app yet): signed sideways trunk lean, shoulder- and hip-line tilt,
    shoulder and hip width (2D width / real width: it shrinks when the body turns)

Rules:
  - no labels in these files: join them from 5_labels/samples.csv by sample_id when training, so a
    feature can never be computed from a label
  - nothing is scaled across samples here: any scaling is fitted on the training people only (phase 7)
  - not available: the app's shoulder_elevation needs the ear, which the 13 common joints do not have
"""
from __future__ import annotations

import argparse
import json
import pickle
import time
from collections import defaultdict

import numpy as np
import pandas as pd

from .labels import movement_of
from .recording import INTERIM, ROOT, load_dataset
from .report import ORDER, TITLES
from .skeletons import COMMON_13

# ---------------------------------------------------------------- settings
MIN_LIMB_RATIO = 0.4     # an angle counts when both its limbs look >= 40 % of their real length (see above)
VIDEO_REF_PCT = 95       # video: a limb's real length = its 95th-percentile 2D length in the recording
JUMP_DEG_S = 600         # for the report: how often a reliable angle still changes faster than this
ANGLES = {               # the app's three-point angles, measured at the middle joint
    "elbow": ("shoulder", "elbow", "wrist"),
    "shoulder": ("hip", "shoulder", "elbow"),
    "hip": ("shoulder", "hip", "knee"),
    "knee": ("hip", "knee", "ankle"),
}
STATS = ["start", "end", "min", "max", "range", "mean", "std", "max_change", "speed_p95", "t_min", "t_max"]
EXERCISES = ROOT / "prototype" / "exercises"
J = {n: i for i, n in enumerate(COMMON_13)}


# ---------------------------------------------------------------- the app's formulas, for whole arrays
def joint_angles(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """[T, 2] points -> [T] angle at b in degrees. The app's joint_angle() for every frame at once:
    NaN when an arm of the angle has (almost) no length."""
    ba, bc = a - b, c - b
    denom = np.linalg.norm(ba, axis=1) * np.linalg.norm(bc, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        cos = np.where(denom < 1e-6, np.nan, (ba * bc).sum(axis=1) / denom)
    return np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))


def tilt_from_vertical(bottom: np.ndarray, top: np.ndarray) -> np.ndarray:
    """[T] angle between bottom -> top and straight up (0 = upright). The app's tilt_from_vertical(),
    for our axes: the app's image y points down, ours points up, so "up" is (0, +1) here."""
    v = top - bottom
    norm = np.linalg.norm(v, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        cos = np.where(norm < 1e-6, np.nan, v[:, 1] / norm)
    return np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))


def signed_angle(v: np.ndarray, ref: str) -> np.ndarray:
    """Signed angle in degrees of vectors [T, 2]: from vertical (ref="up": + = leaning to the image right)
    or from horizontal (ref="right": + = the line rises to the right)."""
    with np.errstate(invalid="ignore"):
        return np.degrees(np.arctan2(v[:, 0], v[:, 1]) if ref == "up" else np.arctan2(v[:, 1], v[:, 0]))


# ---------------------------------------------------------------- limb lengths and features of one view
def limbs() -> dict[str, tuple[str, str]]:
    """Every limb an angle uses, plus the shoulder and hip lines: name -> (joint, joint)."""
    out = {}
    for name, (a, b, c) in ANGLES.items():
        for side in ("left", "right"):
            out[f"{side}_{b}_{a}"] = (f"{side}_{b}", f"{side}_{a}")
            out[f"{side}_{b}_{c}"] = (f"{side}_{b}", f"{side}_{c}")
    out["shoulder_line"] = ("left_shoulder", "right_shoulder")
    out["hip_line"] = ("left_hip", "right_hip")
    return out


def lengths(p: np.ndarray) -> dict[str, np.ndarray]:
    """Every limb's length in every frame (2D or 3D points)."""
    return {n: np.linalg.norm(p[:, J[a]] - p[:, J[b]], axis=1) for n, (a, b) in limbs().items()}


def reference_from_points(p: np.ndarray, from_3d: bool) -> dict[str, float]:
    """Every limb's real length from points [T, 13, dims]: the median 3D length (bones keep their length),
    or the 95th-percentile 2D length (the limb seen at its longest = in the picture plane)."""
    pick = (lambda x: np.nanmedian(x)) if from_3d else (lambda x: np.nanpercentile(x, VIDEO_REF_PCT))
    return {n: float(pick(x)) if np.isfinite(x).any() else np.nan for n, x in lengths(p).items()}


def reference_lengths(views: list) -> dict[str, float]:
    """For the views of one recording: Kinect -> its 3D points; video -> the 2D points of the whole
    recording in this view (the camera does not move)."""
    if "joints_3d" in views[0].extra:
        return reference_from_points(np.concatenate([v.extra["joints_3d"] for v in views]), from_3d=True)
    return reference_from_points(np.concatenate([v.joints for v in views]), from_3d=False)


def frame_features(p: np.ndarray, ref: dict[str, float]) -> tuple[list[str], np.ndarray]:
    """[T, 13, 2] (torso units, y up) -> (names, [T, F])."""
    g = lambda name: p[:, J[name]]
    mid = lambda a, b: (g(a) + g(b)) / 2
    seen = lengths(p)
    ratio = {n: seen[n] / ref[n] if ref.get(n) and np.isfinite(ref[n]) and ref[n] > 0 else np.full(len(p), np.nan)
             for n in seen}
    cols = {}
    for name, (a, b, c) in ANGLES.items():
        for side in ("left", "right"):
            cols[f"{name}_{side}"] = joint_angles(g(f"{side}_{a}"), g(f"{side}_{b}"), g(f"{side}_{c}"))
    for name, (a, b, c) in ANGLES.items():
        for side in ("left", "right"):
            with np.errstate(invalid="ignore"):                   # one limb unknown -> reliability unknown
                cols[f"{name}_{side}_reliability"] = np.minimum(ratio[f"{side}_{b}_{a}"], ratio[f"{side}_{b}_{c}"])
    for side in ("left", "right"):
        cols[f"trunk_tilt_{side}"] = tilt_from_vertical(g(f"{side}_hip"), g(f"{side}_shoulder"))
    sh, hip = mid("left_shoulder", "right_shoulder"), mid("left_hip", "right_hip")
    cols["trunk_tilt_mid"] = tilt_from_vertical(hip, sh)
    cols["trunk_lean"] = signed_angle(sh - hip, "up")
    cols["shoulder_line_tilt"] = signed_angle(g("left_shoulder") - g("right_shoulder"), "right")
    cols["hip_line_tilt"] = signed_angle(g("left_hip") - g("right_hip"), "right")
    cols["shoulder_width"] = ratio["shoulder_line"]
    cols["hip_width"] = ratio["hip_line"]
    names = list(cols)
    return names, np.stack([cols[n] for n in names], axis=1).astype(np.float32)


FEATURE_INFO = {                      # name pattern -> (how it is computed, used by the app?)
    "angle": ("joint_angle() at the middle joint, degrees (0-180)", True),
    "reliability": ("shorter limb of the angle: 2D length / real length (1 = in the picture plane)", False),
    "trunk_tilt": ("trunk_tilt(): hip -> shoulder vs vertical, degrees (0 = upright)", True),
    "trunk_tilt_mid": ("tilt_from_vertical(mid-hip, mid-shoulder), degrees", False),
    "trunk_lean": ("signed sideways lean of mid-hip -> mid-shoulder, degrees (+ = image right)", False),
    "line_tilt": ("signed tilt of the right -> left line from horizontal, degrees", False),
    "width": ("2D width / real width (smaller = the body is turned)", False),
}


def describe(name: str) -> dict:
    key = ("reliability" if name.endswith("_reliability") else "trunk_tilt_mid" if name == "trunk_tilt_mid"
           else "trunk_tilt" if name.startswith("trunk_tilt") else "trunk_lean" if name == "trunk_lean"
           else "line_tilt" if name.endswith("line_tilt") else "width" if name.endswith("_width") else "angle")
    how, app = FEATURE_INFO[key]
    return {"name": name, "how": how, "used_by_app": app}


# ---------------------------------------------------------------- summaries over one sample
def summarize(names: list[str], feats: np.ndarray, t: np.ndarray) -> dict:
    """Summary numbers of every feature over the sample. Angles use only their reliable frames.
    max_change = the largest distance from the starting value: the app's "change" metrics
    (trunk_tilt_change, upper_arm_drift) and its range of motion are of this kind."""
    out = {}
    col = {n: feats[:, i].astype(np.float64) for i, n in enumerate(names)}
    duration = float(t[-1] - t[0]) if len(t) > 1 else 0.0
    for n in names:
        if n.endswith("_reliability"):
            continue
        x = col[n].copy()
        rel = col.get(f"{n}_reliability")
        if rel is not None:
            ok = np.isfinite(rel) & (rel >= MIN_LIMB_RATIO)
            out[f"{n}__reliable_share"] = round(float(ok.mean()), 4) if len(x) else np.nan
            x[~ok] = np.nan
        good = np.flatnonzero(np.isfinite(x))
        if not len(good):
            out.update({f"{n}__{s}": np.nan for s in STATS})
            continue
        v = x[good]
        start, end = v[0], v[-1]
        dx = np.diff(x) / np.diff(t) if len(t) > 1 else np.array([])
        speed = np.abs(dx[np.isfinite(dx)])
        out.update({f"{n}__start": start, f"{n}__end": end, f"{n}__min": v.min(), f"{n}__max": v.max(),
                    f"{n}__range": v.max() - v.min(), f"{n}__mean": v.mean(), f"{n}__std": v.std(),
                    f"{n}__max_change": np.abs(v - start).max(),
                    f"{n}__speed_p95": np.percentile(speed, 95) if len(speed) else np.nan,
                    f"{n}__t_min": (t[good[v.argmin()]] - t[0]) / duration if duration else np.nan,
                    f"{n}__t_max": (t[good[v.argmax()]] - t[0]) / duration if duration else np.nan})
    return out


# ---------------------------------------------------------------- the app's camera view per movement
def app_camera_views() -> dict[str, str]:
    """{movement: "front" / "side"} from the app's exercise files (prototype/exercises/*.json)."""
    out = {}
    for f in sorted(EXERCISES.glob("*.json")):
        ex = json.loads(f.read_text(encoding="utf-8"))
        out[ex["id"]] = ex.get("camera_view")
    return out


def view_matches_app(view: str, app_view: str | None) -> bool | None:
    """Does this view show the body the way the app's camera would? None = cannot tell."""
    if not app_view:
        return None
    kind = view.replace("camera_", "")
    if kind == "camera":
        return None                                       # a video whose camera position is not known
    return kind.startswith(app_view)


# ---------------------------------------------------------------- one dataset
def run_dataset(name: str, app_views: dict) -> tuple[list[dict], list[dict], dict]:
    recs = load_dataset(name, "4_reps")
    by_set_view = defaultdict(list)                       # the reference lengths come from the recording
    for r in recs:
        by_set_view[(r.meta["set_rec_id"], r.meta.get("view"))].append(r)
    refs = {k: reference_lengths(v) for k, v in by_set_view.items()}
    frames, rows, jumps = [], [], {"reliable_steps": 0, "fast_steps": 0}
    for r in recs:
        view = r.meta.get("view", "")
        names, feats = frame_features(r.joints, refs[(r.meta["set_rec_id"], view)])
        t = np.asarray(r.extra["time_s"], dtype=np.float64)
        frames.append({"rec_id": r.rec_id, "sample_id": r.rec_id.split("@")[0], "view": view,
                       "time_s": t.astype(np.float32), "features": feats})
        movement = movement_of(name, r.exercise)
        app_view = app_views.get(movement)
        row = {"rec_id": r.rec_id, "sample_id": r.rec_id.split("@")[0], "set_id": r.meta["set_rec_id"],
               "dataset": name, "subject": r.subject, "exercise": r.exercise, "movement": movement,
               "view": view, "view_type": r.meta.get("view_type"), "app_camera_view": app_view,
               "view_matches_app": view_matches_app(view, app_view),
               "n_frames": r.n_frames, "duration_s": round(r.duration_s, 3)}
        row.update(summarize(names, feats, t))
        rows.append(row)
        for i, n in enumerate(names):                     # how often a reliable angle still jumps
            if n in {f"{a}_{s}" for a in ANGLES for s in ("left", "right")}:
                x, rel = feats[:, i].astype(float), feats[:, names.index(f"{n}_reliability")]
                ok = (rel[1:] >= MIN_LIMB_RATIO) & (rel[:-1] >= MIN_LIMB_RATIO) & np.isfinite(np.diff(x))
                jumps["reliable_steps"] += int(ok.sum())
                jumps["fast_steps"] += int((np.abs(np.diff(x))[ok] * r.fps > JUMP_DEG_S).sum())
    out = INTERIM / "6_features" / name
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "frames.pkl", "wb") as f:
        pickle.dump(frames, f, protocol=pickle.HIGHEST_PROTOCOL)
    return frames, rows, jumps


# ---------------------------------------------------------------- report and picture
def report(df: pd.DataFrame, names: list[str], jumps: dict, timings: dict) -> str:
    angle_names = [f"{a}_{s}" for a in ANGLES for s in ("left", "right")]
    rows = []
    for d in [x for x in ORDER if x in set(df.dataset)]:
        s = df[df.dataset == d]
        rel = s[[f"{n}__reliable_share" for n in angle_names]].median()
        m = s.view_matches_app
        rows.append({"Dataset": TITLES[d], "Sample-views": len(s), "Samples": s.sample_id.nunique(),
                     "Frames": int(s.n_frames.sum()),
                     "Reliable angle frames (median per angle)": f"{rel.min():.0%}-{rel.max():.0%}",
                     "Reliable angles that still jump": f"{jumps[d]['fast_steps'] / max(jumps[d]['reliable_steps'], 1):.3%}",
                     "Views like the app's camera": f"{int(m.eq(True).sum())} yes / {int(m.eq(False).sum())} no / "
                                                    f"{int(m.isna().sum())} unknown",
                     "Time (s)": round(timings[d])})
    feats = pd.DataFrame([describe(n) for n in names])
    md = ["# Phase 6 (FEATURES) report", "", "Made by `python -m data_pipeline.features`.", "",
          "## Summary", "", pd.DataFrame(rows).to_markdown(index=False), "",
          f"- **Reliable angle frames**: both limbs of the angle look at least {MIN_LIMB_RATIO:.0%} of their real "
          "length. Shorter = the limb points at the camera and the 2D angle is not trustworthy (it is kept, "
          "but summaries skip it).",
          f"- **Reliable angles that still jump**: steps between two reliable frames faster than {JUMP_DEG_S} deg/s "
          "(pose errors that remain, e.g. a wrist that jumps for several frames in KERAAL group 1A).",
          "- **Views like the app's camera**: the app films squats and elbow flexion from the side and shoulder "
          "abduction from the front (prototype/exercises/*.json); unknown = no matching app exercise or "
          "the video's camera position is not known.",
          "- No labels and no scaling across samples in these files (see phase 7).", "",
          "## Per-frame features", "", feats.to_markdown(index=False), "",
          f"Summaries per feature in `rep_features.csv` (one row per sample and view): {', '.join(STATS)}; "
          "angles also `reliable_share`. `max_change` = largest distance from the starting value (the app's "
          "trunk_tilt_change and upper_arm_drift are of this kind); `t_min` / `t_max` = when the minimum / "
          "maximum happens (0 = start, 1 = end).", "",
          "Not available: the app's `shoulder_elevation` (needs the ear, not one of the 13 common joints).", ""]
    out = INTERIM / "6_features" / "report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return str(out)


def draw_features_check(df: pd.DataFrame, names: list[str]) -> str:
    """Example angle curves: one rep of each app movement, in the view the app uses."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    picks = []
    for movement, angle in (("squat", "knee"), ("shoulder_abduction", "shoulder"), ("elbow_flexion", "elbow")):
        s = df[(df.movement == movement) & df.view_matches_app.eq(True)]
        for d in [x for x in ORDER if x in set(s.dataset)][:2]:
            row = s[s.dataset == d].iloc[0]
            picks.append((row, angle))
    if not picks:
        return ""
    fig, axes = plt.subplots(len(picks), 1, figsize=(10, 2.2 * len(picks)), squeeze=False)
    cache = {}
    for ax, (row, angle) in zip(axes[:, 0], picks):
        if row.dataset not in cache:
            with open(INTERIM / "6_features" / row.dataset / "frames.pkl", "rb") as f:
                cache[row.dataset] = {x["rec_id"]: x for x in pickle.load(f)}
        fr = cache[row.dataset][row.rec_id]
        t = fr["time_s"] - fr["time_s"][0]
        for side, colour in (("left", "#1f6feb"), ("right", "#e8710a")):
            x = fr["features"][:, names.index(f"{angle}_{side}")]
            rel = fr["features"][:, names.index(f"{angle}_{side}_reliability")] >= MIN_LIMB_RATIO
            ax.plot(t, np.where(rel, x, np.nan), "-", color=colour, lw=1.5, label=f"{side} (reliable)")
            ax.plot(t, np.where(~rel, x, np.nan), ".", color="#999999", ms=3)
        ax.set_title(f"{row['sample_id']} [{row['view']}] — {angle} angle", fontsize=8)   # row.view = a pandas method
        ax.set_ylabel("degrees", fontsize=7)
        ax.tick_params(labelsize=7)
        ax.legend(fontsize=6, loc="best")
    axes[-1, 0].set_xlabel("time in the repetition (s); grey = not reliable (limb points at the camera)")
    fig.tight_layout()
    out = INTERIM / "6_features" / "features_check.png"
    fig.savefig(out, dpi=100)
    plt.close(fig)
    return str(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/4_reps")
    args = p.parse_args()
    names_ds = args.datasets or [d for d in ORDER if (INTERIM / "4_reps" / d / "recordings.pkl").exists()]
    app_views = app_camera_views()
    all_rows, jumps, timings, names = [], {}, {}, None
    for name in names_ds:
        t0 = time.time()
        frames, rows, jumps[name] = run_dataset(name, app_views)
        timings[name] = time.time() - t0
        all_rows += rows
        names = names or frame_features(np.zeros((2, 13, 2)), {})[0]
        print(f"=== {name}: {len(rows)} sample-views, {sum(len(f['time_s']) for f in frames):,} frames, "
              f"{timings[name]:.0f} s")
    df = pd.DataFrame(all_rows)
    path = INTERIM / "6_features" / "rep_features.csv"
    if path.exists():                                   # keep the rows of datasets not run this time
        old = pd.read_csv(path, float_precision="round_trip")
        df = pd.concat([old[~old["dataset"].isin(names_ds)], df], ignore_index=True)
    df.to_csv(path, index=False)
    (INTERIM / "6_features" / "feature_names.json").write_text(
        json.dumps([describe(n) for n in names], indent=1), encoding="utf-8")
    print("report:", report(df[df.dataset.isin(names_ds)], names, jumps, timings))
    print("picture:", draw_features_check(df, names))


if __name__ == "__main__":
    main()
