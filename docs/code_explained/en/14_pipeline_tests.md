# 14 — Data pipeline: the tests

Seven test files protect the tricky parts of phases 1 to 7. Each test is a function named `test_...`
that runs real code on an input whose answer we know and checks it with `assert`.

Two kinds of tests:
- **Made-up inputs** (always run): tiny files or arrays written inside the test — e.g. a fake annotation
  in UTF-16, a Kinect frame with a visitor, a person placed facing the sensor, a body turned upside down, a signal with five bumps.
- **Real data** (skipped if a dataset is missing): read a few real recordings and check facts we
  discovered — feet stay still in squats, no zero padding, mirror copies keep the same person, the
  KERAAL chair recording is flagged, the cutter matches the authors' UI-PRMD cuts.

```bash
python data_pipeline/tests/test_readers.py
python data_pipeline/tests/test_map.py
python data_pipeline/tests/test_clean.py
python data_pipeline/tests/test_cut_reps.py
python data_pipeline/tests/test_labels.py
python data_pipeline/tests/test_features.py
python data_pipeline/tests/test_split.py
```

---

## `tests/test_readers.py` — phase 1

**File:** [`data_pipeline/tests/test_readers.py`](../../../data_pipeline/tests/test_readers.py) — 197 lines

### Lines 1–8 — docstring

```python
"""
Tests for phase 1 (READ).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_readers.py

Part 1 uses small made-up inputs (always runs).
Part 2 reads a few real files (skipped when a dataset is not downloaded).
"""
```

- **4** — run with pytest or with plain Python. **6–7** — the two parts.

### Lines 9–20 — imports

```python
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from data_pipeline.readers import execheck, irds, keraal, kimore, mobiphysio, uiprmd  # noqa: E402
from data_pipeline.readers.common import read_table  # noqa: E402
from data_pipeline.recording import DATA  # noqa: E402
from data_pipeline.skeletons import BONES, KINECT_V2_25, SKELETONS, UIPRMD_KINECT_22  # noqa: E402
```

- **10** — `tempfile`: make temporary files for the made-up inputs.
- **15** — add the project folder (`parents[2]`: tests → data_pipeline → project) so `import data_pipeline` works.
- **17–20** — the readers and helpers under test.

### Lines 23–27 — `_tmp()`: write a temporary file

```python
def _tmp(text: str | bytes, suffix=".txt") -> Path:
    f = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    f.close()
    return Path(f.name)
```

- **24–27** — create a temporary file with the given suffix, write text (as UTF-8) or raw bytes, close it,
  return its path. `delete=False` keeps it after closing so the reader can open it.

### Lines 30–34 — `read_table` accepts commas, spaces and blank lines

```python
# ---------------------------------------------------------------- part 1: made-up inputs
def test_read_table_commas_spaces_blank_lines():
    assert read_table(_tmp("1,2,3\n4,5,6\n")).tolist() == [[1, 2, 3], [4, 5, 6]]
    assert read_table(_tmp("  1  2  3\n\n 4 5 6 \n")).tolist() == [[1, 2, 3], [4, 5, 6]]
    assert read_table(_tmp("1,2,3,\n\n4,5,6,\n")).tolist() == [[1, 2, 3], [4, 5, 6]]
```

- **32** — commas. **33** — spaces and a blank line. **34** — trailing commas and a blank line.
  All three must give the same 2×3 table.

### Lines 37–44 — the rotation order

```python
def test_euler_zxy_order():
    rz90 = uiprmd.euler_zxy(np.array([0.0, 0.0, 90.0]))
    assert np.allclose(rz90 @ [1, 0, 0], [0, 1, 0])              # z turns x into y
    # order matters: x then y differs between Rz*Rx*Ry and Rz*Ry*Rx
    r = uiprmd.euler_zxy(np.array([90.0, 90.0, 0.0]))
    rx = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    ry = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])
    assert np.allclose(r, rx @ ry) and not np.allclose(r, ry @ rx)
```

- **38–39** — a 90° turn around z turns the x direction into the y direction.
- **41–44** — with 90° around x and 90° around y, our result must equal `Rx @ Ry` and **not** `Ry @ Rx`:
  this proves the order Z·X·Y is really used.

### Lines 47–55 — forward kinematics with no rotation

```python
def test_forward_kinematics_zero_angles_adds_offsets():
    rel = np.zeros((1, 22, 3))
    rel[0, 0] = [0, 100, 0]                                       # waist (absolute)
    rel[0, 1:] = [0, 10, 0]                                       # every bone 10 cm "up"
    out = uiprmd.forward_kinematics(rel, np.zeros((1, 22, 3)))
    names = UIPRMD_KINECT_22
    assert np.allclose(out[0, names.index("Head")], [0, 140, 0])            # waist + 4 bones
    assert np.allclose(out[0, names.index("LeftHand")], [0, 160, 0])        # chest(120) + 4 bones
    assert np.allclose(out[0, names.index("RightLegToes")], [0, 140, 0])    # waist + 4 bones
```

- **48–50** — the waist at height 100; every bone "10 up".
- **51** — rebuild with all angles 0.
- **53–55** — the head is 4 bones above the waist (140); the left hand is 4 bones above the chest
  (120 + 40 = 160); the right toes are 4 bones from the waist (140). This checks every chain's parents.

### Lines 58–65 — an IntelliRehabDS line

```python
def test_irds_parse_raw_line():
    joints = ",".join(f"({n},Tracked,{i},{i + 0.5},{2.0},10,20)" for i, n in enumerate(KINECT_V2_25))
    text = f"Version0.1\n100,4,1000,{joints}\n101,4,1033,{joints}\n"
    j3, j2, track, times = irds.parse_raw(text)
    assert j3.shape == (2, 25, 3) and j2.shape == (2, 25, 2) and (track == 2).all()
    assert times.tolist() == [1000, 1033] and j3[0, 4].tolist() == [4, 4.5, 2.0]
    bad = text.replace(",10,20)", ",-∞,20)", 1)                  # Kinect writes -∞ for points off the picture
    assert np.isnan(irds.parse_raw(bad)[1][0, 0, 0])
```

- **59–60** — build two raw lines with the 25 joints in order and a header line.
- **61–63** — shapes, tracking state, times and one joint's values must be right.
- **64–65** — put `-∞` in a 2D value: it must become NaN (not crash).

### Lines 68–79 — KERAAL annotation in UTF-16 and UTF-8

```python
def test_keraal_annotation_utf16_and_utf8_give_the_same():
    xml = ('<?xml version="1.0" encoding="{enc}"?><annotation><body>'
           '<track name="Global evaluation"><el index="0" start="0" end="5">'
           '<attribute name="evaluation">Incorrect</attribute></el></track>'
           '<track name="Global error"><el index="0" start="1" end="4">'
           '<attribute name="Evaluation">SmallError</attribute><attribute name="type">Error2</attribute>'
           '<attribute name="bodyPart">Spine</attribute></el></track></body></annotation>')
    a = keraal.read_anvil(_tmp(xml.format(enc="UTF-16").encode("utf-16"), ".anvil"))
    b = keraal.read_anvil(_tmp(xml.format(enc="UTF-8").encode("utf-8"), ".anvil"))
    assert a == b and a["evaluation"] == "Incorrect"
    assert a["global_errors"][0] == {"error_type": "Error2", "body_part": "Spine", "severity": "SmallError",
                                     "start_s": 1.0, "end_s": 4.0}
```

- **69–74** — a tiny annotation XML with one evaluation and one error.
- **75–76** — save it once as UTF-16 (like annotator A) and once as UTF-8 (like annotator B), read both.
- **77–79** — both must give the **same** result, with the right evaluation and error details.

### Lines 82–86 — annotators who disagree

```python
def test_keraal_disagreement_gives_unknown():
    ann = {"A": {"evaluation": "Correct", "global_errors": [], "temporal_errors": []},
           "B": {"evaluation": "Incorrect", "global_errors": [], "temporal_errors": []}}
    lab = keraal.labels_from_annotators(ann, keraal.Log("t"), "x")
    assert lab["correct"] is None and lab["annotators_agree"] is False
```

- **83–86** — A says Correct, B says Incorrect → `correct` must be None and `annotators_agree` False.

### Lines 89–93 — ExeCheck rep boundaries

```python
def test_execheck_repseg():
    f = _tmp("video name,Frame No.\nfile:///a/ExeCheck/p3/squat_correct.mkv,10,40,75,100,140,170\n", ".csv")
    lengths = execheck.rep_lengths(f)
    assert lengths[("3", "squat", "correct", 1)] == (10, 30)
    assert lengths[("3", "squat", "correct", 5)] == (140, 30) and len(lengths) == 5
```

- **90** — a RepSeg line with 6 cut frames.
- **92–93** — rep 1 starts at 10 and lasts 30 frames; rep 5 starts at 140; there are 5 reps.

### Lines 96–103 — MobiPhysio scores

