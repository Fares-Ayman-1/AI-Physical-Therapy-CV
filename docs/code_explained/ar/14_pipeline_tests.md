<div dir="rtl" markdown="1">

# ‏14 — خط البيانات: الاختبارات

سبعة ملفات اختبار تحمي الأجزاء الصعبة في المراحل من 1 إلى 7. كل اختبار دالة اسمها `test_...` تشغّل الكود الحقيقي على مدخل
نعرف إجابته وتتحقق منها بـ `assert`.

نوعان من الاختبارات:
- **مدخلات مصنوعة** (تعمل دائمًا): ملفات أو مصفوفات صغيرة تُكتب داخل الاختبار — مثل ملف تقييم مزيف بـ UTF-16، أو إطار Kinect
  فيه زائر، أو شخص موضوع يواجه الجهاز، أو جسم مقلوب، أو إشارة فيها خمسة نتوءات.
- **بيانات حقيقية** (تُتخطى إن كانت المجموعة غير محمّلة): تقرأ بعض التسجيلات الحقيقية وتتحقق من حقائق اكتشفناها —
  القدمان ثابتتان في السكوات، لا حشو أصفار، والنسخ المعكوسة تحتفظ بنفس الشخص، وتسجيل الكرسي في KERAAL معلَّم، والقاطع يطابق تقطيع مؤلفي UI-PRMD.

</div>

```bash
python data_pipeline/tests/test_readers.py
python data_pipeline/tests/test_map.py
python data_pipeline/tests/test_clean.py
python data_pipeline/tests/test_cut_reps.py
python data_pipeline/tests/test_labels.py
python data_pipeline/tests/test_features.py
python data_pipeline/tests/test_split.py
```

<div dir="rtl" markdown="1">

---

## ‏`tests/test_readers.py` — المرحلة 1

**الملف:** [`data_pipeline/tests/test_readers.py`](../../../data_pipeline/tests/test_readers.py) — 197 سطرًا

### الأسطر 1–8 — التوثيق

</div>

```python
"""
Tests for phase 1 (READ).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_readers.py

Part 1 uses small made-up inputs (always runs).
Part 2 reads a few real files (skipped when a dataset is not downloaded).
"""
```

<div dir="rtl" markdown="1">

- **4** — شغّله بـ pytest أو بـ Python العادية. **6–7** — الجزءان.

### الأسطر 9–20 — الاستيراد

</div>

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

<div dir="rtl" markdown="1">

- **10** — `tempfile`: إنشاء ملفات مؤقتة للمدخلات المصنوعة.
- **15** — أضف مجلد المشروع (`parents[2]`: ‏tests ← data_pipeline ← المشروع) ليعمل `import data_pipeline`.
- **17–20** — القارئات والأدوات التي نختبرها.

### الأسطر 23–27 — `_tmp()`: كتابة ملف مؤقت

</div>

```python
def _tmp(text: str | bytes, suffix=".txt") -> Path:
    f = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    f.close()
    return Path(f.name)
```

<div dir="rtl" markdown="1">

- **24–27** — أنشئ ملفًا مؤقتًا بالامتداد المعطى، اكتب نصًا (بـ UTF-8) أو بايتات خام، أغلقه، وأعد مساره.
  ‏`delete=False` تبقيه بعد الإغلاق ليستطيع القارئ فتحه.

### الأسطر 30–34 — `read_table` يقبل الفواصل والمسافات والأسطر الفارغة

</div>

```python
# ---------------------------------------------------------------- part 1: made-up inputs
def test_read_table_commas_spaces_blank_lines():
    assert read_table(_tmp("1,2,3\n4,5,6\n")).tolist() == [[1, 2, 3], [4, 5, 6]]
    assert read_table(_tmp("  1  2  3\n\n 4 5 6 \n")).tolist() == [[1, 2, 3], [4, 5, 6]]
    assert read_table(_tmp("1,2,3,\n\n4,5,6,\n")).tolist() == [[1, 2, 3], [4, 5, 6]]
```

<div dir="rtl" markdown="1">

- **32** — فواصل. **33** — مسافات وسطر فارغ. **34** — فواصل في نهاية السطر وسطر فارغ.
  الثلاثة يجب أن تعطي نفس الجدول 2×3.

### الأسطر 37–44 — ترتيب الدوران

</div>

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

<div dir="rtl" markdown="1">

- **38–39** — دوران 90° حول z يحوّل اتجاه x إلى اتجاه y.
- **41–44** — مع 90° حول x و 90° حول y، يجب أن تساوي نتيجتنا `Rx @ Ry` و**لا** تساوي `Ry @ Rx`:
  هذا يثبت أن الترتيب Z·X·Y مستخدم فعلًا.

### الأسطر 47–55 — الحركيات الأمامية بدون دوران

</div>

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

<div dir="rtl" markdown="1">

- **48–50** — الخصر على ارتفاع 100؛ وكل عظمة "10 للأعلى".
- **51** — أعد البناء وكل الزوايا 0.
- **53–55** — الرأس أعلى من الخصر بـ 4 عظام (140)؛ واليد اليسرى أعلى من الصدر بـ 4 عظام (‏120 + 40 = 160)؛
  وأصابع القدم اليمنى على بعد 4 عظام من الخصر (140). هذا يتحقق من آباء كل سلسلة.

### الأسطر 58–65 — سطر من IntelliRehabDS

</div>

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

<div dir="rtl" markdown="1">

- **59–60** — ابنِ سطرين خامين فيهما المفاصل الـ 25 بالترتيب وسطر ترويسة.
- **61–63** — الأشكال وحالة التتبع والأزمنة وقيم مفصل واحد يجب أن تكون صحيحة.
- **64–65** — ضع `-∞` في قيمة 2D: يجب أن تصبح NaN (لا أن يتوقف البرنامج).

### الأسطر 68–79 — تقييم KERAAL بـ UTF-16 و UTF-8

</div>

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

<div dir="rtl" markdown="1">

- **69–74** — ملف XML صغير فيه تقييم واحد وخطأ واحد.
- **75–76** — احفظه مرة بـ UTF-16 (مثل المقيّم A) ومرة بـ UTF-8 (مثل المقيّم B)، واقرأ الاثنين.
- **77–79** — يجب أن يعطيا **نفس** النتيجة، مع التقييم وتفاصيل الخطأ الصحيحة.

### الأسطر 82–86 — مقيّمان مختلفان

</div>

```python
def test_keraal_disagreement_gives_unknown():
    ann = {"A": {"evaluation": "Correct", "global_errors": [], "temporal_errors": []},
           "B": {"evaluation": "Incorrect", "global_errors": [], "temporal_errors": []}}
    lab = keraal.labels_from_annotators(ann, keraal.Log("t"), "x")
    assert lab["correct"] is None and lab["annotators_agree"] is False
```

<div dir="rtl" markdown="1">

- **83–86** — ‏A يقول Correct و B يقول Incorrect ← يجب أن يكون `correct` = None و `annotators_agree` = False.

### الأسطر 89–93 — حدود تكرارات ExeCheck

</div>

```python
def test_execheck_repseg():
    f = _tmp("video name,Frame No.\nfile:///a/ExeCheck/p3/squat_correct.mkv,10,40,75,100,140,170\n", ".csv")
    lengths = execheck.rep_lengths(f)
    assert lengths[("3", "squat", "correct", 1)] == (10, 30)
    assert lengths[("3", "squat", "correct", 5)] == (140, 30) and len(lengths) == 5
```

<div dir="rtl" markdown="1">

- **90** — سطر RepSeg فيه 6 إطارات قطع.
- **92–93** — التكرار 1 يبدأ عند 10 وطوله 30 إطارًا؛ والتكرار 5 يبدأ عند 140؛ وهناك 5 تكرارات.

### الأسطر 96–103 — تقييمات MobiPhysio

</div>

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

<div dir="rtl" markdown="1">

- **97–100** — ملف CSV مثل الحقيقي: صفّا عناوين و 3 محكّمين لفيديو واحد.
- **102** — المتوسط 79.52 وهناك 3 محكّمين.
- **103** — **أسماء** المحكّمين يجب ألا تُحفظ في أي مكان (الخصوصية).

### الأسطر 106–116 — KIMORE مع زائر

</div>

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

<div dir="rtl" markdown="1">

- **107–110** — `body(x, z)`: جسم Kinect واحد (‏25 مفصلًا) واقف عند الموضع (x, z) على الأرض.
- **111** — المريض عند (0, 2)، والزائر عند (‏−1.2, 3).
- **112** — ‏20 إطارًا للمريض وحده، و 5 إطارات للاثنين (الزائر أولًا!)، و 3 إطارات للزائر وحده، و 5 للمريض وحده؛
  وأسطر فارغة بينها مثل الملفات الحقيقية.
- **113–116** — ‏33 إطارًا؛ الإطارات الثلاثة التي فيها الزائر وحده "مفقودة" (NaN)؛ وعند وجود الاثنين يُحتفظ **بالمريض**.

### الأسطر 119–122 — عظام الرسم تستخدم أسماء حقيقية

</div>

```python
def test_bones_use_real_joint_names():
    for skel, bones in BONES.items():
        for a, b in bones:
            assert a in SKELETONS[skel] and b in SKELETONS[skel], (skel, a, b)
```

