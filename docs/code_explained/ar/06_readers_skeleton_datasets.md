<div dir="rtl" markdown="1">

# ‏06 — قارئات مجموعات بيانات الهياكل

**القارئ** يفتح الملفات الخام لمجموعة بيانات واحدة ويُخرج (`yield`) كائن `Recording` (الصفحة 05) لكل تسجيل،
مع المفاصل والوسوم و meta. هذه الصفحة تغطي المجموعات الأربع المسجلة بكاميرا عمق (Kinect)، والتي تحتوي هياكل
ثلاثية الأبعاد جاهزة: UI-PRMD و IntelliRehabDS و ExeCheck و KIMORE.

القارئات الأربعة لها نفس الشكل:

</div>

```python
def read(limit=None, log=None):
    log = log or Log("<dataset>")          # collect data problems
    for <each raw file>:
        <parse it, fix its traps, log.warn(...) on problems>
        yield Recording(...)
        if limit and count >= limit: return  # --limit for quick tries
```

<div dir="rtl" markdown="1">

---

## ‏`readers/uiprmd.py` — UI-PRMD (المجموعة 01)

**الملف:** [`data_pipeline/readers/uiprmd.py`](../../../data_pipeline/readers/uiprmd.py) — 125 سطرًا

### الأسطر 1–13 — التوثيق: الفخ والحل

</div>

```python
"""UI-PRMD reader (dataset 01): Kinect skeletons, correct + incorrect, segmented + full recordings.

TRAP: the Kinect "positions" files are RELATIVE: each joint is stored as an offset from its
parent joint, in the parent's rotated frame. Only joint 0 (Waist) is absolute. The real body
shape must be rebuilt with the joint angles (forward kinematics), following the chains of the
authors' MATLAB file  raw/UI-PRMD Visualize/Animation.m.
FIX: Animation.m combines the 3 angles as R = Rz*Ry*Rx and the authors say the lower body then
looks wrong (m03, m04, m05). We tested all 36 column/order combinations: R = Rz*Rx*Ry (the
usual Brekel/BVH "ZXY" order) keeps the feet still during deep squats (5.9 cm of movement
vs 41.9 cm with Rz*Ry*Rx) and gives the same arms. So we use ZXY.

Vicon files (39 markers) and "Reduced Data" (Vicon angles + quality scores) are not read here.
"""
```

<div dir="rtl" markdown="1">

- **3–6** — **الفخ**: مواضع Kinect في UI-PRMD **نسبية**. كل مفصل محفوظ كإزاحة عن المفصل الأب، مُدارة بدوران الأب؛
  والخصر فقط مطلق. يجب إعادة بناء الجسم الحقيقي مفصلًا بعد مفصل من الزوايا ("الحركيات الأمامية / forward kinematics").
- **7–10** — **الحل**: كود MATLAB الخاص بالمؤلفين يجمع الزوايا الثلاث بالترتيب Z·Y·X، وهذا يكسر الساقين.
  جرّبنا كل التركيبات الـ 36؛ والترتيب Z·X·Y يبقي القدمين ثابتتين في السكوات العميق (5.9 سم بدل 41.9 سم).
- **12** — بيانات Vicon و "Reduced Data" لا تُقرأ (حتى الآن).

### الأسطر 14–21 — الاستيراد

</div>

```python
from __future__ import annotations

import re

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir, read_table
```

<div dir="rtl" markdown="1">

- **16** — `re` لنمط أسماء الملفات. **20–21** — `Recording` والأدوات من الصفحة 05.

### الأسطر 23–31 — أسماء الحركات والجهات

</div>

```python
MOVEMENTS = {
    1: "deep_squat", 2: "hurdle_step", 3: "inline_lunge", 4: "side_lunge", 5: "sit_to_stand",
    6: "standing_active_straight_leg_raise", 7: "standing_shoulder_abduction",
    8: "standing_shoulder_extension", 9: "standing_shoulder_internal_external_rotation",
    10: "standing_shoulder_scaption",
}
RIGHT_SIDE = {6, 7, 8, 9, 10}         # Animation.m: "Right leg raise", "Right arm raise", ...
LEFT_SIDE_SUBJECTS = {7, 10}          # measured in phase 2: s07 and s10 do m06-m10 with the LEFT side
                                      # (the README's "subject used a different arm/leg")
```

<div dir="rtl" markdown="1">

- **23–28** — رقم الحركة ← الاسم (`m01` = السكوات العميق، `m07` = رفع الكتف الجانبي، …).
- **29** — الحركات 6–10 تُؤدى بجهة واحدة (كود المؤلفين يقول "right").
- **30–31** — لكن الشخصين **s07 و s10 يستخدمان الجهة اليسرى** — قسناها في المرحلة 2 (الصفحة 08): رسغهما/كاحلهما الأيسر
  هو الذي يتحرك، وليس الأيمن.

### الأسطر 33–41 — المجلدات وأسماء الملفات ومعدل الإطارات

</div>

```python
# (folder, one repetition per file?, correct?)
FOLDERS = [
    ("Segmented Movements", True, 1),
    ("Incorrect Segmented Movements", True, 0),
    ("Movements", False, 1),
    ("Incorrect Movements", False, 0),
]
FILE_RE = re.compile(r"^m(\d+)_s(\d+)(?:_e(\d+))?_positions(_inc)?\.txt$")
FPS = 30.0   # Kinect v2 (Brekel Pro Body); a full file of 10 deep squats has ~765 frames = ~2.5 s per rep
```

<div dir="rtl" markdown="1">

- **34–39** — المجلدات الأربعة: (الاسم، تكرار واحد في كل ملف؟، صحيح؟). ‏"Segmented" = تكرار واحد في كل ملف؛
  و "Movements" الكاملة فيها 10 تكرارات في كل ملف (مفيدة لاحقًا لاختبار عدّاد التكرارات).
- **40** — تعبير نمطي لأسماء مثل `m01_s05_e03_positions_inc.txt`: ‏`(\d+)` تلتقط رقم الحركة والشخص والحلقة الاختيارية
  (`(?:_e(\d+))?` = "ربما")؛ و `(_inc)?` = ربما خاطئ.
- **41** — ‏Kinect v2 يسجّل 30 إطارًا في الثانية.

### الأسطر 44–53 — `euler_zxy()`: ‏3 زوايا ← مصفوفة دوران

</div>