```python
def test_mobiphysio_scores_three_judges():
    csv = ("Video Name,Judges,Primary Factors,,,,Control Factors,,,Assesment Score,,,\n"
           ",,1,2,3,4,1,2,3,Total Mark,On scale of 100,Average Score,Rounding to 2 Decimal\n"
           "E01_P01_AF_VFL_GM,Dr A,1,1,0,0.9,1,1,0,4.9,70,79.52,79.52\n"
           ",Dr B,1,1,0,0.9,1,1,1,5.9,84.29,,\n,Dr C,1,1,0,0.9,1,1,1,5.9,84.29,,\n")
    s = mobiphysio.read_scores(_tmp(csv, ".csv"))
    assert s["E01_P01_AF_VFL_GM"]["score"] == 79.52 and len(s["E01_P01_AF_VFL_GM"]["judges"]) == 3
    assert "Dr A" not in str(s)                                    # judges' names are not kept
```

- **97–100** — a CSV like the real one: 2 header rows and 3 judges for one video.
- **102** — the average is 79.52 and there are 3 judges.
- **103** — the judges' **names** must not be stored anywhere (privacy).

### Lines 106–116 — KIMORE with a visitor

```python
def test_kimore_keeps_the_patient_when_two_people_are_tracked():
    def body(x, z):
        b = np.zeros((25, 4))
        b[:, 0], b[:, 2], b[:, 3] = x, z, 2
        return ",".join(f"{v:g}" for v in b.ravel())
    patient, visitor = body(0.0, 2.0), body(-1.2, 3.0)
    lines = [patient] * 20 + [visitor + "," + patient] * 5 + [visitor] * 3 + [patient] * 5
    pos, lost = kimore.read_positions(_tmp("\n\n".join(lines), ".csv"), kimore.Log("t"))
    assert pos.shape == (33, 25, 4) and lost == 3                 # 3 frames with only the visitor -> NaN
    assert np.allclose(pos[20:25, 0, [0, 2]], [0.0, 2.0])         # 2 people -> the patient is kept
    assert np.isnan(pos[25:28]).all()
```

- **107–110** — `body(x, z)`: one Kinect body (25 joints) standing at floor position (x, z).
- **111** — the patient at (0, 2), a visitor at (−1.2, 3).
- **112** — 20 frames patient only, 5 frames both (visitor first!), 3 frames visitor only, 5 patient only;
  blank lines between them like the real files.
- **113–116** — 33 frames; the 3 visitor-only frames are "lost" (NaN); when both are present, the
  **patient** is kept.

### Lines 119–122 — drawing bones use real names

```python
def test_bones_use_real_joint_names():
    for skel, bones in BONES.items():
        for a, b in bones:
            assert a in SKELETONS[skel] and b in SKELETONS[skel], (skel, a, b)
```

- **120–122** — every bone of every skeleton must name joints that exist (a typo would break the pictures).

### Lines 125–133 — helpers for the real-data tests

```python
# ---------------------------------------------------------------- part 2: real files
def _have(folder):
    return (DATA / folder / "raw").exists()


def _check(rec):
    assert rec.n_frames > 1 and rec.joints.shape[1] == len(rec.joint_names)
    assert rec.subject.startswith(rec.dataset + "_") and rec.rec_id.startswith(rec.dataset + "/")
    assert rec.labels.get("correct") in (0, 1, None)
```

- **126–127** — `_have()`: is this dataset downloaded?
- **130–133** — `_check()`: basic rules every Recording must follow (frames, joint count, ids, label values).

### Lines 136–144 — UI-PRMD: feet stay still in squats

```python
def test_real_uiprmd_feet_stay_still_in_squats():
    if not _have("01_UI-PRMD"):
        return
    recs = [r for r in uiprmd.read(limit=10) if r.exercise == "deep_squat"]
    assert recs
    for r in recs:
        _check(r)
        foot = r.joints[:, UIPRMD_KINECT_22.index("LeftFoot")]
        assert foot.std(0).sum() < 15, f"{r.rec_id}: feet move {foot.std(0).sum():.1f} cm"
```

- **139** — read 10 recordings and keep the deep squats.
- **143–144** — the left ankle's movement (standard deviation over time, summed over x, y, z) must be
  under 15 cm. With the authors' rotation order it was ~42 cm — this test guards our fix.

### Lines 147–151 — IntelliRehabDS

```python
def test_real_irds():
    if _have("02_IntelliRehabDS"):
        for r in irds.read(limit=3):
            _check(r)
            assert 25 < r.fps < 35 and r.extra["tracking"].shape == r.joints.shape[:2]
```

- **149–151** — fps near 30 and one tracking value per joint and frame.

### Lines 154–164 — KERAAL

```python
def test_real_keraal_both_label_kinds():
    if not _have("03_KERAAL"):
        return
    recs = list(keraal.read(limit=3))
    for r in recs:
        _check(r)
        assert r.meta["width"] and "annotators" in r.labels
    g3 = (DATA / "03_KERAAL" / "raw" / "group3" / "blazepose")
    if g3.exists():
        name = sorted(g3.glob("*-E*B*-*.json"))[0].stem
        assert "E" in name.split("-")[5]
```

- **157–160** — the first recordings have a video width and the annotators' labels.
- **161–164** — group 3 file names contain an error label like `E1B2` in the 6th part.

### Lines 167–177 — ExeCheck: no padding, mirror = same person

```python
def test_real_execheck_no_padding_and_mirror_same_person():
    if not _have("04_ExeCheck"):
        return
    recs = list(execheck.read(limit=1300))
    for r in recs[:50]:
        _check(r)
        assert np.abs(r.joints[-1]).sum() > 0, f"{r.rec_id} ends with zero padding"
    by_name = {r.rec_id.split("/")[1]: r for r in recs}
    orig, mirror = by_name.get("0-squat-correct-R1"), by_name.get("m0-squat-correct-R1")
    if orig and mirror:
        assert orig.subject == mirror.subject and mirror.meta["mirrored"]
```

- **170** — read (almost) all reps.
- **171–173** — the last frame of a rep must not be all zeros (the padding was cut).
- **174–177** — `0-squat-correct-R1` and its mirror `m0-squat-correct-R1` must have the same subject, and
  the mirror must be marked as mirrored.

### Lines 180–182 — KIMORE: the last take wins

```python
def test_kimore_keeps_the_last_take():
    takes = [Path(f"JointPosition{d}.csv") for d in ("040716_110849", "040716_110734", "311215_090000")]
    assert kimore.pick_take(takes).name == "JointPosition040716_110849.csv"   # the latest date and time
```

- **181** — three made-up file names: two takes on 4 July 2016 (11:08:49 and 11:07:34) and one on
  31 December 2015. As plain text, "311215" would sort last, but it is the oldest.
- **182** — `pick_take()` must choose the latest real date and time: 4 July 2016, 11:08:49.

### Lines 185–189 — KIMORE scores

```python
def test_real_kimore_scores():
    if _have("05_KIMORE"):
        for r in kimore.read(limit=3):
            _check(r)
            assert r.labels.get("score") is not None and 25 < r.fps < 35
```

- **187–189** — a score exists and the fps is near 30.

### Lines 192–197 — run without pytest

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

- **193–197** — call every `test_` function and print PASS (same as page 03).

---

## `tests/test_map.py` — phase 2

**File:** [`data_pipeline/tests/test_map.py`](../../../data_pipeline/tests/test_map.py) — 116 lines

### Lines 1–5 — docstring

```python
"""
Tests for phase 2 (MAP).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_map.py
"""
```

- **4** — how to run it.

### Lines 6–17 — imports

```python
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from data_pipeline import map as mp  # noqa: E402
from data_pipeline.recording import INTERIM, Recording, load_dataset  # noqa: E402
from data_pipeline.skeletons import COMMON_13, SKELETONS, TO_COMMON_13  # noqa: E402

J = {n: i for i, n in enumerate(COMMON_13)}
```

- **13** — `map.py` imported as `mp` (`map` is also a built-in Python word, so a short name avoids confusion).
- **17** — joint name → column, as in map.py.

### Lines 20–22 — `_rec()`: a quick Recording for tests

```python
def _rec(dataset, skeleton, joints, units="m", **meta):
    return Recording(rec_id=f"{dataset}/x", dataset=dataset, subject=f"{dataset}_1", exercise=meta.pop("exercise", "x"),
                     skeleton=skeleton, joints=joints, units=units, fps=30.0, segmented=True, meta=meta)
```

- **21–22** — fills the required fields; extra named arguments go into `meta` (the exercise name is taken
  out of them first with `pop`).

### Lines 25–27 — rotations, never mirrors

```python
def test_axes_are_rotations_never_mirrors():
    for ds, signs in mp.AXES.items():
        assert np.prod(signs) == 1, f"{ds}: {signs} would mirror the body (left <-> right)"
```

- **26–27** — the product of each dataset's three signs must be +1 (an even number of −1s = a rotation).
  A product of −1 would be a mirror and would swap left and right.

### Lines 30–35 — the mappings

```python
def test_every_mapping_has_13_existing_joints_in_common_order():
    for skel, names in TO_COMMON_13.items():
        assert len(names) == 13 and all(n in SKELETONS[skel] for n in names), skel
    # common order = MediaPipe indices 0, 11-16, 23-28, so the app can take them directly
    mp33 = SKELETONS["mediapipe_33"]
    assert [mp33.index(n) for n in TO_COMMON_13["mediapipe_33"]] == [0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
```