<div dir="rtl" markdown="1">

- **120–122** — كل عظمة في كل هيكل يجب أن تذكر مفاصل موجودة (خطأ كتابة سيكسر الصور).

### الأسطر 125–133 — أدوات لاختبارات البيانات الحقيقية

</div>

```python
# ---------------------------------------------------------------- part 2: real files
def _have(folder):
    return (DATA / folder / "raw").exists()


def _check(rec):
    assert rec.n_frames > 1 and rec.joints.shape[1] == len(rec.joint_names)
    assert rec.subject.startswith(rec.dataset + "_") and rec.rec_id.startswith(rec.dataset + "/")
    assert rec.labels.get("correct") in (0, 1, None)
```

<div dir="rtl" markdown="1">

- **126–127** — `_have()`: هل هذه المجموعة محمّلة؟
- **130–133** — `_check()`: قواعد أساسية يجب أن يتبعها كل Recording (الإطارات، عدد المفاصل، المعرّفات، قيم الوسوم).

### الأسطر 136–144 — UI-PRMD: القدمان ثابتتان في السكوات

</div>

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

<div dir="rtl" markdown="1">

- **139** — اقرأ 10 تسجيلات واحتفظ بالسكوات العميق.
- **143–144** — حركة الكاحل الأيسر (الانحراف المعياري عبر الزمن، مجموعًا على x و y و z) يجب أن تكون أقل من 15 سم.
  مع ترتيب دوران المؤلفين كانت حوالي 42 سم — هذا الاختبار يحرس إصلاحنا.

### الأسطر 147–151 — IntelliRehabDS

</div>

```python
def test_real_irds():
    if _have("02_IntelliRehabDS"):
        for r in irds.read(limit=3):
            _check(r)
            assert 25 < r.fps < 35 and r.extra["tracking"].shape == r.joints.shape[:2]
```

<div dir="rtl" markdown="1">

- **149–151** — الـ fps قريب من 30، وقيمة تتبع واحدة لكل مفصل وإطار.

### الأسطر 154–164 — KERAAL

</div>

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

<div dir="rtl" markdown="1">

- **157–160** — أول التسجيلات لها عرض فيديو ووسوم المقيّمين.
- **161–164** — أسماء ملفات المجموعة 3 تحتوي وسم خطأ مثل `E1B2` في الجزء السادس.

### الأسطر 167–177 — ExeCheck: لا حشو، والمعكوس = نفس الشخص

</div>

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

<div dir="rtl" markdown="1">

- **170** — اقرأ (تقريبًا) كل التكرارات.
- **171–173** — آخر إطار في التكرار يجب ألا يكون كله أصفارًا (الحشو قُطع).
- **174–177** — `0-squat-correct-R1` ونسخته المعكوسة `m0-squat-correct-R1` يجب أن يكون لهما نفس الشخص، والمعكوسة معلَّمة كمعكوسة.

### الأسطر 180–182 — KIMORE: المحاولة الأخيرة تفوز

</div>

```python
def test_kimore_keeps_the_last_take():
    takes = [Path(f"JointPosition{d}.csv") for d in ("040716_110849", "040716_110734", "311215_090000")]
    assert kimore.pick_take(takes).name == "JointPosition040716_110849.csv"   # the latest date and time
```

<div dir="rtl" markdown="1">

- **181** — ثلاثة أسماء ملفات مصنوعة: محاولتان في 4 يوليو 2016 (11:08:49 و 11:07:34) وواحدة في 31 ديسمبر 2015.
  كنص عادي سيأتي "311215" أخيرًا، مع أنه الأقدم.
- **182** — يجب أن تختار `pick_take()` أحدث تاريخ ووقت حقيقيين: 4 يوليو 2016، الساعة 11:08:49.

### الأسطر 185–189 — تقييمات KIMORE

</div>

```python
def test_real_kimore_scores():
    if _have("05_KIMORE"):
        for r in kimore.read(limit=3):
            _check(r)
            assert r.labels.get("score") is not None and 25 < r.fps < 35
```

<div dir="rtl" markdown="1">

- **187–189** — يوجد تقييم والـ fps قريب من 30.

### الأسطر 192–197 — التشغيل بدون pytest

</div>

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

<div dir="rtl" markdown="1">

- **193–197** — استدعِ كل دالة `test_` واطبع PASS (مثل الصفحة 03).

---

## ‏`tests/test_map.py` — المرحلة 2

**الملف:** [`data_pipeline/tests/test_map.py`](../../../data_pipeline/tests/test_map.py) — 116 سطرًا

### الأسطر 1–5 — التوثيق

</div>

```python
"""
Tests for phase 2 (MAP).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_map.py
"""
```

<div dir="rtl" markdown="1">

- **4** — طريقة التشغيل.

### الأسطر 6–17 — الاستيراد

</div>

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

<div dir="rtl" markdown="1">

- **13** — `map.py` مستورد باسم `mp` (‏`map` كلمة مدمجة في Python أيضًا، فالاسم القصير يمنع الالتباس).
- **17** — اسم المفصل ← العمود، كما في map.py.

### الأسطر 20–22 — `_rec()`: تسجيل سريع للاختبارات

</div>

```python
def _rec(dataset, skeleton, joints, units="m", **meta):
    return Recording(rec_id=f"{dataset}/x", dataset=dataset, subject=f"{dataset}_1", exercise=meta.pop("exercise", "x"),
                     skeleton=skeleton, joints=joints, units=units, fps=30.0, segmented=True, meta=meta)
```

<div dir="rtl" markdown="1">

- **21–22** — يملأ الحقول المطلوبة؛ والوسائط المسماة الإضافية تذهب إلى `meta` (اسم التمرين يُؤخذ منها أولًا بـ `pop`).

### الأسطر 25–27 — دوران، وليس مرآة أبدًا

</div>

```python
def test_axes_are_rotations_never_mirrors():
    for ds, signs in mp.AXES.items():
        assert np.prod(signs) == 1, f"{ds}: {signs} would mirror the body (left <-> right)"
```

<div dir="rtl" markdown="1">

- **26–27** — حاصل ضرب الإشارات الثلاث لكل مجموعة يجب أن يكون ‏+1 (عدد زوجي من ‏−1 = دوران).
  حاصل ضرب ‏−1 سيكون مرآة ويبدّل اليسار واليمين.

### الأسطر 30–35 — التحويلات

</div>

```python
def test_every_mapping_has_13_existing_joints_in_common_order():
    for skel, names in TO_COMMON_13.items():
        assert len(names) == 13 and all(n in SKELETONS[skel] for n in names), skel
    # common order = MediaPipe indices 0, 11-16, 23-28, so the app can take them directly
    mp33 = SKELETONS["mediapipe_33"]
    assert [mp33.index(n) for n in TO_COMMON_13["mediapipe_33"]] == [0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
```

<div dir="rtl" markdown="1">

- **31–32** — كل تحويل فيه 13 اسمًا موجودة في هيكله.
- **34–35** — في MediaPipe، المفاصل المشتركة الـ 13 هي بالضبط أرقام MediaPipe ‏0 و 11–16 و 23–28 (ليستخدمها التطبيق مباشرة).

### الأسطر 38–47 — شخص Kinect مصنوع

</div>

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

<div dir="rtl" markdown="1">

- **39** — شخص على بعد 2 متر من Kinect يواجهه: في محاور Kinect الجهة اليسرى عند ‏−x والأصابع تشير إلى ‏−z (نحو الجهاز).
- **42–44** — الرأس والكتفان والوركان والكاحلان والقدمان (القدمان أقرب للجهاز بـ 15 سم من الكاحلين).
- **45–47** — ضعها في مصفوفة من إطارين.

### الأسطر 50–56 — بعد التحويل، شخص Kinect يواجه الكاميرا

</div>

```python
def test_kinect_person_ends_up_facing_the_camera_with_left_on_image_right():
    rec = _rec("irds", "kinect_v2_25", _kinect_person_facing_sensor(), tracking=None)
    m = mp.map_recording(rec)
    assert m.skeleton == "common_13" and m.joints.shape == (2, 13, 3)
    assert m.joints[0, J["left_shoulder"], 0] > m.joints[0, J["right_shoulder"], 0]   # left on image right
    assert m.joints[0, J["head"], 1] > m.joints[0, J["left_hip"], 1]                  # head above hips
    assert mp.facing_share(m) == 1.0 and mp.mirror_test(rec) == 1.0
```

<div dir="rtl" markdown="1">

- **52** — حوّله.
- **53** — ‏13 مفصلًا.
- **54** — الكتف الأيسر على **يمين** الصورة (x أكبر).
- **55** — الرأس **أعلى** من الوركين (y للأعلى).
- **56** — المواجهة 100% واختبار المرآة 100%.

### الأسطر 59–62 — صورة المرآة تُكتشف

</div>

```python
def test_mirror_image_is_detected():
    p = _kinect_person_facing_sensor()
    p[..., 0] *= -1                                       # mirror the body (left/right labels now wrong)
    assert mp.mirror_test(_rec("irds", "kinect_v2_25", p)) == 0.0
```

<div dir="rtl" markdown="1">

- **60–62** — اقلب x لكل نقطة (الآن الوسوم في الجهة الخطأ): يجب أن يعطي اختبار المرآة 0%.

