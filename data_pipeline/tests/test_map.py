"""
Tests for phase 2 (MAP).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_map.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from data_pipeline import map as mp  # noqa: E402
from data_pipeline.recording import INTERIM, Recording, load_dataset  # noqa: E402
from data_pipeline.skeletons import COMMON_13, SKELETONS, TO_COMMON_13  # noqa: E402

J = {n: i for i, n in enumerate(COMMON_13)}


def _rec(dataset, skeleton, joints, units="m", **meta):
    return Recording(rec_id=f"{dataset}/x", dataset=dataset, subject=f"{dataset}_1", exercise=meta.pop("exercise", "x"),
                     skeleton=skeleton, joints=joints, units=units, fps=30.0, segmented=True, meta=meta)


def test_axes_are_rotations_never_mirrors():
    for ds, signs in mp.AXES.items():
        assert np.prod(signs) == 1, f"{ds}: {signs} would mirror the body (left <-> right)"


def test_every_mapping_has_13_existing_joints_in_common_order():
    for skel, names in TO_COMMON_13.items():
        assert len(names) == 13 and all(n in SKELETONS[skel] for n in names), skel
    # common order = MediaPipe indices 0, 11-16, 23-28, so the app can take them directly
    mp33 = SKELETONS["mediapipe_33"]
    assert [mp33.index(n) for n in TO_COMMON_13["mediapipe_33"]] == [0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]


def _kinect_person_facing_sensor():
    """A Kinect-space person standing 2 m from the sensor, facing it (left = -x, toes = -z)."""
    names = SKELETONS["kinect_v2_25"]
    p = np.zeros((2, 25, 3))
    pos = {"Head": (0, 1.6, 2), "ShoulderLeft": (-0.2, 1.4, 2), "ShoulderRight": (0.2, 1.4, 2),
           "HipLeft": (-0.1, 0.9, 2), "HipRight": (0.1, 0.9, 2), "AnkleLeft": (-0.1, 0.1, 2),
           "AnkleRight": (0.1, 0.1, 2), "FootLeft": (-0.1, 0.05, 1.85), "FootRight": (0.1, 0.05, 1.85)}
    for n, xyz in pos.items():
        p[:, names.index(n)] = xyz
    return p


def test_kinect_person_ends_up_facing_the_camera_with_left_on_image_right():
    rec = _rec("irds", "kinect_v2_25", _kinect_person_facing_sensor(), tracking=None)
    m = mp.map_recording(rec)
    assert m.skeleton == "common_13" and m.joints.shape == (2, 13, 3)
    assert m.joints[0, J["left_shoulder"], 0] > m.joints[0, J["right_shoulder"], 0]   # left on image right
    assert m.joints[0, J["head"], 1] > m.joints[0, J["left_hip"], 1]                  # head above hips
    assert mp.facing_share(m) == 1.0 and mp.mirror_test(rec) == 1.0


def test_mirror_image_is_detected():
    p = _kinect_person_facing_sensor()
    p[..., 0] *= -1                                       # mirror the body (left/right labels now wrong)
    assert mp.mirror_test(_rec("irds", "kinect_v2_25", p)) == 0.0


def test_mediapipe_units_and_aspect():
    p = np.full((1, 33, 3), np.nan)
    p[0, :, :] = [0.5, 0.5, 0.0]
    p[0, 11] = [0.6, 0.3, 0.0]                            # left shoulder: right part of the image, high
    rec = _rec("keraal", "mediapipe_33", p, units="normalized", width=640, height=480)
    m = mp.map_recording(rec)
    assert m.units == "image_heights"
    assert np.isclose(m.joints[0, J["left_shoulder"], 0], 0.6 * 640 / 480)    # x scaled to image heights
    assert np.isclose(m.joints[0, J["left_shoulder"], 1], -0.3)               # y flipped to point up


def test_confidence_from_kinect_tracking_and_nan():
    p = _kinect_person_facing_sensor()
    p[1, SKELETONS["kinect_v2_25"].index("WristLeft")] = np.nan
    track = np.full((2, 25), 2)
    track[0, SKELETONS["kinect_v2_25"].index("ElbowLeft")] = 1
    rec = _rec("kimore", "kinect_v2_25", p)
    rec.extra["tracking"] = track
    c = mp.map_recording(rec).extra["confidence"]
    assert c[0, J["left_elbow"]] == 0.5 and c[0, J["head"]] == 1.0 and c[1, J["left_wrist"]] == 0.0


def test_stated_side():
    common = np.zeros((2, 13, 3))
    assert mp.stated_side(_rec("irds", "common_13", common, exercise="elbow_flexion_left")) == ("left", "arm")
    assert mp.stated_side(_rec("irds", "common_13", common, exercise="side_tap_right")) == ("right", "leg")
    assert mp.stated_side(_rec("execheck", "common_13", common, exercise="squat", mirrored=False)) is None
    assert mp.stated_side(_rec("execheck", "common_13", common, exercise="hip_abduction", mirrored=True)) == ("right", "leg")


# ---------------------------------------------------------------- real data (skipped if phase 2 not run)
def test_real_mapped_data_passes_the_checks():
    for ds in ("uiprmd", "irds", "execheck", "kimore"):
        if not (INTERIM / "2_mapped" / ds / "recordings.pkl").exists():
            continue
        recs = load_dataset(ds, "2_mapped")[:300]
        sides = [r.meta["side_test"] for r in recs if r.meta.get("side_test") is not None]
        mirror = [r.meta["mirror_test"] for r in recs if r.meta.get("mirror_test") is not None]
        assert np.mean(mirror) > 0.95, ds
        if sides:
            assert np.mean(sides) > 0.9, f"{ds}: side test only {np.mean(sides):.0%}"
        for r in recs[:20]:
            assert r.skeleton == "common_13" and r.joints.shape[1:] == (13, 3)
            assert r.extra["confidence"].shape == r.joints.shape[:2]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
