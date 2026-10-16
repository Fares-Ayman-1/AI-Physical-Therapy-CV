<div dir="rtl" markdown="1">

# ‏05 — خط البيانات: النواة

خط البيانات (`data_pipeline/`) يحوّل مجموعات البيانات الخام إلى مجموعة تدريب واحدة نظيفة. هذه الصفحة
تشرح الأجزاء المشتركة التي تستخدمها كل مرحلة:

| الملف | مهمته |
|---|---|
| `skeletons.py` | أسماء المفاصل لكل صيغة هيكل، والمفاصل الـ 13 المشتركة، وعظام الرسم |
| `recording.py` | كائن **`Recording`** الذي يعيده كل قارئ، والحفظ والتحميل |
| `readers/common.py` | أدوات صغيرة للقارئات: إيجاد `raw/`، قراءة جداول الأرقام، جمع التحذيرات |
| `readers/__init__.py` | قائمة القارئات |
| `read.py` | أمر المرحلة 1: تشغيل القارئات وحفظ النتائج |
| `report.py` | التقرير وصورة فحص الهياكل لكل مرحلة |
| `precache.py` | تشغيل MediaPipe على فيديوهات كثيرة في نفس الوقت |

</div>

```
python -m data_pipeline.read  ->  READERS[name]() yields Recordings  ->  save_dataset(stage="1_read")
                              ->  write_report() + draw_check()
```

<div dir="rtl" markdown="1">

‏`python -m data_pipeline.read` = "شغّل الوحدة `read` داخل الحزمة `data_pipeline`". يجب تشغيله من مجلد المشروع
حتى يجد Python الحزمة.

---

## ‏`data_pipeline/__init__.py`

**الملف:** [`data_pipeline/__init__.py`](../../../data_pipeline/__init__.py) — 5 سطرًا

</div>

```python
"""Data pipeline: turns the 9 raw datasets in data/ into one clean training set.

Phase 1 (READ): every dataset has a reader in readers/ that returns Recording objects
(see recording.py). Run it with:   python -m data_pipeline.read
"""
```

<div dir="rtl" markdown="1">

- **1–5** — يجعل `data_pipeline` حزمة (مثل `pt_demo` في الصفحة 01) ويصفها.

---

## ‏`data_pipeline/skeletons.py` — أسماء المفاصل

**الملف:** [`data_pipeline/skeletons.py`](../../../data_pipeline/skeletons.py) — 130 سطرًا

كل مجموعة بيانات تستخدم هيكلًا مختلفًا. مصفوفة `joints` في التسجيل فيها عمود لكل مفصل؛ وهذا الملف يقول
**أي مفصل في أي عمود**.

### الأسطر 1–5

</div>

```python
"""Joint names (and drawing bones) of every skeleton format the readers return.

The index of a name in its list = the joint's position in Recording.joints[:, j, :].
Phase 2 (MAP) converts all of them to our common 13-joint skeleton.
"""
```

<div dir="rtl" markdown="1">

- **1–5** — موضع الاسم في قائمته = عموده في `joints[:, j, :]`.

### الأسطر 7–15 — Kinect v2 ‏(25 مفصلًا)

</div>

```python
# Microsoft Kinect v2 (IntelliRehabDS, KIMORE, KERAAL kinect files)
KINECT_V2_25 = [
    "SpineBase", "SpineMid", "Neck", "Head",
    "ShoulderLeft", "ElbowLeft", "WristLeft", "HandLeft",
    "ShoulderRight", "ElbowRight", "WristRight", "HandRight",
    "HipLeft", "KneeLeft", "AnkleLeft", "FootLeft",
    "HipRight", "KneeRight", "AnkleRight", "FootRight",
    "SpineShoulder", "HandTipLeft", "ThumbLeft", "HandTipRight", "ThumbRight",
]
```

<div dir="rtl" markdown="1">

- **8–15** — الترتيب الذي يستخدمه Kinect v2 من Microsoft ‏(IntelliRehabDS و KIMORE). ‏`SpineBase` العمود 0،
  و `Head` العمود 3، و `ShoulderLeft` العمود 4، وهكذا.

### الأسطر 17–26 — UI-PRMD ‏(22 مفصلًا)

</div>

```python
# UI-PRMD Kinect (recorded with Brekel Pro Body; order from the authors' Animation.m).
# "UpperArm" = shoulder joint, "Forearm" = elbow, "Hand" = wrist,
# "UpperLeg" = hip, "LowerLeg" = knee, "Foot" = ankle.
UIPRMD_KINECT_22 = [
    "Waist", "Spine", "Chest", "Neck", "Head", "HeadTip",
    "LeftCollar", "LeftUpperArm", "LeftForearm", "LeftHand",
    "RightCollar", "RightUpperArm", "RightForearm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftLegToes",
    "RightUpperLeg", "RightLowerLeg", "RightFoot", "RightLegToes",
]
```

<div dir="rtl" markdown="1">

- **17–19** — ‏UI-PRMD تسمّي المفاصل باسم **العظمة التي تبدأ منها** (أسلوب BVH): ‏`LeftUpperArm` هو مفصل الكتف،
  و `LeftForearm` المرفق، و `LeftHand` الرسغ، و `LeftUpperLeg` الورك، و `LeftLowerLeg` الركبة، و `LeftFoot` الكاحل.
  الترتيب من ملف المؤلفين `Animation.m`.
- **20–26** — الأسماء الـ 22.

### الأسطر 28–36 — Azure Kinect، مفاصل ExeCheck الـ 21

</div>

```python
# Azure Kinect, the 21-joint subset used by ExeCheck (processing_scripts/joints21_handfoot.txt)
AZURE_21 = [
    "PELVIS", "SPINE_NAVEL", "SPINE_CHEST", "NECK",
    "SHOULDER_LEFT", "ELBOW_LEFT", "WRIST_LEFT",
    "SHOULDER_RIGHT", "ELBOW_RIGHT", "WRIST_RIGHT",
    "HIP_LEFT", "KNEE_LEFT", "ANKLE_LEFT",
    "HIP_RIGHT", "KNEE_RIGHT", "ANKLE_RIGHT",
    "NOSE", "HAND_LEFT", "HAND_RIGHT", "FOOT_LEFT", "FOOT_RIGHT",
]
```

<div dir="rtl" markdown="1">

- **29–36** — المفاصل الـ 21 التي احتفظ بها ExeCheck من مفاصل Azure Kinect الـ 32 (مذكورة في
  `joints21_handfoot.txt`؛ والقارئ يتحقق أن الملف مطابق).

### الأسطر 38–47 — MediaPipe ‏(33 نقطة)