### الأسطر 65–73 — وحدات MediaPipe ونسبة الصورة

</div>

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

<div dir="rtl" markdown="1">

- **66–68** — كل النقاط في منتصف الصورة، والكتف الأيسر عند x = 0.6 و y = 0.3.
- **69** — فيديو 640×480.
- **72** — تصبح x = ‏0.6 × 640 / 480 = ‏0.8 ارتفاع صورة.
- **73** — تصبح y = ‏−0.3 (مقلوبة لتشير للأعلى).

### الأسطر 76–84 — قيم الثقة

</div>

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

<div dir="rtl" markdown="1">

- **78** — الرسغ الأيسر مفقود في الإطار 1.
- **79–80** — كل المفاصل متتبَّعة (2)، والمرفق الأيسر مُستنتج فقط (1) في الإطار 0.
- **83–84** — مُستنتج ← 0.5، متتبَّع ← 1.0، مفقود ← 0.0.

### الأسطر 87–92 — أي جهة يجب أن تتحرك

</div>

```python
def test_stated_side():
    common = np.zeros((2, 13, 3))
    assert mp.stated_side(_rec("irds", "common_13", common, exercise="elbow_flexion_left")) == ("left", "arm")
    assert mp.stated_side(_rec("irds", "common_13", common, exercise="side_tap_right")) == ("right", "leg")
    assert mp.stated_side(_rec("execheck", "common_13", common, exercise="squat", mirrored=False)) is None
    assert mp.stated_side(_rec("execheck", "common_13", common, exercise="hip_abduction", mirrored=True)) == ("right", "leg")
```

<div dir="rtl" markdown="1">

- **89–92** — `elbow_flexion_left` ← الذراع اليسرى؛ و `side_tap_right` ← الساق اليمنى؛ وسكوات ExeCheck ← لا جهة (الساقان معًا)؛
  و hip abduction المعكوس في ExeCheck ← الساق اليمنى.

### الأسطر 95–108 — البيانات الحقيقية المحوّلة تجتاز الفحوص

</div>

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

<div dir="rtl" markdown="1">

- **97–100** — لمجموعات Kinect الأربع التي حوّلتها المرحلة 2: حمّل حتى 300 تسجيل.
- **101–105** — اختبار المرآة يجب أن يكون فوق 95% واختبار الجهة فوق 90% (قبل إصلاحاتنا كانت IRDS عند 2.5% —
  وكان هذا الاختبار سيفشل).
- **106–108** — ‏13 مفصلًا بثلاث قيم، وقيمة ثقة لكل مفصل وإطار.

### الأسطر 111–116 — التشغيل بدون pytest

</div>

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

<div dir="rtl" markdown="1">

- **112–116** — استدعِ كل دالة `test_` واطبع PASS.

---

## ‏`tests/test_clean.py` — المرحلة 3

**الملف:** [`data_pipeline/tests/test_clean.py`](../../../data_pipeline/tests/test_clean.py) — 209 سطرًا

### الأسطر 1–5 — التوثيق

</div>

```python
"""
Tests for phase 3 (CLEAN).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_clean.py
"""
```

<div dir="rtl" markdown="1">

- **4** — طريقة التشغيل: بـ pytest، أو مباشرة بـ Python.

### الأسطر 6–19 — الاستيراد

</div>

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

<div dir="rtl" markdown="1">

- **11–12** — مجلد المشروع، يوضع أولًا في مسار بحث Python ليمكن استيراد `data_pipeline`.
- **13** — مجلد `prototype/` أيضًا، ليستطيع الاختبار استيراد فلتر One-Euro **الخاص بالتطبيق نفسه**.
- **15** — `clean.py` مستورد باسم `cl`.
- **16–17** — أدوات Recording وأسماء المفاصل الـ 13.
- **19** — اسم المفصل ← العمود.

### الأسطر 22–33 — `_body()`: شخص مصنوع

</div>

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

<div dir="rtl" markdown="1">

- **24** — `n` إطارًا من 13 مفصلًا، كلها أصفار في البداية.
- **25–29** — شخص واقف يواجه الكاميرا (اليسار = ‏+x). الوركان على ارتفاع 1 والكتفان على 1.5، فطول الجذع **0.5** بالضبط.
  الركبتان للأمام 5 سم.
- **30–31** — ضع كل مفصل في كل إطار.
- **32** — الرسغ الأيسر يتحرك للأعلى والأسفل (موجة جيبية واحدة)، فالجسم ليس جامدًا.
- **33** — المصفوفة `[n, 13, 3]`.

### الأسطر 36–40 — `_rec()`: تغليفه في Recording

</div>

```python
def _rec(p, dataset="irds", fps=30.0, **meta):
    meta.setdefault("depth_reliable", True)
    return Recording(rec_id=f"{dataset}/x", dataset=dataset, subject=f"{dataset}_1", exercise="x",
                     skeleton="common_13", joints=p, units="m", fps=fps, segmented=True, meta=meta,
                     extra={"confidence": np.ones(p.shape[:2], dtype=np.float32)})
```

<div dir="rtl" markdown="1">

- **36** — `**meta` تجمع أي وسائط مسمّاة إضافية (مثل `side="left"`) في قاموس.
- **37** — ثلاثي الأبعاد (مثل Kinect) ما لم يقل الاختبار `depth_reliable=False` (فيديو).
- **38–40** — تسجيل لشخص `irds_1` وتمرين `x`، بالمتر، عند 30 إطارًا/ث، والثقة 1 في كل مكان.

### الأسطر 43–51 — فلتر One-Euro يساوي فلتر التطبيق

</div>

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

<div dir="rtl" markdown="1">

- **45** — استورد صنف الفلتر الحقيقي في التطبيق (`prototype/pt_demo/filters.py`).
- **46–47** — مشي عشوائي بالبكسلات (90 إطارًا، 4 نقاط، x و y)، مثل جسم يتحرك في التطبيق.
- **48–49** — فلتر التطبيق، يُغذّى إطارًا إطارًا بأزمنة 0، 1/30، 2/30…
- **50** — فلترنا على المصفوفة كلها دفعة واحدة، بالإعدادات نفسها.
- **51** — يجب أن تكون الأرقام نفسها. هذا يثبت أن `one_euro()` تنسخ التطبيق بشكل صحيح.

### الأسطر 54–59 — الفلتر يبدأ من جديد بعد ثقب

</div>

```python
def test_one_euro_restarts_after_a_hole():
    x = np.ones((10, 1, 1)) * 5.0
    x[4] = np.nan
    x[5:] = 9.0
    y = cl.one_euro(x, 30.0, **cl.ONE_EURO)
    assert np.isnan(y[4]).all() and y[5, 0, 0] == 9.0         # starts again from the new value
```

<div dir="rtl" markdown="1">

- **55–57** — القيمة 5، ثم إطار مفقود، ثم القيمة 9.
- **58–59** — الإطار المفقود يبقى مفقودًا، والفلتر يبدأ من جديد **عند 9**. لا ينزلق ببطء من 5 إلى 9 عبر الثقب، فذلك
  سيخترع حركة.

### الأسطر 62–72 — القفزات تُحذف، والحركة الحقيقية تبقى

</div>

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

<div dir="rtl" markdown="1">

- **65** — المفصل 1 يتحرك بسرعة ونعومة من 0 إلى 2 (يجب أن يبقى).
- **66** — المفصل 0 يقفز للأعلى لإطار واحد.
- **67** — المفصل 0 يقفز للأعلى لـ 3 إطارات.
- **68–69** — إطار مفقود، وخطأ مفاجئ بعده مباشرة.
- **70–71** — يجب حذف عينات الخطأ الخمس كلها، بما فيها التي بجوار الثقب.
- **72** — الحركة السريعة تحتفظ بكل قيمها.

### الأسطر 75–79 — نقطة الانعطاف ليست قفزة

</div>

```python
def test_turning_point_is_not_a_spike():
    t = np.arange(60) / 30.0
    p = np.zeros((60, 1, 3))
    p[:, 0, 1] = np.sin(np.linspace(0, 2 * np.pi, 60))       # up and down: smooth peaks
    assert cl.remove_spikes(p, t, limit=0.25)[1] == 0
```

<div dir="rtl" markdown="1">

- **78–79** — حركة ناعمة للأعلى والأسفل: قمة الموجة يجب ألا تُعتبر قفزة.

### الأسطر 82–93 — إعادة أخذ العينات تستخدم الأزمنة الحقيقية وتملأ الثقوب القصيرة فقط

</div>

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

<div dir="rtl" markdown="1">

- **83** — أزمنة حقيقية غير منتظمة، فيها ثقب 0.3 ثانية (0.4 ← 0.7) وثقب 1.3 ثانية (0.7 ← 2.0).
- **85** — ‏x = الزمن نفسه، فالإجابة الصحيحة بعد إعادة أخذ العينات سهلة: x يجب أن يساوي الزمن الجديد.
- **87** — الأزمنة الجديدة متباعدة 1/30 ثانية بالضبط.
- **88–89** — كل قيمة موجودة تقع على الخط المستقيم (x = الزمن).
- **90–92** — ثقب 0.3 ثانية مُلئ؛ وثقب 1.3 ثانية بقي فارغًا.
- **93** — قبل 0.4 ثانية العينات جيران حقيقيون، فلا شيء هناك معلَّم "مملوء".