- **31–32** — every mapping has 13 names that exist in its skeleton.
- **34–35** — for MediaPipe, the 13 common joints are exactly MediaPipe numbers 0, 11–16, 23–28 (so the app
  can use them directly).

### Lines 38–47 — a made-up Kinect person

```python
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
```

- **39** — a person 2 m from the Kinect, facing it: in Kinect axes the left side is at −x and the toes point
  to −z (toward the sensor).
- **42–44** — head, shoulders, hips, ankles and feet (the feet are 15 cm closer to the sensor than the ankles).
- **45–47** — put them in a 2-frame array.

### Lines 50–56 — after mapping, the Kinect person faces the camera

```python
def test_kinect_person_ends_up_facing_the_camera_with_left_on_image_right():
    rec = _rec("irds", "kinect_v2_25", _kinect_person_facing_sensor(), tracking=None)
    m = mp.map_recording(rec)
    assert m.skeleton == "common_13" and m.joints.shape == (2, 13, 3)
    assert m.joints[0, J["left_shoulder"], 0] > m.joints[0, J["right_shoulder"], 0]   # left on image right
    assert m.joints[0, J["head"], 1] > m.joints[0, J["left_hip"], 1]                  # head above hips
    assert mp.facing_share(m) == 1.0 and mp.mirror_test(rec) == 1.0
```

- **52** — map it.
- **53** — 13 joints.
- **54** — the left shoulder is on the image **right** (bigger x).
- **55** — the head is **above** the hips (y up).
- **56** — facing 100 % and the mirror test 100 %.

### Lines 59–62 — a mirror image is detected

```python
def test_mirror_image_is_detected():
    p = _kinect_person_facing_sensor()
    p[..., 0] *= -1                                       # mirror the body (left/right labels now wrong)
    assert mp.mirror_test(_rec("irds", "kinect_v2_25", p)) == 0.0
```

- **60–62** — flip the x of every point (now the labels are on the wrong side): the mirror test must give 0 %.

### Lines 65–73 — MediaPipe units and aspect

```python
def test_mediapipe_units_and_aspect():
    p = np.full((1, 33, 3), np.nan)
    p[0, :, :] = [0.5, 0.5, 0.0]
    p[0, 11] = [0.6, 0.3, 0.0]                            # left shoulder: right part of the image, high
    rec = _rec("keraal", "mediapipe_33", p, units="normalized", width=640, height=480)
    m = mp.map_recording(rec)
    assert m.units == "image_heights"
    assert np.isclose(m.joints[0, J["left_shoulder"], 0], 0.6 * 640 / 480)    # x scaled to image heights
    assert np.isclose(m.joints[0, J["left_shoulder"], 1], -0.3)               # y flipped to point up
```

- **66–68** — every point in the middle of the picture, the left shoulder at x = 0.6, y = 0.3.
- **69** — a 640×480 video.
- **72** — x becomes 0.6 × 640 / 480 = 0.8 image heights.
- **73** — y becomes −0.3 (flipped to point up).

### Lines 76–84 — confidence values

```python
def test_confidence_from_kinect_tracking_and_nan():
    p = _kinect_person_facing_sensor()
    p[1, SKELETONS["kinect_v2_25"].index("WristLeft")] = np.nan
    track = np.full((2, 25), 2)
    track[0, SKELETONS["kinect_v2_25"].index("ElbowLeft")] = 1
    rec = _rec("kimore", "kinect_v2_25", p)
    rec.extra["tracking"] = track
    c = mp.map_recording(rec).extra["confidence"]
    assert c[0, J["left_elbow"]] == 0.5 and c[0, J["head"]] == 1.0 and c[1, J["left_wrist"]] == 0.0
```

- **78** — the left wrist missing in frame 1.
- **79–80** — all joints tracked (2), the left elbow only inferred (1) in frame 0.
- **83–84** — inferred → 0.5, tracked → 1.0, missing → 0.0.

### Lines 87–92 — which side should move

```python
def test_stated_side():
    common = np.zeros((2, 13, 3))
    assert mp.stated_side(_rec("irds", "common_13", common, exercise="elbow_flexion_left")) == ("left", "arm")
    assert mp.stated_side(_rec("irds", "common_13", common, exercise="side_tap_right")) == ("right", "leg")
    assert mp.stated_side(_rec("execheck", "common_13", common, exercise="squat", mirrored=False)) is None
    assert mp.stated_side(_rec("execheck", "common_13", common, exercise="hip_abduction", mirrored=True)) == ("right", "leg")
```

- **89–92** — `elbow_flexion_left` → left arm; `side_tap_right` → right leg; an ExeCheck squat → no side
  (both legs); an ExeCheck mirrored hip abduction → right leg.

### Lines 95–108 — the real mapped data passes the checks

```python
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
```

- **97–100** — for the 4 Kinect datasets that phase 2 has mapped: load up to 300 recordings.
- **101–105** — the mirror test must be above 95 % and the side test above 90 % (before our fixes IRDS was
  at 2.5 % — this test would have failed).
- **106–108** — 13 joints with 3 values, and one confidence value per joint and frame.

### Lines 111–116 — run without pytest

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

- **112–116** — call every `test_` function and print PASS.

---

## `tests/test_clean.py` — phase 3

**File:** [`data_pipeline/tests/test_clean.py`](../../../data_pipeline/tests/test_clean.py) — 209 lines

### Lines 1–5 — docstring

```python
"""
Tests for phase 3 (CLEAN).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_clean.py
"""
```

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–19 — imports

```python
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
```

- **11–12** — the project folder, put first on Python's search path so `data_pipeline` can be imported.
- **13** — the `prototype/` folder too, so the test can import **the app's own** One-Euro filter.
- **15** — `clean.py` imported as `cl`.
- **16–17** — the Recording tools and the 13 joint names.
- **19** — joint name → column.

### Lines 22–33 — `_body()`: a made-up person

```python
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
```

- **24** — `n` frames of 13 joints, all zeros at first.
- **25–29** — a person standing and facing the camera (left = +x). The hips are at height 1 and the
  shoulders at 1.5, so the torso is exactly **0.5** long. The knees are 5 cm forward.
- **30–31** — put every joint in every frame.
- **32** — the left wrist moves up and down (one sine wave), so the body is not frozen.
- **33** — the array `[n, 13, 3]`.

### Lines 36–40 — `_rec()`: wrap it in a Recording

```python
def _rec(p, dataset="irds", fps=30.0, **meta):
    meta.setdefault("depth_reliable", True)
    return Recording(rec_id=f"{dataset}/x", dataset=dataset, subject=f"{dataset}_1", exercise="x",
                     skeleton="common_13", joints=p, units="m", fps=fps, segmented=True, meta=meta,
                     extra={"confidence": np.ones(p.shape[:2], dtype=np.float32)})
```

- **36** — `**meta` collects any extra named arguments (e.g. `side="left"`) into a dictionary.
- **37** — 3D (Kinect-like) unless the test says `depth_reliable=False` (video).
- **38–40** — a Recording with person `irds_1` and exercise `x`, in metres, at 30 fps, with confidence 1
  everywhere.

### Lines 43–51 — the One-Euro filter equals the app's

```python
# ---------------------------------------------------------------- the steps
def test_one_euro_is_the_apps_filter():
    from pt_demo.filters import OneEuroFilter                  # the app's own code
    rng = np.random.default_rng(1)
    x = np.cumsum(rng.normal(0, 5, (90, 4, 2)), axis=0)       # pixels, like the app
    app = OneEuroFilter(min_cutoff=1.2, beta=0.01, d_cutoff=1.0)
    expected = np.array([app(x[i], i / 30.0) for i in range(len(x))])
    ours = cl.one_euro(x, 30.0, min_cutoff=1.2, beta=0.01, d_cutoff=1.0)
    assert np.allclose(ours, expected)
```

- **45** — import the app's real filter class (`prototype/pt_demo/filters.py`).
- **46–47** — a random walk in pixels (90 frames, 4 points, x and y), like a moving body in the app.
- **48–49** — the app's filter, fed one frame at a time with times 0, 1/30, 2/30…
- **50** — our filter on the whole array at once, with the same settings.
- **51** — the numbers must be the same. This proves `one_euro()` copies the app correctly.

### Lines 54–59 — the filter restarts after a hole

```python
def test_one_euro_restarts_after_a_hole():
    x = np.ones((10, 1, 1)) * 5.0
    x[4] = np.nan
    x[5:] = 9.0
    y = cl.one_euro(x, 30.0, **cl.ONE_EURO)
    assert np.isnan(y[4]).all() and y[5, 0, 0] == 9.0         # starts again from the new value
```

- **55–57** — value 5, a missing frame, then value 9.
- **58–59** — the missing frame stays missing, and the filter starts again **at 9**. It doesn't slide
  slowly from 5 to 9 across the hole, which would invent a movement.

### Lines 62–72 — spikes are removed, real movement is kept

