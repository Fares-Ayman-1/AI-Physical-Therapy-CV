"""Phase 4 (CUT REPS): one repetition per recording - the unit the app counts and scores.

    python -m data_pipeline.cut_reps                # every dataset found in data/interim/3_clean
    python -m data_pipeline.cut_reps kimore         # only some

What happens to each dataset (input: data/interim/3_clean, one Recording per view):
  - sets (KIMORE, MobiPhysio)   cut into repetitions; all views of a recording are cut at the same times
  - single repetitions          kept whole (UI-PRMD reps, IRDS, ExeCheck). The cutter still runs on them
                                as a check and flags files that hide several repetitions
  - KERAAL                      every recording is ONE execution (hiding face: raise, hold ~10 s, lower;
                                flank stretch / torso rotation: one side, then the other) -> kept whole
  - UI-PRMD full sets           NOT written: the authors' single reps are the very same frames. They are
                                the answer key that measures the cutter (10 reps per set, exact frames)

How a set is cut:
  1. a movement signal that goes UP during every repetition: the hips going down (squats, lunges), the
     highest wrist going up (arm raises), the highest ankle going up (leg raises); for every other
     exercise the main direction of motion (PCA), oriented so the starting pose is low
  2. peaks: every peak that rises above its neighbouring valleys (its "prominence") by at least 20 % of
     what the big peaks of the recording rise, and at least 0.6 s from the next peak
  3. a peak counts only if the signal comes back down about as far as it went up (a last movement that
     never returns, or a recording that starts mid-movement, is not a repetition)
  4. a rep starts at the last moment near rest before its peak and ends at the first moment back near
     rest after it (within 10 % of its movement) - like the app's counter (prototype/pt_demo/counter.py)

Every output says what it is (meta): unit = rep | execution | cut_rep | multi_rep_file; label_scope = what
its labels belong to (rep | execution | file | set); cut_reliability = not_cut | counts_checked |
not_checked | uncertain. A single-rep file in which the check finds 2+ repetitions stays whole but becomes
unit = multi_rep_file with segmented = False, so it is never taken for one repetition.

Output (data/interim/4_reps/): <dataset>/recordings.pkl (+ index.csv, warnings.txt), stats.csv,
report.md (with the checks against known answers), skeleton_check.png and cutting_check.png.
"""
from __future__ import annotations

import argparse
import time
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from .readers.common import Log
from .recording import DATA, INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13

# ---------------------------------------------------------------- settings (measured, see the report)
MIN_PEAK_GAP_S = 0.6     # two repetitions are never closer than this
REL_PROMINENCE = 0.2     # a peak must rise at least 20 % of what the recording's big peaks rise
RETURN_RATIO = 0.5       # ... and come back down at least half as far as it went up (and the other way)
REST_SHARE = 0.1         # "near rest" = within 10 % of the movement from the valley
MIN_REP_S = 0.5          # shorter "repetitions" are noise
REST_REF_S = 0.5         # PCA signal: the first 0.5 s = the starting pose (low side of the signal)
MAX_MISSING_SHARE = 0.2  # a cut rep with shoulders/hips missing in more frames than this is not usable
# A simple signal per exercise where the movement is clear (checked against known answers: e.g. side
# lunge 80 % -> 100 % exact counts, KIMORE squat 71 % -> 84 %); every other exercise uses PCA.
SIGNALS = {
    "hips_down": {"deep_squat", "inline_lunge", "side_lunge", "squatting", "squat"},
    "wrist_up": {"standing_shoulder_abduction", "standing_shoulder_scaption", "lifting_of_the_arms",
                 "abduction", "shoulder_abduction"},
    "ankle_up": {"standing_active_straight_leg_raise", "hurdle_step"},
}
CUT_SETS = {"kimore", "mobiphysio"}
ONE_EXECUTION = {"keraal"}
# KIMORE's hand-made annotations agree poorly for this exercise (31 % exact, 61 % within 1 rep): a small
# pelvis twist that Kinect follows badly. Its reps are cut but marked, and are not valid repetitions.
UNCERTAIN = {"pelvis_rotation"}
# Where our rep COUNTS were compared with hand-made annotations (KIMORE, 72-89 % exact). The boundaries
# themselves are not verified there (the annotators' video clock differs from the skeleton clock).
COUNTS_CHECKED = {"kimore"}
HARD_FLAGS = {"many_holes"}
ANNOTATIONS = DATA / "05_KIMORE" / "rep_annotations"          # optional, never uploaded (see .gitignore)