### الأسطر 96–103 — تبادل اليسار/اليمين يُصلَح

</div>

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

<div dir="rtl" markdown="1">

- **100–101** — في الإطارات 5 و 6 و 12 تتبادل الذراع اليسرى (العمودان 3، 5) واليمنى (4، 6) مكانيهما، كما تفعل MediaPipe.
- **102–103** — تُصلَح 3 تبادلات بالضبط، والنتيجة تساوي الجسم الأصلي.

### الأسطر 106–110 — تقاطع الذراعين البطيء لا "يُصلَح"

</div>

```python
def test_arms_crossing_slowly_are_not_swapped():
    p = _body(60)
    p[:, J["left_wrist"], 0] = np.linspace(0.3, -0.3, 60)     # the left hand slowly crosses to the right
    p[:, J["right_wrist"], 0] = np.linspace(-0.3, 0.3, 60)
    assert cl.fix_left_right_swaps(p, np.ones((60, 13)), min_jump=0.1)[2] == 0
```

<div dir="rtl" markdown="1">

- **108–109** — اليد اليسرى تتحرك ببطء إلى الجهة اليمنى، واليمنى إلى اليسرى (حركة حقيقية).
- **110** — لا تبادل: كل إطار يتحرك قليلًا فقط، فلا تصبح `keep` قفزة كبيرة أبدًا.

### الأسطر 113–118 — `_turn()`: إمالة الجسم كله

</div>

```python
def _turn(p, deg):
    """The whole body tilted by `deg` in the picture plane, around the hip centre."""
    a = np.radians(deg)
    rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    c = (p[:, [J["left_hip"]]] + p[:, [J["right_hip"]]]) / 2
    return (p - c) @ rz.T + c
```

<div dir="rtl" markdown="1">

- **115–116** — مصفوفة دوران حول المحور z (في مستوى الصورة).
- **117** — منتصف الوركين في كل إطار (`[J[...]]` بالأقواس تُبقي محور المفاصل، فتتوافق الأشكال).
- **118** — انقل الوركين إلى 0، أدِر، ثم أعِد. ‏180° = مقلوب؛ و 90° = مستلقٍ.

### الأسطر 121–128 — إيجاد إطارات الجسم الخطأ

</div>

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

<div dir="rtl" markdown="1">

- **124** — الإطارات 10–12: مقلوبة.
- **125** — الإطارات 20–22: مصغّرة إلى 0.4 × حول الوركين (الجذع الآن 0.2 = مثل جسم الكرسي).
- **126** — الإطار 30: أكبر مرتين (شخص يمرّ قريبًا من الكاميرا).
- **127** — مع إعطاء الجذع المعتاد (0.5)، تُكتشف هذه الإطارات السبعة بالضبط.
- **128** — بدونه (بيانات ثلاثية الأبعاد) تُكتشف الإطارات المقلوبة فقط: اختبار الحجم متوقف.

### الأسطر 131–134 — الاستلقاء جسم حقيقي

</div>

```python
def test_lying_down_is_not_a_wrong_body():
    for deg in (90, -100, 115):                               # lying, or bent far forward
        assert not cl.wrong_body_frames(_turn(_body(10), deg), 3).any()
    assert cl.wrong_body_frames(_turn(_body(10), 130), 3).all()
```

<div dir="rtl" markdown="1">

- **132–133** — أجسام مائلة 90° و −100° و 115° (مستلقية، أو منحنية كثيرًا للأمام) **لا** تُحذف.
- **134** — مائل 130° ← كل الإطارات تُحذف (أكثر من حد 120°).

### الأسطر 137–144 — كثرة الإطارات الخطأ تجعل التسجيل غير صالح

</div>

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

<div dir="rtl" markdown="1">

- **139** — ‏3 إطارات من 60 (5%) مقلوبة.
- **140** — ‏20 إطارًا من 60 (33%) مقلوبة.
- **141–142** — نظّف الاثنين كتسجيلات فيديو، بجذع معتاد 0.5.
- **143** — ‏5%: تُحذف الإطارات الثلاثة، ولا علامة `wrong_body`، والتسجيل يبقى صالحًا.
- **144** — ‏33% (أكثر من 20%): علامة `wrong_body`، وغير صالح.

### الأسطر 147–149 — الجذع المعتاد هو الوسيط على تسجيلات الشخص

</div>

```python
def test_usual_torso_per_person_and_exercise():
    recs = [_rec(_body(20) * s) for s in (1.0, 1.04, 0.4)]   # torsos 0.5, 0.52 and 0.2 (followed a chair)
    assert abs(cl.usual_torsos(recs)[("irds_1", "x")] - 0.5) < 1e-6
```

<div dir="rtl" markdown="1">

- **148** — ثلاثة تسجيلات لشخص واحد: الجذوع 0.5 و 0.52 و 0.2 (الأخير "تتبّع كرسيًا").
- **149** — الجذع المعتاد هو الوسيط، **0.5**. التسجيل السيئ لا يغيّره.

### الأسطر 152–162 — تدوير الجسم ليواجه الكاميرا، والمناظر

</div>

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

<div dir="rtl" markdown="1">

- **154–156** — أدِر الجسم 40° حول المحور العمودي، ثم دع `face_forward()` تعيده.
- **157–158** — خط الوركين الآن يشير إلى ‏+x بلا جزء z، والزاوية المكتشفة 40°.
- **159–161** — المنظران `front` و `side_left`. يسار–يمين المنظر الجانبي هو −z؛ والمنظر الأمامي هو x و y.
- **162** — مع الجهة اليمنى، يكون المنظر `side_right`.

### الأسطر 165–175 — `clean_recording()` من البداية للنهاية

</div>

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

<div dir="rtl" markdown="1">

- **167** — خطأ Kinect: الركبة اليسرى تقفز 0.8 للأعلى لإطار واحد.
- **168** — نظّفه (ثلاثي الأبعاد، جهة العمل يسار).
- **169** — يخرج منظران: الأمامي والجانبي الأيسر.
- **171** — ثنائي الأبعاد، والوحدة "torso"، و 30 إطارًا/ث، والخطأ حُذف.
- **172–173** — وسيط الجذع 1 بالضبط.
- **174** — الوركان في المركز عند 0.
- **175** — صالح، ونفس الشخص، والاسم ينتهي بـ `@front`.

### الأسطر 178–182 — علامات الجودة

</div>

```python
def test_flags():
    short = cl.clean_recording(_rec(_body(10)), cl.Log("t"))[0][0]
    assert "too_short" in short.meta["quality_flags"] and not short.meta["usable"]
    excluded = cl.clean_recording(_rec(_body(60), exclude_reason="stopped"), cl.Log("t"))[0][0]
    assert "excluded_by_authors" in excluded.meta["quality_flags"]
```

<div dir="rtl" markdown="1">

- **179–180** — ‏10 إطارات = 0.33 ثانية ← `too_short`، وغير صالح.
- **181–182** — التسجيل الذي استبعده المؤلفون يأخذ `excluded_by_authors`.

### الأسطر 185–201 — البيانات الحقيقية المنظفة

</div>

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

<div dir="rtl" markdown="1">

كل جزء يعمل فقط إذا نُظّفت تلك المجموعة.
- **188–192** — ‏UI-PRMD، أول سكوات للشخص 1، المنظر الأمامي: لا قيمة مفقودة، و 30 إطارًا/ث، وجذع نحو 1. هو أقل قليلًا من
  ‏1 لأن المنظر الأمامي لا يرى ميل الجذع للأمام.
- **193–196** — ‏KERAAL: بعض تبادلات اليسار/اليمين أُصلحت، والمناظر ثنائية الأبعاد عند 30 إطارًا/ث.
- **197–198** — التسجيل الذي تتبّعت فيه MediaPipe كرسيًا يجب أن يُعلَّم `wrong_body`.
- **199–201** — ‏MobiPhysio ‏`E07_P02` (شخص مستلقٍ لثني الورك) يجب ألا يخسر **أي** إطار كجسم مستحيل.

### الأسطر 204–209 — التشغيل بدون pytest

</div>

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

<div dir="rtl" markdown="1">

- **205–209** — استدعِ كل دالة `test_` واطبع PASS.

## ‏`tests/test_cut_reps.py` — المرحلة 4

**الملف:** [`data_pipeline/tests/test_cut_reps.py`](../../../data_pipeline/tests/test_cut_reps.py) — 169 سطرًا

### الأسطر 1–5 — التوثيق

</div>

```python
"""
Tests for phase 4 (CUT REPS).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_cut_reps.py
"""
```

<div dir="rtl" markdown="1">

- **4** — طريقة التشغيل: بـ pytest، أو مباشرة بـ Python.

### الأسطر 6–19 — الاستيراد والثوابت

</div>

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

<div dir="rtl" markdown="1">

- **11–12** — مجلد المشروع أولًا في مسار بحث Python، ليمكن استيراد `data_pipeline`.
- **14** — `cut_reps.py` مستورد باسم `cr`.
- **15–16** — أدوات Recording وأسماء المفاصل الـ 13.
- **18–19** — اسم المفصل ← العمود، و 30 إطارًا في الثانية لكل تسجيل مصنوع.