</div>

```python
# MediaPipe Pose / BlazePose (our app, KERAAL blazepose files, MobiPhysio, QEVD)
MEDIAPIPE_33 = [
    "nose", "left_eye_inner", "left_eye", "left_eye_outer",
    "right_eye_inner", "right_eye", "right_eye_outer", "left_ear", "right_ear",
    "mouth_left", "mouth_right", "left_shoulder", "right_shoulder",
    "left_elbow", "right_elbow", "left_wrist", "right_wrist",
    "left_pinky", "right_pinky", "left_index", "right_index", "left_thumb", "right_thumb",
    "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle",
    "left_heel", "right_heel", "left_foot_index", "right_foot_index",
]
```

<div dir="rtl" markdown="1">

- **39–47** — ترتيب MediaPipe الرسمي (نفس `landmarks.py` في التطبيق): ‏0 الأنف، 1–10 الوجه،
  ‏11–22 الذراعان واليدان، ‏23–32 الساقان والقدمان.

### الأسطر 49–55 — مفاصلنا المشتركة الـ 13

</div>

```python
# OUR COMMON SKELETON (phase 2): the 13 points every dataset has, in MediaPipe order
# (MediaPipe index 0, 11-16, 23-28), so the app can take them straight from MediaPipe.
COMMON_13 = [
    "head", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee",
    "left_ankle", "right_ankle",
]
```

<div dir="rtl" markdown="1">

- **49–50** — المرحلة 2 تحوّل كل شيء إلى هذه النقاط الـ 13، **بترتيب MediaPipe** (أرقام MediaPipe ‏0 و 11–16 و 23–28).
  هكذا يستطيع التطبيق أخذ نفس النقاط الـ 13 مباشرة من MediaPipe.
- **51–55** — الرأس، الكتفان، المرفقان، الرسغان، الوركان، الركبتان، الكاحلان.

### الأسطر 57–75 — أي مفصل مصدر يصبح كل مفصل مشترك

</div>

```python
# Which source joint becomes each common joint (same order as COMMON_13).
# Note the different names for the same point: UI-PRMD "LeftUpperArm" = shoulder joint,
# "LeftForearm" = elbow, "LeftHand" = wrist, "LeftUpperLeg" = hip, "LeftLowerLeg" = knee, "LeftFoot" = ankle.
# "head" is the nose (MediaPipe, Azure) or the head centre (Kinect): about 10 cm apart, so use
# head-based measures as CHANGES from the person's own start, not as absolute values.
TO_COMMON_13 = {
    "mediapipe_33": ["nose", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
                     "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee",
                     "left_ankle", "right_ankle"],
    "kinect_v2_25": ["Head", "ShoulderLeft", "ShoulderRight", "ElbowLeft", "ElbowRight",
                     "WristLeft", "WristRight", "HipLeft", "HipRight", "KneeLeft", "KneeRight",
                     "AnkleLeft", "AnkleRight"],
    "azure_21": ["NOSE", "SHOULDER_LEFT", "SHOULDER_RIGHT", "ELBOW_LEFT", "ELBOW_RIGHT",
                 "WRIST_LEFT", "WRIST_RIGHT", "HIP_LEFT", "HIP_RIGHT", "KNEE_LEFT", "KNEE_RIGHT",
                 "ANKLE_LEFT", "ANKLE_RIGHT"],
    "uiprmd_kinect_22": ["Head", "LeftUpperArm", "RightUpperArm", "LeftForearm", "RightForearm",
                         "LeftHand", "RightHand", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg",
                         "RightLowerLeg", "LeftFoot", "RightFoot"],
}
```

<div dir="rtl" markdown="1">

- **57–61** — ملاحظات: أسماء UI-PRMD، وتحذير "الرأس": هو **الأنف** في MediaPipe/Azure لكنه **مركز الرأس** في Kinect
  (بينهما حوالي 10 سم). القياسات التي تستخدم الرأس يجب أن تكون **تغيّرات** عن بداية الشخص نفسه (مثل فحص رفع الكتف)،
  لا قيمًا مطلقة.
- **62–75** — لكل هيكل مصدر، الأسماء الـ 13 بالترتيب المشترك. مثال: ‏`"ShoulderLeft"` في Kinect يصبح `"left_shoulder"`.

### الأسطر 77–83 — `SKELETONS`: الاسم ← قائمة المفاصل

</div>

```python
SKELETONS = {
    "common_13": COMMON_13,
    "kinect_v2_25": KINECT_V2_25,
    "uiprmd_kinect_22": UIPRMD_KINECT_22,
    "azure_21": AZURE_21,
    "mediapipe_33": MEDIAPIPE_33,
}
```

<div dir="rtl" markdown="1">

- **77–83** — كائن `Recording` يحفظ اسم الهيكل فقط (مثل `"kinect_v2_25"`)؛ وهذا القاموس يجد قائمة المفاصل.

### الأسطر 86–97 — `_sym`: اكتب العظمة مرة واحدة واحصل على الجهتين

</div>

```python
def _sym(pairs):
    """Bones given once for the left side are repeated for the right side."""
    out = []
    for a, b in pairs:
        out.append((a, b))
        if "right" in (a + b).lower():          # already joins left and right (e.g. the shoulder line)
            continue
        for left, right in (("Left", "Right"), ("left", "right"), ("LEFT", "RIGHT")):
            if left in a or left in b:
                out.append((a.replace(left, right), b.replace(left, right)))
                break
    return out
```

<div dir="rtl" markdown="1">

- **86–87** — لرسم هيكل نسرد عظام الجهة اليسرى فقط؛ وهذه الدالة تضيف النسخة اليمنى.
- **90** — احتفظ بالعظمة كما هي.
- **91–92** — العظمة التي تصل اليسار باليمين أصلًا (مثل من كتف إلى كتف) يجب ألا تُنسخ
  (أصلحنا خطأً هنا: كانت تنشئ عظمة طولها صفر "right_shoulder–right_shoulder").
- **93–96** — الكتابات الثلاث لليسار/اليمين في الهياكل (`Left` و `left` و `LEFT`): استبدل وأضف العظمة المعكوسة.

### الأسطر 100–130 — `BONES`: الخطوط المرسومة

</div>