J = {n: i for i, n in enumerate(COMMON_13)}
CORE = [J["left_shoulder"], J["right_shoulder"], J["left_hip"], J["right_hip"]]


# ---------------------------------------------------------------- the signal
def fill_gaps(p: np.ndarray) -> np.ndarray:
    """Missing values -> straight lines between the known ones (only to draw the signal; the rep's
    joints keep their holes). A coordinate that is never known becomes 0."""
    X = p.reshape(len(p), -1).astype(np.float64)
    for c in range(X.shape[1]):
        ok = np.isfinite(X[:, c])
        if ok.all():
            continue
        X[:, c] = np.interp(np.arange(len(X)), np.flatnonzero(ok), X[ok, c]) if ok.sum() > 1 else 0.0
    return X.reshape(p.shape)


def signal_kind(exercise: str) -> str:
    return next((kind for kind, names in SIGNALS.items() if exercise in names), "main_motion")


def movement_signal(p: np.ndarray, exercise: str, fps: float) -> tuple[np.ndarray, str]:
    """[frames, 13, 2 or 3] (y up) -> a 1D signal that goes UP in every repetition, and its kind."""
    p = fill_gaps(p)
    kind = signal_kind(exercise)
    hip = (p[:, J["left_hip"], 1] + p[:, J["right_hip"], 1]) / 2
    if kind == "hips_down":
        return -hip, kind
    if kind == "wrist_up":
        return p[:, [J["left_wrist"], J["right_wrist"]], 1].max(axis=1) - hip, kind
    if kind == "ankle_up":
        return p[:, [J["left_ankle"], J["right_ankle"]], 1].max(axis=1) - hip, kind
    X = p.reshape(len(p), -1)
    direction = np.linalg.svd(X - X.mean(axis=0), full_matrices=False)[2][0]   # the main direction of motion
    s = X @ direction
    s = s - np.median(s[:max(1, int(REST_REF_S * fps))])                     # the starting pose -> 0
    return (s if abs(np.percentile(s, 95)) >= abs(np.percentile(s, 5)) else -s), kind


# ---------------------------------------------------------------- the repetitions
def valleys(s: np.ndarray, peaks: np.ndarray) -> list[int]:
    """The lowest point before the first peak, between every two peaks, and after the last one."""
    edges = [0, *peaks, len(s) - 1]
    return [edges[i] + int(np.argmin(s[edges[i]:edges[i + 1] + 1])) for i in range(len(edges) - 1)]


def find_reps(s: np.ndarray, fps: float) -> list[tuple[int, int, int, float]]:
    """-> [(start, peak, end, prominence)] frame numbers of every repetition in signal s."""
    pk, props = find_peaks(s, prominence=1e-9, distance=max(1, int(MIN_PEAK_GAP_S * fps)))
    if not len(pk):
        return []
    prom = props["prominences"]
    typical = np.median(prom[prom >= 0.5 * prom.max()])                    # what the big peaks rise
    pk = pk[prom >= REL_PROMINENCE * typical]
    while len(pk):                                                          # the return rule
        v = valleys(s, pk)
        rise, drop = s[pk] - s[v[:-1]], s[pk] - s[v[1:]]
        ok = np.minimum(rise, drop) >= RETURN_RATIO * np.maximum(rise, drop)
        if ok.all():
            break
        pk = pk[ok]                                                         # valleys change: check again
    if not len(pk):
        return []
    v = valleys(s, pk)
    reps = []
    for i, k in enumerate(pk):
        lo, hi = v[i], v[i + 1]
        start = lo + int(np.flatnonzero(s[lo:k + 1] <= s[lo] + REST_SHARE * (s[k] - s[lo]))[-1])
        end = k + int(np.flatnonzero(s[k:hi + 1] <= s[hi] + REST_SHARE * (s[k] - s[hi]))[0])
        if (end - start) / fps >= MIN_REP_S:
            reps.append((start, int(k), end, float(min(s[k] - s[lo], s[k] - s[hi]))))
    return reps


