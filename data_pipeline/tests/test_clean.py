"""
Tests for phase 3 (CLEAN).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_clean.py
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "prototype"))

from data_pipeline import clean as cl  # noqa: E402
from data_pipeline.recording import INTERIM, Recording, load_dataset  # noqa: E402
from data_pipeline.skeletons import COMMON_13  # noqa: E402

J = {n: i for i, n in enumerate(COMMON_13)}


def _body(n=60):
    """A standing body facing the camera (left = +x), hips at height 1, torso 0.5, arms moving."""
    p = np.zeros((n, 13, 3))
    pos = {"head": (0, 1.7, 0), "left_shoulder": (0.2, 1.5, 0), "right_shoulder": (-0.2, 1.5, 0),
           "left_elbow": (0.25, 1.2, 0), "right_elbow": (-0.25, 1.2, 0), "left_wrist": (0.3, 0.95, 0),
           "right_wrist": (-0.3, 0.95, 0), "left_hip": (0.1, 1.0, 0), "right_hip": (-0.1, 1.0, 0),
           "left_knee": (0.1, 0.55, 0.05), "right_knee": (-0.1, 0.55, 0.05),
           "left_ankle": (0.1, 0.1, 0), "right_ankle": (-0.1, 0.1, 0)}
    for name, xyz in pos.items():
        p[:, J[name]] = xyz
    p[:, J["left_wrist"], 1] += 0.3 * np.sin(np.linspace(0, 2 * np.pi, n))     # the left arm moves
    return p


def _rec(p, dataset="irds", fps=30.0, **meta):
    meta.setdefault("depth_reliable", True)
    return Recording(rec_id=f"{dataset}/x", dataset=dataset, subject=f"{dataset}_1", exercise="x",
                     skeleton="common_13", joints=p, units="m", fps=fps, segmented=True, meta=meta,
                     extra={"confidence": np.ones(p.shape[:2], dtype=np.float32)})


# ---------------------------------------------------------------- the steps
def test_one_euro_is_the_apps_filter():
    from pt_demo.filters import OneEuroFilter                  # the app's own code
    rng = np.random.default_rng(1)
    x = np.cumsum(rng.normal(0, 5, (90, 4, 2)), axis=0)       # pixels, like the app
    app = OneEuroFilter(min_cutoff=1.2, beta=0.01, d_cutoff=1.0)
    expected = np.array([app(x[i], i / 30.0) for i in range(len(x))])
    ours = cl.one_euro(x, 30.0, min_cutoff=1.2, beta=0.01, d_cutoff=1.0)
    assert np.allclose(ours, expected)


def test_one_euro_restarts_after_a_hole():
    x = np.ones((10, 1, 1)) * 5.0
    x[4] = np.nan
    x[5:] = 9.0
    y = cl.one_euro(x, 30.0, **cl.ONE_EURO)
    assert np.isnan(y[4]).all() and y[5, 0, 0] == 9.0         # starts again from the new value


def test_spikes_removed_but_real_movement_kept():
    t = np.arange(40) / 30.0
    p = np.zeros((40, 2, 3))
    p[:, 1, 0] = np.linspace(0, 2, 40)                        # joint 1: a fast smooth movement (kept)
    p[10, 0, 1] = 1.0                                         # joint 0: 1-frame glitch
    p[20:23, 0, 1] = 1.0                                      # joint 0: 3-frame glitch
    p[30, 0] = np.nan                                         # a hole ...
    p[31, 0, 1] = 1.0                                         # ... right next to a glitch
    out, removed = cl.remove_spikes(p, t, limit=0.25)
    assert np.isnan(out[[10, 20, 21, 22, 31], 0]).all() and removed == 5
    assert np.isfinite(out[:, 1]).all()


def test_turning_point_is_not_a_spike():
    t = np.arange(60) / 30.0
    p = np.zeros((60, 1, 3))
    p[:, 0, 1] = np.sin(np.linspace(0, 2 * np.pi, 60))       # up and down: smooth peaks
    assert cl.remove_spikes(p, t, limit=0.25)[1] == 0


def test_resample_uses_real_times_and_fills_only_short_holes():
    t = np.r_[0.0, 0.1, 0.2, 0.3, 0.4, 0.7, 2.0, 2.1]         # uneven, a 0.3 s and a 1.3 s gap
    p = np.zeros((len(t), 1, 3))
    p[:, 0, 0] = t                                            # x = time, easy to check
    out, t_new, filled = cl.resample(p, t, fps=30.0, max_gap=0.5)
    assert np.allclose(np.diff(t_new), 1 / 30)
    ok = np.isfinite(out[:, 0, 0])
    assert np.allclose(out[ok, 0, 0], t_new[ok])              # straight-line values in time
    in_short = (t_new > 0.4) & (t_new < 0.7)
    in_long = (t_new > 0.71) & (t_new < 1.99)
    assert ok[in_short].all() and not ok[in_long].any()       # 0.3 s filled, 1.3 s left empty
    assert not filled[t_new <= 0.4, 0].any()                  # ordinary samples are not "filled"


def test_left_right_swap_is_fixed():
    p = _body(20)
    conf = np.ones((20, 13))
    swapped = p.copy()
    for i in (5, 6, 12):                                      # MediaPipe swaps both arms in 3 frames
        swapped[i, [3, 5]], swapped[i, [4, 6]] = p[i, [4, 6]], p[i, [3, 5]]
    fixed, _, n = cl.fix_left_right_swaps(swapped, conf, min_jump=0.1)
    assert n == 3 and np.allclose(fixed, p)


def test_arms_crossing_slowly_are_not_swapped():
    p = _body(60)
    p[:, J["left_wrist"], 0] = np.linspace(0.3, -0.3, 60)     # the left hand slowly crosses to the right
    p[:, J["right_wrist"], 0] = np.linspace(-0.3, 0.3, 60)
    assert cl.fix_left_right_swaps(p, np.ones((60, 13)), min_jump=0.1)[2] == 0


def _turn(p, deg):
    """The whole body tilted by `deg` in the picture plane, around the hip centre."""
    a = np.radians(deg)
    rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    c = (p[:, [J["left_hip"]]] + p[:, [J["right_hip"]]]) / 2
    return (p - c) @ rz.T + c


def test_wrong_body_frames():
    p = _body(60)                                             # torso 0.5
    c = (p[:, [J["left_hip"]]] + p[:, [J["right_hip"]]]) / 2
    p[10:13] = _turn(p[10:13], 180)                           # fitted upside down
    p[20:23] = c[20:23] + 0.4 * (p[20:23] - c[20:23])         # jumped to a small chair
    p[30] = c[30] + 2.0 * (p[30] - c[30])                     # someone walking past, near the camera
    assert set(np.flatnonzero(cl.wrong_body_frames(p, 2, usual_torso=0.5))) == {10, 11, 12, 20, 21, 22, 30}
    assert set(np.flatnonzero(cl.wrong_body_frames(p, 2))) == {10, 11, 12}   # no size check without usual torso


def test_lying_down_is_not_a_wrong_body():
    for deg in (90, -100, 115):                               # lying, or bent far forward
        assert not cl.wrong_body_frames(_turn(_body(10), deg), 3).any()
    assert cl.wrong_body_frames(_turn(_body(10), 130), 3).all()


def test_many_wrong_body_frames_make_the_recording_unusable():
    few, many = _body(60), _body(60)
    few[10:13] = _turn(few[10:13], 180)                       # 5 % of the frames: removed, still usable
    many[10:30] = _turn(many[10:30], 180)                     # 33 %: not trusted
    a = cl.clean_recording(_rec(few, depth_reliable=False), cl.Log("t"), usual_torso=0.5)[0][0].meta
    b = cl.clean_recording(_rec(many, depth_reliable=False), cl.Log("t"), usual_torso=0.5)[0][0].meta
    assert a["usable"] and a["cleaned"]["wrong_body_frames"] == 3 and "wrong_body" not in a["quality_flags"]
    assert not b["usable"] and "wrong_body" in b["quality_flags"]


def test_usual_torso_per_person_and_exercise():
    recs = [_rec(_body(20) * s) for s in (1.0, 1.04, 0.4)]   # torsos 0.5, 0.52 and 0.2 (followed a chair)
    assert abs(cl.usual_torsos(recs)[("irds_1", "x")] - 0.5) < 1e-6


def test_face_forward_and_side_views():
    p = _body(10)
    a = np.radians(40)                                        # the person stands turned by 40 degrees
    ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    turned, yaw = cl.face_forward(p @ ry.T)
    hip = turned[0, J["left_hip"]] - turned[0, J["right_hip"]]
    assert abs(hip[2]) < 1e-9 and hip[0] > 0 and abs(abs(yaw) - 40) < 1e-6
    v = cl.views(turned, "left")
    assert set(v) == {"front", "side_left"}
    assert np.allclose(v["side_left"][..., 0], -turned[..., 2]) and np.allclose(v["front"], turned[..., :2])
    assert set(cl.views(turned, "right")) == {"front", "side_right"}


def test_clean_recording_gives_2d_views_centred_and_scaled():
    p = _body(60)
    p[10, J["left_knee"]] += (0, 0.8, 0)                      # a Kinect glitch
    outs, st = cl.clean_recording(_rec(p, side="left"), cl.Log("t"))
    assert [o.meta["view"] for o in outs] == ["front", "side_left"]
    o = outs[0]
    assert o.joints.shape[1:] == (13, 2) and o.units == "torso" and o.fps == 30.0 and st["spikes_removed"] >= 1
    torso = np.linalg.norm((o.joints[:, 1] + o.joints[:, 2]) / 2 - (o.joints[:, 7] + o.joints[:, 8]) / 2, axis=1)
    assert abs(np.median(torso) - 1) < 1e-6                     # 1 = torso length
    assert np.allclose(np.median((o.joints[:, 7] + o.joints[:, 8]) / 2, axis=0), 0, atol=1e-6)   # hips centred
    assert o.meta["usable"] and o.subject == "irds_1" and o.rec_id.endswith("@front")


def test_flags():
    short = cl.clean_recording(_rec(_body(10)), cl.Log("t"))[0][0]
    assert "too_short" in short.meta["quality_flags"] and not short.meta["usable"]
    excluded = cl.clean_recording(_rec(_body(60), exclude_reason="stopped"), cl.Log("t"))[0][0]
    assert "excluded_by_authors" in excluded.meta["quality_flags"]


# ---------------------------------------------------------------- real data (skipped if phase 3 not run)
def test_real_clean_data():
    path = INTERIM / "3_clean"
    if (path / "uiprmd" / "recordings.pkl").exists():
        r = next(x for x in load_dataset("uiprmd", "3_clean") if x.rec_id.endswith("m01_s01_e01@front"))
        assert np.isfinite(r.joints).all() and r.fps == 30.0
        torso = np.linalg.norm((r.joints[:, 1] + r.joints[:, 2]) / 2 - (r.joints[:, 7] + r.joints[:, 8]) / 2, axis=1)
        assert 0.8 < np.median(torso) < 1.1                   # front view of a 3D torso: about 1
    if (path / "keraal" / "recordings.pkl").exists():
        recs = load_dataset("keraal", "3_clean")
        assert sum(r.meta["cleaned"]["swaps_fixed"] for r in recs) > 0
        assert all(r.joints.shape[2] == 2 and r.fps == 30.0 for r in recs[:20])
        chair = [r for r in recs if r.rec_id.startswith("keraal/G3-CTK-P1T3-Unknown-E3B3-1@")]
        assert not chair or "wrong_body" in chair[0].meta["quality_flags"]      # MediaPipe followed a chair
    if (path / "mobiphysio" / "recordings.pkl").exists():
        lying = [r for r in load_dataset("mobiphysio", "3_clean") if r.rec_id.startswith("mobiphysio/E07_P02")]
        assert lying and lying[0].meta["cleaned"]["wrong_body_frames"] == 0   # lying down is a real body


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