```python
# Bones, used only for drawing check pictures
BONES = {
    "common_13": _sym([
        ("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("head", "left_shoulder"),
        ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"), ("left_shoulder", "left_hip"),
        ("left_hip", "left_knee"), ("left_knee", "left_ankle"),
    ]),
    "kinect_v2_25": _sym([
        ("SpineBase", "SpineMid"), ("SpineMid", "SpineShoulder"), ("SpineShoulder", "Neck"), ("Neck", "Head"),
        ("SpineShoulder", "ShoulderLeft"), ("ShoulderLeft", "ElbowLeft"), ("ElbowLeft", "WristLeft"),
        ("WristLeft", "HandLeft"), ("SpineBase", "HipLeft"), ("HipLeft", "KneeLeft"),
        ("KneeLeft", "AnkleLeft"), ("AnkleLeft", "FootLeft"),
    ]),
    "uiprmd_kinect_22": _sym([
        ("Waist", "Spine"), ("Spine", "Chest"), ("Chest", "Neck"), ("Neck", "Head"), ("Head", "HeadTip"),
        ("Chest", "LeftCollar"), ("LeftCollar", "LeftUpperArm"), ("LeftUpperArm", "LeftForearm"),
        ("LeftForearm", "LeftHand"), ("Waist", "LeftUpperLeg"), ("LeftUpperLeg", "LeftLowerLeg"),
        ("LeftLowerLeg", "LeftFoot"), ("LeftFoot", "LeftLegToes"),
    ]),
    "azure_21": _sym([
        ("PELVIS", "SPINE_NAVEL"), ("SPINE_NAVEL", "SPINE_CHEST"), ("SPINE_CHEST", "NECK"), ("NECK", "NOSE"),
        ("SPINE_CHEST", "SHOULDER_LEFT"), ("SHOULDER_LEFT", "ELBOW_LEFT"), ("ELBOW_LEFT", "WRIST_LEFT"),
        ("WRIST_LEFT", "HAND_LEFT"), ("PELVIS", "HIP_LEFT"), ("HIP_LEFT", "KNEE_LEFT"),
        ("KNEE_LEFT", "ANKLE_LEFT"), ("ANKLE_LEFT", "FOOT_LEFT"),
    ]),
    "mediapipe_33": _sym([
        ("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("nose", "left_ear"),
        ("left_shoulder", "left_elbow"), ("left_elbow", "left_wrist"), ("left_shoulder", "left_hip"),
        ("left_hip", "left_knee"), ("left_knee", "left_ankle"), ("left_ankle", "left_foot_index"),
    ]),
}
```

<div dir="rtl" markdown="1">

- **100–130** — لكل هيكل، العظام (أزواج أسماء مفاصل) المستخدمة فقط في صور الفحص: الجذع، الذراعان، الساقان، والرأس.

---

## ‏`data_pipeline/recording.py` — الصيغة المشتركة

**الملف:** [`data_pipeline/recording.py`](../../../data_pipeline/recording.py) — 90 سطرًا

### الأسطر 1–8 — التوثيق

</div>

```python
"""The one object every reader returns: a Recording = one skeleton sequence + its labels.

Every dataset is different, but after phase 1 each one is a list of Recordings. Every phase
saves its result in its own folder:
    data/interim/<stage>/<dataset>/recordings.pkl   (the arrays)
    data/interim/<stage>/<dataset>/index.csv        (one row per recording, easy to open in Excel)
with stage = "1_read", "2_mapped", ...
"""
```

<div dir="rtl" markdown="1">

- **1–8** — كل مرحلة تحفظ نتيجتها في `data/interim/<stage>/<dataset>/`: المصفوفات في `recordings.pkl` وجدولًا في `index.csv`.

### الأسطر 9–21 — الاستيراد والمجلدات

</div>

```python
from __future__ import annotations

import json
import pickle
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
INTERIM = DATA / "interim"
```

<div dir="rtl" markdown="1">

- **9** — `from __future__ import annotations` تسمح بكتابة تلميحات أنواع مثل `float | None` بحرية
  (لا تُقيَّم أثناء تشغيل البرنامج).
- **11–17** — `json`، `pickle`، `dataclass`، `Path`، ‏numpy، و **pandas** (جداول، مثل Excel داخل Python).
- **19–21** — `ROOT` = مجلد المشروع (مستويان فوق هذا الملف)، و `DATA` = ‏`data/`، و `INTERIM` = ‏`data/interim/`.

### الأسطر 24–37 — `Recording`: تسلسل هيكل واحد + وسومه

</div>

```python
@dataclass
class Recording:
    rec_id: str                 # unique: "<dataset>/<original name>"
    dataset: str                # uiprmd, irds, keraal, execheck, kimore, mobiphysio, qevd
    subject: str                # the PERSON, prefixed with the dataset ("irds_101"); used for the person split
    exercise: str               # the dataset's own exercise name (mapped to our app names in phase 5)
    skeleton: str               # key of skeletons.SKELETONS
    joints: np.ndarray          # [frames, joints, dims] float32; NaN = joint not available in that frame
    units: str                  # "m", "cm", "normalized" (fraction of the image width/height)
    fps: float | None           # None if the source was stretched to a fixed number of frames
    segmented: bool | None      # True = one repetition, False = a whole set, None = unknown
    labels: dict = field(default_factory=dict)   # correct (1/0/None), error_type, body_part, score, ...
    meta: dict = field(default_factory=dict)     # everything else: side, group, source file, axes, ...
    extra: dict = field(default_factory=dict)    # more per-frame arrays: timestamps, tracking, visibility, ...
```

<div dir="rtl" markdown="1">

- **26** — `rec_id`: اسم فريد، مثل `irds/101_18_0_1_1_stand`.
- **27** — `dataset`: اسم قصير (`uiprmd`، `irds`، …).
- **28** — `subject`: **الشخص**، مسبوقًا باسم المجموعة (`irds_101`). يُستخدم لاحقًا لتقسيم التدريب والاختبار حسب الشخص —
  أهم حقل للحصول على نتائج صادقة.
- **29** — `exercise`: اسم التمرين في المجموعة نفسها (يُعاد تسميته بأسماء التطبيق في المرحلة 5).
- **30** — `skeleton`: أي قائمة مفاصل (مفتاح في `SKELETONS`).
- **31** — `joints`: المصفوفة `[frames, joints, 3]`؛ **NaN** حيث المفصل مفقود (وليس 0 أبدًا، لأن 0 موضع حقيقي).
- **32** — `units`: ‏`m`، `cm`، `normalized` (كسر من الصورة)، ولاحقًا `image_heights` و `spine_lengths`.
- **33** — `fps`: الإطارات في الثانية.
- **34** — `segmented`: ‏True = تكرار واحد، False = مجموعة كاملة، None = غير معروف.
- **35–37** — ثلاثة قواميس: `labels` (صحيح، نوع الخطأ، التقييم…)، و `meta` (كل شيء آخر: الجهة، المجموعة، ملف المصدر،
  المحاور…)، و `extra` (مصفوفات إضافية لكل إطار: الزمن، جودة التتبع، درجة الظهور…).