def signal_of(rec: Recording) -> tuple[np.ndarray, str]:
    """The movement signal of a cleaned recording (3D points if it has them, else its 2D view)."""
    return movement_signal(rec.extra.get("joints_3d", rec.joints), rec.exercise, rec.fps)


# ---------------------------------------------------------------- one recording (all its views)
def rep_views(views: list[Recording], a: int, b: int, i: int, n: int, info: dict,
              segmented: bool = True) -> list[Recording]:
    """Frames a..b of every view -> one Recording per view. The labels are copied UNCHANGED (they still
    belong to what meta["label_scope"] says: a set's score is not this rep's score)."""
    out = []
    for v in views:
        base, view = v.rec_id.split("@")
        extra = {k: x[a:b + 1] for k, x in v.extra.items() if isinstance(x, np.ndarray) and len(x) == v.n_frames}
        out.append(Recording(
            rec_id=f"{base}#r{i:02d}@{view}", dataset=v.dataset, subject=v.subject, exercise=v.exercise,
            skeleton=v.skeleton, joints=v.joints[a:b + 1], units=v.units, fps=v.fps, segmented=segmented,
            labels=v.labels, meta=dict(v.meta, set_rec_id=base, rep_index=i, reps_in_set=n, **info), extra=extra))
    return out


def cut_recording(views: list[Recording], log: Log) -> tuple[list[Recording], dict]:
    first = views[0]
    base = first.rec_id.split("@")[0]
    s, kind = signal_of(first)
    found = find_reps(s, first.fps)
    t = first.extra["time_s"]
    set_usable = bool(first.meta.get("usable", True))
    stats = {"rec_id": base, "dataset": first.dataset, "exercise": first.exercise, "signal": kind,
             "set_usable": set_usable, "reps_found": len(found)}
    out, flags_seen = [], []
    if first.dataset in CUT_SETS:
        stats.update(source="cut", unit="cut_rep")
        if not found:
            log.warn(f"{base}: no repetition found, nothing written")
        durations = np.array([(b - a) / first.fps for a, _, b, _ in found])
        proms = np.array([p for *_, p in found])
        for i, (a, k, b, prom) in enumerate(found, 1):
            flags = []
            if prom < 0.5 * np.median(proms):
                flags.append("small_rep")
            if durations[i - 1] > 2 * np.median(durations):
                flags.append("long_rep")
            if first.exercise in UNCERTAIN:
                flags.append("cut_uncertain")
            if np.isnan(first.joints[a:b + 1][:, CORE]).any(axis=(1, 2)).mean() > MAX_MISSING_SHARE:
                flags.append("many_holes")
            flags_seen += flags
            reliability = ("uncertain" if first.exercise in UNCERTAIN else
                           "counts_checked" if first.dataset in COUNTS_CHECKED else "not_checked")
            info = {"rep_source": "cut", "unit": "cut_rep", "label_scope": "set", "cut_reliability": reliability,
                    "rep_signal": kind, "rep_start_s": round(float(t[a]), 3),
                    "rep_peak_s": round(float(t[k]), 3), "rep_end_s": round(float(t[b]), 3),
                    "rep_flags": flags, "rep_quality": ";".join(flags), "set_usable": set_usable,
                    "usable": set_usable and not (set(flags) & HARD_FLAGS)}
            out += rep_views(views, a, b, i, len(found), info)
    else:
        source = "one_execution" if first.dataset in ONE_EXECUTION else "single_rep_file"
        stats["source"] = source
        flags = []
        if source == "single_rep_file" and len(found) != 1:
            flags.append("several_reps_inside" if len(found) > 1 else "no_rep_found")
        flags_seen += flags
        multi = "several_reps_inside" in flags            # kept whole, but NOT one repetition
        unit = "execution" if source == "one_execution" else "multi_rep_file" if multi else "rep"
        info = {"rep_source": source, "unit": unit,
                "label_scope": {"execution": "execution", "multi_rep_file": "file", "rep": "rep"}[unit],
                "cut_reliability": "not_cut", "rep_signal": kind, "rep_start_s": round(float(t[0]), 3),
                "rep_peak_s": round(float(t[int(np.argmax(s))]), 3), "rep_end_s": round(float(t[-1]), 3),
                "reps_found_check": len(found), "rep_flags": flags, "rep_quality": ";".join(flags),
                "set_usable": set_usable, "usable": set_usable}
        out = rep_views(views, 0, first.n_frames - 1, 1, 1, info, segmented=not multi)
        stats["unit"] = unit
    stats.update(reps_out=len(out) // len(views), usable_reps=sum(r.meta["usable"] for r in out) // len(views),
                 flags=";".join(flags_seen))
    return out, stats


