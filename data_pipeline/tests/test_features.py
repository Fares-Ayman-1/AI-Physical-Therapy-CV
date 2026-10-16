"""
Tests for phase 6 (FEATURES).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_features.py
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "prototype"))

from data_pipeline import features as ft  # noqa: E402
from data_pipeline.recording import INTERIM, load_dataset  # noqa: E402
from data_pipeline.skeletons import COMMON_13  # noqa: E402

J = {n: i for i, n in enumerate(COMMON_13)}


def _pose(n=30):
    """A person facing the camera in torso units (y up): arms down, legs straight."""
    p = np.zeros((n, 13, 2))
    pos = {"head": (0, 1.4), "left_shoulder": (0.4, 1), "right_shoulder": (-0.4, 1), "left_elbow": (0.45, 0.5),
           "right_elbow": (-0.45, 0.5), "left_wrist": (0.5, 0), "right_wrist": (-0.5, 0), "left_hip": (0.2, 0),
           "right_hip": (-0.2, 0), "left_knee": (0.2, -1), "right_knee": (-0.2, -1), "left_ankle": (0.2, -2),
           "right_ankle": (-0.2, -2)}
    for name, xy in pos.items():
        p[:, J[name]] = xy
    return p


def _ref(p):
    """Real limb lengths for a made-up 2D pose (as for a video: its longest 2D lengths)."""
    return ft.reference_from_points(p, from_3d=False)


# ---------------------------------------------------------------- the app's formulas
def test_joint_angles_equal_the_apps_function():
    from pt_demo.geometry import joint_angle                       # the app's own code
    rng = np.random.default_rng(3)
    a, b, c = (rng.normal(0, 1, (200, 2)) for _ in range(3))
    c[:5] = b[:5]                                                  # an arm of length 0: NaN in both
    ours = ft.joint_angles(a, b, c)
    app = np.array([joint_angle(a[i], b[i], c[i]) for i in range(200)])
    assert np.allclose(ours, app, equal_nan=True) and np.isnan(ours[:5]).all()


def test_trunk_tilt_equals_the_apps_function_with_y_flipped():
    from pt_demo.geometry import tilt_from_vertical as app_tilt
    rng = np.random.default_rng(4)
    bottom, top = rng.normal(0, 1, (100, 2)), rng.normal(0, 1, (100, 2))
    flip = np.array([1.0, -1.0])                                   # the app's image y points down, ours up
    app = np.array([app_tilt(bottom[i] * flip, top[i] * flip) for i in range(100)])
    assert np.allclose(ft.tilt_from_vertical(bottom, top), app)


def test_known_angles():
    p = _pose()
    names, f = ft.frame_features(p, _ref(p))
    col = lambda n: f[:, names.index(n)]
    assert np.allclose(col("knee_left"), 180) and np.allclose(col("trunk_tilt_mid"), 0)
    p[:, J["left_elbow"]], p[:, J["left_wrist"]] = (0.4, 0.5), (0.9, 0.5)   # upper arm down, forearm out: 90 deg
    names, f = ft.frame_features(p, _ref(_pose()))
    assert abs(f[0, names.index("elbow_left")] - 90) < 1.0
    lean = _pose()
    lean[:, [J["left_shoulder"], J["right_shoulder"]], 0] += np.tan(np.radians(30))   # trunk 30 deg to the right
    names, f = ft.frame_features(lean, _ref(_pose()))
    assert abs(f[0, names.index("trunk_tilt_mid")] - 30) < 1e-4 and f[0, names.index("trunk_lean")] > 0


# ---------------------------------------------------------------- reliability: a limb pointing at the camera
def test_a_limb_pointing_at_the_camera_makes_its_angle_unreliable():
    ref = _ref(_pose())
    p = _pose(20)
    p[10:, J["left_wrist"]] = p[10:, J["left_elbow"]] + (0.02, 0.05)   # forearm seen end-on: looks tiny
    names, f = ft.frame_features(p, ref)
    rel = f[:, names.index("elbow_left_reliability")]
    assert (rel[:10] > 0.9).all() and (rel[10:] < ft.MIN_LIMB_RATIO).all()
    s = ft.summarize(names, f, np.arange(20) / 30.0)
    assert s["elbow_left__reliable_share"] == 0.5
    assert abs(s["elbow_left__max"] - s["elbow_left__min"]) < 1e-6   # the jumpy end-on frames are skipped


def test_unknown_limb_length_means_unknown_reliability():
    p = _pose(5)
    p[:, J["left_wrist"]] = np.nan
    names, f = ft.frame_features(p, _ref(_pose()))
    assert np.isnan(f[:, names.index("elbow_left_reliability")]).all()


# ---------------------------------------------------------------- summaries
def test_summaries_match_the_apps_kind_of_measure():
    names = ["knee_left", "knee_left_reliability"]
    t = np.arange(5) / 30.0
    x = np.array([[170, 1], [150, 1], [100, 1], [140, 1], [165, 1]], dtype=np.float32)
    s = ft.summarize(names, x, t)
    assert (s["knee_left__start"], s["knee_left__end"], s["knee_left__min"]) == (170, 165, 100)
    assert s["knee_left__range"] == 70 and s["knee_left__max_change"] == 70       # like the app's ROM
    assert s["knee_left__t_min"] == 0.5 and s["knee_left__reliable_share"] == 1.0


# ---------------------------------------------------------------- the app's camera views
def test_views_like_the_apps_camera():
    views = ft.app_camera_views()
    assert views["squat"] == "side" and views["shoulder_abduction"] == "front" and views["elbow_flexion"] == "side"
    assert ft.view_matches_app("side_left", "side") is True and ft.view_matches_app("front", "side") is False
    assert ft.view_matches_app("camera_front", "front") is True and ft.view_matches_app("camera", "front") is None
    assert ft.view_matches_app("front", None) is None


# ---------------------------------------------------------------- real data (skipped if phase 6 not run)
def test_real_features():
    path = INTERIM / "6_features" / "rep_features.csv"
    if not path.exists():
        return
    import pandas as pd
    df = pd.read_csv(path, float_precision="round_trip")
    label_words = ("correct", "score", "error", "evaluation", "annotator", "label")
    assert not [c for c in df.columns if any(w in c for w in label_words)]      # no label inside the features
    if (INTERIM / "4_reps" / "uiprmd" / "recordings.pkl").exists():
        ids = {r.rec_id for r in load_dataset("uiprmd", "4_reps")}
        assert ids == set(df[df.dataset == "uiprmd"].rec_id)                    # every sample and view
    angles = [c for c in df.columns if c.endswith(("__min", "__max")) and c.split("__")[0] in
              {f"{a}_{s}" for a in ft.ANGLES for s in ("left", "right")}]
    assert df[angles].stack().between(0, 180).all()
    shares = df[[c for c in df.columns if c.endswith("__reliable_share")]].stack()
    assert shares.between(0, 1).all()
    squat = df[(df.exercise == "deep_squat") & df.view_matches_app.eq(True)]
    if len(squat):                                     # a deep squat bends the knee far, seen from the side
        knee = squat[["knee_left__min", "knee_right__min"]].min(axis=1)
        assert knee.median() < 100 and squat.knee_left__max.median() > 150


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