### الأسطر 39–55 — التحقق من الشكل، وخصائص مفيدة

</div>

```python
    def __post_init__(self):
        self.joints = np.asarray(self.joints, dtype=np.float32)
        if self.joints.ndim != 3:
            raise ValueError(f"{self.rec_id}: joints must be [frames, joints, dims], got {self.joints.shape}")

    @property
    def n_frames(self) -> int:
        return self.joints.shape[0]

    @property
    def duration_s(self) -> float | None:
        return self.n_frames / self.fps if self.fps else None

    @property
    def joint_names(self) -> list[str]:
        from .skeletons import SKELETONS
        return SKELETONS[self.skeleton]
```

<div dir="rtl" markdown="1">

- **39** — `__post_init__` تعمل مباشرة بعد دالة `__init__` التلقائية للـ dataclass.
- **40** — احفظ المفاصل كـ `float32` (نصف ذاكرة float64، ودقة كافية).
- **41–42** — ارفض أي شيء ليس ثلاثي الأبعاد: الشكل الخاطئ يُكتشف فورًا، وليس بعد ثلاث مراحل.
- **44–46** — عدد الإطارات. **48–50** — المدة بالثواني (الإطارات ÷ fps)، أو None.
- **52–55** — أسماء مفاصل هذا التسجيل (الاستيراد داخل الدالة لتجنب حلقة استيراد بين الملفين).

### الأسطر 57–75 — `index_row()`: صف واحد لـ `index.csv`

</div>

```python
    def index_row(self) -> dict:
        """One flat row for index.csv."""
        lab = self.labels
        row = {
            "rec_id": self.rec_id, "dataset": self.dataset, "subject": self.subject,
            "exercise": self.exercise, "skeleton": self.skeleton,
            "frames": self.n_frames, "joints": self.joints.shape[1], "dims": self.joints.shape[2],
            "units": self.units, "fps": self.fps,
            "duration_s": round(self.duration_s, 2) if self.duration_s else None,
            "segmented": self.segmented,
            "correct": lab.get("correct"), "error_type": lab.get("error_type"),
            "body_part": lab.get("body_part"), "score": lab.get("score"), "score_max": lab.get("score_max"),
            "nan_frac": round(float(np.isnan(self.joints).mean()), 4),
        }
        for k, v in self.meta.items():
            if isinstance(v, (str, int, float, bool)) or v is None:
                row[f"meta_{k}"] = v
        row["labels_json"] = json.dumps(lab, ensure_ascii=False, default=str)
        return row
```

<div dir="rtl" markdown="1">

- **60–70** — الحقائق الأساسية في قاموس مسطح واحد: المعرّفات، الشكل، الوحدات، fps، المدة، الوسوم، و `nan_frac`
  (نسبة القيم المفقودة).
- **71–73** — كل قيمة بسيطة في `meta` تصبح عمودًا `meta_<name>` (القوائم والقواميس تُتخطى).
- **74** — كل الوسوم كنص JSON في عمود واحد (`default=str` تحوّل أي شيء غير مألوف إلى نص).

### الأسطر 78–85 — `save_dataset()`

</div>

```python
def save_dataset(name: str, recordings: list[Recording], warnings: list[str], stage: str = "1_read") -> Path:
    out = INTERIM / stage / name
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "recordings.pkl", "wb") as f:   # plain dicts, so it loads without this package too
        pickle.dump([vars(r) for r in recordings], f, protocol=pickle.HIGHEST_PROTOCOL)
    pd.DataFrame([r.index_row() for r in recordings]).to_csv(out / "index.csv", index=False, encoding="utf-8")
    (out / "warnings.txt").write_text("\n".join(warnings) + ("\n" if warnings else ""), encoding="utf-8")
    return out
```

<div dir="rtl" markdown="1">

- **79–80** — مجلد المرحلة، مثل `data/interim/2_mapped/irds/`.
- **81–82** — احفظ كل التسجيلات بـ pickle. ‏`vars(r)` = حقول الكائن كـ **قاموس عادي**، فيُحمَّل الملف أيضًا بدون هذه الحزمة
  (يستطيع زميل فتحه بـ `pickle` وحدها).
- **83** — الجدول: صف لكل تسجيل ← `index.csv` (افتحه في Excel).
- **84** — التحذيرات، واحد في كل سطر.

### الأسطر 88–90 — `load_dataset()`

</div>

```python
def load_dataset(name: str, stage: str = "1_read") -> list[Recording]:
    with open(INTERIM / stage / name / "recordings.pkl", "rb") as f:
        return [Recording(**d) for d in pickle.load(f)]
```

<div dir="rtl" markdown="1">

- **89–90** — اقرأ ملف pickle وأعد كل قاموس إلى `Recording` (`**d` = القاموس كوسائط مسماة).

---

## ‏`data_pipeline/readers/common.py` — أدوات للقارئات

**الملف:** [`data_pipeline/readers/common.py`](../../../data_pipeline/readers/common.py) — 43 سطرًا

### الأسطر 1–8

</div>

```python
"""Small helpers shared by the readers."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from ..recording import DATA
```

<div dir="rtl" markdown="1">

- **8** — `..recording` = ملف `recording.py` في المجلد الأعلى (مجلد readers/ داخل data_pipeline/).

### الأسطر 11–16 — `raw_dir()`

</div>

```python
def raw_dir(folder: str) -> Path:
    """data/<folder>/raw, with a clear message if the dataset was not downloaded."""
    path = DATA / folder / "raw"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Download it first:  python data/download_data.py")
    return path
```

<div dir="rtl" markdown="1">

- **13–16** — `data/<folder>/raw`؛ وإن لم يوجد تخبرك رسالة واضحة أن تحمّله أولًا. ‏`read.py` يلتقط هذا الخطأ ويتخطى تلك المجموعة.

### الأسطر 19–27 — `read_table()`: أرقام من أي جدول نصي

</div>

```python
def read_table(path: Path) -> np.ndarray:
    """A text table of numbers -> [rows, cols]. Works with commas OR spaces (UI-PRMD mixes both)
    and ignores blank lines and trailing commas (IntelliRehabDS, KIMORE)."""
    lines = [ln for ln in Path(path).read_text().splitlines() if ln.strip()]
    values = " ".join(lines).replace(",", " ").split()
    table = np.array(values, dtype=np.float64)
    if table.size % len(lines):
        raise ValueError(f"{path}: rows have different lengths")
    return table.reshape(len(lines), -1)
```

<div dir="rtl" markdown="1">