### الأسطر 22–28 — `_bumps()`: إشارة حركة مصنوعة

</div>

```python
def _bumps(heights, rep_s=2.0, rest_s=1.0, start_rest_s=1.0, end_rest_s=1.0):
    """A signal at rest (0) with one smooth bump per height, rest between them."""
    parts = [np.zeros(int(start_rest_s * FPS))]
    for h in heights:
        parts += [h * np.sin(np.linspace(0, np.pi, int(rep_s * FPS))) ** 2, np.zeros(int(rest_s * FPS))]
    parts.append(np.zeros(int(end_rest_s * FPS)))
    return np.concatenate(parts)
```

<div dir="rtl" markdown="1">

- **24** — ابدأ براحة مدتها ثانية (أصفار).
- **25–26** — لكل ارتفاع: نتوء ناعم مدته ثانيتان (‏`sin²` تذهب 0 ← 1 ← 0 بلا زوايا)، ثم ثانية راحة.
- **27–28** — راحة في النهاية، ثم ضمّ كل شيء في مصفوفة واحدة.
- إذن `_bumps([1, 1, 1])` = ثلاثة تكرارات متساوية مع توقفات: نعرف أن الإجابة الصحيحة 3.

### الأسطر 31–46 — `_body()`: شخص مصنوع

</div>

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

<div dir="rtl" markdown="1">

- **33–39** — شخص واقف بوحدة الجذع والوركان عند 0 (كما بعد المرحلة 3): الكتفان على ارتفاع 1، والكاحلان عند −2.
- **40–43** — إن أُعطي `hips_y`، ينزل الوركان وكل ما فوقهما ويصعدون معه (سكوات).
- **44–45** — إن أُعطي `wrists_y`، يتحرك الرسغان أيضًا (‏`[:, None]` تضيف محور المفاصل، فيُضاف الرقم نفسه للرسغين).

### الأسطر 49–58 — `_views()`: ما كانت المرحلة 3 ستكتبه

</div>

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

<div dir="rtl" markdown="1">

- **51–53** — الإضافات الخاصة بالإطارات: الأزمنة، والثقة، وعلامات الملء، والنقاط ثلاثية الأبعاد.
- **54** — صالح، بلا علامات.
- **55–58** — تسجيلان: المنظر الأمامي (x, y) والمنظر الجانبي (z, y)، بالإطارات والأزمنة نفسها وتقييم 40: بالضبط الشكل الذي
  تستقبله `cut_recording()`.

### الأسطر 61–70 — خمسة نتوءات = خمسة تكرارات

</div>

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

<div dir="rtl" markdown="1">

- **63–65** — خمسة نتوءات متساوية ← 5 تكرارات بالضبط.
- **66–69** — كل تكرار: البداية قبل القمة والقمة قبل النهاية؛ والبداية والنهاية في الراحة (ضمن 10% من الارتفاع 1)؛ والبداية
  حيث تبدأ الحركة.
- **70** — التكرارات لا تتداخل: كل واحد ينتهي قبل أن يبدأ التالي (التوقفات مستبعدة).

### الأسطر 73–75 — التكرار الضحل يُحسب، والاهتزاز لا

</div>

```python
def test_small_real_reps_are_kept_but_wiggles_are_not():
    s = _bumps([1, 0.3, 1, 0.03, 1])                            # a shallow rep (30 %) and a wiggle (3 %)
    assert len(cr.find_reps(s, FPS)) == 4
```

<div dir="rtl" markdown="1">

- **74–75** — نتوءات 1، 0.3، 1، 0.03، 1. النتوء الضحل 0.3 (‏30% من الآخرين) تكرار حقيقي، كما قد يفعل مريض ضعيف؛ و 0.03
  ‏(3%) اهتزاز. إذن **4**.

### الأسطر 78–83 — الحركة التي لا تعود ليست تكرارًا

</div>

```python
def test_a_movement_that_never_comes_back_is_not_a_rep():
    s = _bumps([1, 1, 1])
    s = np.concatenate([s, np.sin(np.linspace(0, np.pi / 2, 60)) ** 2])   # the arm goes up at the end and stays
    assert len(cr.find_reps(s, FPS)) == 3
    s2 = np.concatenate([np.cos(np.linspace(0, np.pi / 2, 30)) ** 2, _bumps([1, 1], start_rest_s=0.5)])
    assert len(cr.find_reps(s2, FPS)) == 2                     # starts mid-movement: that half is not a rep
```

<div dir="rtl" markdown="1">

- **79–81** — ثلاثة تكرارات، ثم ترتفع الإشارة في النهاية وتبقى مرتفعة (الذراع تصعد مع نهاية التسجيل) ← ما زالت 3.
- **82–83** — التسجيل يبدأ في منتصف حركة (نزول من 1 إلى 0)، ثم تكراران ← 2. نصف الحركة في البداية لا يُحسب.

### الأسطر 86–92 — السكوات تُقطع بالوركين، حتى بعد رفع كبير للذراعين

</div>

```python
def test_squats_are_cut_by_the_hips_even_after_a_big_arm_setup():
    hips = -0.5 * _bumps([1, 1, 1, 1], start_rest_s=3)          # 4 squats ...
    wrists = np.clip((np.arange(len(hips)) - 40) / 20, 0, 1) * 1.5   # ... after the arms are raised forward
    p = _body(len(hips), hips_y=hips, wrists_y=wrists)
    s, kind = cr.movement_signal(p, "squatting", FPS)
    assert kind == "hips_down" and len(cr.find_reps(s, FPS)) == 4
    assert cr.signal_kind("standing_shoulder_extension") == "main_motion"
```

<div dir="rtl" markdown="1">

- **87** — ‏4 سكوات (الوركان ينزلان 0.5 جذع) بعد 3 ثوانٍ راحة.
- **88** — قبل السكوات ترتفع الذراعان للأمام 1.5 جذع وتبقيان: حركة كبيرة، أكبر من السكوات.
- **89–91** — التمرين `squatting`، فالإشارة ارتفاع الوركين (`hips_down`)، وتجد السكوات الأربع بالضبط. هذه حالة KIMORE التي
  أخطأت فيها الإشارة العامة.
- **92** — التمرين الذي ليس له إشارة بسيطة يستخدم الإشارة العامة.

### الأسطر 95–110 — المجموعة تُقطع عند الإطارات نفسها في كل منظر

</div>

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

<div dir="rtl" markdown="1">

- **97–99** — ‏3 سكوات في مجموعة تشبه KIMORE بمنظرين؛ قطّعها.
- **100** — ‏3 تكرارات، تُكتب مرة لكل منظر = 6 تسجيلات.
- **101–103** — الأسماء `kimore/X_Es5#r01@front` و `#r02` و `#r03`.
- **104–108** — لكل تكرار، القطعتان الأمامية والجانبية لهما الإطارات والأزمنة نفسها. وكل قطعة أيضًا:
  - معلَّمة كتكرار واحد، وتحتفظ بوسوم المجموعة (بلا تغيير)، وتعرف مجموعتها؛
  - تحتفظ بنقاطها ثلاثية الأبعاد وصالحة؛
  - بدايتها قبل قمتها، وقمتها قبل نهايتها.
- **109–110** — التكرار يقول ما هو:
  - الوحدة `cut_rep`، مع `label_scope = set`: التقييم 40 يخص **المجموعة**، لا هذا التكرار؛
  - تقطيعات KIMORE هي `counts_checked`؛
  - المجموعة كلها كانت صالحة.

### الأسطر 113–120 — تقطيعات الحوض غير مؤكدة؛ وتقطيعات MobiPhysio غير مفحوصة

</div>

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

<div dir="rtl" markdown="1">

- **114–118** — الحركة نفسها كدوران حوض في KIMORE. كل تكرار يجب أن يقول `uncertain` ويحمل العلامة `cut_uncertain`، فلا
  تستخدمه المرحلة 5 أبدًا كصف تدريب على مستوى التكرار.
- **119–120** — الحركة نفسها كفيديو MobiPhysio: ‏`not_checked`، لأنه لا توجد تعليقات نفحص تقطيعات MobiPhysio مقابلها.

### الأسطر 123–133 — ملفات التكرار الواحد تبقى كاملة؛ والمجموعات المخفية تُعلَّم

</div>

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

<div dir="rtl" markdown="1">

- **124–128** — ملف IRDS (وسم واحد، فيجب أن يبقى كاملًا) يحتوي فعلًا 3 سكوات. يبقى كاملًا (كل إطاراته، والمنظران)، ويأخذ
  `several_reps_inside`، والفحص عدّ 3.
- **129–130** — يصبح `multi_rep_file`، مع `label_scope = file` و `segmented = False`: لا يُعدّ أبدًا تكرارًا واحدًا.
- **131–133** — الحركة نفسها كتسجيل KERAAL: يبقى كاملًا كـ `one_execution`، بلا علامة (التنفيذ الواحد قد يكون له جهتان).
  وحدته ونطاق وسومه `execution`، ويُعدّ تكرارًا واحدًا.

### الأسطر 136–141 — ملف التكرار الواحد الحقيقي يبقى تكرارًا

</div>