```python
def euler_zxy(angles_deg: np.ndarray) -> np.ndarray:
    """[..., 3] angles (x, y, z) in degrees -> [..., 3, 3] rotation R = Rz * Rx * Ry (Brekel/BVH order;
    Animation.m uses Rz * Ry * Rx, which breaks the legs, see the note at the top)."""
    gx, by, az = np.moveaxis(np.radians(angles_deg), -1, 0)
    cx, sx, cy, sy, cz, sz = np.cos(gx), np.sin(gx), np.cos(by), np.sin(by), np.cos(az), np.sin(az)
    one, zero = np.ones_like(gx), np.zeros_like(gx)
    rx = np.stack([one, zero, zero, zero, cx, -sx, zero, sx, cx], -1).reshape(*gx.shape, 3, 3)
    ry = np.stack([cy, zero, sy, zero, one, zero, -sy, zero, cy], -1).reshape(*gx.shape, 3, 3)
    rz = np.stack([cz, -sz, zero, sz, cz, zero, zero, zero, one], -1).reshape(*gx.shape, 3, 3)
    return rz @ rx @ ry
```

<div dir="rtl" markdown="1">

- **47** — افصل البعد الأخير إلى الزوايا الثلاث (x، y، z) بالراديان. ‏`moveaxis(..., -1, 0)` تضع "3" أولًا لنفكّها.
- **48–49** — جيوب التمام والجيوب؛ ومصفوفات آحاد وأصفار بالشكل المناسب.
- **50–52** — مصفوفات الدوران الأساسية الثلاث (حول x، حول y، حول z)، تُبنى لكل إطار ومفصل دفعة واحدة،
  ويُعاد تشكيل كل منها إلى `3 × 3`.
- **53** — **الترتيب مهم**: ‏`Rz @ Rx @ Ry` ‏(Z·X·Y). ‏`@` ضرب المصفوفات.

> **فكرة أساسية — ترتيب الدوران.** الدوران 90° حول x ثم 90° حول y **لا** يعطي نفس نتيجة y ثم x. إن كان الترتيب خاطئًا،
> تكبر الأخطاء الصغيرة عند الورك على طول الساق (ورك ← ركبة ← كاحل ← أصابع)، ولهذا جعل ترتيب المؤلفين Z·Y·X القدمين "تطيران"
> حتى 60 سم بينما بدت الذراعان سليمتين.

### الأسطر 56–63 — `forward_kinematics()`: البداية

</div>

```python
def forward_kinematics(rel: np.ndarray, ang: np.ndarray) -> np.ndarray:
    """rel, ang: [frames, 22, 3] (relative offsets, Euler angles in degrees) -> absolute [frames, 22, 3]."""
    R = euler_zxy(ang)                       # rotation of every joint, [T, 22, 3, 3]
    out = np.zeros_like(rel)
    out[:, 0] = rel[:, 0]                    # Waist is absolute

    def place(j, parent, rot):
        out[:, j] = np.einsum("tij,tj->ti", rot, rel[:, j]) + out[:, parent]
```

<div dir="rtl" markdown="1">

- **58** — مصفوفة دوران لكل مفصل وإطار: الشكل `[T, 22, 3, 3]`.
- **59–60** — نتيجة فارغة؛ والخصر (المفصل 0) يُنسخ كما هو (فهو مطلق).
- **62–63** — `place(j, parent, rot)`: موضع المفصل j = إزاحته مُدارة بـ `rot` + موضع الأب.
  ‏`einsum("tij,tj->ti")` = "مصفوفة × متجه" لكل إطار (المقدمة 4.5).

### الأسطر 65–82 — `forward_kinematics()`: السلاسل

</div>

```python
    # chains exactly as in Animation.m (MATLAB joint k = index k-1 here)
    rot = R[:, 0]                                            # spine, chest, neck, head, head tip
    for j in range(1, 6):
        place(j, j - 1, rot)
        rot = rot @ R[:, j]
    for start in (6, 10):                                    # left arm 6-9, right arm 10-13 (from the chest)
        rot = R[:, 2]
        place(start, 2, rot)
        for j in range(start + 1, start + 4):
            rot = rot @ R[:, j - 1]
            place(j, j - 1, rot)
    for start in (14, 18):                                   # left leg 14-17, right leg 18-21 (from the waist)
        rot = R[:, 0]
        place(start, 0, rot)
        for j in range(start + 1, start + 4):
            rot = rot @ R[:, j - 1]
            place(j, j - 1, rot)
    return out
```

<div dir="rtl" markdown="1">

- **66–69** — سلسلة العمود الفقري: الخصر ← العمود ← الصدر ← الرقبة ← الرأس ← قمة الرأس. بعد وضع كل مفصل،
  يُضاف دورانه هو إلى الدوران المتراكم (`rot = rot @ R[:, j]`).
- **70–75** — الذراعان تبدآن من الصدر (المفصل 2): الترقوة ← الكتف ← المرفق ← الرسغ.
- **76–81** — الساقان تبدآن من الخصر (المفصل 0): الورك ← الركبة ← الكاحل ← الأصابع.
- **82** — المواضع المطلقة.

> **مثال بدون دوران** (الاختبار يفعل هذا): الخصر على ارتفاع 100، وكل عظمة 10 "للأعلى". إذن
> الرأس = ‏100 + 4×10 = ‏140، واليد اليسرى = الصدر (120) + 4×10 = ‏160.

### الأسطر 85–104 — `read()`: إيجاد كل ملف والتحقق منه

</div>

```python
def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("uiprmd")
    root = raw_dir("01_UI-PRMD")
    count = 0
    for folder, segmented, correct in FOLDERS:
        pos_dir, ang_dir = root / folder / "Kinect" / "Positions", root / folder / "Kinect" / "Angles"
        for path in sorted(pos_dir.glob("*.txt")):
            m = FILE_RE.match(path.name)
            if not m:
                log.warn(f"unexpected file name: {folder}/{path.name}")
                continue
            mov, subj, ep = int(m.group(1)), int(m.group(2)), m.group(3)
            ang_path = ang_dir / path.name.replace("_positions", "_angles")
            if not ang_path.exists():
                log.warn(f"angles file missing for {folder}/{path.name}")
                continue
            rel, ang = read_table(path), read_table(ang_path)
            if rel.shape != ang.shape or rel.shape[1] != 66:
                log.warn(f"{folder}/{path.name}: positions {rel.shape} vs angles {ang.shape}, expected (*, 66)")
                continue
```

<div dir="rtl" markdown="1">

- **89–91** — كل مجلد، وكل ملف مواضع فيه (مرتبة، ليبقى الترتيب ثابتًا دائمًا).
- **92–95** — الاسم يجب أن يطابق النمط؛ وإلا تحذير.
- **96** — أرقام الحركة والشخص والحلقة من الاسم.
- **97–100** — ملف الزوايا المطابق (نفس الاسم مع `_angles`)؛ مفقود ← تحذير.
- **101** — اقرأ الجدولين (فواصل أو مسافات — `read_table`، الصفحة 05).
- **102–104** — يجب أن يكون لهما نفس الشكل و 66 عمودًا (‏22 مفصلًا × 3).