```python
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
```

- **65** — joint 1 moves fast and smoothly from 0 to 2 (must be kept).
- **66** — joint 0 jumps up for 1 frame.
- **67** — joint 0 jumps up for 3 frames.
- **68–69** — a missing frame, and a glitch right after it.
- **70–71** — all 5 glitch samples must be removed, including the one next to the hole.
- **72** — the fast movement keeps all its values.

### Lines 75–79 — a turning point is not a spike

```python
def test_turning_point_is_not_a_spike():
    t = np.arange(60) / 30.0
    p = np.zeros((60, 1, 3))
    p[:, 0, 1] = np.sin(np.linspace(0, 2 * np.pi, 60))       # up and down: smooth peaks
    assert cl.remove_spikes(p, t, limit=0.25)[1] == 0
```

- **78–79** — a smooth up-and-down movement: the top of the wave must not be taken for a spike.

### Lines 82–93 — resampling uses the real times and fills only short holes

```python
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
```

- **83** — uneven real times, with a 0.3 s hole (0.4 → 0.7) and a 1.3 s hole (0.7 → 2.0).
- **85** — x = the time itself, so the right answer after resampling is easy: x must equal the new time.
- **87** — the new times are exactly 1/30 s apart.
- **88–89** — every value that exists lies on the straight line (x = time).
- **90–92** — the 0.3 s hole is filled; the 1.3 s hole stays empty.
- **93** — before 0.4 s the samples are real neighbours, so nothing there is marked "filled".

### Lines 96–103 — a left/right swap is fixed

```python
def test_left_right_swap_is_fixed():
    p = _body(20)
    conf = np.ones((20, 13))
    swapped = p.copy()
    for i in (5, 6, 12):                                      # MediaPipe swaps both arms in 3 frames
        swapped[i, [3, 5]], swapped[i, [4, 6]] = p[i, [4, 6]], p[i, [3, 5]]
    fixed, _, n = cl.fix_left_right_swaps(swapped, conf, min_jump=0.1)
    assert n == 3 and np.allclose(fixed, p)
```

- **100–101** — in frames 5, 6 and 12 the left arm (columns 3, 5) and the right arm (4, 6) trade places,
  like MediaPipe does.
- **102–103** — exactly 3 swaps are fixed, and the result equals the original body.

### Lines 106–110 — arms crossing slowly are not "fixed"

```python
def test_arms_crossing_slowly_are_not_swapped():
    p = _body(60)
    p[:, J["left_wrist"], 0] = np.linspace(0.3, -0.3, 60)     # the left hand slowly crosses to the right
    p[:, J["right_wrist"], 0] = np.linspace(-0.3, 0.3, 60)
    assert cl.fix_left_right_swaps(p, np.ones((60, 13)), min_jump=0.1)[2] == 0
```

- **108–109** — the left hand moves slowly to the right side and the right hand to the left (a real
  movement).
- **110** — no swap: each frame moves only a little, so `keep` never becomes a big jump.

### Lines 113–118 — `_turn()`: tilt the whole body

```python
def _turn(p, deg):
    """The whole body tilted by `deg` in the picture plane, around the hip centre."""
    a = np.radians(deg)
    rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    c = (p[:, [J["left_hip"]]] + p[:, [J["right_hip"]]]) / 2
    return (p - c) @ rz.T + c
```

- **115–116** — a rotation matrix around the z axis (in the picture plane).
- **117** — the middle of the hips in every frame (`[J[...]]` with brackets keeps the joint axis, so
  the shapes fit).
- **118** — move the hips to 0, rotate, and move back. 180° = upside down; 90° = lying down.

### Lines 121–128 — wrong-body frames are found

```python
def test_wrong_body_frames():
    p = _body(60)                                             # torso 0.5
    c = (p[:, [J["left_hip"]]] + p[:, [J["right_hip"]]]) / 2
    p[10:13] = _turn(p[10:13], 180)                           # fitted upside down
    p[20:23] = c[20:23] + 0.4 * (p[20:23] - c[20:23])         # jumped to a small chair
    p[30] = c[30] + 2.0 * (p[30] - c[30])                     # someone walking past, near the camera
    assert set(np.flatnonzero(cl.wrong_body_frames(p, 2, usual_torso=0.5))) == {10, 11, 12, 20, 21, 22, 30}
    assert set(np.flatnonzero(cl.wrong_body_frames(p, 2))) == {10, 11, 12}   # no size check without usual torso
```

- **124** — frames 10–12: upside down.
- **125** — frames 20–22: shrunk to 0.4 × around the hips (the torso is now 0.2 = like a chair fit).
- **126** — frame 30: 2 × bigger (someone walking past close to the camera).
- **127** — with the usual torso (0.5) given, exactly these 7 frames are found.
- **128** — without it (3D data), only the upside-down frames are found: the size test is off.

### Lines 131–134 — lying down is a real body

```python
def test_lying_down_is_not_a_wrong_body():
    for deg in (90, -100, 115):                               # lying, or bent far forward
        assert not cl.wrong_body_frames(_turn(_body(10), deg), 3).any()
    assert cl.wrong_body_frames(_turn(_body(10), 130), 3).all()
```

- **132–133** — bodies tilted 90°, −100° and 115° (lying, or bent far forward) are **not** removed.
- **134** — tilted 130° → every frame is removed (more than the 120° limit).

### Lines 137–144 — many wrong frames make the recording unusable

```python
def test_many_wrong_body_frames_make_the_recording_unusable():
    few, many = _body(60), _body(60)
    few[10:13] = _turn(few[10:13], 180)                       # 5 % of the frames: removed, still usable
    many[10:30] = _turn(many[10:30], 180)                     # 33 %: not trusted
    a = cl.clean_recording(_rec(few, depth_reliable=False), cl.Log("t"), usual_torso=0.5)[0][0].meta
    b = cl.clean_recording(_rec(many, depth_reliable=False), cl.Log("t"), usual_torso=0.5)[0][0].meta
    assert a["usable"] and a["cleaned"]["wrong_body_frames"] == 3 and "wrong_body" not in a["quality_flags"]
    assert not b["usable"] and "wrong_body" in b["quality_flags"]
```

- **139** — 3 frames of 60 (5 %) upside down.
- **140** — 20 frames of 60 (33 %) upside down.
- **141–142** — clean both as video recordings, with the usual torso 0.5.
- **143** — 5 %: the 3 frames are removed, there is no `wrong_body` flag, and the recording stays usable.
- **144** — 33 % (more than 20 %): flagged `wrong_body`, not usable.

### Lines 147–149 — the usual torso is the median over the person's recordings

```python
def test_usual_torso_per_person_and_exercise():
    recs = [_rec(_body(20) * s) for s in (1.0, 1.04, 0.4)]   # torsos 0.5, 0.52 and 0.2 (followed a chair)
    assert abs(cl.usual_torsos(recs)[("irds_1", "x")] - 0.5) < 1e-6
```

- **148** — three recordings of one person: torsos 0.5, 0.52 and 0.2 (the last one "followed a chair").
- **149** — the usual torso is the median, **0.5**. The bad recording doesn't change it.

### Lines 152–162 — turning the body to face the camera, and the views

```python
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
```

- **154–156** — turn the body by 40° around the vertical axis, then let `face_forward()` turn it back.
- **157–158** — the hip line now points to +x with no z part, and the angle found is 40°.
- **159–161** — the views are `front` and `side_left`. The side view's left–right is −z; the front view
  is x and y.
- **162** — with the right side, the view is `side_right`.

### Lines 165–175 — `clean_recording()` from start to end

```python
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
```

- **167** — a Kinect glitch: the left knee jumps 0.8 up for one frame.
- **168** — clean it (3D, working side left).
- **169** — two views come out: front and left side.
- **171** — 2D, units "torso", 30 fps, and the glitch was removed.
- **172–173** — the median torso is exactly 1.
- **174** — the hips are centred at 0.
- **175** — usable, same person, and the name ends with `@front`.

### Lines 178–182 — the flags

```python
def test_flags():
    short = cl.clean_recording(_rec(_body(10)), cl.Log("t"))[0][0]
    assert "too_short" in short.meta["quality_flags"] and not short.meta["usable"]
    excluded = cl.clean_recording(_rec(_body(60), exclude_reason="stopped"), cl.Log("t"))[0][0]
    assert "excluded_by_authors" in excluded.meta["quality_flags"]
```

- **179–180** — 10 frames = 0.33 s → `too_short`, not usable.
- **181–182** — a recording the authors excluded gets `excluded_by_authors`.

### Lines 185–201 — the real cleaned data

```python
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
```

Each block runs only if that dataset has been cleaned.
- **188–192** — UI-PRMD, person 1's first squat, front view: no missing value, 30 fps, and a torso of
  about 1. It is a bit under 1 because the front view doesn't see the torso's forward lean.
- **193–196** — KERAAL: some left/right swaps were fixed, and the views are 2D at 30 fps.
- **197–198** — the recording where MediaPipe followed a chair must be flagged `wrong_body`.
- **199–201** — MobiPhysio `E07_P02` (a person lying down for hip flexion) must lose **no** frame as an
  impossible body.