def by_recording(views: list[Recording]) -> dict[str, list[Recording]]:
    """3_clean has one Recording per view: group the views of each recording (same frames, same times)."""
    groups = defaultdict(list)
    for v in views:
        groups[v.rec_id.split("@")[0]].append(v)
    return groups


def run_dataset(name: str):
    log = Log(name)
    out, stats = [], []
    for base, views in by_recording(load_dataset(name, "3_clean")).items():
        if name == "uiprmd" and not views[0].segmented:
            continue                                      # a full set: the answer key, not training data
        reps, st = cut_recording(views, log)
        out += reps
        stats.append(st)
    save_dataset(name, out, log.items, stage="4_reps")
    return out, stats, log


# ---------------------------------------------------------------- checks against known answers
def uiprmd_answer_key() -> dict[str, list[tuple[float, float]]]:
    """UI-PRMD: each authors' single rep is an exact piece of the full set (checked: difference 0.0).
    Find where each one starts -> {set rec_id: [(start_s, end_s), ...]} (10 per set)."""
    raw = load_dataset("uiprmd", "1_read")
    reps = defaultdict(list)
    for r in raw:
        if r.segmented:
            reps[(r.subject, r.exercise, r.labels.get("correct"))].append(r)
    key = {}
    for full in (r for r in raw if not r.segmented):
        X = full.joints.reshape(full.n_frames, -1)
        spans = []
        for r in reps[(full.subject, full.exercise, full.labels.get("correct"))]:
            i = int(np.argmin(np.nanmax(np.abs(X - r.joints.reshape(r.n_frames, -1)[0]), axis=1)))
            spans.append((i / full.fps, (i + r.n_frames) / full.fps))
        key[full.rec_id] = sorted(spans)
    return key