- **20–21** — المشاكل التي يحلها: UI-PRMD تخلط الفواصل والمسافات؛ و IntelliRehabDS و KIMORE فيها فواصل زائدة في آخر السطر وأسطر فارغة.
- **22** — احتفظ بالأسطر غير الفارغة فقط.
- **23** — اجمع كل الأسطر، حوّل الفواصل إلى مسافات، وقسّم على المسافات ← قائمة طويلة واحدة من نصوص الأرقام.
- **24** — حوّلها كلها إلى أرقام دفعة واحدة (سريع).
- **25–26** — إن لم ينقسم العدد على عدد الأسطر بالتساوي، فهناك صف أطول أو أقصر ← خطأ
  (هكذا اكتشفنا أسطر KIMORE التي فيها 2–3 أشخاص).
- **27** — غيّر الشكل إلى `[صفوف، أعمدة]`.

### الأسطر 30–43 — `Log`: جمع مشاكل البيانات

</div>

```python
class Log:
    """Collects warnings (problems in the data) so they end up in the report."""

    def __init__(self, dataset: str):
        self.dataset = dataset
        self.items: list[str] = []

    def warn(self, msg: str):
        self.items.append(msg)

    def summary(self, limit: int = 15) -> list[str]:
        if len(self.items) <= limit:
            return self.items
        return self.items[:limit] + [f"... and {len(self.items) - limit} more of the same kind"]
```

<div dir="rtl" markdown="1">

- **30–35** — كائن صغير يحمل قائمة تحذيرات لمجموعة بيانات واحدة.
- **37–38** — `warn()`: أضف واحدًا. القارئات تستدعيها بدل التوقف عند ملف معطوب.
- **40–43** — `summary()`: أول 15 ثم "... and N more".

---

## ‏`data_pipeline/readers/__init__.py` — قائمة القارئات

**الملف:** [`data_pipeline/readers/__init__.py`](../../../data_pipeline/readers/__init__.py) — 14 سطرًا

</div>

```python
"""One reader per dataset. Each has  read(limit=None, log=None) -> iterator of Recording."""
from . import execheck, irds, keraal, kimore, mobiphysio, qevd, uiprmd

READERS = {
    "uiprmd": uiprmd.read,          # 01
    "irds": irds.read,              # 02
    "keraal": keraal.read,          # 03
    "execheck": execheck.read,      # 04
    "kimore": kimore.read,          # 05
    "mobiphysio": mobiphysio.read,  # 06 (runs MediaPipe on the videos, ~5 min the first time)
    "qevd": qevd.read,              # 07 (runs MediaPipe on 100 long videos: hours; not in the default run)
}
DEFAULT = ["uiprmd", "irds", "keraal", "execheck", "kimore", "mobiphysio"]
# 08 QEVD-FIT-300K: not downloaded.  09 FitAQA: already plain tables (parquet), nothing to read.
```

<div dir="rtl" markdown="1">

- **2** — استيراد ملفات القارئات السبعة (الصفحتان 06 و 07).
- **4–12** — الاسم ← دالة القراءة. ‏`read.py` يبحث عن المجموعة هنا.
- **13** — المجموعات التي تُقرأ عندما لا يُعطى اسم (QEVD مستثناة: تأخذ ساعات).
- **14** — لماذا لا يوجد قارئ لـ 08 و 09.

---

## ‏`data_pipeline/read.py` — أمر المرحلة 1

**الملف:** [`data_pipeline/read.py`](../../../data_pipeline/read.py) — 60 سطرًا

### الأسطر 1–14 — التوثيق (وهو أيضًا نص `--help`)

</div>

```python
"""Phase 1 (READ): read every dataset into the common Recording format.

    python -m data_pipeline.read                      # all datasets except qevd (~5-10 min first time)
    python -m data_pipeline.read uiprmd irds          # only some
    python -m data_pipeline.read keraal --limit 20    # quick try on 20 recordings
    python -m data_pipeline.read qevd --limit 2       # the slow one (MediaPipe on long videos)

Output (data/interim/1_read/):
    <dataset>/recordings.pkl   all recordings (load with data_pipeline.recording.load_dataset)
    <dataset>/index.csv        one row per recording (open in Excel)
    <dataset>/warnings.txt     problems found in the raw data
    report.md                  summary of everything
    skeleton_check.png         one skeleton per dataset, to check by eye
"""
```

<div dir="rtl" markdown="1">

- **3–6** — أوامر كمثال. **8–13** — ما يُكتب في `data/interim/1_read/`.

### الأسطر 15–25 — الاستيراد

</div>

```python
from __future__ import annotations

import argparse
import sys
import time
import traceback

from .readers import DEFAULT, READERS
from .readers.common import Log
from .recording import save_dataset
from .report import draw_check, write_report
```

<div dir="rtl" markdown="1">

- **20** — `traceback` يطبع الخطأ الكامل لمجموعة فشلت.
- **22–25** — القارئات، و `Log`، و `save_dataset`، ودوال التقرير.

### الأسطر 28–36 — الخيارات

</div>

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help=f"any of: {', '.join(READERS)} (default: {' '.join(DEFAULT)})")
    p.add_argument("--limit", type=int, help="read only the first N recordings of each dataset (for testing)")
    args = p.parse_args()
    names = args.datasets or DEFAULT
    unknown = [n for n in names if n not in READERS]
    if unknown:
        sys.exit(f"unknown dataset(s): {unknown}. Choose from: {', '.join(READERS)}")
```

<div dir="rtl" markdown="1">

- **30** — أسماء المجموعات (صفر أو أكثر). **31** — `--limit N` لتجربة سريعة.
- **33** — لم يُعطَ شيء ← القائمة الافتراضية.
- **34–36** — أسماء غير معروفة ← توقّف مع قائمة الأسماء الصحيحة.

### الأسطر 38–56 — القراءة والحفظ والتقرير

</div>

```python
    timings = {}
    for name in names:
        print(f"=== {name}")
        t0, log = time.time(), Log(name)
        try:
            recs = list(READERS[name](limit=args.limit, log=log))
        except FileNotFoundError as e:
            print(f"    skipped: {e}")
            continue
        except Exception:                      # one broken dataset must not stop the others
            print(f"    FAILED, nothing saved for {name}:")
            traceback.print_exc()
            continue
        out = save_dataset(name, recs, log.items, stage="1_read")
        timings[name] = time.time() - t0
        print(f"    {len(recs)} recordings, {len({r.subject for r in recs})} people, "
              f"{len(log.items)} warnings, {timings[name]:.0f} s -> {out}")
    print("report:", write_report("1_read", timings=timings))
    print("check picture:", draw_check("1_read"))