### الأسطر 105–125 — إعادة بناء الجسم وإخراج التسجيل

</div>

```python
            frames = rel.shape[0]
            joints = forward_kinematics(rel.reshape(frames, 22, 3), ang.reshape(frames, 22, 3))
            name = path.name.replace("_positions", "").removesuffix(".txt") + ("" if segmented else "_full")
            yield Recording(
                rec_id=f"uiprmd/{name}", dataset="uiprmd", subject=f"uiprmd_s{subj:02d}",
                exercise=MOVEMENTS[mov], skeleton="uiprmd_kinect_22", joints=joints,
                units="cm", fps=FPS, segmented=segmented,
                labels={"correct": correct},
                meta={
                    "movement": f"m{mov:02d}", "episode": int(ep) if ep else None,
                    "side": (("left" if subj in LEFT_SIDE_SUBJECTS else "right") if mov in RIGHT_SIDE
                             else None),
                    "reps_in_file": 1 if segmented else 10,
                    "axes": "x right, y up, z toward the camera",
                    "source": f"{folder}/Kinect/Positions/{path.name}",
                },
                extra={"joint_angles_deg": ang.reshape(frames, 22, 3).astype(np.float32)},
            )
            count += 1
            if limit and count >= limit:
                return
```

<div dir="rtl" markdown="1">

- **105–106** — أعد بناء الجسم المطلق من الإزاحات + الزوايا.
- **107** — المعرّف: اسم الملف بدون `_positions` و `.txt`؛ والملفات الكاملة تأخذ `_full`.
- **109–112** — الشخص `uiprmd_s05`؛ الوحدة سم؛ ‏30 إطارًا/ث؛ صحيح 1/0 من المجلد.
- **114–116** — رمز الحركة، والحلقة، والجهة (يسار لـ s07/s10 ويمين للباقين، للحركات 6–10 فقط).
- **117** — تكرار واحد في الملف المقسّم، و 10 في الملف الكامل.
- **118** — المحاور: x لليمين، y للأعلى، z نحو الكاميرا (مقاسة في المرحلة 2).
- **121** — الزوايا الأصلية محفوظة أيضًا (`extra`).
- **123–125** — توقّف مبكرًا إن وصلنا إلى `--limit`.

---

## ‏`readers/irds.py` — IntelliRehabDS (المجموعة 02)

**الملف:** [`data_pipeline/readers/irds.py`](../../../data_pipeline/readers/irds.py) — 115 سطرًا

### الأسطر 1–17 — التوثيق

</div>

```python
"""IntelliRehabDS reader (dataset 02): Kinect v2 skeletons of patients + healthy people, one rep per file.

We read RawData/ (not Simplified/) because it also has the time of every frame, the 2D image
position of every joint, and the tracking quality (Tracked / Inferred / NotTracked).
Line format:  frame_no, ?, time_ms, (JointName, State, x, y, z, u, v), ... 25 joints

Problems handled:
  - CorrectLabel "3" is not documented (12 files): stored as correct=None, raw value kept.
  - The position is written 5 ways (stand, Stand-frame, sit, chair, wheelchair): normalised.
  - Subject 217 stopped mid-recording (authors excluded it): flagged in meta["exclude_reason"].
  - Some 2D image positions are written as "-∞" / "∞" (joint outside the picture): stored as NaN.
  - SIDES: we name every one-side gesture by the side of the person's body that MOVES (checked in
    phase 2 with elbow / shoulder angles and ankle movement, which do not depend on the axes):
    gesture 0 bends the RIGHT elbow (119 deg vs 3 deg), 1 the left, 2/4/7 the right side, 3/5/8 the
    left. This is the opposite of the left/right we first took from the paper's list, so the
    paper's names are from the camera's point of view. meta["gesture_id"] keeps the original number.
"""
```

<div dir="rtl" markdown="1">

- **3–5** — نقرأ `RawData/` لأن كل سطر فيه أيضًا زمن الإطار، وموضع كل مفصل في الصورة 2D، وجودة تتبعه.
  **5** يعرض صيغة السطر.
- **7–16** — المشاكل الخمس التي يعالجها هذا القارئ، ومنها **أسماء الجهات**: قائمة الإيماءات التي استخدمناها أولًا سمّت
  الجهات بالعكس؛ وبالقياس على البيانات (الصفحة 08) الإيماءة 0 تثني المرفق **الأيمن**.

### الأسطر 18–24 — الاستيراد

</div>

```python
from __future__ import annotations

import numpy as np

from ..recording import Recording
from ..skeletons import KINECT_V2_25
from .common import Log, raw_dir
```

<div dir="rtl" markdown="1">

- **23** — ترتيب مفاصل Kinect (للتحقق من ترتيب كل سطر وإصلاحه).

### الأسطر 26–36 — الجداول

</div>

```python
# Gesture labels 0-8, named by the side of the person's body that moves (measured, see above)
GESTURES = {
    0: "elbow_flexion_right", 1: "elbow_flexion_left",
    2: "shoulder_flexion_right", 3: "shoulder_flexion_left",
    4: "shoulder_abduction_right", 5: "shoulder_abduction_left",
    6: "shoulder_forward_elevation", 7: "side_tap_right", 8: "side_tap_left",
}
POSITIONS = {"stand": "standing", "Stand-frame": "standing_with_frame", "sit": "seated",
             "chair": "seated", "wheelchair": "wheelchair"}
STATES = {"Tracked": 2, "Inferred": 1, "NotTracked": 0}
CORRECT = {"1": 1, "2": 0}
```

<div dir="rtl" markdown="1">

- **27–32** — رقم الإيماءة ← الاسم، مع الجهة التي تتحرك فعلًا.
- **33–34** — خمس كتابات للوضعية ← كلمات قليلة نظيفة.
- **35** — جودة التتبع: ‏Tracked 2، و Inferred 1 (‏Kinect خمّن المفصل)، و NotTracked 0.
- **36** — وسم الصحة: "1" ← 1، و "2" ← 0 (و "3" غير موجود في الجدول ← None).

### الأسطر 39–44 — `_num()`

</div>

```python
def _num(text: str) -> float:
    """float, or NaN for values like '-∞' that Kinect writes when a joint is outside the picture."""
    try:
        return float(text)
    except ValueError:
        return float("nan")
```

<div dir="rtl" markdown="1">

- **39–44** — رقم، أو NaN إن لم يكن النص رقمًا. ‏Kinect يكتب `-∞` عندما يكون المفصل خارج الصورة؛ و `float("-∞")` تفشل،
  فنحفظ NaN بدل التوقف.

