"""
Tests for phase 4 (CUT REPS).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_cut_reps.py
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from data_pipeline import cut_reps as cr  # noqa: E402
from data_pipeline.recording import INTERIM, Recording, load_dataset  # noqa: E402
from data_pipeline.skeletons import COMMON_13  # noqa: E402

J = {n: i for i, n in enumerate(COMMON_13)}
FPS = 30.0


def _bumps(heights, rep_s=2.0, rest_s=1.0, start_rest_s=1.0, end_rest_s=1.0):
    """A signal at rest (0) with one smooth bump per height, rest between them."""
    parts = [np.zeros(int(start_rest_s * FPS))]
    for h in heights:
        parts += [h * np.sin(np.linspace(0, np.pi, int(rep_s * FPS))) ** 2, np.zeros(int(rest_s * FPS))]
    parts.append(np.zeros(int(end_rest_s * FPS)))
    return np.concatenate(parts)


def _body(n, hips_y=None, wrists_y=None):
    """A standing body (torso units, hips centred); hips and wrists may move."""
    p = np.zeros((n, 13, 3))
    pos = {"head": (0, 1.4, 0), "left_shoulder": (0.4, 1, 0), "right_shoulder": (-0.4, 1, 0),
           "left_elbow": (0.5, 0.5, 0), "right_elbow": (-0.5, 0.5, 0), "left_wrist": (0.5, 0, 0),
           "right_wrist": (-0.5, 0, 0), "left_hip": (0.2, 0, 0), "right_hip": (-0.2, 0, 0),
           "left_knee": (0.2, -1, 0), "right_knee": (-0.2, -1, 0), "left_ankle": (0.2, -2, 0), "right_ankle": (-0.2, -2, 0)}
    for name, xyz in pos.items():
        p[:, J[name]] = xyz
    if hips_y is not None:                                   # the upper body goes down with the hips
        for name in ("head", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
                     "left_wrist", "right_wrist", "left_hip", "right_hip"):
            p[:, J[name], 1] += hips_y
    if wrists_y is not None:
        p[:, [J["left_wrist"], J["right_wrist"]], 1] += wrists_y[:, None]
    return p


def _views(p, dataset="kimore", exercise="squatting", base="kimore/X_Es5", usable=True):
    """What phase 3 writes: one Recording per view, same frames and times, plus the 3D points."""
    t = np.arange(len(p)) / FPS
    extra = {"time_s": t.astype(np.float32), "confidence": np.ones(p.shape[:2], np.float32),
             "filled": np.zeros(p.shape[:2], bool), "joints_3d": p.astype(np.float32)}
    meta = {"usable": usable, "quality_flags": []}
    return [Recording(rec_id=f"{base}@{v}", dataset=dataset, subject="kimore_X", exercise=exercise,
                      skeleton="common_13", joints=p[..., [0, 1]] if v == "front" else p[..., [2, 1]],
                      units="torso", fps=FPS, segmented=False, labels={"score": 40.0}, meta=dict(meta, view=v),
                      extra=dict(extra)) for v in ("front", "side_left")]


# ---------------------------------------------------------------- finding repetitions
def test_five_bumps_are_five_reps_with_rest_trimmed():
    s = _bumps([1, 1, 1, 1, 1])
    reps = cr.find_reps(s, FPS)
    assert len(reps) == 5
    for start, peak, end, _ in reps:
        assert start < peak < end
        assert s[start] <= 0.1 + 1e-9 and s[end] <= 0.1 + 1e-9   # starts and ends at rest ...
        assert s[start + 1] > 0 or s[start] > 0                   # ... right where the movement begins
    assert all(reps[i][2] < reps[i + 1][0] for i in range(4))     # no overlap; the pauses are left out


def test_small_real_reps_are_kept_but_wiggles_are_not():
    s = _bumps([1, 0.3, 1, 0.03, 1])                            # a shallow rep (30 %) and a wiggle (3 %)
    assert len(cr.find_reps(s, FPS)) == 4


def test_a_movement_that_never_comes_back_is_not_a_rep():
    s = _bumps([1, 1, 1])
    s = np.concatenate([s, np.sin(np.linspace(0, np.pi / 2, 60)) ** 2])   # the arm goes up at the end and stays
    assert len(cr.find_reps(s, FPS)) == 3
    s2 = np.concatenate([np.cos(np.linspace(0, np.pi / 2, 30)) ** 2, _bumps([1, 1], start_rest_s=0.5)])
    assert len(cr.find_reps(s2, FPS)) == 2                     # starts mid-movement: that half is not a rep


def test_squats_are_cut_by_the_hips_even_after_a_big_arm_setup():
    hips = -0.5 * _bumps([1, 1, 1, 1], start_rest_s=3)          # 4 squats ...
    wrists = np.clip((np.arange(len(hips)) - 40) / 20, 0, 1) * 1.5   # ... after the arms are raised forward
    p = _body(len(hips), hips_y=hips, wrists_y=wrists)
    s, kind = cr.movement_signal(p, "squatting", FPS)
    assert kind == "hips_down" and len(cr.find_reps(s, FPS)) == 4
    assert cr.signal_kind("standing_shoulder_extension") == "main_motion"


# ---------------------------------------------------------------- one recording, all views
def test_a_set_is_cut_at_the_same_frames_in_every_view():
    hips = -0.5 * _bumps([1, 1, 1])                             # 3 squats
    p = _body(len(hips), hips_y=hips)
    outs, st = cr.cut_recording(_views(p), cr.Log("t"))
    assert st["reps_out"] == 3 and len(outs) == 6               # 3 reps x 2 views
    front = [o for o in outs if o.rec_id.endswith("@front")]
    side = [o for o in outs if o.rec_id.endswith("@side_left")]
    assert [o.rec_id for o in front] == [f"kimore/X_Es5#r0{i}@front" for i in (1, 2, 3)]
    for f, s in zip(front, side):
        assert f.n_frames == s.n_frames and np.allclose(f.extra["time_s"], s.extra["time_s"])
        assert f.segmented and f.labels == {"score": 40.0} and f.meta["set_rec_id"] == "kimore/X_Es5"
        assert f.extra["joints_3d"].shape == (f.n_frames, 13, 3) and f.meta["usable"]
        assert f.meta["rep_start_s"] < f.meta["rep_peak_s"] < f.meta["rep_end_s"]
        assert f.meta["unit"] == "cut_rep" and f.meta["label_scope"] == "set"   # the score is the SET's
        assert f.meta["cut_reliability"] == "counts_checked" and f.meta["set_usable"]


def test_pelvis_rotation_cuts_are_uncertain_and_mobiphysio_cuts_unchecked():
    hips = -0.5 * _bumps([1, 1, 1])
    p = _body(len(hips), hips_y=hips)
    pelvis, _ = cr.cut_recording(_views(p, exercise="pelvis_rotation", base="kimore/X_Es4"), cr.Log("t"))
    assert pelvis and all(o.meta["cut_reliability"] == "uncertain" and "cut_uncertain" in o.meta["rep_flags"]
                          for o in pelvis)
    mobi, _ = cr.cut_recording(_views(p, dataset="mobiphysio", exercise="abduction", base="mobiphysio/X"), cr.Log("t"))
    assert all(o.meta["cut_reliability"] == "not_checked" for o in mobi)


def test_single_rep_files_stay_whole_and_hidden_sets_are_flagged():
    hips = -0.5 * _bumps([1, 1, 1])                             # 3 squats
    p = _body(len(hips), hips_y=hips)
    outs, st = cr.cut_recording(_views(p, dataset="irds", exercise="squat", base="irds/Y"), cr.Log("t"))
    assert len(outs) == 2 and outs[0].n_frames == len(p)        # whole file, both views
    assert "several_reps_inside" in outs[0].meta["rep_flags"] and outs[0].meta["reps_found_check"] == 3
    assert all(o.meta["unit"] == "multi_rep_file" and o.meta["label_scope"] == "file" and not o.segmented
               for o in outs)                                   # never taken for ONE repetition
    outs, _ = cr.cut_recording(_views(p, dataset="keraal", exercise="flank_stretch", base="keraal/Z"), cr.Log("t"))
    assert outs[0].meta["rep_source"] == "one_execution" and outs[0].meta["rep_flags"] == []
    assert outs[0].meta["unit"] == "execution" and outs[0].meta["label_scope"] == "execution" and outs[0].segmented


def test_a_real_single_rep_file_stays_a_rep():
    hips = -0.5 * _bumps([1])                                   # one squat
    p = _body(len(hips), hips_y=hips)
    outs, _ = cr.cut_recording(_views(p, dataset="irds", exercise="squat", base="irds/W"), cr.Log("t"))
    assert outs[0].meta["unit"] == "rep" and outs[0].meta["label_scope"] == "rep" and outs[0].segmented
    assert outs[0].meta["rep_flags"] == [] and outs[0].meta["cut_reliability"] == "not_cut"


# ---------------------------------------------------------------- real data (skipped if phase 4 not run)
def test_real_reps():
    path = INTERIM / "4_reps"
    if (path / "uiprmd" / "recordings.pkl").exists() and (INTERIM / "1_read" / "uiprmd").exists():
        recs = load_dataset("uiprmd", "4_reps")
        assert not any("_full" in r.rec_id for r in recs)      # the full sets are the answer key only
        _, df = cr.check_uiprmd(cr.uiprmd_answer_key())
        assert (df.found == df.true).mean() > 0.9 and df.matched.sum() / df.true.sum() > 0.98
    if (path / "kimore" / "recordings.pkl").exists():
        recs = [r for r in load_dataset("kimore", "4_reps") if r.rec_id.endswith("@front")]
        per_set = np.bincount(np.unique([r.meta["set_rec_id"] for r in recs], return_inverse=True)[1])
        assert 4 <= np.median(per_set) <= 6                      # the protocol: about 5 repetitions
    if (path / "mobiphysio" / "recordings.pkl").exists():
        recs = [r for r in load_dataset("mobiphysio", "4_reps") if r.meta["set_rec_id"] == "mobiphysio/E01_P01_AF_VFL_GM"]
        assert len(recs) == 8                                    # 8 arm raises (checked on the plot)
    if (path / "irds" / "recordings.pkl").exists():
        multi = [r for r in load_dataset("irds", "4_reps") if "several_reps_inside" in r.meta["rep_flags"]]
        assert multi and all(r.meta["unit"] == "multi_rep_file" and not r.segmented for r in multi)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