```

<div dir="rtl" markdown="1">

- **41** — وقت البدء و `Log` جديد.
- **43** — شغّل القارئ حتى النهاية (`list(...)` تجمع كل ما يُخرجه المولّد).
- **44–46** — المجموعة غير محمّلة ← تخطَّها.
- **47–50** — أي خطأ آخر ← اطبعه وتابع مع المجموعة التالية (مجموعة معطوبة يجب ألا توقف الباقي —
  أُضيف بعد أن أوقفت قيم `-∞` في IntelliRehabDS التشغيل الأول).
- **51** — احفظ في `data/interim/1_read/<name>/`.
- **52–54** — الزمن المستغرق ونتيجة في سطر: التسجيلات، الأشخاص، التحذيرات.
- **55–56** — التقرير وصورة الفحص لكل ما في `1_read`.

### الأسطر 59–60

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **59–60** — شغّل `main()` عند التشغيل المباشر.

---

## ‏`data_pipeline/report.py` — التقرير وصورة الفحص

**الملف:** [`data_pipeline/report.py`](../../../data_pipeline/report.py) — 138 سطرًا

### الأسطر 1–6 — التوثيق

</div>

```python
"""Report of a phase: a summary table per dataset + a picture with one skeleton from each dataset.

    data/interim/<stage>/report.md
    data/interim/<stage>/skeleton_check.png   (every skeleton must look like a person;
                                               the person's LEFT side is blue, RIGHT side orange)
"""
```

<div dir="rtl" markdown="1">

- **1–6** — مخرجا كل مرحلة؛ وفي الصورة يسار الشخص **أزرق** ويمينه **برتقالي**.

### الأسطر 7–23 — الاستيراد والثوابت

</div>

```python
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from .recording import INTERIM, load_dataset
from .skeletons import BONES, SKELETONS

ORDER = ["uiprmd", "irds", "keraal", "execheck", "kimore", "mobiphysio", "qevd"]
TITLES = {"uiprmd": "01 UI-PRMD", "irds": "02 IntelliRehabDS", "keraal": "03 KERAAL", "execheck": "04 ExeCheck",
          "kimore": "05 KIMORE", "mobiphysio": "06 MobiPhysio", "qevd": "07 QEVD-FIT-COACH"}
# one recording to draw per dataset: (exercise, prefer correct)
SHOW = {"uiprmd": "deep_squat", "irds": "shoulder_abduction_right", "keraal": "torso_rotation",
        "execheck": "squat", "kimore": "squatting", "mobiphysio": "abduction", "qevd": "workout"}
```

<div dir="rtl" markdown="1">

- **10** — تاريخ اليوم للتقرير.
- **15–16** — تحميل التسجيلات، وأسماء المفاصل / العظام.
- **18** — ترتيب المجموعات. **19–20** — عناوين جميلة.
- **22–23** — أي تمرين نرسم لكل مجموعة (تمرين يسهل التعرف عليه).

### الأسطر 26–41 — أداتان

</div>

```python
def _available(stage):
    return [d for d in ORDER if (INTERIM / stage / d / "index.csv").exists()]


def _label_text(df: pd.DataFrame) -> str:
    parts = []
    c = df["correct"]
    if c.notna().any():
        parts.append(f"correct {int((c == 1).sum())} / incorrect {int((c == 0).sum())}"
                     + (f" / unknown {int(c.isna().sum())}" if c.isna().any() else ""))
    if df["error_type"].notna().any():
        parts.append(f"{df['error_type'].nunique()} error types")
    if df["score"].notna().any():
        s = df["score"].dropna()
        parts.append(f"score {s.min():.0f}-{s.max():.0f} (mean {s.mean():.1f})")
    return "; ".join(parts) or "-"
```

<div dir="rtl" markdown="1">

- **26–27** — المجموعات التي لها `index.csv` في هذه المرحلة.
- **30–41** — نص قصير عن وسوم المجموعة: أعداد الصحيح/الخاطئ/غير المعروف، وعدد أنواع الأخطاء، ومدى التقييم ومتوسطه.
  ‏`(c == 1).sum()` تعدّ قيم True.

### الأسطر 44–61 — `write_report()`: صف ملخص لكل مجموعة

</div>

```python
def write_report(stage: str = "1_read", title: str = "Phase 1 (READ) report", command: str = "read",
                 timings: dict | None = None, extra_md: list[str] | None = None) -> str:
    rows, sections = [], []
    for d in _available(stage):
        df = pd.read_csv(INTERIM / stage / d / "index.csv")
        fps = df["fps"].dropna()
        seg = df["segmented"].map({True: "rep", False: "set"}).fillna("?").value_counts().to_dict()
        rows.append({
            "Dataset": TITLES[d], "Recordings": len(df), "People": df["subject"].nunique(),
            "Exercises": df["exercise"].nunique(), "Skeleton": df["skeleton"].iloc[0],
            "Units": df["units"].iloc[0],
            "FPS": (f"{fps.median():.0f}" + (f" ({fps.min():.0f}-{fps.max():.0f})" if fps.max() - fps.min() > 1 else "")
                    if len(fps) else "-"),
            "Hours": round(df["duration_s"].sum() / 3600, 2),
            "Rep / set": ", ".join(f"{k} {v}" for k, v in seg.items()),
            "Labels": _label_text(df),
            "Missing points": f"{df['nan_frac'].mean():.1%}",
        })
```

<div dir="rtl" markdown="1">

- **44–45** — المرحلة، العنوان، اسم الأمر، الأزمنة اختياريًا، ونص إضافي اختياريًا (المرحلة 2 تضيف فحوصها).
- **48** — اقرأ `index.csv` للمجموعة إلى جدول pandas.
- **49** — معدلات الإطارات.
- **50** — عُدّ التسجيلات التي هي تكرار واحد / مجموعة كاملة / غير معروف.
- **51–61** — الصف: التسجيلات، الأشخاص، التمارين، الهيكل، الوحدات، الـ FPS كـ "الوسيط (الأدنى–الأعلى)"، مجموع الساعات،
  أعداد التكرار/المجموعة، نص الوسوم، ومتوسط نسبة النقاط المفقودة.

### الأسطر 62–74 — قسم لكل مجموعة

</div>

```python
        warn = (INTERIM / stage / d / "warnings.txt").read_text(encoding="utf-8").strip().splitlines()
        ex = df.groupby("exercise").agg(recordings=("rec_id", "size"), people=("subject", "nunique"),
                                        correct=("correct", lambda s: int((s == 1).sum())),
                                        incorrect=("correct", lambda s: int((s == 0).sum())))
        text = [f"### {TITLES[d]}", "", ex.to_markdown(), ""]
        if warn:
            text += [f"**Problems found in the data ({len(warn)}):**", ""]
            text += [f"- {w}" for w in warn[:12]]
            if len(warn) > 12:
                text.append(f"- ... and {len(warn) - 12} more (see `data/interim/{stage}/{d}/warnings.txt`)")
        else:
            text.append("No problems found.")
        sections.append("\n".join(text))