### Lines 204–209 — run without pytest

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

- **205–209** — call every `test_` function and print PASS.

## `tests/test_cut_reps.py` — phase 4

**File:** [`data_pipeline/tests/test_cut_reps.py`](../../../data_pipeline/tests/test_cut_reps.py) — 169 lines

### Lines 1–5 — docstring

```python
"""
Tests for phase 4 (CUT REPS).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_cut_reps.py
"""
```

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–19 — imports and constants

```python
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
```

- **11–12** — the project folder first on Python's search path, so `data_pipeline` can be imported.
- **14** — `cut_reps.py` imported as `cr`.
- **15–16** — the Recording tools and the 13 joint names.
- **18–19** — joint name → column, and 30 frames per second for every made-up recording.

### Lines 22–28 — `_bumps()`: a made-up movement signal

```python
def _bumps(heights, rep_s=2.0, rest_s=1.0, start_rest_s=1.0, end_rest_s=1.0):
    """A signal at rest (0) with one smooth bump per height, rest between them."""
    parts = [np.zeros(int(start_rest_s * FPS))]
    for h in heights:
        parts += [h * np.sin(np.linspace(0, np.pi, int(rep_s * FPS))) ** 2, np.zeros(int(rest_s * FPS))]
    parts.append(np.zeros(int(end_rest_s * FPS)))
    return np.concatenate(parts)
```

- **24** — start with a rest of 1 s (zeros).
- **25–26** — for every height: one smooth bump of 2 s (`sin²` goes 0 → 1 → 0 without corners), then 1 s
  of rest.
- **27–28** — a rest at the end, and everything joined into one array.
- So `_bumps([1, 1, 1])` = three equal repetitions with pauses: we know the right answer is 3.

### Lines 31–46 — `_body()`: a made-up person

```python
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
```

- **33–39** — a person standing in torso units with the hips at 0 (as after phase 3): shoulders at
  height 1, ankles at −2.
- **40–43** — if `hips_y` is given, the hips and everything above them go down and up with it (a squat).
- **44–45** — if `wrists_y` is given, both wrists move too (`[:, None]` adds the joint axis, so the same
  number is added to both wrists).

### Lines 49–58 — `_views()`: what phase 3 would write

```python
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
```

- **51–53** — the per-frame extras: times, confidence, filled marks and the 3D points.
- **54** — usable, no flags.
- **55–58** — two Recordings, the front view (x, y) and the side view (z, y), with the same frames and
  times and a score of 40: exactly the shape `cut_recording()` receives.

### Lines 61–70 — five bumps are five repetitions

```python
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
```

- **63–65** — five equal bumps → exactly 5 reps.
- **66–69** — each rep: start before the peak before the end; start and end at rest (within 10 % of the
  height of 1); the start is where the movement begins.
- **70** — the reps do not overlap: each one ends before the next starts (the pauses are left out).

### Lines 73–75 — a shallow rep counts, a wiggle does not

```python
def test_small_real_reps_are_kept_but_wiggles_are_not():
    s = _bumps([1, 0.3, 1, 0.03, 1])                            # a shallow rep (30 %) and a wiggle (3 %)
    assert len(cr.find_reps(s, FPS)) == 4
```

- **74–75** — bumps of 1, 0.3, 1, 0.03 and 1. The shallow 0.3 (30 % of the others) is a real repetition, as a
  weak patient might do; the 0.03 (3 %) is a wiggle. So **4**.

### Lines 78–83 — a movement that never comes back is not a repetition

```python
def test_a_movement_that_never_comes_back_is_not_a_rep():
    s = _bumps([1, 1, 1])
    s = np.concatenate([s, np.sin(np.linspace(0, np.pi / 2, 60)) ** 2])   # the arm goes up at the end and stays
    assert len(cr.find_reps(s, FPS)) == 3
    s2 = np.concatenate([np.cos(np.linspace(0, np.pi / 2, 30)) ** 2, _bumps([1, 1], start_rest_s=0.5)])
    assert len(cr.find_reps(s2, FPS)) == 2                     # starts mid-movement: that half is not a rep
```

- **79–81** — three reps, then the signal rises at the end and stays up (the arm goes up as the recording
  ends) → still 3.
- **82–83** — the recording starts in the middle of a movement (a fall from 1 to 0), then 2 reps → 2. The
  half movement at the start is not counted.

### Lines 86–92 — squats are cut by the hips, even after a big arm setup

```python
def test_squats_are_cut_by_the_hips_even_after_a_big_arm_setup():
    hips = -0.5 * _bumps([1, 1, 1, 1], start_rest_s=3)          # 4 squats ...
    wrists = np.clip((np.arange(len(hips)) - 40) / 20, 0, 1) * 1.5   # ... after the arms are raised forward
    p = _body(len(hips), hips_y=hips, wrists_y=wrists)
    s, kind = cr.movement_signal(p, "squatting", FPS)
    assert kind == "hips_down" and len(cr.find_reps(s, FPS)) == 4
    assert cr.signal_kind("standing_shoulder_extension") == "main_motion"
```

- **87** — 4 squats (the hips go down 0.5 torso) after 3 s of rest.
- **88** — before the squats the arms rise forward by 1.5 torso and stay up: a big movement, bigger than
  the squats.
- **89–91** — the exercise is `squatting`, so the signal is the hip height (`hips_down`), and it finds
  exactly the 4 squats. This is the KIMORE case that the generic signal got wrong.
- **92** — an exercise without a simple signal uses the generic one.

### Lines 95–110 — a set is cut at the same frames in every view

```python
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
```

- **97–99** — 3 squats in a KIMORE-like set with two views; cut it.
- **100** — 3 reps, written once per view = 6 Recordings.
- **101–103** — the names are `kimore/X_Es5#r01@front`, `#r02`, `#r03`.
- **104–108** — for each rep, the front and side pieces have the same frames and times. Each piece also:
  - is marked as one repetition, keeps the set's (unchanged) labels, and knows its set;
  - keeps its 3D points and is usable;
  - has its start before its peak, and its peak before its end.
- **109–110** — the rep says what it is:
  - unit `cut_rep`, with `label_scope = set`: the score of 40 belongs to the **set**, not to this rep;
  - KIMORE cuts are `counts_checked`;
  - the whole set was usable.

### Lines 113–120 — pelvis cuts are uncertain; MobiPhysio cuts are not checked

```python
def test_pelvis_rotation_cuts_are_uncertain_and_mobiphysio_cuts_unchecked():
    hips = -0.5 * _bumps([1, 1, 1])
    p = _body(len(hips), hips_y=hips)
    pelvis, _ = cr.cut_recording(_views(p, exercise="pelvis_rotation", base="kimore/X_Es4"), cr.Log("t"))
    assert pelvis and all(o.meta["cut_reliability"] == "uncertain" and "cut_uncertain" in o.meta["rep_flags"]
                          for o in pelvis)
    mobi, _ = cr.cut_recording(_views(p, dataset="mobiphysio", exercise="abduction", base="mobiphysio/X"), cr.Log("t"))
    assert all(o.meta["cut_reliability"] == "not_checked" for o in mobi)
```

- **114–118** — the same movement as a KIMORE pelvis rotation. Every rep must say `uncertain` and carry the
  flag `cut_uncertain`, so phase 5 never uses it as a per-rep training row.
- **119–120** — the same movement as a MobiPhysio video: `not_checked`, because there are no annotations
  to check MobiPhysio cuts against.

### Lines 123–133 — single-rep files stay whole; hidden sets are flagged

```python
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
```

- **124–128** — an IRDS file (one label, so it must stay whole) that really holds 3 squats. It stays whole (all
  its frames, both views), gets `several_reps_inside`, and the check counted 3.
- **129–130** — it becomes `multi_rep_file`, with `label_scope = file` and `segmented = False`: it is never
  taken for one repetition.
- **131–133** — the same movement as a KERAAL recording: kept whole as `one_execution`, with no flag (one
  execution may have two sides). Its unit and label scope are `execution`, and it counts as one repetition.

### Lines 136–141 — a real single-rep file stays a repetition

```python
def test_a_real_single_rep_file_stays_a_rep():
    hips = -0.5 * _bumps([1])                                   # one squat
    p = _body(len(hips), hips_y=hips)
    outs, _ = cr.cut_recording(_views(p, dataset="irds", exercise="squat", base="irds/W"), cr.Log("t"))
    assert outs[0].meta["unit"] == "rep" and outs[0].meta["label_scope"] == "rep" and outs[0].segmented
    assert outs[0].meta["rep_flags"] == [] and outs[0].meta["cut_reliability"] == "not_cut"
```

- **137–139** — an IRDS file with **one** squat.
- **140–141** — unit `rep`, `label_scope = rep`, segmented, no flag, `not_cut`: a normal single repetition.

### Lines 144–161 — the real repetitions

```python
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
```

Each block runs only if that dataset went through phase 4.
- **147–151** — UI-PRMD:
  - no full set was written (they are only the answer key);
  - against the authors' cuts, more than 90 % of the sets get the exact count and more than 98 % of the
    true reps are found.