def check_uiprmd(key: dict) -> tuple[list[str], pd.DataFrame]:
    rows = []
    for base, views in by_recording(load_dataset("uiprmd", "3_clean")).items():
        if views[0].segmented or base not in key:
            continue
        r, truth = views[0], key[base]
        t = r.extra["time_s"]
        s, kind = signal_of(r)
        found = find_reps(s, r.fps)
        hit = {j for _, k, _, _ in found for j, (a, b) in enumerate(truth) if a <= t[k] < b}
        offsets = [(t[a] - truth[j][0], t[b] - truth[j][1]) for a, k, b, _ in found
                   for j, (ta, tb) in enumerate(truth) if ta <= t[k] < tb]
        rows.append({"exercise": r.exercise, "signal": kind, "true": len(truth), "found": len(found),
                     "matched": len(hit), "extra": len(found) - len(hit),
                     "start_off": np.median([o[0] for o in offsets]) if offsets else np.nan,
                     "end_off": np.median([o[1] for o in offsets]) if offsets else np.nan})
    df = pd.DataFrame(rows)
    g = df.groupby("exercise")
    table = pd.DataFrame({"signal": g.signal.first(), "sets": g.size(),
                          "exact count": g.apply(lambda x: f"{(x.found == x.true).mean():.0%}", include_groups=False),
                          "within 1": g.apply(lambda x: f"{((x.found - x.true).abs() <= 1).mean():.0%}", include_groups=False),
                          "reps found": g.apply(lambda x: f"{x.matched.sum() / x.true.sum():.1%}", include_groups=False),
                          "extra reps": g.extra.sum()})
    md = ["### UI-PRMD full sets vs. the authors' own cuts", "",
          f"{len(df)} sets, {int(df.true.sum())} true repetitions with exact boundaries. "
          f"**Exact count: {(df.found == df.true).mean():.1%}**, within 1 rep: "
          f"{((df.found - df.true).abs() <= 1).mean():.1%}, true reps found in the right place: "
          f"{df.matched.sum() / df.true.sum():.1%}, extra reps: {int(df.extra.sum())}.", "",
          table.to_markdown(), "",
          f"- Our reps start {df.start_off.median():+.2f} s and end {df.end_off.median():+.2f} s from the "
          "authors' (median). The authors cut back to back, so their reps include the pause between "
          "repetitions; ours start when the movement starts and end when it is back at rest, like the app.", ""]
    return md, df


def kimore_annotations() -> dict | None:
    """Hand-made rep annotations (Abedi et al. 2023, github.com/abediai/repetition-segmentation), if
    downloaded: {(person, exercise_no): (number of reps, first start s, last end s)}."""
    reps_file, map_file = ANNOTATIONS / "kimore_annotations_all_exercises.csv", ANNOTATIONS / "video_person_exercise_mapping.csv"
    if not (reps_file.exists() and map_file.exists()):
        return None
    a = pd.read_csv(reps_file)
    m = pd.read_csv(map_file)
    seconds = lambda x: sum(float(v) * f for v, f in zip(str(x).split(":"), (3600, 60, 1)))
    a["ex"] = a["Exercise"].str[-1].astype(int)          # their exercises are numbered 0-4, KIMORE's 1-5
    a["t0"], a["t1"] = a["Start"].map(seconds), a["End"].map(seconds)
    a = a.merge(m, left_on=["ex", "Video"], right_on=["ExerciseNum", "AnnotationVideoNum"])
    return {(p, ex + 1): (len(g), g.t0.min(), g.t1.max()) for (p, ex), g in a.groupby(["PersonID", "ex"])}


def check_kimore(stats: pd.DataFrame) -> list[str]:
    ann = kimore_annotations()
    if ann is None:
        return ["### KIMORE vs. hand-made annotations", "",
                f"Not checked: the annotation files are not in `{ANNOTATIONS.relative_to(DATA.parent)}`.", ""]
    rows, short = [], 0
    durations = {b: v[0].duration_s for b, v in by_recording(load_dataset("kimore", "3_clean")).items()}
    for _, st in stats[stats.dataset == "kimore"].iterrows():
        person, es = st.rec_id.split("/")[1].rsplit("_Es", 1)
        if (person, int(es)) not in ann:
            continue
        n, t0, t1 = ann[(person, int(es))]
        if durations[st.rec_id] < 0.7 * (t1 - t0):          # the skeleton file is shorter than the video
            short += 1
            continue
        rows.append({"exercise": st.exercise, "signal": st.signal, "annotated": n, "found": st.reps_found})
    df = pd.DataFrame(rows)
    g = df.groupby("exercise")
    table = pd.DataFrame({"signal": g.signal.first(), "recordings": g.size(),
                          "annotated reps (median)": g.annotated.median(), "found (median)": g.found.median(),
                          "exact count": g.apply(lambda x: f"{(x.found == x.annotated).mean():.0%}", include_groups=False),
                          "within 1": g.apply(lambda x: f"{((x.found - x.annotated).abs() <= 1).mean():.0%}", include_groups=False)})
    return ["### KIMORE vs. hand-made annotations", "",
            "Two researchers marked every repetition on the KIMORE videos (Abedi et al. 2023, "
            "github.com/abediai/repetition-segmentation; kept locally, not uploaded). Their video clock differs "
            "from the skeleton clock by up to ~10 s, so only the **counts** are compared. "
            f"{len(df)} recordings ({short} skipped: the skeleton file is much shorter than the annotated video).", "",
            table.to_markdown(), "",
            "- Trunk rotation and lateral tilt: one repetition = one side + the other side, as the annotators count.",
            "- Pelvis rotation agrees poorly, so its reps carry the flag `cut_uncertain`.", ""]