### الأسطر 47–69 — `parse_raw()`: ملف نصي واحد ← مصفوفات

</div>

```python
def parse_raw(text: str):
    """-> joints [T,25,3] (m), image_2d [T,25,2] (px), tracking [T,25], time_ms [T]."""
    joints, image, track, times = [], [], [], []
    for line in text.splitlines():
        if not line.startswith(tuple("0123456789")):
            continue                                   # "Version0.1" header
        head, *items = line.rstrip().rstrip(",").split(",(")
        times.append(float(head.split(",")[2]))
        names, j3, j2, st = [], [], [], []
        for item in items:
            name, state, x, y, z, u, v = item.rstrip(")").split(",")
            names.append(name)
            j3.append((_num(x), _num(y), _num(z)))
            j2.append((_num(u), _num(v)))
            st.append(STATES.get(state, -1))
        if names != KINECT_V2_25:
            order = [names.index(n) for n in KINECT_V2_25]
            j3, j2, st = [j3[i] for i in order], [j2[i] for i in order], [st[i] for i in order]
        joints.append(j3)
        image.append(j2)
        track.append(st)
    return (np.array(joints), np.array(image, dtype=np.float32),
            np.array(track, dtype=np.int8), np.array(times))
```

<div dir="rtl" markdown="1">

- **48** — تعيد المفاصل 3D، ونقاط الصورة 2D، وجودة التتبع، والأزمنة.
- **50–52** — تخطَّ الأسطر التي لا تبدأ برقم (ترويسة `Version0.1`).
- **53** — قسّم `35578,4,4113,(SpineBase,...),(SpineMid,...)` عند كل `,(`: الجزء الأول هو الترويسة، والباقي المفاصل الـ 25.
- **54** — الرقم الثالث في الترويسة هو الزمن بالملّي ثانية.
- **56–61** — كل مفصل: الاسم، الحالة، x و y و z (بالمتر)، u و v (بكسل الصورة).
- **62–64** — إن لم تكن المفاصل بالترتيب القياسي، أعد ترتيبها بالاسم.
- **65–67** — أضف هذا الإطار.
- **68–69** — حوّل القوائم إلى مصفوفات numpy.

### الأسطر 72–93 — `read()`: الاسم، التحليل، التحقق

</div>

```python
def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("irds")
    folder = raw_dir("02_IntelliRehabDS") / "SkeletonData" / "RawData"
    count = 0
    for path in sorted(folder.glob("*.txt")):
        parts = path.stem.split("_")
        if len(parts) != 6:
            log.warn(f"unexpected file name: {path.name}")
            continue
        subject, date_id, gesture, rep, correct_raw, position_raw = parts
        joints, image, track, times = parse_raw(path.read_bytes().decode("utf-8", errors="replace"))
        bad_2d = int(np.isnan(image).any(axis=2).sum())
        if bad_2d:
            log.warn(f"{path.name}: {bad_2d} 2D image points are not numbers (e.g. '-inf'), stored as NaN")
        if len(joints) < 2:
            log.warn(f"{path.name}: only {len(joints)} frame(s), skipped")
            continue
        fps = round(1000.0 / float(np.median(np.diff(times))), 1)
        if correct_raw not in CORRECT:
            log.warn(f"{path.name}: undocumented CorrectLabel '{correct_raw}' -> correct=None")
        if position_raw not in POSITIONS:
            log.warn(f"{path.name}: unknown position '{position_raw}'")
```

<div dir="rtl" markdown="1">

- **76–81** — اسم الملف من 6 أجزاء: الشخص، الجلسة، الإيماءة، التكرار، وسم الصحة، الوضعية.
- **82** — اقرأ البايتات وفكّها كـ UTF-8 (‏`errors="replace"` لا تتوقف أبدًا عند حرف غريب).
- **83–85** — عُدّ نقاط الصورة غير الرقمية وسجّل تحذيرًا.
- **86–88** — أقل من إطارين ← تخطَّ.
- **89** — معدل الإطارات الحقيقي من الأزمنة: ‏1000 ÷ وسيط الفجوة بالملّي ثانية (معظم الملفات ≈ 30؛ و 161 ملفًا أسقطت
  إطارات وهي أبطأ، لذا تستخدم المراحل اللاحقة `time_s`).
- **90–93** — تحذيرات للوسم المجهول "3" والوضعيات غير المعروفة.

### الأسطر 94–115 — meta والتسجيل

</div>

```python
        meta = {
            "gesture_id": int(gesture), "session": date_id, "repetition": int(rep),
            "position": POSITIONS.get(position_raw, position_raw), "position_raw": position_raw,
            "side": "right" if gesture in "0247" else "left" if gesture in "1358" else "both",
            "subject_id_prefix": subject[0],     # 1xx / 2xx / 3xx groups; meaning not documented
            "axes": "Kinect camera space (m): x to the sensor's left, y up, z away from the sensor",
            "source": f"SkeletonData/RawData/{path.name}",
        }
        if subject == "217":
            meta["exclude_reason"] = "stopped in the middle of the recording (excluded by the authors)"
        yield Recording(
            rec_id=f"irds/{path.stem}", dataset="irds", subject=f"irds_{subject}",
            exercise=GESTURES[int(gesture)], skeleton="kinect_v2_25", joints=joints,
            units="m", fps=fps, segmented=True,
            labels={"correct": CORRECT.get(correct_raw), "correct_label_raw": correct_raw},
            meta=meta,
            extra={"time_s": ((times - times[0]) / 1000.0).astype(np.float32),
                   "image_2d": image, "tracking": track},
        )
        count += 1
        if limit and count >= limit:
            return
```

<div dir="rtl" markdown="1">

- **95–98** — رقم الإيماءة، الجلسة، التكرار، الوضعية النظيفة والخام، الجهة التي تتحرك، وأول رقم من معرّف الشخص
  (‏1xx/2xx/3xx — معناه غير موثّق).
- **99** — محاور Kinect: ‏x نحو يسار **الجهاز**، و y للأعلى، و z بعيدًا عن الجهاز.
- **102–103** — الشخص 217 توقف في منتصف التسجيل: يُعلَّم (لا يُحذف — المراحل اللاحقة تقرر).
- **104–112** — التسجيل: الشخص `irds_<id>`، بالمتر، الـ fps الحقيقي، تكرار واحد في الملف، الوسم (والوسم الخام)، والإضافات:
  الزمن بالثواني من البداية، ونقاط 2D، وجودة التتبع.

---

## ‏`readers/execheck.py` — ExeCheck (المجموعة 04)

**الملف:** [`data_pipeline/readers/execheck.py`](../../../data_pipeline/readers/execheck.py) — 94 سطرًا

