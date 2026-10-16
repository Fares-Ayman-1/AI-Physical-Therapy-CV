"""
Tests for phase 1 (READ).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_readers.py

Part 1 uses small made-up inputs (always runs).
Part 2 reads a few real files (skipped when a dataset is not downloaded).
"""
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from data_pipeline.readers import execheck, irds, keraal, kimore, mobiphysio, uiprmd  # noqa: E402
from data_pipeline.readers.common import read_table  # noqa: E402
from data_pipeline.recording import DATA  # noqa: E402
from data_pipeline.skeletons import BONES, KINECT_V2_25, SKELETONS, UIPRMD_KINECT_22  # noqa: E402


def _tmp(text: str | bytes, suffix=".txt") -> Path:
    f = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    f.close()
    return Path(f.name)


# ---------------------------------------------------------------- part 1: made-up inputs
def test_read_table_commas_spaces_blank_lines():
    assert read_table(_tmp("1,2,3\n4,5,6\n")).tolist() == [[1, 2, 3], [4, 5, 6]]
    assert read_table(_tmp("  1  2  3\n\n 4 5 6 \n")).tolist() == [[1, 2, 3], [4, 5, 6]]
    assert read_table(_tmp("1,2,3,\n\n4,5,6,\n")).tolist() == [[1, 2, 3], [4, 5, 6]]


def test_euler_zxy_order():
    rz90 = uiprmd.euler_zxy(np.array([0.0, 0.0, 90.0]))
    assert np.allclose(rz90 @ [1, 0, 0], [0, 1, 0])              # z turns x into y
    # order matters: x then y differs between Rz*Rx*Ry and Rz*Ry*Rx
    r = uiprmd.euler_zxy(np.array([90.0, 90.0, 0.0]))
    rx = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    ry = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])
    assert np.allclose(r, rx @ ry) and not np.allclose(r, ry @ rx)


def test_forward_kinematics_zero_angles_adds_offsets():
    rel = np.zeros((1, 22, 3))
    rel[0, 0] = [0, 100, 0]                                       # waist (absolute)
    rel[0, 1:] = [0, 10, 0]                                       # every bone 10 cm "up"
    out = uiprmd.forward_kinematics(rel, np.zeros((1, 22, 3)))
    names = UIPRMD_KINECT_22
    assert np.allclose(out[0, names.index("Head")], [0, 140, 0])            # waist + 4 bones
    assert np.allclose(out[0, names.index("LeftHand")], [0, 160, 0])        # chest(120) + 4 bones
    assert np.allclose(out[0, names.index("RightLegToes")], [0, 140, 0])    # waist + 4 bones


def test_irds_parse_raw_line():
    joints = ",".join(f"({n},Tracked,{i},{i + 0.5},{2.0},10,20)" for i, n in enumerate(KINECT_V2_25))
    text = f"Version0.1\n100,4,1000,{joints}\n101,4,1033,{joints}\n"
    j3, j2, track, times = irds.parse_raw(text)
    assert j3.shape == (2, 25, 3) and j2.shape == (2, 25, 2) and (track == 2).all()
    assert times.tolist() == [1000, 1033] and j3[0, 4].tolist() == [4, 4.5, 2.0]
    bad = text.replace(",10,20)", ",-∞,20)", 1)                  # Kinect writes -∞ for points off the picture
    assert np.isnan(irds.parse_raw(bad)[1][0, 0, 0])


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


def test_keraal_disagreement_gives_unknown():
    ann = {"A": {"evaluation": "Correct", "global_errors": [], "temporal_errors": []},
           "B": {"evaluation": "Incorrect", "global_errors": [], "temporal_errors": []}}
    lab = keraal.labels_from_annotators(ann, keraal.Log("t"), "x")
    assert lab["correct"] is None and lab["annotators_agree"] is False


def test_execheck_repseg():
    f = _tmp("video name,Frame No.\nfile:///a/ExeCheck/p3/squat_correct.mkv,10,40,75,100,140,170\n", ".csv")
    lengths = execheck.rep_lengths(f)
    assert lengths[("3", "squat", "correct", 1)] == (10, 30)
    assert lengths[("3", "squat", "correct", 5)] == (140, 30) and len(lengths) == 5


def test_mobiphysio_scores_three_judges():
    csv = ("Video Name,Judges,Primary Factors,,,,Control Factors,,,Assesment Score,,,\n"
           ",,1,2,3,4,1,2,3,Total Mark,On scale of 100,Average Score,Rounding to 2 Decimal\n"
           "E01_P01_AF_VFL_GM,Dr A,1,1,0,0.9,1,1,0,4.9,70,79.52,79.52\n"
           ",Dr B,1,1,0,0.9,1,1,1,5.9,84.29,,\n,Dr C,1,1,0,0.9,1,1,1,5.9,84.29,,\n")
    s = mobiphysio.read_scores(_tmp(csv, ".csv"))
    assert s["E01_P01_AF_VFL_GM"]["score"] == 79.52 and len(s["E01_P01_AF_VFL_GM"]["judges"]) == 3
    assert "Dr A" not in str(s)                                    # judges' names are not kept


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


def test_bones_use_real_joint_names():
    for skel, bones in BONES.items():
        for a, b in bones:
            assert a in SKELETONS[skel] and b in SKELETONS[skel], (skel, a, b)


# ---------------------------------------------------------------- part 2: real files
def _have(folder):
    return (DATA / folder / "raw").exists()


def _check(rec):
    assert rec.n_frames > 1 and rec.joints.shape[1] == len(rec.joint_names)
    assert rec.subject.startswith(rec.dataset + "_") and rec.rec_id.startswith(rec.dataset + "/")
    assert rec.labels.get("correct") in (0, 1, None)


def test_real_uiprmd_feet_stay_still_in_squats():
    if not _have("01_UI-PRMD"):
        return
    recs = [r for r in uiprmd.read(limit=10) if r.exercise == "deep_squat"]
    assert recs
    for r in recs:
        _check(r)
        foot = r.joints[:, UIPRMD_KINECT_22.index("LeftFoot")]
        assert foot.std(0).sum() < 15, f"{r.rec_id}: feet move {foot.std(0).sum():.1f} cm"


def test_real_irds():
    if _have("02_IntelliRehabDS"):
        for r in irds.read(limit=3):
            _check(r)
            assert 25 < r.fps < 35 and r.extra["tracking"].shape == r.joints.shape[:2]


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


def test_kimore_keeps_the_last_take():
    takes = [Path(f"JointPosition{d}.csv") for d in ("040716_110849", "040716_110734", "311215_090000")]
    assert kimore.pick_take(takes).name == "JointPosition040716_110849.csv"   # the latest date and time


def test_real_kimore_scores():
    if _have("05_KIMORE"):
        for r in kimore.read(limit=3):
            _check(r)
            assert r.labels.get("score") is not None and 25 < r.fps < 35


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