def check_single_files(stats: pd.DataFrame) -> list[str]:
    single = stats[stats.source == "single_rep_file"]
    if single.empty:
        return []
    rows = []
    for d in [x for x in ORDER if x in set(single.dataset)]:
        s = single[single.dataset == d]
        rows.append({"Dataset": TITLES[d], "Files": len(s), "Exactly 1 rep found": f"{(s.reps_found == 1).mean():.1%}",
                     "0 found": int((s.reps_found == 0).sum()), "2 or more found": int((s.reps_found > 1).sum())})
    return ["### Files that should hold one repetition", "",
            "The cutter also runs on files that already are single repetitions; it should find exactly 1.", "",
            pd.DataFrame(rows).to_markdown(index=False), "",
            "- Some IntelliRehabDS files are 10-175 s long and hold several repetitions. They are kept whole "
            "(their one label covers the whole file) but become `unit = multi_rep_file`, `segmented = False`, "
            "`label_scope = file`: they are never treated as one repetition.", ""]


# ---------------------------------------------------------------- report
def stats_markdown(df: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(df.dataset)]:
        s = df[df.dataset == d]
        flags = pd.Series([f for x in s["flags"].dropna() for f in str(x).split(";") if f]).value_counts()
        cut = s[s.source == "cut"]
        rows.append({
            "Dataset": TITLES[d], "Recordings in": len(s), "How": ", ".join(sorted(set(s.source))),
            "Reps out": int(s.reps_out.sum()), "Usable reps": int(s.usable_reps.sum()),
            "Reps per set": (f"{cut.reps_out.median():.0f} ({cut.reps_out.min()}-{cut.reps_out.max()})"
                             if len(cut) else "1"),
            "Units": ", ".join(f"{k} {v}" for k, v in s["unit"].value_counts().items()),
            "Signals": ", ".join(f"{k} {v}" for k, v in s.signal.value_counts().items()),
            "Flags": ", ".join(f"{k} {v}" for k, v in flags.items()) or "-",
        })
    return ["## Cutting", "",
            "Counts are per recording (each rep is written once per view: front + side for 3D data).", "",
            pd.DataFrame(rows).to_markdown(index=False), "",
            f"- Settings: peaks at least {MIN_PEAK_GAP_S} s apart that rise at least {REL_PROMINENCE:.0%} of the "
            f"recording's big peaks and come back down at least {RETURN_RATIO:.0%} as far; a rep runs from the last "
            f"moment within {REST_SHARE:.0%} of rest before its peak to the first one after it; reps shorter than "
            f"{MIN_REP_S} s are dropped.",
            "- Rep flags: `many_holes` (hard: shoulders/hips missing in more than "
            f"{MAX_MISSING_SHARE:.0%} of the rep) and the notes `small_rep` (less than half the set's usual size), "
            "`long_rep` (more than twice the usual duration), `cut_uncertain`, `several_reps_inside`, `no_rep_found`.",
            "- A rep is usable if its recording was usable in phase 3 and it has no hard flag.",
            "- **Units** (the table counts recordings): `rep` = the authors' single repetition, "
            "`execution` = one KERAAL execution, `cut_rep` = a repetition we cut from a set (its labels belong to "
            "the SET: `label_scope = set`), `multi_rep_file` = a file that should hold one repetition but holds "
            "several (kept whole, `label_scope = file`).",
            "- `cut_reliability`: `counts_checked` (KIMORE: counts compared with hand annotations; boundaries not "
            "verified), `uncertain` (pelvis rotation: not valid repetitions), `not_checked` (MobiPhysio: no "
            "annotations to compare with), `not_cut` (we did not cut it).",
            "- See `cutting_check.png`: the movement signal with the reps found (blue) and, for UI-PRMD, the "
            "authors' cuts (red lines).", "",
            "## Checks against known answers", ""]