### الأسطر 1–14 — التوثيق

</div>

```python
"""ExeCheck reader (dataset 04): Azure Kinect skeletons, 10 exercises, correct/incorrect pairs.

We read the authors' processed arrays (raw videos are 48 GB). What gendata.py did to them:
  - kept 21 of the 32 Azure joints (skeletons.AZURE_21)
  - rotated each recording upright (right hip->left hip = +x; pelvis->neck ends up as -y in the
    saved arrays, i.e. y points DOWN, checked on the data)
    moved the pelvis of frame 0 to (0,0,0) and divided by the pelvis-neck length
  - smoothed with a low-pass filter (Butterworth 7.5 Hz at 30 fps)
  - cut into reps with RepSeg.csv and put each rep in a 160-frame slot
TRAP: a rep shorter than 160 frames is followed by ZEROS (padding), not stretched.
      We cut every rep back to its real length (from RepSeg.csv, checked against the zeros).
TRAP: names starting with "m" are MIRROR copies (left <-> right) of the same person.
      They keep the same subject id, so a person never ends up in both train and test.
"""
```

<div dir="rtl" markdown="1">

- **3–9** — ما فعله `gendata.py` الخاص بالمؤلفين بالمصفوفات مسبقًا: أبقى 21 مفصلًا، أدار الجسم ليقف معتدلًا،
  وسّطه على الحوض، قسّمه على طول الحوض–الرقبة، نعّمه، وقسّمه إلى تكرارات.
- **10–11** — **الفخ 1**: كل تكرار في خانة من 160 إطارًا **تليها أصفار**. إبقاء الأصفار سيعلّم النموذج أن كل تكرار
  ينتهي بانهيار الجسم إلى نقطة واحدة.
- **12–13** — **الفخ 2**: الأسماء التي تبدأ بـ `m` نسخ معكوسة لنفس الشخص ← نفس معرّف الشخص.

### الأسطر 15–24 — الاستيراد

</div>

```python
from __future__ import annotations

import csv
import pickle

import numpy as np

from ..recording import Recording
from ..skeletons import AZURE_21
from .common import Log, raw_dir
```

<div dir="rtl" markdown="1">

- **17–18** — `csv` (‏RepSeg.csv) و `pickle` (ملفات الوسوم).

### الأسطر 26–30 — الثوابت

</div>

```python
FPS = 30.0
EXERCISES = ["arm_circle", "forward_lunge", "high_knee_raise", "hip_abduction", "leg_extension",
             "shoulder_abduction", "shoulder_external_rotation", "shoulder_flexion",
             "side_step_squat", "squat"]                               # order of the 1st label number
SIDES = {0: "both", 1: "original_side", 2: "mirrored_side"}   # 3rd label number; our reading, not documented
```

<div dir="rtl" markdown="1">

- **26** — ‏Azure Kinect بـ 30 إطارًا/ث.
- **27–29** — قائمة التمارين بترتيب أرقام الوسوم.
- **30** — رقم الوسم الثالث: تفسيرنا (0 الجهتان، 1 الجهة الأصلية، 2 الجهة المعكوسة).

### الأسطر 33–45 — `rep_lengths()`: أين يبدأ كل تكرار وكم طوله

</div>

```python
def rep_lengths(repseg_path) -> dict:
    """RepSeg.csv -> {(person, exercise, correctness, rep): (start_frame, length)}."""
    out = {}
    with open(repseg_path, newline="") as f:
        for row in csv.reader(f):
            if not row or not row[0].startswith("file://"):
                continue
            person = row[0].split("/")[-2].lstrip("p")
            ex, cor = row[0].split("/")[-1].removesuffix(".mkv").rsplit("_", 1)
            cuts = [int(x) for x in row[1:] if x.strip()]
            for k, (a, b) in enumerate(zip(cuts[:-1], cuts[1:]), start=1):
                out[(person, ex, cor, k)] = (a, b - a)
    return out
```

<div dir="rtl" markdown="1">

- **38–39** — فقط الأسطر التي تبدأ بمسار `file://`.
- **40** — `.../p3/squat_correct.mkv` ← الشخص `"3"`.
- **41** — `squat_correct` ← `("squat", "correct")` (‏`rsplit("_", 1)` تقسم عند **آخر** شرطة سفلية، فيعمل
  `side_step_squat_correct` أيضًا).
- **42** — إطارات القطع الستة: حدود 5 تكرارات.
- **43–44** — التكرار k من القطع k إلى القطع k+1: احفظ (البداية، الطول).

### الأسطر 48–62 — `read()`: التحقق من قائمة المفاصل وفتح المصفوفات

</div>

```python
def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("execheck")
    root = raw_dir("04_ExeCheck")
    names_file = root / "processing_scripts" / "joints21_handfoot.txt"
    listed = [ln.split("-", 1)[1].strip() for ln in names_file.read_text().splitlines()
              if "-" in ln and ln.split("-", 1)[0].strip().isdigit()]
    if listed[:21] != AZURE_21:
        log.warn(f"joint names in {names_file.name} differ from skeletons.AZURE_21: {listed[:21]}")
    lengths = rep_lengths(root / "processing_scripts" / "RepSeg.csv")
    base = root / "processed_dataset" / "execheck" / "xsub_v6"
    count = 0
    for split in ("train", "val"):
        data = np.load(base / f"seg_data_joint_{split}.npy", mmap_mode="r")      # [N, 3, 160, 21, 1]
        with open(base / f"seg_label_{split}.pkl", "rb") as f:
            names, tuples = pickle.load(f)
```

<div dir="rtl" markdown="1">

- **51–55** — اقرأ `joints21_handfoot.txt` (أسطر مثل `0-PELVIS`) وحذّر إن اختلفت عن قائمتنا.
- **56** — أطوال التكرارات.
- **57** — مجلد التقسيم حسب الشخص.
- **59–62** — للتدريب والتحقق: المصفوفة `[N, 3, 160, 21, 1]` (مفتوحة بـ `mmap_mode="r"` = اقرأ من القرص ما نحتاجه فقط)
  والأسماء + أرقام الوسوم.

### الأسطر 63–78 — تكرار واحد: قص الحشو والتحقق من الوسوم

</div>