- **152–155** — KIMORE: count the reps of each set (`np.unique(..., return_inverse=True)` gives each rep the
  number of its set, `np.bincount` counts them). The median must be 4–6, matching the protocol of about
  5 repetitions.
- **156–158** — MobiPhysio `E01_P01`: exactly the 8 arm raises seen on the plot.
- **159–161** — IRDS: every real file in which the check found several repetitions is `multi_rep_file`
  and not segmented.

### Lines 164–169 — run without pytest

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

- **165–169** — call every `test_` function and print PASS.

---

## `tests/test_labels.py` — phase 5

**File:** [`data_pipeline/tests/test_labels.py`](../../../data_pipeline/tests/test_labels.py) — 117 lines

### Lines 1–5 — docstring

```python
"""
Tests for phase 5 (LABELS).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_labels.py
"""
```

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–14 — imports

```python
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from data_pipeline import labels as lb  # noqa: E402
from data_pipeline.recording import INTERIM, load_dataset  # noqa: E402
```

- **10–11** — the project folder first on Python's search path.
- **13** — `labels.py` imported as `lb`.
- **14** — the stage folder and the loader (for the real-data test).

### Lines 17–26 — made-up KERAAL annotations

```python
def _keraal(a, b, err_a=None, err_b=None):
    """Raw labels of a doctor-annotated KERAAL recording, as phase 1 reads them (2 annotators)."""
    ann = {"A": {"evaluation": a, "global_errors": [err_a] if err_a else [], "temporal_errors": []},
           "B": {"evaluation": b, "global_errors": [err_b] if err_b else [], "temporal_errors": []}}
    return {"correct": None, "annotators_agree": a == b, "evaluations": {"A": a, "B": b},
            "error_spans": [], "annotators": ann}


def _err(etype, part):
    return {"error_type": etype, "body_part": part, "severity": "LargeError"}
```

- **17–22** — `_keraal(a, b, ...)` builds the raw labels of a doctor-annotated recording **in the same shape
  phase 1 reads them**: annotator A answered `a`, annotator B answered `b`, each with an optional worst
  error.
- **25–26** — `_err()` = one error: type, body part, severity.

### Lines 29–33 — annotators who disagree give no label, but both answers are kept

```python
# ---------------------------------------------------------------- unknown stays unknown
def test_annotators_who_disagree_give_no_label_but_both_answers_are_kept():
    out = lb.keraal_labels("keraal/G1A-RTK-R1-Brest-001", _keraal("Correct", "Incorrect"))
    assert out["correct"] is None and out["correct_status"] == lb.DISAGREEMENT
    assert (out["annotator_a"], out["annotator_b"]) == ("Correct", "Incorrect")
```

- **31–33** — A says Correct, B says Incorrect: `correct` must be empty with status `disagreement`, and
  both original answers must be in `annotator_a` / `annotator_b`.

### Lines 36–40 — "Incomplete" is its own class, not "incorrect"

```python
def test_incomplete_is_its_own_class_not_incorrect():
    both = lb.keraal_labels("keraal/G1A-ELK-R1-Brest-002", _keraal("Incomplete", "Incomplete"))
    assert both["correct"] is None and both["correct_status"] == lb.OTHER_CLASS and both["evaluation"] == "Incomplete"
    mixed = lb.keraal_labels("keraal/G1A-ELK-R1-Brest-003", _keraal("Incomplete", "Incorrect"))
    assert mixed["correct"] is None and mixed["correct_status"] == lb.DISAGREEMENT   # phase 1 said "agree, 0"
```

- **37–38** — both say Incomplete: `correct` is empty, the status is `other_class`, and the class is kept
  in `evaluation`.
- **39–40** — Incomplete + Incorrect: a **disagreement**. Phase 1 read this as "agree, incorrect"; phase 5
  must not.

### Lines 43–46 — IRDS's undocumented code stays empty

```python
def test_undocumented_irds_code_stays_empty():
    assert lb.correct_label("irds", "irds/x", {"correct": None, "correct_label_raw": "3"}) == \
        {"correct": None, "correct_source": None, "correct_status": lb.UNDOCUMENTED}
    assert lb.correct_label("irds", "irds/x", {"correct": 0, "correct_label_raw": "2"})["correct"] == 0
```

- **44–45** — raw code "3" → no label, status `undocumented`. The whole answer is compared, so no other
  field can sneak in.
- **46** — raw code "2" → 0 (incorrect), as documented.

### Lines 49–60 — KERAAL codes are decoded only where the guide is clear

```python
# ---------------------------------------------------------------- KERAAL codes: decoded only where the guide says
def test_keraal_errors_decoded_only_where_the_guide_is_clear():
    rtk = lb.keraal_labels("keraal/G1A-RTK-R1-Brest-004",
                           _keraal("Incorrect", "Incorrect", _err("Error2", "Spine"), _err("Error2", "Spine")))
    assert rtk["correct"] == 0 and rtk["error_status"] == lb.VERIFIED and rtk["error_type_raw"] == "Error2"
    assert rtk["error_meaning"] == "the torso not turned enough" and rtk["body_part_meaning"] == "spine"
    ctk = lb.keraal_labels("keraal/G1A-CTK-R1-Brest-005",
                           _keraal("Incorrect", "Incorrect", _err("Error1", "BothArms"), _err("Error1", "BothArms")))
    assert ctk["error_type_raw"] == "Error1" and ctk["error_meaning"] is None      # CTK: not in the guide
    g3 = lb.keraal_labels("keraal/G3-RTK-P1T1-Unknown-E2B3-0",
                          {"correct": 0, "error_type": "Error2", "body_part": "Bodypart3", "label_raw": "E2B3"})
    assert g3["error_type_raw"] == "Error2" and g3["error_meaning"] is None and g3["body_part_meaning"] is None
```

- **51–54** — torso rotation (RTK), both annotators name (Error2, Spine): the raw code is kept **and** the
  guide's meaning is added ("the torso not turned enough", "spine").
- **55–57** — hiding face (CTK), the same kind of agreement: the raw code is kept, but the meaning stays
  empty, because the guide does not describe CTK.
- **58–60** — group 3 (`E2B3` in the file name): the raw codes are kept, and no meaning is given for the
  error or the body part.

### Lines 63–66 — annotators naming different errors give no error label

```python
def test_annotators_naming_different_errors_give_no_error_label():
    out = lb.keraal_labels("keraal/G1A-RTK-R1-Brest-006",
                           _keraal("Incorrect", "Incorrect", _err("Error2", "Spine"), _err("Error2", "BothArms")))
    assert out["correct"] == 0 and out["error_status"] == lb.DISAGREEMENT and out["error_type_raw"] is None
```

- **64–66** — both say Incorrect (so `correct` = 0), but one blames the spine and the other both arms:
  the error is `disagreement`, and no error code is chosen.

### Lines 69–75 — set scores keep their scope

```python
# ---------------------------------------------------------------- set scores stay set scores
def test_set_scores_keep_their_scope():
    k = lb.set_score("kimore", {"correct": None, "score": 40.0, "score_po": 12.0, "score_cf": 28.0})
    assert k["score"] == 40.0 and k["score_scope"] == "set" and k["score_status"] == lb.VERIFIED
    assert k["score_max"] is None                                 # not documented in our files: not guessed
    m = lb.set_score("mobiphysio", {"correct": None, "score": None, "score_max": 100, "judges": []})
    assert m["score"] is None and m["score_status"] == lb.NOT_AVAILABLE
```

- **71–72** — a KIMORE set score of 40 stays 40, with `score_scope = set` and status `verified`.
- **73** — `score_max` stays empty: the maximum is not documented in our files, so it is not guessed.
- **74–75** — a MobiPhysio video without a score: empty, `not_available` (nothing is made up).

### Lines 78–84 — which samples may be per-rep training rows

```python
def test_which_samples_may_be_per_rep_training_rows():
    assert lb.training_use(True, "rep", lb.VERIFIED, "not_cut") == (True, True)
    assert lb.training_use(True, "multi_rep_file", lb.VERIFIED, "not_cut") == (False, False)    # IRDS multi-rep
    assert lb.training_use(True, "cut_rep", lb.NOT_AVAILABLE, "uncertain") == (False, False)  # pelvis rotation
    assert lb.training_use(True, "cut_rep", lb.NOT_AVAILABLE, "counts_checked") == (False, True)
    assert lb.training_use(True, "execution", lb.DISAGREEMENT, "not_cut") == (False, True)
    assert lb.training_use(False, "rep", lb.VERIFIED, "not_cut") == (False, False)
```

Each line is one case of `training_use()` → (labelled row?, unlabelled row?):

| Line | Case | Labelled? | Unlabelled? |
|---|---|---|---|
| **79** | a normal single rep with a verified label | yes | yes |
| **80** | an IRDS **multi-rep file** | no | no |
| **81** | a **pelvis-rotation** cut (uncertain) | no | no |
| **82** | a KIMORE cut rep (the labels belong to the set) | no | yes |
| **83** | a KERAAL execution where the annotators disagree | no | yes |
| **84** | an unusable rep | no | no |