```python
def test_a_real_single_rep_file_stays_a_rep():
    hips = -0.5 * _bumps([1])                                   # one squat
    p = _body(len(hips), hips_y=hips)
    outs, _ = cr.cut_recording(_views(p, dataset="irds", exercise="squat", base="irds/W"), cr.Log("t"))
    assert outs[0].meta["unit"] == "rep" and outs[0].meta["label_scope"] == "rep" and outs[0].segmented
    assert outs[0].meta["rep_flags"] == [] and outs[0].meta["cut_reliability"] == "not_cut"
```

<div dir="rtl" markdown="1">

- **137–139** — ملف IRDS فيه سكوات **واحد**.
- **140–141** — الوحدة `rep`، و `label_scope = rep`، ومقطّع، وبلا علامة، و `not_cut`: تكرار واحد عادي.

### الأسطر 144–161 — التكرارات الحقيقية

</div>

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

<div dir="rtl" markdown="1">

كل جزء يعمل فقط إذا مرّت تلك المجموعة بالمرحلة 4.
- **147–151** — ‏UI-PRMD:
  - لم تُكتب أي مجموعة كاملة (هي مفتاح الإجابة فقط)؛
  - مقابل تقطيع المؤلفين، أكثر من 90% من المجموعات أعدادها صحيحة تمامًا، وأكثر من 98% من التكرارات الحقيقية وُجدت.
- **152–155** — ‏KIMORE: عُدّ تكرارات كل مجموعة (‏`np.unique(..., return_inverse=True)` تعطي كل تكرار رقم مجموعته، و
  `np.bincount` تعدّها). الوسيط يجب أن يكون 4–6، موافقًا للبروتوكول بنحو 5 تكرارات.
- **156–158** — ‏MobiPhysio ‏`E01_P01`: بالضبط رفعات الذراع الثماني التي رأيناها في الرسم.
- **159–161** — ‏IRDS: كل ملف حقيقي وجد فيه الفحص عدة تكرارات هو `multi_rep_file` وغير مقطّع.

### الأسطر 164–169 — التشغيل بدون pytest

</div>

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

<div dir="rtl" markdown="1">

- **165–169** — استدعِ كل دالة `test_` واطبع PASS.

---

## ‏`tests/test_labels.py` — المرحلة 5

**الملف:** [`data_pipeline/tests/test_labels.py`](../../../data_pipeline/tests/test_labels.py) — 117 سطرًا

### الأسطر 1–5 — التوثيق

</div>

```python
"""
Tests for phase 5 (LABELS).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_labels.py
"""
```

<div dir="rtl" markdown="1">

- **4** — طريقة التشغيل: بـ pytest، أو مباشرة بـ Python.

### الأسطر 6–14 — الاستيراد

</div>

```python
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from data_pipeline import labels as lb  # noqa: E402
from data_pipeline.recording import INTERIM, load_dataset  # noqa: E402
```

<div dir="rtl" markdown="1">

- **10–11** — مجلد المشروع أولًا في مسار بحث Python.
- **13** — `labels.py` مستورد باسم `lb`.
- **14** — مجلد المراحل والمحمّل (لاختبار البيانات الحقيقية).

### الأسطر 17–26 — تعليقات KERAAL مصنوعة

</div>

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

<div dir="rtl" markdown="1">

- **17–22** — `_keraal(a, b, ...)` تبني الوسوم الخام لتسجيل علّق عليه طبيب **بالشكل نفسه الذي تقرؤه به المرحلة 1**: المعلّق A
  أجاب `a`، والمعلّق B أجاب `b`، ولكل منهما أسوأ خطأ اختياري.
- **25–26** — `_err()` = خطأ واحد: النوع، وجزء الجسم، والشدة.

### الأسطر 29–33 — المعلّقان المختلفان لا يعطيان وسمًا، لكن الإجابتين تُحفظان

</div>

```python
# ---------------------------------------------------------------- unknown stays unknown
def test_annotators_who_disagree_give_no_label_but_both_answers_are_kept():
    out = lb.keraal_labels("keraal/G1A-RTK-R1-Brest-001", _keraal("Correct", "Incorrect"))
    assert out["correct"] is None and out["correct_status"] == lb.DISAGREEMENT
    assert (out["annotator_a"], out["annotator_b"]) == ("Correct", "Incorrect")
```

<div dir="rtl" markdown="1">

- **31–33** — ‏A يقول Correct، و B يقول Incorrect: يجب أن يكون `correct` فارغًا بحالة `disagreement`، والإجابتان الأصليتان في
  `annotator_a` / `annotator_b`.

### الأسطر 36–40 — "Incomplete" فئة مستقلة، وليست "خاطئ"

</div>

```python
def test_incomplete_is_its_own_class_not_incorrect():
    both = lb.keraal_labels("keraal/G1A-ELK-R1-Brest-002", _keraal("Incomplete", "Incomplete"))
    assert both["correct"] is None and both["correct_status"] == lb.OTHER_CLASS and both["evaluation"] == "Incomplete"
    mixed = lb.keraal_labels("keraal/G1A-ELK-R1-Brest-003", _keraal("Incomplete", "Incorrect"))
    assert mixed["correct"] is None and mixed["correct_status"] == lb.DISAGREEMENT   # phase 1 said "agree, 0"
```

<div dir="rtl" markdown="1">

- **37–38** — كلاهما يقول Incomplete: ‏`correct` فارغ، والحالة `other_class`، والفئة محفوظة في `evaluation`.
- **39–40** — ‏Incomplete + Incorrect: **خلاف**. المرحلة 1 قرأت هذا "متفقان، خاطئ"؛ والمرحلة 5 يجب ألا تفعل.

### الأسطر 43–46 — رمز IRDS غير الموثّق يبقى فارغًا

</div>

```python
def test_undocumented_irds_code_stays_empty():
    assert lb.correct_label("irds", "irds/x", {"correct": None, "correct_label_raw": "3"}) == \
        {"correct": None, "correct_source": None, "correct_status": lb.UNDOCUMENTED}
    assert lb.correct_label("irds", "irds/x", {"correct": 0, "correct_label_raw": "2"})["correct"] == 0
```

<div dir="rtl" markdown="1">

- **44–45** — الرمز الخام "3" ← لا وسم، والحالة `undocumented`. تُقارن الإجابة كلها، فلا يتسلل أي حقل آخر.
- **46** — الرمز الخام "2" ← ‏0 (خاطئ)، كما هو موثّق.

### الأسطر 49–60 — رموز KERAAL تُفك فقط حيث يكون الدليل واضحًا

</div>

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

<div dir="rtl" markdown="1">