```python
        for i, (name, tup) in enumerate(zip(names, tuples)):
            person_tag, ex, cor, rep = name.split("-")
            mirrored = person_tag.startswith("m")
            person = person_tag.lstrip("m")
            joints = np.asarray(data[i, :, :, :, 0]).transpose(1, 2, 0)          # -> [160, 21, 3]
            nonzero = np.flatnonzero(np.abs(joints).sum(axis=(1, 2)) > 0)
            used = int(nonzero[-1]) + 1 if len(nonzero) else 0
            start, length = lengths.get((person, ex, cor, int(rep[1:])), (None, None))
            if length is None:
                log.warn(f"{name}: not in RepSeg.csv, length taken from the zero padding ({used})")
                length = used
            elif abs(length - used) > 1:
                log.warn(f"{name}: RepSeg length {length} but {used} non-zero frames")
            joints = joints[:length]
            if tup[0] != EXERCISES.index(ex) or tup[1] != (cor == "correct"):
                log.warn(f"{name}: label numbers {tup} do not match the name")
```

<div dir="rtl" markdown="1">

- **64–66** — `"m3-squat-correct-R2"` ← معكوس، الشخص `"3"`، التمرين، الصحة، التكرار.
- **67** — مصفوفة التكرار، مُعاد ترتيبها من `[3, 160, 21]` إلى `[160, 21, 3]` (إطارات، مفاصل، xyz).
- **68–69** — آخر إطار ليس كله أصفارًا ← كم إطارًا مستخدم فعلًا.
- **70** — الطول الحقيقي من RepSeg.csv.
- **71–75** — غير موجود في RepSeg ← استخدم اختبار الأصفار؛ وإن عُرف الاثنان واختلفا بأكثر من 1 ← تحذير.
- **76** — **اقطع الأصفار**.
- **77–78** — تحقق أن أرقام الوسوم توافق الاسم.

### الأسطر 79–94 — التسجيل

</div>

```python
            yield Recording(
                rec_id=f"execheck/{name}", dataset="execheck", subject=f"execheck_p{person}",
                exercise=ex, skeleton="azure_21", joints=joints,
                units="spine_lengths", fps=FPS, segmented=True,
                labels={"correct": 1 if cor == "correct" else 0, "label_tuple": list(tup)},
                meta={"mirrored": mirrored, "repetition": int(rep[1:]), "authors_split": split,
                      "side_code": SIDES.get(tup[2], tup[2]) if len(tup) > 2 else None,
                      "start_frame_in_video": start,
                      "preprocessed": "rotated upright, pelvis-centred, divided by pelvis-neck length, "
                                      "low-pass 7.5 Hz",
                      "axes": "x = right hip -> left hip, y DOWN (neck is at -y from the pelvis)",
                      "source": f"processed_dataset/execheck/xsub_v6/seg_data_joint_{split}.npy[{i}]"},
            )
            count += 1
            if limit and count >= limit:
                return
```

<div dir="rtl" markdown="1">

- **80** — الشخص `execheck_p3` هو **نفسه** للنسخ المعكوسة لهذا الشخص.
- **82** — الوحدة: "أطوال العمود الفقري" (قسّم المؤلفون على طول الحوض–الرقبة).
- **83** — صحيح 1/0 وأرقام الوسوم الخام.
- **84–90** — معكوس أم لا، رقم التكرار، تقسيم المؤلفين، رمز الجهة، أين يبدأ التكرار في الفيديو الأصلي، ما فعله المؤلفون
  بالبيانات، المحاور (y للأسفل — مقاسة)، والمصدر.

---

## ‏`readers/kimore.py` — KIMORE (المجموعة 05)

**الملف:** [`data_pipeline/readers/kimore.py`](../../../data_pipeline/readers/kimore.py) — 152 سطرًا

### الأسطر 1–12 — التوثيق

</div>

```python
"""KIMORE reader (dataset 05): Kinect v2 skeletons + clinical scores, 78 people, 5 exercises.

Folder: raw/<CG|GPP>/<group>/<person>/Es<1-5>/Raw/JointPosition*.csv, TimeStamp*.csv
                                            /Label/ClinicalAssessment_*.xlsx, SuppInfo_*.xlsx
JointPosition: per frame, 25 joints x (x, y, z, tracking state) = 100 numbers.
TimeStamp: Kinect time in 100-nanosecond ticks -> about 30 fps.
Problems handled: blank lines inside the CSV files, 5 Es folders without data,
an extra "Es6" folder for 2 people (ignored), and 4 files where some frames hold 2-3 BODIES
(someone else walked into the picture: 200 or 300 numbers on the line). We keep the patient
= the body on the floor spot where someone stands most often (see read_positions).
Score: TS = total, PO = primary outcome, CF = control factor (TS = PO + CF), per exercise.
"""
```

<div dir="rtl" markdown="1">

- **3–6** — ترتيب المجلدات وصيغ الملفات (‏100 رقم لكل إطار؛ الزمن بوحدات 100 نانوثانية).
- **7–10** — المشاكل المعالجة، ومنها إطارات فيها **2–3 أشخاص** (دخل شخص آخر).
- **11** — التقييم السريري: ‏TS = PO + CF.

### الأسطر 13–23 — الاستيراد

</div>

```python
from __future__ import annotations

import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from ..recording import Recording
from .common import Log, raw_dir
```

<div dir="rtl" markdown="1">

- **15** — `warnings` (لإسكات رسالة غير مؤذية من مكتبة Excel).
- **16** — `datetime` تقرأ التاريخ والوقت المكتوبين في اسم الملف.
- **17** — `Path`، لتلميح النوع في `pick_take()`.
- **20** — ‏pandas تقرأ ملفات Excel.

### الأسطر 25–30 — الثوابت

</div>

```python
BODY = 100          # 25 joints x (x, y, z, state)

EXERCISES = {1: "lifting_of_the_arms", 2: "lateral_tilt_of_the_trunk", 3: "trunk_rotation",
             4: "pelvis_rotation", 5: "squatting"}
GROUPS = {("CG", "Expert"): "healthy_expert", ("CG", "NotExpert"): "healthy_non_expert",
          ("GPP", "BackPain"): "back_pain", ("GPP", "Parkinson"): "parkinson", ("GPP", "Stroke"): "stroke"}
```

<div dir="rtl" markdown="1">

- **25** — جسم واحد = 25 مفصلًا × 4 أرقام.
- **27–28** — التمارين الخمسة. **29–30** — أزواج المجلدات ← أسماء المجموعات.

### الأسطر 33–37 — `read_excel_row()`

</div>

```python
def read_excel_row(path) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")            # openpyxl: "Unknown extension is not supported"
        df = pd.read_excel(path)
    return {str(k).strip(): v for k, v in df.iloc[0].items()}
```

<div dir="rtl" markdown="1">

- **34–36** — اقرأ ملف Excel مع إخفاء رسالة openpyxl ‏"Unknown extension".
- **37** — الصف الأول كقاموس: اسم العمود ← القيمة.

### الأسطر 40–54 — `read_positions()`: قراءة كل جسم في كل إطار

</div>