```

<div dir="rtl" markdown="1">

- **62** — التحذيرات.
- **63–65** — جدول لكل تمرين: التسجيلات، الأشخاص، الصحيح، الخاطئ (`groupby` + `agg`).
- **66** — `to_markdown()` تحوّل الجدول إلى نص Markdown.
- **67–73** — أول 12 تحذيرًا ثم "… and N more"، أو "No problems found."

### الأسطر 75–85 — تجميع التقرير وحفظه

</div>

```python
    md = [f"# {title}", "", f"Made on {date.today()} by `python -m data_pipeline.{command}`.", "",
          "## Summary", "", pd.DataFrame(rows).to_markdown(index=False), "",
          "- **rep** = the file holds one repetition; **set** = a whole set (cut into reps in phase 4).",
          "- **Missing points** = joints with no value (NaN), e.g. frames where MediaPipe found no person.",
          "- Check `skeleton_check.png`: every dataset must look like a person.", ""]
    if timings:
        md += ["Reading time: " + ", ".join(f"{k} {v:.0f} s" for k, v in timings.items()), ""]
    md += (extra_md or []) + ["## Per dataset", ""] + sections
    out = INTERIM / stage / "report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return str(out)
```

<div dir="rtl" markdown="1">

- **75–79** — العنوان، التاريخ، جدول الملخص، وثلاثة أسطر شرح.
- **80–81** — أزمنة القراءة إن وُجدت.
- **82** — النص الإضافي (إن وُجد)، ثم قسم كل مجموعة.
- **83–85** — اكتب `report.md` وأعد مساره.

### الأسطر 88–104 — `draw_check()`: اختيار ما يُرسم

</div>

```python
def draw_check(stage: str = "1_read", title: str = "Phase 1 check") -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sets = _available(stage)
    fig, axes = plt.subplots(1, len(sets), figsize=(2.6 * len(sets), 4.2))
    axes = np.atleast_1d(axes)
    for ax, d in zip(axes, sets):
        recs = load_dataset(d, stage)
        pick = [r for r in recs if r.exercise.startswith(SHOW[d]) and r.labels.get("correct") in (1, None)
                and np.isfinite(r.joints).all(axis=(1, 2)).mean() > 0.8] or recs
        rec = pick[0]
        names = SKELETONS[rec.skeleton]
        y_down = "y DOWN" in rec.meta.get("axes", "")
        good = np.flatnonzero(np.isfinite(rec.joints).all(axis=(1, 2)))
        frames = [good[0], good[len(good) // 2]] if len(good) else []
```

<div dir="rtl" markdown="1">

- **89–91** — ‏matplotlib (الرسوم البيانية). ‏`use("Agg")` = ارسم في ملف دون فتح نافذة.
- **94–95** — رسم صغير لكل مجموعة، جنبًا إلى جنب.
- **97–100** — حمّل المجموعة؛ اختر تسجيلًا للتمرين المختار، صحيحًا (أو بدون وسم)، فيه 80% على الأقل من الإطارات كاملة؛
  وإن لم يوجد خذ أي تسجيل.
- **101–102** — أسماء مفاصله؛ وهل محور y فيه يتجه للأسفل (مكتوب في `meta["axes"]`).
- **103–104** — الإطارات التي لا مفصل مفقود فيها؛ ارسم الأول والأوسط.

### الأسطر 105–129 — الرسم والحفظ

</div>

```python
        for f, faded, lw in zip(frames, (True, False), (1.5, 2.6)):
            p = rec.joints[f].copy()
            if rec.units == "normalized" and rec.meta.get("width") and rec.meta.get("height"):
                p[:, 0] *= rec.meta["width"] / rec.meta["height"]     # fractions -> true proportions
            for a, b in BONES[rec.skeleton]:
                i, j = names.index(a), names.index(b)
                both = (a + b).lower()
                side = ("mid" if "left" in both and "right" in both else
                        "left" if "left" in both else "right" if "right" in both else "mid")
                color = {"left": "#1f6feb", "right": "#e8710a", "mid": "#555555"}[side]
                ax.plot([p[i, 0], p[j, 0]], [p[i, 1], p[j, 1]], color=color, lw=lw, alpha=0.3 if faded else 1)
        ax.set_aspect("equal")
        if y_down:
            ax.invert_yaxis()
        if "sensor's left" in rec.meta.get("axes", ""):
            ax.invert_xaxis()                    # Kinect x points to the sensor's left: flip to look natural
        ax.set_xticks([]), ax.set_yticks([])
        ax.set_title(f"{TITLES[d]}\n{rec.exercise}\n{rec.rec_id.split('/')[-1][:22]}", fontsize=7.5)
    fig.suptitle(f"{title}: start of the recording (faded) and middle (solid). "
                 "Person's LEFT = blue, RIGHT = orange", fontsize=10)
    fig.tight_layout()
    out = INTERIM / stage / "skeleton_check.png"
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return str(out)
```

<div dir="rtl" markdown="1">

- **105** — مرّتان: الإطار الأول باهت (رفيع)، والأوسط واضح (سميك).
- **106–108** — انسخ النقاط؛ ولكسور MediaPipe مدّد x بنسبة العرض ÷ الارتفاع حتى يظهر الجسم بنسبه الحقيقية (وإلا يبدو منضغطًا).
- **109–115** — كل عظمة: زرقاء إن كانت على اليسار، برتقالية على اليمين، رمادية في الوسط (العظمة التي تلمس الجهتين تُعد وسطًا)؛
  و `alpha` = الشفافية.
- **116** — مقياس متساوٍ على المحورين (الدائرة تبقى دائرة).
- **117–120** — اقلب محور y لبيانات الصور (y للأسفل)، واقلب x لبيانات Kinect الخام (x فيها نحو يسار الجهاز) —
  للرسم فقط، والبيانات لا تتغير.
- **121–122** — بدون أرقام على المحاور؛ وعنوان من 3 أسطر (المجموعة، التمرين، التسجيل).
- **123–129** — العنوان الرئيسي، تنسيق محكم، الحفظ كـ `skeleton_check.png`، وإغلاق الشكل (لتحرير الذاكرة).

### الأسطر 132–138

</div>

```python
def main():
    print(write_report())
    print(draw_check())


if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **132–138** — `python -m data_pipeline.report` يعيد بناء تقرير وصورة المرحلة 1.

---

## ‏`data_pipeline/precache.py` — ‏MediaPipe على فيديوهات كثيرة معًا

**الملف:** [`data_pipeline/precache.py`](../../../data_pipeline/precache.py) — 58 سطرًا

### الأسطر 1–8 — التوثيق

</div>

```python
"""Run MediaPipe on many videos AT THE SAME TIME and save the results in the pose cache.
The readers then find every video already done, so `python -m data_pipeline.read` is fast.

    python -m data_pipeline.precache keraal --workers 4
    python -m data_pipeline.precache mobiphysio qevd --workers 4

Safe to stop and restart: finished videos are skipped.
"""
```

<div dir="rtl" markdown="1">

- **1–8** — يشغّل MediaPipe على عدة فيديوهات **في نفس الوقت** ويحفظ النتائج في الذاكرة المؤقتة (cache) التي تستخدمها القارئات.
  آمن للإيقاف وإعادة التشغيل.

### الأسطر 9–18 — الاستيراد والإعدادات

</div>

```python
from __future__ import annotations

import argparse
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from .recording import DATA
from .readers.video_pose import pose_from_video

STRIDE = {"qevd": 2}
```

<div dir="rtl" markdown="1">

- **13** — `ProcessPoolExecutor` يشغّل العمل في عدة **عمليات منفصلة** (كل واحدة تستخدم نواة معالج خاصة بها)؛
  و `as_completed` تعطي النتائج بترتيب انتهائها.
- **16** — الدالة التي تشغّل MediaPipe على فيديو واحد وتحفظه (الصفحة 07).
- **18** — ‏QEVD تستخدم إطارًا من كل اثنين (فيديوهاتها طويلة).

### الأسطر 21–28 — `videos_of()`: ملفات فيديو المجموعة

</div>

```python
def videos_of(dataset: str):
    if dataset == "keraal":
        return sorted((DATA / "03_KERAAL" / "raw").glob("group*/videos/*-Anon-*.*"))
    if dataset == "mobiphysio":
        return sorted((DATA / "06_MobiPhysio" / "raw" / "videos").glob("*.mp4"))
    if dataset == "qevd":
        return sorted((DATA / "07_QEVD-FIT-COACH" / "raw").glob("*/long_range_videos/*.mp4"))
    raise SystemExit(f"no videos for {dataset}; choose keraal, mobiphysio or qevd")
```

<div dir="rtl" markdown="1">

- **22–27** — نفس أنماط الملفات التي تستخدمها القارئات (KERAAL: الفيديوهات المجهّلة لكل مجموعة).
- **28** — أي اسم آخر ← توقّف برسالة.

### الأسطر 31–35 — `_one()`: مهمة عامل واحد

</div>

```python
def _one(args):
    video, dataset, stride = args
    t0 = time.time()
    out = pose_from_video(video, dataset, stride=stride)
    return video.name, len(out["joints"]), time.time() - t0
```

<div dir="rtl" markdown="1">

- **32–35** — شغّل (أو حمّل من الذاكرة المؤقتة) فيديو واحدًا؛ وأعد اسمه وعدد إطاراته والزمن المستغرق.
  يجب أن تكون دالة على المستوى الأعلى حتى يمكن إرسالها إلى عملية أخرى.

### الأسطر 38–54 — `main()`

</div>

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="+")
    p.add_argument("--workers", type=int, default=4, help="videos processed at the same time (default 4)")
    args = p.parse_args()
    for ds in args.datasets:
        jobs = [(v, ds, STRIDE.get(ds, 1)) for v in videos_of(ds)]
        print(f"=== {ds}: {len(jobs)} videos, {args.workers} at a time", flush=True)
        t0, done = time.time(), 0
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for fut in as_completed([pool.submit(_one, j) for j in jobs]):
                name, frames, sec = fut.result()
                done += 1
                left = (time.time() - t0) / done * (len(jobs) - done)
                print(f"    {done}/{len(jobs)}  {name:42s} {frames:5d} frames {sec:5.1f} s   ~{left / 60:.0f} min left",
                      flush=True)
        print(f"    done in {(time.time() - t0) / 60:.1f} min", flush=True)
```

<div dir="rtl" markdown="1">

- **40–41** — اسم مجموعة أو أكثر؛ و `--workers` (الافتراضي 4).
- **44** — مهمة لكل فيديو.
- **47** — ابدأ مجموعة العمليات العاملة؛ و `with` تغلقها في النهاية.
- **48** — أرسل كل المهام؛ وخذ النتائج عند انتهائها.
- **49–53** — عُدّ، وقدّر الزمن المتبقي (متوسط الزمن لكل فيديو × الفيديوهات المتبقية)، واطبع سطرًا.
  ‏`flush=True` تجعل كل سطر يظهر فورًا في السجل.
- **54** — مجموع الدقائق.

> **فكرة أساسية — العمليات المتوازية.** الفيديو الواحد يأخذ حوالي 11 ثانية. واحدًا بعد الآخر: ‏841 فيديو ≈ 2.6 ساعة.
> ‏4 عمّال على حاسوب بـ 12 نواة: ‏4 فيديوهات معًا، أسرع 4 مرات تقريبًا (تشغيل KERAAL الحقيقي استغرق 36 دقيقة). كل عامل عملية Python منفصلة
> لها MediaPipe خاصة بها؛ ولأن كل فيديو يُكتب في ملف ذاكرة مؤقتة خاص به، فلا يتصادمون أبدًا.

### الأسطر 57–58

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **57–58** — شغّل `main()` عند التشغيل المباشر. (على Windows هذا الشرط **ضروري** مع `ProcessPoolExecutor`:
  كل عامل يعيد استيراد الملف ويجب ألا يبدأ البرنامج كله من جديد.)

---

## الخلاصة
- ‏`skeletons.py` = أي مفصل في أي عمود، لكل صيغة، بالإضافة إلى المفاصل الـ 13 المشتركة.
- ‏`Recording` = تسلسل واحد + وسوم + meta + مصفوفات إضافية؛ يُحفظ كقواميس عادية في `recordings.pkl` مع `index.csv`.
- ‏`read.py` يشغّل كل قارئ، ويستمر إن فشل أحدها، ويحفظ في `1_read/`، ويكتب تقريرًا + صورة.
- ‏`precache.py` يشغّل MediaPipe على عدة فيديوهات بالتوازي؛ ثم تحمّل القارئات النتائج المحفوظة.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