### Lines 87–109 — the real labels

```python
# ---------------------------------------------------------------- real data (skipped if phase 5 not run)
def test_real_labels():
    if not (INTERIM / "5_labels" / "samples.csv").exists():
        return
    samples, sets = lb.read_tables()
    for d in sets.dataset.unique():                                # raw labels identical to phase 1
        n, changed = lb.raw_labels_unchanged(d, sets)
        assert n > 0 and not changed, (d, changed[:3])
    assert samples.rep_score.isna().all()                          # no repetition ever gets a score
    scored = sets[sets.dataset.isin(["kimore", "mobiphysio"]) & sets.score.notna()]
    assert len(scored) > 0 and (scored.score_scope == "set").all()
    for _, s in scored.iterrows():                                 # the set score = the raw score, unchanged
        assert json.loads(s.raw_labels)["score"] == s.score
    assert not samples[(samples.cut_reliability == "uncertain")][["use_rep_labelled", "use_rep_unlabelled"]].any().any()
    multi = samples[samples.unit == "multi_rep_file"]
    assert len(multi) > 0 and not multi.use_rep_labelled.any() and not multi.use_rep_unlabelled.any()
    assert (multi[multi.correct.notna()].correct_scope == "file").all()
    k = samples[(samples.dataset == "keraal") & (samples.correct_status == lb.DISAGREEMENT)]
    assert len(k) > 0 and k.correct.isna().all() and k.annotator_a.notna().all() and k.annotator_b.notna().all()
    raw = {i: json.loads(r) for i, r in zip(sets.set_id, sets.raw_labels)}
    for _, row in k.iterrows():                                    # both original answers, as the annotators wrote
        assert raw[row.set_id]["evaluations"] == {"A": row.annotator_a, "B": row.annotator_b}
    assert set(sets[sets.dataset == "kimore"].set_id) == {r.rec_id.split("@")[0] for r in load_dataset("kimore", "3_clean")}
```

Runs only if phase 5 has been run.
- **91** — read both tables exactly (`read_tables()`).
- **92–94** — for every dataset, the raw labels are **identical** to phase 1.
- **95** — no repetition anywhere has a score.
- **96–99** — every KIMORE / MobiPhysio score has `score_scope = set` and equals the raw score.
- **100** — no uncertain (pelvis) sample is a per-rep training row of either kind.
- **101–103** — multi-rep files exist, are never per-rep training rows, and their label's scope is `file`.
- **104–108** — every KERAAL disagreement:
  - has an empty `correct` and both annotators' answers;
  - those answers are exactly the ones in the raw labels.
- **109** — every KIMORE recording of phase 3 has a row in `sets.csv`, including the sets where no
  repetition was found.

### Lines 112–117 — run without pytest

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

- **113–117** — call every `test_` function and print PASS.

---

## `tests/test_features.py` — phase 6

**File:** [`data_pipeline/tests/test_features.py`](../../../data_pipeline/tests/test_features.py) — 141 lines

### Lines 1–5 — docstring

```python
"""
Tests for phase 6 (FEATURES).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_features.py
"""
```

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–19 — imports

```python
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
```

- **11–13** — the project folder **and** `prototype/` on Python's search path, so the tests can import the
  app's own geometry code.
- **15** — `features.py` imported as `ft`.
- **19** — joint name → column.

### Lines 22–36 — a made-up person, and its limb lengths

```python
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
```

- **24–31** — a person facing the camera, in torso units with y up: arms hanging, legs straight.
- **34–36** — `_ref(p)` = the real limb lengths of a made-up 2D pose, computed the way phase 6 does it for
  video.

### Lines 39–47 — the joint angle equals the app's

```python
# ---------------------------------------------------------------- the app's formulas
def test_joint_angles_equal_the_apps_function():
    from pt_demo.geometry import joint_angle                       # the app's own code
    rng = np.random.default_rng(3)
    a, b, c = (rng.normal(0, 1, (200, 2)) for _ in range(3))
    c[:5] = b[:5]                                                  # an arm of length 0: NaN in both
    ours = ft.joint_angles(a, b, c)
    app = np.array([joint_angle(a[i], b[i], c[i]) for i in range(200)])
    assert np.allclose(ours, app, equal_nan=True) and np.isnan(ours[:5]).all()
```

- **41** — import the app's real `joint_angle()`.
- **42–44** — 200 random triangles; in the first 5, one arm has length 0.
- **45–47** — our vectorised angles equal the app's angle on every frame (NaN included), and the
  zero-length cases are NaN.

### Lines 50–56 — the trunk tilt equals the app's, with y flipped

```python
def test_trunk_tilt_equals_the_apps_function_with_y_flipped():
    from pt_demo.geometry import tilt_from_vertical as app_tilt
    rng = np.random.default_rng(4)
    bottom, top = rng.normal(0, 1, (100, 2)), rng.normal(0, 1, (100, 2))
    flip = np.array([1.0, -1.0])                                   # the app's image y points down, ours up
    app = np.array([app_tilt(bottom[i] * flip, top[i] * flip) for i in range(100)])
    assert np.allclose(ft.tilt_from_vertical(bottom, top), app)
```

- **51** — the app's `tilt_from_vertical()`.
- **53–55** — 100 random pairs of points. The app gets them with y flipped, because its image y points
  down.
- **56** — same numbers: the flip is the only difference between the two coordinate systems.

### Lines 59–70 — known poses give known angles

```python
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
```

- **60–63** — straight legs → knee 180°, upright body → trunk tilt 0°.
- **64–66** — upper arm straight down, forearm straight out → elbow 90°.
- **67–70** — shoulders moved sideways by tan(30°) → the trunk tilts 30°, and the signed lean is positive
  (toward the image right).

### Lines 73–83 — a limb pointing at the camera makes its angle unreliable

```python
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
```

- **77** — from frame 10 the forearm is seen end-on: it looks only ~10 % of its real length.
- **79–80** — reliability above 0.9 before, below 0.4 after.
- **81–83** — the summary counts half the frames as reliable, and min = max: the jumpy end-on frames were
  left out.

### Lines 86–90 — an unknown limb means an unknown reliability

```python
def test_unknown_limb_length_means_unknown_reliability():
    p = _pose(5)
    p[:, J["left_wrist"]] = np.nan
    names, f = ft.frame_features(p, _ref(_pose()))
    assert np.isnan(f[:, names.index("elbow_left_reliability")]).all()
```

- **88–90** — no wrist at all → the elbow angle's reliability is NaN, not the other limb's value. This is
  why the code uses `np.minimum`, not `np.fmin`.

### Lines 93–101 — summaries are the app's kind of measure

```python
# ---------------------------------------------------------------- summaries
def test_summaries_match_the_apps_kind_of_measure():
    names = ["knee_left", "knee_left_reliability"]
    t = np.arange(5) / 30.0
    x = np.array([[170, 1], [150, 1], [100, 1], [140, 1], [165, 1]], dtype=np.float32)
    s = ft.summarize(names, x, t)
    assert (s["knee_left__start"], s["knee_left__end"], s["knee_left__min"]) == (170, 165, 100)
    assert s["knee_left__range"] == 70 and s["knee_left__max_change"] == 70       # like the app's ROM
    assert s["knee_left__t_min"] == 0.5 and s["knee_left__reliable_share"] == 1.0
```

- **95–98** — a knee angle going 170 → 100 → 165 over 5 frames.
- **99–101** — start 170, end 165, min 100, range 70, and `max_change` 70 (like the app's range of
  motion). The minimum happens halfway (0.5), and every frame is reliable.

### Lines 104–110 — views like the app's camera

```python
# ---------------------------------------------------------------- the app's camera views
def test_views_like_the_apps_camera():
    views = ft.app_camera_views()
    assert views["squat"] == "side" and views["shoulder_abduction"] == "front" and views["elbow_flexion"] == "side"
    assert ft.view_matches_app("side_left", "side") is True and ft.view_matches_app("front", "side") is False
    assert ft.view_matches_app("camera_front", "front") is True and ft.view_matches_app("camera", "front") is None
    assert ft.view_matches_app("front", None) is None
```

- **106–107** — the app's exercise files say: squat and elbow flexion from the side, shoulder abduction
  from the front.
- **108–110** — the matching rules:
  - `side_left` matches a side view; `front` does not;
  - `camera_front` matches front;
  - a video of unknown position, or a movement the app does not have, gives None.

### Lines 113–133 — the real features

```python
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
```

Runs only if phase 6 has been run.
- **120–121** — **no label column** (correct, score, error, evaluation, annotator, label) in the features
  table.
- **122–124** — every UI-PRMD sample and view of phase 4 has a row.
- **125–127** — every angle summary lies between 0° and 180°.
- **128–129** — every reliable share lies between 0 and 1.
- **130–133** — UI-PRMD deep squats seen from the side (like the app): the knee bends below 100° and starts
  near straight (above 150°).

### Lines 136–141 — run without pytest

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

- **137–141** — call every `test_` function and print PASS.

---

## `tests/test_split.py` — phase 7