- **51–54** — دوران الجذع (‏RTK)، والمعلّقان يذكران (‏Error2، Spine): يُحفظ الرمز الخام **ويُضاف** معنى الدليل ("الجذع لم يُلفّ
  بما يكفي"، "العمود الفقري").
- **55–57** — إخفاء الوجه (‏CTK)، بنوع الاتفاق نفسه: يُحفظ الرمز الخام، لكن المعنى يبقى فارغًا، لأن الدليل لا يصف CTK.
- **58–60** — المجموعة 3 (‏`E2B3` في اسم الملف): تُحفظ الرموز الخام، ولا يُعطى معنى للخطأ ولا لجزء الجسم.

### الأسطر 63–66 — المعلّقان اللذان يذكران خطأين مختلفين لا يعطيان وسم خطأ

</div>

```python
def test_annotators_naming_different_errors_give_no_error_label():
    out = lb.keraal_labels("keraal/G1A-RTK-R1-Brest-006",
                           _keraal("Incorrect", "Incorrect", _err("Error2", "Spine"), _err("Error2", "BothArms")))
    assert out["correct"] == 0 and out["error_status"] == lb.DISAGREEMENT and out["error_type_raw"] is None
```

<div dir="rtl" markdown="1">

- **64–66** — كلاهما يقول Incorrect (إذن `correct` = 0)، لكن أحدهما يحمّل العمود الفقري والآخر الذراعين: الخطأ `disagreement`،
  ولا يُختار أي رمز خطأ.

### الأسطر 69–75 — تقييمات المجموعات تحتفظ بنطاقها

</div>

```python
# ---------------------------------------------------------------- set scores stay set scores
def test_set_scores_keep_their_scope():
    k = lb.set_score("kimore", {"correct": None, "score": 40.0, "score_po": 12.0, "score_cf": 28.0})
    assert k["score"] == 40.0 and k["score_scope"] == "set" and k["score_status"] == lb.VERIFIED
    assert k["score_max"] is None                                 # not documented in our files: not guessed
    m = lb.set_score("mobiphysio", {"correct": None, "score": None, "score_max": 100, "judges": []})
    assert m["score"] is None and m["score_status"] == lb.NOT_AVAILABLE
```

<div dir="rtl" markdown="1">

- **71–72** — تقييم مجموعة KIMORE ‏40 يبقى 40، مع `score_scope = set` والحالة `verified`.
- **73** — ‏`score_max` يبقى فارغًا: الحد الأقصى غير موثّق في ملفاتنا، فلا يُخمَّن.
- **74–75** — فيديو MobiPhysio بلا تقييم: فارغ، ‏`not_available` (لا شيء يُختلق).

### الأسطر 78–84 — أي العينات قد تكون صفوف تدريب على مستوى التكرار

</div>

```python
def test_which_samples_may_be_per_rep_training_rows():
    assert lb.training_use(True, "rep", lb.VERIFIED, "not_cut") == (True, True)
    assert lb.training_use(True, "multi_rep_file", lb.VERIFIED, "not_cut") == (False, False)    # IRDS multi-rep
    assert lb.training_use(True, "cut_rep", lb.NOT_AVAILABLE, "uncertain") == (False, False)  # pelvis rotation
    assert lb.training_use(True, "cut_rep", lb.NOT_AVAILABLE, "counts_checked") == (False, True)
    assert lb.training_use(True, "execution", lb.DISAGREEMENT, "not_cut") == (False, True)
    assert lb.training_use(False, "rep", lb.VERIFIED, "not_cut") == (False, False)
```

<div dir="rtl" markdown="1">

كل سطر حالة واحدة لـ `training_use()` ← (صف بوسم؟، صف بلا وسم؟):

| السطر | الحالة | بوسم؟ | بلا وسم؟ |
|---|---|---|---|
| **79** | تكرار مفرد عادي بوسم مُتحقق منه | نعم | نعم |
| **80** | **ملف متعدد التكرارات** في IRDS | لا | لا |
| **81** | تقطيع **دوران الحوض** (غير مؤكد) | لا | لا |
| **82** | تكرار مقطوع من KIMORE (الوسوم تخص المجموعة) | لا | نعم |
| **83** | تنفيذ KERAAL اختلف عليه المعلّقان | لا | نعم |
| **84** | تكرار غير صالح | لا | لا |

### الأسطر 87–109 — الوسوم الحقيقية

</div>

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

<div dir="rtl" markdown="1">

يعمل فقط إذا شُغّلت المرحلة 5.
- **91** — اقرأ الجدولين بدقة (`read_tables()`).
- **92–94** — لكل مجموعة بيانات، الوسوم الخام **مطابقة** للمرحلة 1.
- **95** — لا يوجد تكرار في أي مكان له تقييم.
- **96–99** — كل تقييم في KIMORE / MobiPhysio له `score_scope = set` ويساوي التقييم الخام.
- **100** — لا عينة غير مؤكدة (حوض) تكون صف تدريب على مستوى التكرار من أي نوع.
- **101–103** — الملفات متعددة التكرارات موجودة، ولا تكون أبدًا صفوف تدريب على مستوى التكرار، ونطاق وسمها `file`.
- **104–108** — كل خلاف في KERAAL:
  - فيه `correct` فارغ وإجابتا المعلّقين؛
  - وهاتان الإجابتان هما بالضبط ما في الوسوم الخام.
- **109** — كل تسجيل KIMORE من المرحلة 3 له صف في `sets.csv`، بما في ذلك المجموعات التي لم يُعثر فيها على تكرار.

### الأسطر 112–117 — التشغيل بدون pytest

</div>

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

<div dir="rtl" markdown="1">

- **113–117** — استدعِ كل دالة `test_` واطبع PASS.

---

## ‏`tests/test_features.py` — المرحلة 6

**الملف:** [`data_pipeline/tests/test_features.py`](../../../data_pipeline/tests/test_features.py) — 141 سطرًا

### الأسطر 1–5 — التوثيق

</div>

```python
"""
Tests for phase 6 (FEATURES).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_features.py
"""
```

<div dir="rtl" markdown="1">

- **4** — طريقة التشغيل: بـ pytest، أو مباشرة بـ Python.

### الأسطر 6–19 — الاستيراد

</div>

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

<div dir="rtl" markdown="1">

- **11–13** — مجلد المشروع **و** `prototype/` في مسار بحث Python، ليستطيع الاختبار استيراد كود الهندسة الخاص بالتطبيق نفسه.
- **15** — `features.py` مستورد باسم `ft`.
- **19** — اسم المفصل ← العمود.

### الأسطر 22–36 — شخص مصنوع، وأطوال أطرافه

</div>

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

<div dir="rtl" markdown="1">

- **24–31** — شخص يواجه الكاميرا، بوحدة الجذع و y للأعلى: الذراعان متدليتان والساقان مستقيمتان.
- **34–36** — `_ref(p)` = الأطوال الحقيقية لأطراف وضعية ثنائية الأبعاد مصنوعة، محسوبة كما تفعل المرحلة 6 للفيديو.

### الأسطر 39–47 — زاوية المفصل تساوي زاوية التطبيق

</div>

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

<div dir="rtl" markdown="1">

- **41** — استورد `joint_angle()` الحقيقية من التطبيق.
- **42–44** — ‏200 مثلث عشوائي؛ في أول 5 منها طول أحد الذراعين صفر.
- **45–47** — زوايانا المحسوبة دفعة واحدة تساوي زاوية التطبيق في كل إطار (بما فيها NaN)، والحالات ذات الطول الصفري NaN.

### الأسطر 50–56 — ميل الجذع يساوي ميل التطبيق، مع قلب y

</div>

```python
def test_trunk_tilt_equals_the_apps_function_with_y_flipped():
    from pt_demo.geometry import tilt_from_vertical as app_tilt
    rng = np.random.default_rng(4)
    bottom, top = rng.normal(0, 1, (100, 2)), rng.normal(0, 1, (100, 2))
    flip = np.array([1.0, -1.0])                                   # the app's image y points down, ours up
    app = np.array([app_tilt(bottom[i] * flip, top[i] * flip) for i in range(100)])
    assert np.allclose(ft.tilt_from_vertical(bottom, top), app)
```

<div dir="rtl" markdown="1">

- **51** — `tilt_from_vertical()` الخاصة بالتطبيق.
- **53–55** — ‏100 زوج عشوائي من النقاط. التطبيق يأخذها مع قلب y، لأن y في صورته تشير للأسفل.
- **56** — الأرقام نفسها: القلب هو الفرق الوحيد بين نظامي الإحداثيات.

### الأسطر 59–70 — وضعيات معروفة تعطي زوايا معروفة

</div>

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

<div dir="rtl" markdown="1">

- **60–63** — ساقان مستقيمتان ← الركبة 180°، والجسم مستقيم ← ميل الجذع 0°.
- **64–66** — الذراع العلوية متجهة للأسفل تمامًا، والساعد للخارج تمامًا ← المرفق 90°.
- **67–70** — الكتفان مُزاحان جانبيًا بمقدار tan(30°) ← الجذع يميل 30°، والميل بإشارة موجب (نحو يمين الصورة).

### الأسطر 73–83 — الطرف الذي يشير نحو الكاميرا يجعل زاويته غير موثوقة

</div>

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

<div dir="rtl" markdown="1">

- **77** — من الإطار 10 يُرى الساعد من طرفه: يبدو نحو 10% فقط من طوله الحقيقي.
- **79–80** — الموثوقية فوق 0.9 قبل ذلك، وتحت 0.4 بعده.
- **81–83** — الملخص يعدّ نصف الإطارات موثوقًا، والأدنى = الأعلى: الإطارات القافزة التي يُرى فيها الساعد من طرفه استُبعدت.

### الأسطر 86–90 — الطرف المجهول يعني موثوقية مجهولة

</div>

```python
def test_unknown_limb_length_means_unknown_reliability():
    p = _pose(5)
    p[:, J["left_wrist"]] = np.nan
    names, f = ft.frame_features(p, _ref(_pose()))
    assert np.isnan(f[:, names.index("elbow_left_reliability")]).all()
```

<div dir="rtl" markdown="1">

- **88–90** — لا رسغ أبدًا ← موثوقية زاوية المرفق NaN، لا قيمة الطرف الآخر. لهذا يستخدم الكود `np.minimum` لا `np.fmin`.

### الأسطر 93–101 — الملخصات من نوع مقاييس التطبيق

</div>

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

<div dir="rtl" markdown="1">

- **95–98** — زاوية ركبة تذهب 170 ← 100 ← 165 خلال 5 إطارات.
- **99–101** — البداية 170، والنهاية 165، والأدنى 100، والمدى 70، و `max_change` ‏70 (مثل مدى الحركة في التطبيق). الأدنى يحدث في
  المنتصف (0.5)، وكل الإطارات موثوقة.

### الأسطر 104–110 — مناظر مثل كاميرا التطبيق

</div>

```python
# ---------------------------------------------------------------- the app's camera views
def test_views_like_the_apps_camera():
    views = ft.app_camera_views()
    assert views["squat"] == "side" and views["shoulder_abduction"] == "front" and views["elbow_flexion"] == "side"
    assert ft.view_matches_app("side_left", "side") is True and ft.view_matches_app("front", "side") is False
    assert ft.view_matches_app("camera_front", "front") is True and ft.view_matches_app("camera", "front") is None
    assert ft.view_matches_app("front", None) is None
```

<div dir="rtl" markdown="1">

- **106–107** — ملفات تمارين التطبيق تقول: السكوات وثني المرفق من الجانب، وإبعاد الكتف من الأمام.
- **108–110** — قواعد المطابقة:
  - ‏`side_left` يطابق منظرًا جانبيًا؛ و `front` لا؛
  - ‏`camera_front` يطابق الأمامي؛
  - فيديو موضعه مجهول، أو حركة ليست في التطبيق، يعطي None.

### الأسطر 113–133 — الخصائص الحقيقية

</div>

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

<div dir="rtl" markdown="1">

يعمل فقط إذا شُغّلت المرحلة 6.
- **120–121** — **لا عمود وسم** (‏correct، score، error، evaluation، annotator، label) في جدول الخصائص.
- **122–124** — كل عينة ومنظر من UI-PRMD في المرحلة 4 لها صف.
- **125–127** — كل ملخص زاوية بين 0° و 180°.
- **128–129** — كل نسبة موثوقية بين 0 و 1.
- **130–133** — سكوات UI-PRMD العميق من الجانب (مثل التطبيق): الركبة تنثني تحت 100° وتبدأ مستقيمة تقريبًا (فوق 150°).

### الأسطر 136–141 — التشغيل بدون pytest

</div>

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

<div dir="rtl" markdown="1">

- **137–141** — استدعِ كل دالة `test_` واطبع PASS.

---

## ‏`tests/test_split.py` — المرحلة 7

**الملف:** [`data_pipeline/tests/test_split.py`](../../../data_pipeline/tests/test_split.py) — 100 سطرًا

### الأسطر 1–5 — التوثيق

</div>

```python
"""
Tests for phase 7 (SPLIT).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_split.py
"""
```

<div dir="rtl" markdown="1">

- **4** — طريقة التشغيل: بـ pytest، أو مباشرة بـ Python.

### الأسطر 6–16 — الاستيراد

</div>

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

<div dir="rtl" markdown="1">

- **12–13** — مجلد المشروع أولًا في مسار بحث Python.
- **15** — `split.py` مستورد باسم `sp`.
- **16** — جداول الوسوم، للتحقق من أن كل عينة أخذت قسمًا.

### الأسطر 19–21 — أشخاص مصنوعون

</div>

```python
def _people(dataset="kimore", groups=(("a", 10), ("b", 5), ("c", 2))):
    rows = [{"subject": f"{dataset}_{g}{i}", "dataset": dataset, "group": g} for g, n in groups for i in range(n)]
    return pd.DataFrame(rows)
```

<div dir="rtl" markdown="1">

- **19–21** — أشخاص في فئات. افتراضيًا: الفئة `a` فيها 10 أشخاص، و `b` فيها 5، و `c` فيها 2.

### الأسطر 24–31 — نحو خُمس كل فئة اختبار؛ والباقون يأخذون طيّات

</div>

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

<div dir="rtl" markdown="1">

- **26–28** — ‏10 أشخاص ← 2 اختبار، و 5 ← 1، والفئة ذات الشخصين تبقى كلها في التدريب.
- **29** — أشخاص الاختبار بلا طيّة.
- **30–31** — أشخاص التدريب يستخدمون الطيّات الخمس كلها، ولا تزيد طيّة على أخرى بأكثر من شخص واحد.

### الأسطر 34–37 — التقسيم نفسه كل مرة، وبأي ترتيب

</div>

```python
def test_the_split_is_the_same_every_time_and_in_any_order():
    a = sp.assign(_people())
    b = sp.assign(_people().sample(frac=1, random_state=1))                # same people, shuffled rows
    assert a.sort_values("subject").reset_index(drop=True).equals(b.sort_values("subject").reset_index(drop=True))
```

<div dir="rtl" markdown="1">

- **35–37** — الأشخاص أنفسهم، مرة مرتبين ومرة مخلوطين، يعطون التقسيم نفسه تمامًا. لا شيء يعتمد على ترتيب قراءة الأشخاص.

### الأسطر 40–42 — ‏MobiPhysio للاختبار فقط

</div>

```python
def test_mobiphysio_is_test_only():
    p = sp.assign(_people("mobiphysio", (("all", 6),)))
    assert (p.split == "test").all() and p.fold.isna().all()
```

<div dir="rtl" markdown="1">

- **41–42** — كل شخص في MobiPhysio اختبار، بلا طيّة.

### الأسطر 45–58 — الفحوص تكتشف التسرّب

</div>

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

<div dir="rtl" markdown="1">

- **47–51** — تقسيم صحيح، بعينة واحدة وتسجيل واحد لكل شخص: لا مشكلة.
- **52–53** — أضف عينة إضافية للشخص الأول في القسم **الآخر**. يجب أن يبلّغ الفحص عن شخص في قسمين.
- **54–56** — أعطِ أشخاص الاختبار طيّة: يُبلَّغ عنه.
- **57–58** — افترض أن الأشخاص من MobiPhysio، وما زال فيها أشخاص تدريب: يُبلَّغ عنه.

### الأسطر 61–69 — المُحجِّم لا يرى صفوف الاختبار أبدًا

</div>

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

<div dir="rtl" markdown="1">

- **63–65** — ‏3 صفوف تدريب (10، 20، 30) وصف اختبار واحد (1000). اضبط المُحجِّم.
- **66–67** — غيّر صف الاختبار وحده إلى قيمة غريبة: يجب أن يبقى المُحجِّم هو نفسه تمامًا، ومتوسطه 20، أي متوسط صفوف التدريب.
- **68–69** — التحجيم: ‏20 ← 0 (المتوسط) و 30 ← 1 (انحراف معياري واحد فوقه).

### الأسطر 72–92 — التقسيم الحقيقي

</div>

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

<div dir="rtl" markdown="1">

يعمل فقط إذا شُغّلت المرحلة 7.
- **78** — التقسيم الحقيقي يجتاز كل فحوص التسرّب.
- **79–80** — كل عينة وكل تسجيل من المرحلة 5 لهما قسم.
- **81** — ‏MobiPhysio للاختبار فقط.
- **82–87** — كل نسخة معكوسة في ExeCheck (`m0-squat-…`) في القسم نفسه مع أصلها (`0-squat-…`). يُفحص أكثر من 100 زوج.
- **88–90** — جدول التدريب على مستوى التكرار:
  - فيه فقط صفوف بوسوم مُتحقق منها على مستوى التكرار؛
  - لكل صف قسم؛
  - لا ملف متعدد التكرارات ولا تقطيع حوض غير مؤكد.
- **91–92** — جدول تقييمات المجموعات فيه فقط تقييمات مُتحقق منها، بالنطاق `set`.

### الأسطر 95–100 — التشغيل بدون pytest

</div>

```python
if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
```

<div dir="rtl" markdown="1">

- **96–100** — استدعِ كل دالة `test_` واطبع PASS.

---

## الخلاصة
- كل فخ وجدناه في البيانات له اختبار صغير: الفواصل/المسافات، ترتيب الدوران، ‏`-∞`، ‏UTF-16/UTF-8، اختلاف المقيّمين،
  حشو الأصفار، النسخ المعكوسة، الزوار في KIMORE، وأسماء المحكّمين.
- اختبارات المرحلة 2 تثبت أن المحاور دورانات (وليست مرايا أبدًا)، وأن ترتيب التحويل يطابق MediaPipe، وأن صورة المرآة تُكتشف،
  وأن الوحدات ونسبة الصورة صحيحة، وأن البيانات الحقيقية تجتاز اختباري المرآة والجهة.
- اختبارات المرحلة 3 تثبت أن الفلتر يساوي فلتر التطبيق، وأن الحركة الحقيقية تنجو من التنظيف (الحركات السريعة، ونقاط
  الانعطاف، وتقاطع الذراعين، والاستلقاء). وتتحقق أيضًا من معالجة الأخطاء المفاجئة والتبادلات والثقوب والأجسام المستحيلة، ومن
  أن تسجيل الكرسي الحقيقي في KERAAL معلَّم.
- اختبارات المرحلة 4 تثبت أن التكرار لا يُحسب إلا إذا برز وعاد. التكرارات الضحلة تبقى والاهتزازات لا؛ والسكوات تُقطع
  بالوركين رغم رفع الذراعين، وكل منظر يُقطع عند الإطارات نفسها. وعلى البيانات الحقيقية يجب أن يطابق القاطع تقطيع مؤلفي UI-PRMD.
- اختبارات المرحلة 5 تثبت أن لا شيء يُخمَّن:
  - الخلافات والرموز غير الموثّقة تبقى فارغة، مع حفظ الإجابتين؛
  - ‏Incomplete ليست خاطئة؛
  - رموز KERAAL تُفك فقط حيث يكون الدليل واضحًا؛
  - تقييمات المجموعات تحتفظ بالنطاق `set` ولا يأخذ أي تكرار تقييمًا؛
  - الملفات متعددة التكرارات والتقطيعات غير المؤكدة لا تصبح أبدًا صفوف تدريب على مستوى التكرار؛
  - الوسوم الخام تساوي المرحلة 1.
- اختبارات المرحلة 6 تثبت أن الزاوية وميل الجذع يساويان دوال التطبيق نفسها. وتتحقق أيضًا من أن الطرف الذي يشير نحو
  الكاميرا يجعل زاويته غير موثوقة، وأن الخصائص لا تحمل أي وسم.
- اختبارات المرحلة 7 تثبت أن الأشخاص هم من يُقسَّمون، لا العينات أبدًا:
  - نحو خُمس كل فئة اختبار، والتقسيم نفسه كل مرة؛
  - الفحوص تكتشف شخصًا في قسمين، والمُحجِّم لا يرى صفوف الاختبار أبدًا؛
  - التقسيم الحقيقي يجتاز كل فحص.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