def draw_cutting_check(uiprmd_key: dict | None) -> str:
    """One example per dataset/exercise kind: the signal and the reps found."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    examples = []
    for d in ("kimore", "mobiphysio"):
        if (INTERIM / "3_clean" / d / "recordings.pkl").exists():
            seen = set()
            for base, views in by_recording(load_dataset(d, "3_clean")).items():
                if views[0].exercise not in seen and views[0].meta.get("usable") and len(seen) < 5:
                    seen.add(views[0].exercise)
                    examples.append(views[0])
    if uiprmd_key:
        sets = [v[0] for b, v in by_recording(load_dataset("uiprmd", "3_clean")).items() if not v[0].segmented]
        examples += [next(r for r in sets if r.exercise == ex) for ex in ("side_lunge", "standing_shoulder_extension")]
    fig, axes = plt.subplots(len(examples), 1, figsize=(11, 1.9 * len(examples)), squeeze=False)
    for ax, r in zip(axes[:, 0], examples):
        s, kind = signal_of(r)
        t = r.extra["time_s"]
        ax.plot(t, s, color="#444444", lw=1)
        found = find_reps(s, r.fps)
        for a, k, b, _ in found:
            ax.axvspan(t[a], t[b], color="#1f6feb", alpha=0.18)
            ax.plot(t[k], s[k], "x", color="#1f6feb")
        base = r.rec_id.split("@")[0]
        if uiprmd_key and base in uiprmd_key:
            for a, b in uiprmd_key[base]:
                ax.axvline(a, color="#d1242f", lw=0.8)
        ax.set_title(f"{base} [{r.exercise}] signal: {kind}, {len(found)} reps", fontsize=8)
        ax.tick_params(labelsize=7)
    axes[-1, 0].set_xlabel("time (s)")
    fig.tight_layout()
    out = INTERIM / "4_reps" / "cutting_check.png"
    fig.savefig(out, dpi=100)
    plt.close(fig)
    return str(out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/3_clean")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "3_clean" / d / "recordings.pkl").exists()]
    all_stats, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, stats, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_stats += stats
        print(f"    {len(stats)} recordings -> {sum(s['reps_out'] for s in stats)} reps "
              f"({len(out)} with all views), {len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_stats)
    path = INTERIM / "4_reps" / "stats.csv"
    if path.exists():                                   # keep the stats of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    md = stats_markdown(df)
    key = None
    if (INTERIM / "1_read" / "uiprmd" / "recordings.pkl").exists() and (INTERIM / "3_clean" / "uiprmd").exists():
        key = uiprmd_answer_key()
        md += check_uiprmd(key)[0]
    if "kimore" in set(df.dataset):
        md += check_kimore(df)
    md += check_single_files(df)
    print("report:", write_report("4_reps", "Phase 4 (CUT REPS) report", "cut_reps", timings, md))
    print("check picture:", draw_check("4_reps", "Phase 4 check (one repetition each)"))
    print("cutting picture:", draw_cutting_check(key))


if __name__ == "__main__":
    main()