```python
def read_positions(path, log: Log) -> tuple[np.ndarray, int] | None:
    """JointPosition CSV -> ([frames, 25, 4], frames without the patient).
    When Kinect tracked several people, keep the patient: the person standing on the floor spot
    (hip x, z) where a body is found most often. Frames where nobody is within 50 cm of that
    spot become NaN instead of following the wrong person."""
    rows = []
    for line in path.read_text().splitlines():
        vals = [float(v) for v in line.replace(",", " ").split()]
        if vals:
            rows.append(vals)
    if not rows:
        return None
    if any(len(r) % BODY for r in rows):
        log.warn(f"{path.name}: a row length is not a multiple of {BODY}, file skipped")
        return None
```

<div dir="rtl" markdown="1">

- **41–44** — القاعدة: احتفظ بالشخص الموجود على البقعة الأكثر استخدامًا من الأرض؛ والإطارات التي لا أحد فيها قربها تصبح NaN.
- **45–49** — اقرأ كل سطر غير فارغ كقائمة أرقام (الأسطر الفارغة تُتخطى).
- **50–51** — ملف فارغ ← None.
- **52–54** — سطر طوله ليس من مضاعفات 100 لا يمكن تقسيمه إلى أجسام ← تخطَّ الملف.

### الأسطر 55–72 — إيجاد بقعة المريض والاحتفاظ به

</div>

```python
    bodies = [np.array(r).reshape(-1, 25, 4) for r in rows]
    floor = np.concatenate([b[:, 0, [0, 2]] for b in bodies])            # hip (x, z) of every body seen
    cells = np.round(floor / 0.3)                                          # 30 cm grid
    uniq, counts = np.unique(cells, axis=0, return_counts=True)
    spot = np.median(floor[(cells == uniq[counts.argmax()]).all(axis=1)], axis=0)
    out = np.full((len(rows), 25, 4), np.nan)
    multi = lost = 0
    for i, b in enumerate(bodies):
        dist = np.linalg.norm(b[:, 0, [0, 2]] - spot, axis=1)
        multi += len(b) > 1
        if dist.min() <= 0.5:
            out[i] = b[dist.argmin()]
        else:
            lost += 1
    if multi or lost:
        log.warn(f"{path.name}: {multi} frames had 2-3 people; kept the patient; "
                 f"{lost} frames without the patient set to NaN")
    return out, lost
```

<div dir="rtl" markdown="1">

- **55** — كل سطر ← مصفوفة `[bodies, 25, 4]` (جسم أو 2 أو 3).
- **56** — موضع الأرض (x و z لقاعدة العمود الفقري) لـ **كل** جسم ظهر.
- **57–58** — ضعها على شبكة خلايا 30 سم وعُدّ كم مرة استُخدمت كل خلية.
- **59** — بقعة المريض = الوسيط (median) للمواضع في الخلية الأكثر ازدحامًا. المريض يتمرن في مكان واحد، بينما يتجول الزائر.
- **60** — المخرج، NaN افتراضيًا.
- **62–68** — لكل إطار: بعد كل جسم عن البقعة؛ احتفظ بالأقرب إن كان ضمن 50 سم، وإلا فالمريض غير ظاهر في هذا الإطار ← يبقى NaN.
- **69–72** — تحذير واحد بالأعداد؛ وأعد المواضع وعدد الإطارات بدون المريض.

> **فكرة أساسية — تتبّع مكانًا، لا الإطار السابق.** نسختنا الأولى تتبعت "الجسم الأقرب للإطار السابق". عندما ظهر الزائر وحده،
> قفزت إليه ثم تبعته (قفزات للورك 3.5 متر بين إطارين). تثبيتها على بقعة المريض من الأرض أصلح ذلك.

### الأسطر 75–85 — `pick_take()`: أي محاولة نحتفظ بها

</div>

```python
def pick_take(pos_files: list[Path]) -> Path:
    """9 exercise folders hold more than one take (file names end in date_time). The earlier ones are
    false starts or retakes (e.g. S_ID5 Es1: 2 s, then 41 s); where the hand-made rep annotations can
    tell, they belong to the LAST take. So we keep the last one (the longest would be wrong: P_ID3
    Es1's first file runs 4 minutes)."""
    def when(f: Path):                                  # "JointPosition040716_110849" -> 4 Jul 2016 11:08:49
        try:
            return datetime.strptime(f.stem[len("JointPosition"):], "%d%m%y_%H%M%S")
        except ValueError:
            return datetime.min
    return max(pos_files, key=lambda f: (when(f), f.name))
```

<div dir="rtl" markdown="1">

- **76–79** — لماذا توجد هذه الدالة:
  - في 9 مجلدات تمارين يوجد 2–4 ملفات مواضع (محاولات). الأولى بدايات فاشلة أو إعادات (‏S_ID5 Es1: محاولة
    مدتها 2 ثانية، ثم واحدة مدتها 41 ثانية).
  - حيث تستطيع تعليقات التكرارات اليدوية أن تحكم (المرحلة 4)، فهي تخص المحاولة **الأخيرة**.
  - "المحاولة الأطول" ستكون خطأ: أول ملف لـ P_ID3 Es1 مدته 4 دقائق.
  - اكتشفنا ذلك في المرحلة 4: النسخة الأولى من القارئ كانت تأخذ الملف الأول.
- **80–84** — `when(f)` تقرأ التاريخ والوقت في اسم الملف. في `JointPosition040716_110849` الجزء بعد "JointPosition" هو
  اليوم 04، والشهر 07، والسنة 16، ثم 11:08:49. النمط `%d%m%y_%H%M%S` يقول ذلك بالضبط. الاسم الذي لا يطابق يأخذ أقدم تاريخ
  ممكن (`datetime.min`)، فلا يفوز أبدًا.
- **85** — الملف ذو التاريخ والوقت الأحدث؛ والاسم يحسم إن تساوى اثنان.

> **لماذا لا نرتّب الأسماء فقط؟** الأسماء تبدأ باليوم لا بالسنة. كنص، "311215" (31 ديسمبر 2015) يأتي بعد "040716"
> ‏(4 يوليو 2016)، مع أنه أقدم. قراءة التاريخ الحقيقي تتجنب هذا الفخ.

### الأسطر 88–109 — `read()`: كل شخص، كل تمرين

</div>