**File:** [`data_pipeline/tests/test_split.py`](../../../data_pipeline/tests/test_split.py) — 100 lines

### Lines 1–5 — docstring

```python
"""
Tests for phase 7 (SPLIT).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_split.py
"""
```

- **4** — how to run it: with pytest, or directly with Python.

### Lines 6–16 — imports

```python
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from data_pipeline import split as sp  # noqa: E402
from data_pipeline.labels import read_tables  # noqa: E402
```

- **12–13** — the project folder first on Python's search path.
- **15** — `split.py` imported as `sp`.
- **16** — the label tables, to check that every sample got a split.

### Lines 19–21 — made-up people

```python
def _people(dataset="kimore", groups=(("a", 10), ("b", 5), ("c", 2))):
    rows = [{"subject": f"{dataset}_{g}{i}", "dataset": dataset, "group": g} for g, n in groups for i in range(n)]
    return pd.DataFrame(rows)
```

- **19–21** — people in groups. By default: group `a` with 10 people, `b` with 5 and `c` with 2.

### Lines 24–31 — about a fifth of every group is test; the rest get folds

```python
# ---------------------------------------------------------------- assigning people
def test_about_a_fifth_of_every_group_is_test_and_the_rest_get_folds():
    p = sp.assign(_people())
    test = p[p.split == "test"].groupby("group").size()
    assert test["a"] == 2 and test["b"] == 1 and "c" not in test           # 20 %; a group of 2 stays in train
    assert p[p.split == "test"].fold.isna().all()
    folds = p[p.split == "train"].fold.astype(int)
    assert set(folds) == set(range(sp.N_FOLDS)) and folds.value_counts().max() - folds.value_counts().min() <= 1
```

- **26–28** — 10 people → 2 test, 5 → 1, and the group of 2 stays fully in train.
- **29** — test people have no fold.
- **30–31** — the training people use all 5 folds, and no fold has more than one person more than another.

### Lines 34–37 — the same split every time, in any order

```python
def test_the_split_is_the_same_every_time_and_in_any_order():
    a = sp.assign(_people())
    b = sp.assign(_people().sample(frac=1, random_state=1))                # same people, shuffled rows
    assert a.sort_values("subject").reset_index(drop=True).equals(b.sort_values("subject").reset_index(drop=True))
```

- **35–37** — the same people, once in order and once shuffled, give exactly the same split. Nothing
  depends on the order the people are read in.

### Lines 40–42 — MobiPhysio is test-only

```python
def test_mobiphysio_is_test_only():
    p = sp.assign(_people("mobiphysio", (("all", 6),)))
    assert (p.split == "test").all() and p.fold.isna().all()
```

- **41–42** — every MobiPhysio person is test, with no fold.

### Lines 45–58 — the checks catch leaks

```python
# ---------------------------------------------------------------- the leakage checks catch mistakes
def test_the_checks_catch_leaks():
    people = sp.assign(_people())
    samples = pd.DataFrame({"sample_id": [f"s{i}" for i in range(len(people))], "set_id": [f"r{i}" for i in range(len(people))],
                            "dataset": "kimore", "subject": people.subject, "split": people.split, "fold": people.fold})
    sets = samples.drop(columns="sample_id")
    assert sp.check(people, samples, sets) == []
    leak = pd.concat([samples, samples.iloc[[0]].assign(sample_id="extra", split="test" if samples.split[0] == "train" else "train")])
    assert any("two splits" in x for x in sp.check(people, leak, sets))   # one person in train AND test
    bad = people.copy()
    bad.loc[bad.split == "test", "fold"] = 0
    assert any("test person has a fold" in x for x in sp.check(bad, samples, sets))
    mobi = people.assign(dataset="mobiphysio")
    assert any("test-only" in x for x in sp.check(mobi, samples, sets))
```

- **47–51** — a correct split, with one sample and one recording per person: no problem.
- **52–53** — add one extra sample of the first person in the **other** split. The check must report a
  person in two splits.
- **54–56** — give the test people a fold: reported.
- **57–58** — pretend the people are MobiPhysio, which still has training people: reported.

### Lines 61–69 — the scaler never sees test rows

```python
# ---------------------------------------------------------------- scaling uses training rows only
def test_the_scaler_never_sees_test_rows():
    feats = pd.DataFrame({"sample_id": ["a", "b", "c", "d"], "knee__min": [10.0, 20.0, 30.0, 1000.0]})
    split = pd.Series({"a": "train", "b": "train", "c": "train", "d": "test"})
    s1 = sp.fit_scaler(feats, split)
    feats2 = feats.assign(knee__min=[10.0, 20.0, 30.0, -5e6])               # change only the test row
    assert sp.fit_scaler(feats2, split) == s1 and s1["knee__min"]["mean"] == 20.0
    scaled = sp.apply_scaler(feats, s1)
    assert np.isclose(scaled.knee__min[1], 0.0) and np.isclose(scaled.knee__min[2], 1.0)
```

- **63–65** — 3 training rows (10, 20, 30) and 1 test row (1000). Fit the scaler.
- **66–67** — change only the test row to a crazy value: the scaler must stay exactly the same, and its mean
  is 20, the training rows' mean.
- **68–69** — scaling: 20 → 0 (the mean) and 30 → 1 (one standard deviation above).

### Lines 72–92 — the real split

```python
# ---------------------------------------------------------------- real data (skipped if phase 7 not run)
def test_real_split():
    if not (sp.OUT / "people.csv").exists():
        return
    people = pd.read_csv(sp.OUT / "people.csv")
    samples, sets = pd.read_csv(sp.OUT / "samples.csv"), pd.read_csv(sp.OUT / "sets.csv")
    assert sp.check(people, samples, sets) == []
    labels, set_labels = read_tables()
    assert set(samples.sample_id) == set(labels.sample_id) and set(sets.set_id) == set(set_labels.set_id)
    assert (people[people.dataset == "mobiphysio"].split == "test").all()
    ex = samples[samples.dataset == "execheck"].copy()                     # mirror copy "m0-..." = same person
    name = ex.set_id.str.split("/").str[1]
    orig = dict(zip(name, ex.split))
    mirrors = ex[name.str.startswith("m")]
    pairs = [(orig[n[1:]], s) for n, s in zip(mirrors.set_id.str.split("/").str[1], mirrors.split) if n[1:] in orig]
    assert len(pairs) > 100 and all(a == b for a, b in pairs)            # each mirror with its original
    table = sp.training_table("rep_labelled")
    assert table.use_rep_labelled.all() and table.split.notna().all()
    assert not (table.unit == "multi_rep_file").any() and not (table.cut_reliability == "uncertain").any()
    scores = sp.training_table("set_score")
    assert scores.use_set_score.all() and (scores.score_scope == "set").all()
```

Runs only if phase 7 has been run.
- **78** — the real split passes every leakage check.
- **79–80** — every sample and every recording of phase 5 has a split.
- **81** — MobiPhysio is test-only.
- **82–87** — every ExeCheck mirror copy (`m0-squat-…`) is in the same split as its original
  (`0-squat-…`). More than 100 pairs are checked.
- **88–90** — the per-rep training table:
  - has only rows with verified per-rep labels;
  - every row has a split;
  - no multi-rep file and no uncertain pelvis cut.
- **91–92** — the set-score table has only verified set scores, with scope `set`.

### Lines 95–100 — run without pytest

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

- **96–100** — call every `test_` function and print PASS.

---

## Summary
- Every trap we found in the data has a small test: commas/spaces, rotation order, `-∞`, UTF-16/UTF-8,
  annotator disagreement, zero padding, mirror copies, visitors in KIMORE, judges' names.
- Phase 2 tests prove the axes are rotations (never mirrors), the mapping order matches MediaPipe, a mirror
  image is detected, units and aspect are right, and the real data passes the mirror and side tests.
- Phase 3 tests prove the filter equals the app's and that real movement survives cleaning (fast moves,
  turning points, arms crossing, people lying down). They also check that glitches, swaps, holes and
  impossible bodies are handled, and that the real KERAAL chair recording is flagged.
- Phase 4 tests prove a repetition is counted only when it stands out and comes back. Shallow reps are
  kept and wiggles are not; squats are cut by the hips despite an arm setup, and every view is cut at
  the same frames. On real data, the cutter must match the authors' UI-PRMD cuts.
- Phase 5 tests prove nothing is guessed:
  - disagreements and undocumented codes stay empty, with both answers kept;
  - Incomplete is not incorrect;
  - KERAAL codes are decoded only where the guide is clear;
  - set scores keep scope `set` and no rep gets a score;
  - multi-rep files and uncertain cuts are never per-rep training rows;
  - the raw labels equal phase 1.
- Phase 6 tests prove the angle and trunk tilt equal the app's own functions. They also check that a
  limb pointing at the camera makes its angle unreliable, and that the features hold no label.
- Phase 7 tests prove that people are split, never samples:
  - about a fifth of every group is test, and the split is the same every time;
  - the checks catch a person in two splits, and the scaler never sees test rows;
  - the real split passes every check.

---

*Matches the code on 2026-10-17.*