```python
def read(limit: int | None = None, log: Log | None = None):
    log = log or Log("kimore")
    root = raw_dir("05_KIMORE")
    count = 0
    for (top, grp), group_name in GROUPS.items():
        for person_dir in sorted((root / top / grp).glob("*")):
            person = person_dir.name                                   # e.g. S_ID1
            info = None
            for es in range(1, 6):
                es_dir = person_dir / f"Es{es}"
                pos_files = sorted((es_dir / "Raw").glob("JointPosition*.csv"))
                if not pos_files:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: no JointPosition file (missing in the source)")
                    continue
                take = pick_take(pos_files)
                if len(pos_files) > 1:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: {len(pos_files)} takes, kept the last "
                             f"({take.name}), skipped {', '.join(f.name for f in pos_files[:-1])}")
                got = read_positions(take, log)
                if got is None:
                    continue
                pos, lost = got
```

<div dir="rtl" markdown="1">

- **92–94** — كل مجلد مجموعة وكل شخص فيه (مثل `S_ID1`).
- **95** — معلومات الشخص تُقرأ مرة واحدة.
- **96–101** — التمارين 1–5 (‏Es6 يُتجاهل)؛ لا ملف مواضع ← تحذير.
- **102** — اختر المحاولة.
- **103–105** — أكثر من محاولة ← تحذير يذكر المحاولة المحتفظ بها والمتروكة.
- **106–109** — اقرأ المواضع؛ وتخطَّ إن تعذّر.

### الأسطر 110–121 — زمن كل إطار

</div>

```python
                ts_files = sorted((es_dir / "Raw").glob("TimeStamp" + take.name[len("JointPosition"):]))
                time_s = fps = None
                if ts_files:
                    ticks = np.array([float(ln.replace(",", " ").split()[0])          # 1st value: extra
                                      for ln in ts_files[0].read_text().splitlines() if ln.strip()])  # bodies repeat it
                    if len(ticks) == len(pos):
                        time_s = ((ticks - ticks[0]) / 1e7).astype(np.float32)
                        fps = round(1.0 / float(np.median(np.diff(time_s))), 1)
                    else:
                        log.warn(f"{ts_files[0].name}: {len(ticks)} times for {len(pos)} frames")
                if fps is None:
                    fps = 30.0
```

<div dir="rtl" markdown="1">

- **110** — ملف الزمن **للمحاولة نفسها**: ‏`JointPosition040716_110849.csv` ← `TimeStamp040716_110849.csv`.
- **113–114** — القيمة الأولى من كل سطر غير فارغ (الأسطر ذات الأجسام المتعددة تكرر الزمن).
- **115–117** — عدد الأزمنة يساوي عدد الإطارات ← ثوانٍ من البداية (النبضات ÷ 10,000,000) والـ fps.
- **118–119** — وإلا تحذير.
- **120–121** — الافتراضي 30 إطارًا/ث.

### الأسطر 122–138 — التقييمات ومعلومات الشخص

</div>

```python
                labels, meta_person = {"correct": None}, {}
                label_dir = es_dir / "Label"
                clin = sorted(label_dir.glob("ClinicalAssessment_*.xlsx"))
                if clin:
                    row = read_excel_row(clin[0])
                    ts, po, cf = (row.get(f"clinical {k} Ex#{es}") for k in ("TS", "PO", "CF"))
                    labels.update(score=None if pd.isna(ts) else float(ts),
                                  score_po=None if pd.isna(po) else float(po),
                                  score_cf=None if pd.isna(cf) else float(cf))
                else:
                    log.warn(f"{top}/{grp}/{person}/Es{es}: no ClinicalAssessment file")
                if info is None:
                    supp = sorted(label_dir.glob("SuppInfo_*.xlsx"))
                    info = read_excel_row(supp[0]) if supp else {}
                if info:
                    age = info.get("Age")
                    meta_person = {"age": None if pd.isna(age) else int(age), "gender": info.get("Gender")}
```

<div dir="rtl" markdown="1">

- **122** — ‏KIMORE لا تحتوي وسم صحيح/خاطئ (`None`)، بل تقييمات فقط.
- **124–130** — اقرأ أعمدة `clinical TS Ex#<n>` و `PO` و `CF` لهذا التمرين (‏`pd.isna` تحوّل الخلايا الفارغة إلى None).
- **131–132** — لا ملف تقييم ← تحذير.
- **133–135** — معلومات الشخص (العمر، الجنس) من `SuppInfo_*.xlsx`، تُقرأ مرة واحدة.
- **136–138** — العمر كعدد صحيح، والجنس.

### الأسطر 139–152 — التسجيل

</div>

```python
                yield Recording(
                    rec_id=f"kimore/{person}_Es{es}", dataset="kimore", subject=f"kimore_{person}",
                    exercise=EXERCISES[es], skeleton="kinect_v2_25", joints=pos[:, :, :3],
                    units="m", fps=fps, segmented=False, labels=labels,
                    meta={"group": group_name, "patient": top == "GPP", "exercise_no": es, **meta_person,
                          "frames_without_patient": lost,
                          "axes": "Kinect camera space (m): x to the sensor's left, y up, z away from the sensor",
                          "source": f"{top}/{grp}/{person}/Es{es}/Raw/{take.name}"},
                    extra={"tracking": np.nan_to_num(pos[:, :, 3], nan=0).astype(np.int8),
                           **({"time_s": time_s} if time_s is not None else {})},
                )
                count += 1
                if limit and count >= limit:
                    return
```

<div dir="rtl" markdown="1">

- **141** — احتفظ بـ x و y و z فقط (`pos[:, :, :3]`)؛ الرقم الرابع حالة التتبع.
- **142** — بالمتر؛ المجموعة الكاملة من التكرارات (المرحلة 4 تقسّمها إلى تكرارات مفردة).
- **143–146** — المجموعة، مريض أم لا، رقم التمرين، العمر، الجنس، الإطارات بدون المريض، المحاور، والمصدر = المحاولة المحتفظ بها.
- **147–148** — حالة التتبع (‏NaN ← 0) والزمن إن عُرف.
- **150–152** — العدّ، والتوقف مبكرًا عند بلوغ `limit`.

---

## الخلاصة
- ‏UI-PRMD: أعد بناء الجسم من الإزاحات النسبية بترتيب الدوران **Z·X·Y**؛ و s07/s10 يستخدمان الجهة اليسرى.
- ‏IntelliRehabDS: حلّل 3D + 2D + التتبع لكل مفصل؛ ‏`-∞` ← NaN؛ وتُسمّى الجهات بالطرف الذي يتحرك.
- ‏ExeCheck: اقطع **حشو الأصفار**؛ والنسخ المعكوسة تحتفظ **بنفس معرّف الشخص**.
- ‏KIMORE: عدة أشخاص في الإطار ← احتفظ بالشخص على **البقعة الأكثر استخدامًا**؛ والتقييمات TS = PO + CF.
  وإذا كان في المجلد أكثر من محاولة ← احتفظ **بالأخيرة** (حسب التاريخ والوقت في اسم الملف).

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
