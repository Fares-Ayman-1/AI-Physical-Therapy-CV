<div dir="rtl" markdown="1">

# ‏09 — المرحلة 3 (CLEAN): حركات ناعمة وكاملة، كما يراها التطبيق

بعد المرحلة 2 أصبح لكل تسجيل نفس المفاصل الـ 13 ونفس المحاور، لكن التسجيلات ما زالت مختلفة جدًا عمّا يراه التطبيق:

- سرعات مختلفة (من 7 إلى 60 إطارًا في الثانية)؛
- ثقوب وأخطاء مفاجئة، وأحيانًا هيكل على الشيء الخطأ (كرسي، أو شخص يمرّ أمام الكاميرا)؛
- نقاط ثلاثية الأبعاد بالمتر، بينما التطبيق لا يملك إلا **صورة ثنائية الأبعاد** من كاميرا واحدة.

المرحلة 3 تجعل كل تسجيل يشبه ما يراه التطبيق:

- ‏30 إطارًا في الثانية؛
- الثقوب القصيرة مملوءة، والقفزات المفاجئة محذوفة، والأجسام المستحيلة محذوفة؛
- الوركان عند 0، والأحجام بوحدة **طول الجذع**؛
- التنعيم بـ **فلتر التطبيق نفسه**؛
- التحويل إلى مناظر كاميرا ثنائية الأبعاد.

لا يُحذف شيء بصمت. كل تسجيل يحتفظ بـ **علامات جودة**، و `meta["usable"]` تقول هل ندرّب عليه أم لا.

</div>

```
2_mapped/<dataset>  --clean_recording()-->  3_clean/<dataset>   one Recording per VIEW
                                            (+ stats.csv, report.md, skeleton_check.png, cleaning_check.png)
```

<div dir="rtl" markdown="1">

---

**الملف:** [`data_pipeline/clean.py`](../../../data_pipeline/clean.py) — 519 سطرًا

## الأسطر 1–25 — التوثيق

</div>

```python
"""Phase 3 (CLEAN): smooth, complete and comparable movements, seen like the app sees them.

    python -m data_pipeline.clean                 # every dataset found in data/interim/2_mapped
    python -m data_pipeline.clean irds kimore     # only some

Steps for every recording (input: data/interim/2_mapped, 13 joints, common axes):
  0. left/right swaps (video only)      MediaPipe sometimes swaps the left and right arm (or leg)
                                         for a frame; if swapping back is much smoother, swap back
  1. low-confidence points -> missing   (Kinect "not tracked", MediaPipe visibility < 0.5)
 1b. impossible bodies -> missing       a whole frame whose skeleton cannot be a real body: upside down,
                                         or (video) far smaller/bigger than the person's usual torso
                                         (the model jumped to a chair or to someone walking past)
  2. remove spikes                     (a point that jumps away for 1-3 frames and comes back)
  3. trim the start/end                 (frames where a CORE joint - shoulders, hips - is missing)
  4. resample to 30 fps                 (using the REAL time of every frame) and fill holes
                                         up to 0.5 s; longer holes stay missing (never invented)
  5. centre and scale                   (median hip centre -> 0, median torso length -> 1)
  6. smooth                             (the app's One-Euro filter; not ExeCheck: already smoothed)
  7. 2D views like the app's camera     3D data -> a FRONT view and a SIDE view (virtual camera);
                                         video data -> its real camera view (x, y)
  8. quality flags                      nothing is deleted: meta["quality_flags"], meta["usable"]

Output (data/interim/3_clean/): <dataset>/recordings.pkl (+ index.csv, warnings.txt),
report.md, skeleton_check.png and cleaning_check.png (a joint before / after cleaning).
"""
```

<div dir="rtl" markdown="1">

- **1** — الهدف: حركات ناعمة وكاملة وقابلة للمقارنة، **كما يراها التطبيق**.
- **3–4** — الأوامر: كل المجموعات، أو التي تذكر أسماءها فقط.
- **6–21** — الخطوات بالترتيب الذي ينفّذه الكود. كل خطوة مشروحة أدناه عند الكود الخاص بها.
  الخطوة **1b** أُضيفت بعد أن رُقّمت الخطوة 1: تحذف إطارات كاملة لا يمكن أن يكون هيكلها جسمًا حقيقيًا.
- **23–24** — ما يُكتب في `data/interim/3_clean/`.

## الأسطر 26–37 — الاستيراد

</div>

```python
from __future__ import annotations

import argparse
import time

import numpy as np
import pandas as pd

from .readers.common import Log
from .recording import INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13
```

<div dir="rtl" markdown="1">

- **26** — يسمح بكتابة تلميحات أنواع مثل `float | None` في أي مكان (تُحفظ كنص ولا تُنفَّذ).
- **28–29** — `argparse` يقرأ سطر الأوامر؛ و `time` يقيس مدة كل مجموعة.
- **31–32** — `numpy` للمصفوفات؛ و `pandas` لجدول الإحصاءات والتقرير.
- **34** — `Log` يجمع التحذيرات بدل التوقف (الصفحة 05).
- **35** — `INTERIM` = `data/interim/`؛ و `load_dataset`/`save_dataset` تقرآن وتكتبان `recordings.pkl`.
- **36** — أدوات التقرير المشتركة بين كل المراحل: `ORDER` (ترتيب المجموعات 01…06)، و `TITLES` (`"03 KERAAL"`…)،
  و `draw_check` (صورة الهياكل)، و `write_report` (صفحة `report.md`).
- **37** — أسماء المفاصل المشتركة الـ 13.

## الأسطر 39–55 — الإعدادات

</div>

```python
# ---------------------------------------------------------------- settings (decided with the team)
TARGET_FPS = 30.0        # every dataset at the same speed
MAX_GAP_S = 0.5          # longest hole we fill
MIN_CONF = 0.5           # points with less confidence are treated as missing (same as the app's VISIBLE)
SPIKE_TORSO = 0.25       # a jump of more than 1/4 torso that comes straight back is a glitch
SPIKE_MAX_FRAMES = 3     # ... lasting 1-3 samples (MediaPipe glitches at 10 fps can last 2-3 frames)
SPIKE_MAX_SPAN_S = 0.6   # ... and the samples before/after it are at most 0.6 s apart
# Shoulders + hips: needed to centre and scale the body. They decide trimming and "many_holes".
# Other joints may be missing (e.g. legs outside a phone picture in an arm exercise): their own
# missing share is stored in meta["missing_by_joint"] so later phases decide per exercise.
# The app's One-Euro filter (prototype/pt_demo/filters.py) uses beta = 0.01 per pixel/s. In the app a
# torso is ~115 px (measured: 14-18 % of the picture height in real videos, 720p), so in torso
# units beta = 0.01 * 115 = ~1.15. Same smoothing as the app, in our units.
ONE_EURO = {"min_cutoff": 1.2, "beta": 1.15, "d_cutoff": 1.0}
NO_SMOOTHING = {"execheck"}   # the authors already low-pass filtered it (7.5 Hz)
SWAP_MIN_JUMP = 0.2      # a limb must jump more than 0.2 torso before we consider a left/right swap
SWAP_RATIO = 0.5         # ... and swapping must make the movement at least 2x smoother
```

<div dir="rtl" markdown="1">

كل الأرقام التي تستخدمها المرحلة في أعلى الملف، ليمكن تغييرها من مكان واحد.

- **40** — `TARGET_FPS`: كل تسجيل ينتهي بـ 30 إطارًا في الثانية، وهو تقريبًا ما تعطيه كاميرا التطبيق.
- **41** — `MAX_GAP_S`: الثقب حتى 0.5 ثانية (15 إطارًا عند 30 إطارًا/ث) يُملأ؛ والأطول يبقى فارغًا.
- **42** — `MIN_CONF`: النقطة التي ثقة الجهاز فيها أقل من 50% تُعامَل كمفقودة. التطبيق يستخدم الحد نفسه
  (`VISIBLE` في `pt_demo/landmarks.py`).
- **43–45** — ما يُعتبر **قفزة مفاجئة (spike)**:
  - النقطة تقفز أكثر من ¼ طول الجذع؛
  - القفزة تستمر من 1 إلى 3 عينات؛
  - العينتان قبلها وبعدها مباشرة بينهما 0.6 ثانية على الأكثر.
- **46–48** — تعليق: الكتفان والوركان ("الأساس") يقرّران القصّ و"الثقوب الكثيرة". ساق خارج صورة الهاتف أثناء تمرين ذراع
  يجب ألا تُسقط التسجيل كله. نسبة الفقد لكل مفصل تُحفظ في `meta["missing_by_joint"]` لتقرر المراحل اللاحقة حسب التمرين.
- **49–52** — إعدادات One-Euro محوَّلة من وحدات التطبيق:
  - التطبيق ينعّم **البكسلات**، بـ `beta = 0.01` لكل بكسل/ثانية. نحن نعمل بـ **أطوال الجذع**، والجذع في التطبيق
    طوله نحو 115 بكسل.
  - إذن سرعة 1 جذع/ث = ‏115 بكسل/ث. ليكون التنعيم نفسه يجب أن تكون beta أكبر 115 مرة: ‏0.01 × 115 ≈ **1.15**.
  - ‏`min_cutoff` و `d_cutoff` لا يعتمدان على الوحدات، فيبقيان كما في التطبيق.
- **53** — مؤلفو ExeCheck نعّموا بياناتهم مسبقًا، فلا ننعّمها مرة ثانية.
- **54–55** — إصلاح تبادل اليسار/اليمين (الخطوة 0): يجب أن يقفز الطرف أكثر من 0.2 جذع، وأن يجعل تبديل الوسمين القفزة
  أصغر مرتين على الأقل (0.5).

## الأسطر 56–67 — الأجسام المستحيلة وعلامات الجودة

</div>

```python
# Impossible bodies. Limits measured on all datasets (2026-10-16): in UI-PRMD, IRDS and ExeCheck no frame
# has the torso (hips -> shoulders) more than 120 deg away from "up"; people lying down are at ~90-100 deg.
# In video, MediaPipe's chair fits were 0.4-0.56 x the person's usual torso, people walking past > 1.5 x,
# while 90 % of all KERAAL frames are 0.83-1.17 x. Kinect (3D) is not size-checked: a real body, and one IRDS
# wheelchair session has a steady but longer torso (noted as torso_size_unusual, not removed).
UPSIDE_DOWN_DEG = 120
BODY_SIZE_RANGE = (0.6, 1.5)     # video: torso / the person's usual torso (same person + exercise)
MAX_WRONG_BODY_SHARE = 0.2       # more wrong-body frames than this -> the rest is not trusted either
MIN_DURATION_S = 0.5
MAX_MISSING_SHARE = 0.2  # more missing points than this after cleaning -> not usable
HARD_FLAGS = {"too_short", "many_holes", "excluded_by_authors", "side_mismatch", "mirror_suspect", "wrong_body"}
SOFT_FLAGS = ["long_gap", "patient_not_visible", "not_facing_camera", "mirror_test_low_video", "torso_size_unusual"]
```

<div dir="rtl" markdown="1">

- **56–60** — كيف وجدنا الحدود: **قسناها على كل المجموعات** أولًا (2026-10-16).
  - لا يوجد إطار Kinect في UI-PRMD أو IRDS أو ExeCheck فيه الجذع مائل أكثر من 120° عن "الأعلى". والأشخاص المستلقون عند
    نحو 90–100°.
  - في الفيديو، كانت أجسام الكرسي التي رسمتها MediaPipe بين 0.4 و 0.56 × الجذع المعتاد للشخص، والأشخاص المارّون أكبر
    من 1.5 ×. و 90% من كل إطارات KERAAL بين 0.83 و 1.17 ×.
- **61** — `UPSIDE_DOWN_DEG = 120`: جذع يشير أبعد من 120° عن الأعلى = مقلوب.
- **62** — `BODY_SIZE_RANGE`: في الفيديو، يجب أن يكون جذع الإطار بين 0.6 و 1.5 من الجذع المعتاد للشخص (نفس الشخص، نفس التمرين).
- **63** — إذا كان أكثر من 20% من إطارات التسجيل أجسامًا مستحيلة، فلا نثق في الباقي أيضًا.
- **64** — التسجيل الأقصر من 0.5 ثانية لا فائدة منه.
- **65** — إذا كان الكتفان أو الوركان مفقودين في أكثر من 20% من الإطارات بعد التنظيف، فالتسجيل غير صالح.
- **66** — `HARD_FLAGS` (مجموعة set): أي واحدة منها تجعل التسجيل **غير صالح**.
- **67** — `SOFT_FLAGS` (قائمة): ملاحظات فقط، تُكتب في التقرير.

## الأسطر 69–73 — أرقام المفاصل

</div>

```python
J = {n: i for i, n in enumerate(COMMON_13)}
LS, RS, LH, RH = J["left_shoulder"], J["right_shoulder"], J["left_hip"], J["right_hip"]
CORE = [LS, RS, LH, RH]
SWAP_GROUPS = [([J["left_elbow"], J["left_wrist"]], [J["right_elbow"], J["right_wrist"]]),   # arms
               ([J["left_knee"], J["left_ankle"]], [J["right_knee"], J["right_ankle"]])]     # legs
```

<div dir="rtl" markdown="1">

- **69** — `J`: اسم المفصل ← العمود (`J["left_hip"]` = 7).
- **70** — مفاصل الأساس الأربعة: الكتف الأيسر/الأيمن (1، 2) والورك الأيسر/الأيمن (7، 8).
- **71** — `CORE`: قائمة هذه الأربعة.
- **72–73** — `SWAP_GROUPS`: لإصلاح التبادل، كل طرف زوج (مفاصل اليسار، مفاصل اليمين): الذراعان = المرفق + الرسغ،
  والساقان = الركبة + الكاحل.

## الأسطر 76–84 — `frame_times()`: الزمن الحقيقي لكل إطار

</div>

```python
# ---------------------------------------------------------------- the steps
def frame_times(rec: Recording) -> np.ndarray:
    """Real time (s) of every frame: recorded times if we have them, else frame number / fps."""
    if "time_s" in rec.extra and len(rec.extra["time_s"]) == rec.n_frames:
        return np.asarray(rec.extra["time_s"], dtype=np.float64)
    if "frame_index" in rec.extra:
        video_fps = rec.fps * rec.meta.get("stride", 1)
        return np.asarray(rec.extra["frame_index"], dtype=np.float64) / video_fps
    return np.arange(rec.n_frames, dtype=np.float64) / rec.fps
```

<div dir="rtl" markdown="1">

- **76** — تعليق فاصل: دوال الخطوات تبدأ هنا.
- **79–80** — إذا حفظ القارئ أزمنة حقيقية (IRDS تُسقط إطارات، و KIMORE فيها طوابع زمنية) نستخدمها. افتراض
  "رقم الإطار ÷ fps" هناك سيجعل الحركة تبدو أسرع أو أبطأ مما كانت.
- **81–83** — الفيديو: رقم الإطار داخل الفيديو ÷ fps الفيديو. ‏`rec.fps` هو fps الوضعيات؛ ومع `stride` = 2
  (‏QEVD، كل إطار ثانٍ) يكون الفيديو نفسه أسرع مرتين.
- **84** — غير ذلك: رقم الإطار ÷ fps.

## الأسطر 87–91 — `torso_length()`

</div>

```python
def torso_length(p: np.ndarray, dims: int = 3) -> float:
    """Median distance mid-shoulder -> mid-hip over the recording (in the recording's units).
    dims=2 for video data: MediaPipe's depth guess would make the torso look longer."""
    t = np.linalg.norm(((p[:, LS] + p[:, RS]) / 2 - (p[:, LH] + p[:, RH]) / 2)[:, :dims], axis=1)
    return float(np.nanmedian(t)) if np.isfinite(t).any() else float("nan")
```

<div dir="rtl" markdown="1">

- **90** — لكل إطار: منتصف الكتفين ناقص منتصف الوركين، نأخذ أول `dims` إحداثيات، ثم طول هذا المتجه.
- **91** — الوسيط على كل الإطارات (`nanmedian` تتجاهل الإطارات المفقودة)؛ و NaN إذا لم يكن في أي إطار جذع.
- ‏`dims = 2` للفيديو: العمق (z) في MediaPipe مجرد تخمين وسيجعل الجذع يبدو أطول.

## الأسطر 94–100 — `body_size()`: جذع تسجيل واحد

</div>

```python
def body_size(rec: Recording) -> float:
    """The recording's torso length once low-confidence points are removed (2D for video).
    usual_torsos() takes the median of these per person + exercise."""
    p = rec.joints.astype(np.float64).copy()
    conf = rec.extra.get("confidence", np.ones(p.shape[:2]))
    p[conf < MIN_CONF] = np.nan
    return torso_length(p, dims=3 if rec.meta.get("depth_reliable", True) else 2)
```

<div dir="rtl" markdown="1">

- **97** — نسخة float64 (بيانات المرحلة 2 لا تتغير أبدًا).
- **98** — ثقة كل نقطة (كلها 1 إن لم يكن للمجموعة قيم ثقة).
- **99** — أخفِ النقاط منخفضة الثقة، كما في الخطوة 1.
- **100** — طول الجذع: ثلاثي الأبعاد لـ Kinect، وثنائي الأبعاد للفيديو.

## الأسطر 103–108 — `usual_torsos()`: الحجم المعتاد لكل شخص

</div>

```python
def usual_torsos(recs: list[Recording]) -> dict:
    """{(subject, exercise): median torso over that person's recordings of that exercise}. A recording
    where the pose model mostly followed a chair has a wrong median of its own; the person's other
    recordings still give the right size."""
    sizes = pd.DataFrame([(r.subject, r.exercise, body_size(r)) for r in recs], columns=["subject", "exercise", "size"])
    return sizes.groupby(["subject", "exercise"])["size"].median().to_dict()
```

<div dir="rtl" markdown="1">

- **107** — جدول صغير، صف لكل تسجيل: الشخص، التمرين، حجم الجذع.
- **108** — جمّع حسب (الشخص، التمرين)، وخذ وسيط كل مجموعة، وحوّلها إلى قاموس:
  `{("keraal_G3_P1", "hiding_face"): 0.165, ...}`.

> **لماذا تسجيلات الشخص الأخرى؟** في تسجيل KERAAL ‏`G3-CTK-P1T3-Unknown-E3B3-1` تتبّعت MediaPipe كرسيًا فارغًا في أكثر
> من نصف الإطارات. وسيط الجذع لهذا التسجيل وحده هو جذع **الكرسي** (0.09)، لكن تسجيلات P1 الـ 59 الأخرى للتمرين نفسه تقول
> ‏0.165. وسيط الكل يبقى 0.165، فتظهر إطارات الكرسي بوضوح.

## الأسطر 111–124 — `wrong_body_frames()`: إطارات لا يمكن أن تكون جسمًا حقيقيًا

</div>

```python
def wrong_body_frames(p: np.ndarray, dims: int, usual_torso: float | None = None) -> np.ndarray:
    """True for frames whose skeleton cannot be a real body:
    - upside down: the torso (mid-hip -> mid-shoulder) points more than UPSIDE_DOWN_DEG away from up;
    - only if usual_torso is given (video): the torso is outside BODY_SIZE_RANGE x usual_torso.
    Frames without shoulders and hips are not judged (False)."""
    v = ((p[:, LS] + p[:, RS]) / 2 - (p[:, LH] + p[:, RH]) / 2)[:, :dims]
    length = np.linalg.norm(v, axis=1)
    seen = np.isfinite(length) & (length > 0)
    bad = np.zeros(len(p), dtype=bool)
    bad[seen] = v[seen, 1] / length[seen] < np.cos(np.radians(UPSIDE_DOWN_DEG))
    if usual_torso is not None and np.isfinite(usual_torso) and usual_torso > 0:
        ratio = length[seen] / usual_torso
        bad[seen] |= (ratio < BODY_SIZE_RANGE[0]) | (ratio > BODY_SIZE_RANGE[1])
    return bad
```

<div dir="rtl" markdown="1">

- **116** — `v` = متجه الجذع (منتصف الوركين ← منتصف الكتفين) في كل إطار.
- **117** — طوله.
- **118** — `seen` = الإطارات التي فيها جذع (الكتفان والوركان موجودون، والطول > 0). هذه فقط يُحكم عليها.
- **119** — نبدأ بـ "لا يوجد إطار سيئ".
- **120** — **اختبار الانقلاب**. ‏`v[:, 1] / length` هو جيب تمام (cos) الزاوية بين الجذع و"الأعلى" ‏(0, 1, 0).
  ‏cos(120°) = −0.5، فالقيمة الأقل من −0.5 تعني أكثر من 120° عن الأعلى.
- **121–123** — **اختبار الحجم**، فقط عندما يُعطى الجذع المعتاد للشخص (الفيديو): النسبة = الجذع ÷ الجذع المعتاد،
  وخارج 0.6–1.5 = سيئ. ‏`|=` تعني "سيئ أيضًا إن تحقق هذا".
- **124** — صح/خطأ لكل إطار.

> **فكرة أساسية — اختبار الزاوية بالأرقام.** واقف: ‏v = (0, 0.5) ← cos = 1 ← ‏0° ✓. مستلقٍ (ثني الورك في MobiPhysio):
> ‏v = (0.5, −0.04) ← cos = −0.08 ← ‏95° ✓ (يُحتفظ به). مرسوم مقلوبًا (KERAAL ‏P3): ‏v = (0.02, −0.5) ← cos = −1.0 ←
> ‏178° ✗ (يُحذف). اختبار الحجم: الجذع المعتاد لـ P1 هو 0.165؛ إطار كرسي بجذع 0.07 يعطي 0.07 ÷ 0.165 = 0.42 < 0.6 ✗.
> وشخص يمرّ بجذع 0.40 يعطي 2.4 > 1.5 ✗.

## الأسطر 127–148 — `fix_left_right_swaps()` (الخطوة 0، فيديو فقط)

</div>

```python
def fix_left_right_swaps(p: np.ndarray, conf: np.ndarray, min_jump: float) -> tuple[np.ndarray, np.ndarray, int]:
    """MediaPipe sometimes gives the left arm's points to the right arm for a frame (seen in KERAAL:
    both wrists swap places, then swap back). For every frame and limb (elbow+wrist, knee+ankle):
    compare the jump from the last known position when keeping the labels vs. when swapping them.
    If keeping means a big jump (> min_jump) and swapping is at least 2x smoother, swap back."""
    p, conf = p.copy(), conf.copy()
    swaps = 0
    last = p[0].copy()
    for i in range(1, len(p)):
        for left, right in SWAP_GROUPS:
            cl, cr, pl, pr = p[i, left, :2], p[i, right, :2], last[left, :2], last[right, :2]
            if not (np.isfinite(cl).all() and np.isfinite(cr).all() and np.isfinite(pl).all() and np.isfinite(pr).all()):
                continue
            keep = np.linalg.norm(cl - pl, axis=1).sum() + np.linalg.norm(cr - pr, axis=1).sum()
            swap = np.linalg.norm(cl - pr, axis=1).sum() + np.linalg.norm(cr - pl, axis=1).sum()
            if keep > min_jump and swap < SWAP_RATIO * keep:
                p[i, left], p[i, right] = p[i, right].copy(), p[i, left].copy()
                conf[i, left], conf[i, right] = conf[i, right].copy(), conf[i, left].copy()
                swaps += 1
        ok = np.isfinite(p[i]).all(axis=1)
        last[ok] = p[i, ok]
    return p, conf, swaps
```

<div dir="rtl" markdown="1">

- **132** — نسخ، حتى لا يتغير المدخل.
- **133** — كم تبادلًا أصلحنا.
- **134** — `last` = آخر موضع معروف لكل مفصل.
- **135** — كل إطار بدءًا من الثاني.
- **136** — الذراعان أولًا، ثم الساقان.
- **137** — `cl` و `cr` = النقاط اليسرى واليمنى الحالية؛ و `pl` و `pr` = آخر يسرى ويمنى معروفة. ‏x و y فقط (`:2`): في
  الفيديو z تخمين.
- **138–139** — إذا كانت أي منها مفقودة لا يمكن المقارنة، فنتخطى.
- **140** — `keep`: كم تحركت النقاط لو كان الوسمان صحيحين (يسار ← يسار، يمين ← يمين).
- **141** — `swap`: كم تحركت لو كان الوسمان خطأ (يسار ← يمين، يمين ← يسار).
- **142** — نبدّل فقط عندما يعني الإبقاء قفزة **كبيرة** (أكثر من `min_jump`) **و** يكون التبديل أصغر مرتين على الأقل.
- **143–144** — أعِد النقاط إلى مكانها، وثقتها أيضًا. ‏`.copy()` ضرورية: بدونها يشير الجانبان إلى نفس الأرقام أثناء التبديل.
- **145** — احسبه.
- **146–147** — حدّث آخر موضع معروف لكل مفصل موجود في هذا الإطار.
- **148** — النقاط والثقة بعد الإصلاح، والعدد.

> **فكرة أساسية — اختبار التبادل بالأرقام (الرسغ فقط).** الإطار السابق: الرسغ الأيسر ‏(0.3, 1.0)، والأيمن ‏(−0.3, 1.0).
> في هذا الإطار تقول MediaPipe: الأيسر ‏(−0.3, 1.0)، والأيمن ‏(0.3, 1.0). ‏keep = 0.6 + 0.6 = 1.2؛ ‏swap = 0 + 0 = 0.
> ‏1.2 كبيرة و 0 < 0.5 × 1.2، فنعيد التبديل. أما تقاطع الذراعين البطيء الحقيقي فيتحرك أجزاءً من المئة في كل إطار:
> تبقى `keep` صغيرة فلا يحدث شيء (يتحقق اختبار من ذلك).

## الأسطر 151–176 — `remove_spikes()` (الخطوة 2)

</div>

```python
def remove_spikes(p: np.ndarray, t: np.ndarray, limit: float, dims: int = 3) -> tuple[np.ndarray, int]:
    """Mark as missing a point that jumps more than `limit` away for 1 to SPIKE_MAX_FRAMES frames
    while the samples just before and after agree with each other (closer than limit/2) and are
    at most SPIKE_MAX_SPAN_S apart. Works per joint on its VALID samples only, so a glitch next
    to a missing frame is still found. Smooth fast movements are not touched: there the samples
    before and after are far apart (the joint does not come straight back)."""
    p = p.copy()
    removed = 0
    for j in range(p.shape[1]):
        ok = np.flatnonzero(np.isfinite(p[:, j, :dims]).all(axis=1))
        q, tq, n = p[ok, j, :dims], t[ok], len(ok)
        bad = np.zeros(n, dtype=bool)
        for width in range(1, SPIKE_MAX_FRAMES + 1):
            if n < width + 2:
                break
            before, after = q[:n - width - 1], q[width + 1:]
            spike = ((np.linalg.norm(before - after, axis=1) < limit / 2)
                     & (tq[width + 1:] - tq[:n - width - 1] <= SPIKE_MAX_SPAN_S))
            for k in range(1, width + 1):
                c = q[k:n - width - 1 + k]
                spike &= (np.linalg.norm(c - before, axis=1) > limit) & (np.linalg.norm(c - after, axis=1) > limit)
            for k in range(1, width + 1):
                bad[np.flatnonzero(spike) + k] = True
        p[ok[bad], j] = np.nan
        removed += int(bad.sum())
    return p, removed
```

<div dir="rtl" markdown="1">

- **157–158** — نسخة وعدّاد.
- **159** — مفصل واحد في كل مرة.
- **160** — `ok` = أرقام الإطارات التي فيها قيمة لهذا المفصل. نعمل على هذه **العينات الصالحة فقط**، فالخطأ المجاور
  لإطار مفقود يُكتشف أيضًا.
- **161** — `q` = نقاطه، و `tq` = أزمنتها، و `n` = عددها.
- **162** — `bad` يعلّم العينات التي ستُحذف.
- **163** — نجرّب سلاسل من 1 و 2 و 3 عينات.
- **164–165** — عينات أقل من اللازم لسلسلة بهذا العرض، فنتوقف.
- **166** — لسلسلة من `width` عينات تبدأ عند العينة i+1: ‏`before` = العينة i و `after` = العينة i+width+1. الشريحتان
  تصفّان كل السلاسل الممكنة دفعة واحدة (بدون حلقة داخلية على الإطارات).
- **167–168** — الشرط 1: العينتان قبل السلسلة وبعدها **متفقتان** (أقرب من نصف الحد) وبينهما 0.6 ثانية على الأكثر.
- **169–171** — الشرط 2: **كل** عينة داخل السلسلة أبعد من الحد عن `before` وعن `after`. ‏`&=` تعني "و أيضًا".
- **172–173** — علّم عينات كل سلسلة نجحت.
- **174** — `ok[bad]` تعيد أرقام العينات إلى أرقام إطارات؛ وتلك النقاط تصبح NaN.
- **175–176** — العدّ والإرجاع.

> **فكرة أساسية — قفزة مفاجئة أم حركة حقيقية؟** الحد = 0.25 جذع. ارتفاع ركبة عبر 4 عينات: ‏0.55، 0.55، **1.35**، 0.55 ←
> قبل = بعد = 0.55 (متفقتان)، و 1.35 تبعد 0.8 عن الاثنتين ← قفزة، تُحذف. رفع ذراع سريع: ‏0.0، 0.5، 1.0 ← قبل (0.0) وبعد
> ‏(1.0) بينهما 1.0 ← غير متفقتين ← تبقى. الحركة الحقيقية لا تعود فورًا.

## الأسطر 179–185 — `trim()` (الخطوة 3)

</div>

```python
def trim(p: np.ndarray, t: np.ndarray, extra: dict) -> tuple[np.ndarray, np.ndarray, dict] | None:
    """Cut start/end frames where a core joint (shoulders, hips) is missing."""
    good = np.flatnonzero(np.isfinite(p[:, CORE]).all(axis=(1, 2)))
    if len(good) < 2:
        return None
    a, b = good[0], good[-1] + 1
    return p[a:b], t[a:b], {k: v[a:b] for k, v in extra.items()}
```

<div dir="rtl" markdown="1">

- **181** — الإطارات التي فيها مفاصل الأساس الأربعة كلها.
- **182–183** — أقل من إطارين كهذين: لا شيء نحتفظ به (`None`).
- **184** — من أول إطار جيد إلى آخر إطار (+1، لأن الشريحة تتوقف **قبل** نهايتها).
- **185** — قصّ النقاط والأزمنة وكل مصفوفة إضافية (الثقة) بالطريقة نفسها.

## الأسطر 188–208 — `resample()` (الخطوة 4): ‏30 إطارًا/ث على خط الزمن الحقيقي

</div>

```python
def resample(p: np.ndarray, t: np.ndarray, fps: float = TARGET_FPS, max_gap: float = MAX_GAP_S):
    """Linear interpolation of every joint onto a regular time grid, using only real samples.
    Between two real samples more than `max_gap` apart the result stays NaN.
    -> (values [T', J, C], new times [T'], filled [T', J] = True where a hole was filled)."""
    t_new = np.arange(t[0], t[-1] + 1e-9, 1.0 / fps)
    out = np.full((len(t_new),) + p.shape[1:], np.nan)
    filled = np.zeros((len(t_new), p.shape[1]), dtype=bool)
    for j in range(p.shape[1]):
        idx = np.flatnonzero(np.isfinite(p[:, j]).all(axis=1))
        if len(idx) < 2:
            continue
        tv = t[idx]
        k = np.clip(np.searchsorted(tv, t_new, side="right"), 1, len(tv) - 1)
        t0, t1 = tv[k - 1], tv[k]
        gap = t1 - t0
        good = (t_new >= tv[0]) & (t_new <= tv[-1]) & (gap <= max_gap + 1e-9)
        w = np.where(gap > 0, (t_new - t0) / np.where(gap > 0, gap, 1), 0.0)[:, None]
        val = p[idx[k - 1], j] * (1 - w) + p[idx[k], j] * w
        out[good, j] = val[good]
        filled[good, j] = (idx[k] - idx[k - 1] > 1)[good]
    return out, t_new, filled
```

<div dir="rtl" markdown="1">

- **192** — الأزمنة الجديدة: من أول زمن حقيقي إلى آخره، كل 1/30 ثانية. ‏`+ 1e-9` تضمن دخول الزمن الأخير رغم التقريب.
- **193** — المخرج مليء بـ NaN: (الإطارات الجديدة، المفاصل، الإحداثيات).
- **194** — `filled` = صح حيث ملأنا ثقبًا.
- **195** — مفصل واحد في كل مرة.
- **196** — `idx` = الإطارات التي فيها قيمة حقيقية لهذا المفصل.
- **197–198** — أقل من قيمتين حقيقيتين: لا يمكن رسم خط بينهما، فيبقى NaN.
- **199** — `tv` = أزمنة هذه القيم الحقيقية.
- **200** — `searchsorted(..., side="right")` تعطي لكل زمن جديد موقع أول زمن حقيقي **بعده**. و `clip` تبقيه بين 1
  والأخير، فيوجد `k − 1` و `k` دائمًا.
- **201** — `t0` و `t1` = الزمنان الحقيقيان قبل كل زمن جديد وبعده مباشرة.
- **202** — الفجوة بينهما.
- **203** — الزمن الجديد يأخذ قيمة فقط إذا كان داخل مدى الأزمنة الحقيقية **و** الفجوة 0.5 ثانية على الأكثر. الثقب
  الطويل يبقى فارغًا: لا نخترع حركة أبدًا.
- **204** — `w` = موقع الزمن الجديد بين `t0` (0) و `t1` (1). ‏`np.where` الداخلية تمنع القسمة على صفر.
- **205** — خط مستقيم: القيمة = (1 − w) × قبل + w × بعد.
- **206** — اكتب الجيدة فقط.
- **207** — "مملوء" إذا لم تكن العينتان الحقيقيتان **متجاورتين** (كان بينهما إطار مفقود).
- **208** — القيم، والأزمنة الجديدة، وعلامات الملء.

> **فكرة أساسية — بالأرقام.** أزمنة حقيقية 0.0، 0.1، 0.2، 0.7 ثانية (الإطارات 3–6 مفقودة). الزمن الجديد 0.45 ثانية:
> أول زمن حقيقي بعده 0.7 (‏k = 3)، إذن t0 = 0.2، و t1 = 0.7، والفجوة = 0.5 ≤ 0.5 ← يُملأ.
> ‏w = (0.45 − 0.2) ÷ 0.5 = 0.5 ← في المنتصف تمامًا بين القيمتين الحقيقيتين. لو كانت الفجوة 1.3 ثانية لبقي كل زمن جديد
> داخلها NaN.

## الأسطر 211–229 — `one_euro()` (الخطوة 6): فلتر التطبيق

</div>

```python
def one_euro(p: np.ndarray, fps: float, min_cutoff: float, beta: float, d_cutoff: float) -> np.ndarray:
    """The app's One-Euro filter (same formulas as prototype/pt_demo/filters.py), for every
    coordinate at once, at a fixed fps. A missing value stays missing and restarts the filter."""
    dt = 1.0 / fps
    alpha = lambda cutoff: 1.0 / (1.0 + (1.0 / (2 * np.pi * cutoff)) / dt)
    out = np.full_like(p, np.nan)
    x_prev, dx_prev = p[0].copy(), np.zeros_like(p[0])
    out[0] = p[0]
    a_d = alpha(d_cutoff)
    for i in range(1, len(p)):
        x = p[i]
        ok = np.isfinite(x) & np.isfinite(x_prev)
        dx = np.where(ok, (x - x_prev) / dt, 0.0)
        dx_hat = a_d * dx + (1 - a_d) * dx_prev
        a = alpha(min_cutoff + beta * np.abs(dx_hat))
        x_hat = np.where(ok, a * x + (1 - a) * x_prev, x)     # no previous value -> start from x
        out[i] = x_hat
        x_prev, dx_prev = x_hat, np.where(ok, dx_hat, 0.0)
    return out
```

<div dir="rtl" markdown="1">

نفس معادلات `OneEuroFilter` في التطبيق (الصفحة 01، `filters.py`). التطبيق ينعّم إطارًا واحدًا كل مرة؛ وهنا ننعّم
تسجيلًا كاملًا، كل المفاصل والإحداثيات دفعة واحدة. يثبت اختبار أن الاثنين يعطيان الأرقام نفسها.

- **214** — `dt` = الزمن بين إطارين (1/30 ثانية).
- **215** — `alpha(cutoff)`: كم نأخذ من القيمة الجديدة. ‏`lambda` دالة من سطر واحد.
- **216** — المخرج، NaN في البداية.
- **217** — آخر قيمة منعّمة وآخر سرعة.
- **218** — الإطار الأول يبقى كما هو.
- **219** — ‏alpha المستخدمة لتنعيم السرعة.
- **220–221** — كل إطار تالٍ.
- **222** — `ok` = الأماكن التي توجد فيها هذه القيمة والقيمة السابقة.
- **223** — السرعة الخام (0 حيث لا يمكن حسابها).
- **224** — السرعة المنعّمة.
- **225** — حد القطع (cutoff) يكبر مع السرعة. حركة سريعة ← alpha أكبر ← الفلتر يلحق بسرعة (بلا تأخير). حركة بطيئة ←
  ‏alpha صغيرة ← تنعيم قوي (بلا اهتزاز).
- **226** — المزج. حيث لا توجد قيمة سابقة (بعد ثقب) نبدأ من جديد من القيمة الجديدة.
- **227–228** — احفظ، وتذكّر للإطار التالي. السرعة تبدأ من 0 بعد الثقب.
- **229** — التسجيل المنعَّم.

> **فكرة أساسية — alpha بالأرقام.** ‏dt = 1/30. ثابت: ‏cutoff = 1.2 ← alpha = 1 ÷ (1 + 30 ÷ (2π × 1.2)) ≈ 0.20، فكل
> إطار يتحرك 20% فقط نحو القيمة الجديدة (ناعم). يتحرك بسرعة 2 جذع/ث: ‏cutoff = 1.2 + 1.15 × 2 = 3.5 ← alpha ≈ 0.42
> (يلحق أسرع).

## الأسطر 232–240 — `face_forward()`: تدوير الجسم ثلاثي الأبعاد ليواجه الكاميرا

</div>

```python
def face_forward(p: np.ndarray) -> tuple[np.ndarray, float]:
    """Turn the 3D body around the vertical axis so the hip line (right -> left) points to +x.
    The person then faces +z. One turn for the whole recording (rotation exercises keep their
    rotation). -> (turned points, angle in degrees)."""
    v = np.nanmedian(p[:, LH] - p[:, RH], axis=0)
    theta = float(np.arctan2(v[2], v[0]))
    c, s = np.cos(theta), np.sin(theta)
    ry = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])
    return p @ ry.T, float(np.degrees(theta))
```

<div dir="rtl" markdown="1">

- **236** — وسيط خط الوركين (الورك الأيسر − الورك الأيمن) عبر التسجيل.
- **237** — زاويته على الأرض (في مستوى x–z). ‏`arctan2(z, x)` تعطي زاوية النقطة (x, z) بالإشارة الصحيحة في الأرباع الأربعة.
- **238–239** — مصفوفة دوران حول المحور العمودي (y لا يتغير).
- **240** — أدِر كل نقطة (`@` = ضرب مصفوفات)، وأرجِع الزاوية بالدرجات.
- زاوية **واحدة** للتسجيل كله: في تمرين دوران الجذع يجب أن يظل الشخص يُرى وهو يدور.

> **بالأرقام.** خط الوركين ‏(0.7, 0, 0.7): الشخص واقف مستديرًا 45°. ‏θ = arctan2(0.7, 0.7) = 45°. بعد التدوير خط
> الوركين ‏(0.99, 0, 0): يشير إلى ‏+x، فالشخص يواجه ‏+z (الكاميرا).

## الأسطر 243–249 — `views()`: كاميرات افتراضية

</div>

```python
def views(p3: np.ndarray, side: str | None) -> dict:
    """Virtual cameras for a body facing +z (left = +x): front, and the side camera on the
    working side (left if not known). In the left-side view the person faces the image left."""
    side = side if side in ("left", "right") else "left"
    sign = -1.0 if side == "left" else 1.0
    return {"front": p3[..., [0, 1]],
            f"side_{side}": np.stack([sign * p3[..., 2], p3[..., 1]], axis=-1)}
```

<div dir="rtl" markdown="1">

- **246** — الكاميرا الجانبية على جهة العمل؛ وإن لم تكن معروفة فاليسار.
- **247** — الإشارة التي تجعل الصورة الجانبية منظرًا حقيقيًا (ليس مرآة).
- **248** — الكاميرا **الأمامية** ترى x (يسار–يمين) و y (الأعلى).
- **249** — الكاميرا **الجانبية** ترى z (أمام–خلف) كيسار–يمين لها، و y كأعلى. مستخدم التطبيق قد يقف مواجهًا للكاميرا
  **أو** جانبيًا، فيتعلّم النموذج الحالتين.

## الأسطر 252–259 — `longest_gap_s()`

</div>

```python
def longest_gap_s(p2: np.ndarray, fps: float) -> float:
    """Longest run of frames with a core joint missing, inside the recording, in seconds."""
    miss = np.isnan(p2[:, CORE]).any(axis=(1, 2)).astype(int)
    if not miss.any():
        return 0.0
    edges = np.diff(np.r_[0, miss, 0])
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    return float((ends - starts).max() / fps)
```

<div dir="rtl" markdown="1">

- **254** — ‏1 للإطار الذي فيه مفصل أساس مفقود، وإلا 0.
- **255–256** — لا شيء مفقود ← 0 ثانية.
- **257** — ضع 0 في الطرفين وخذ الفرق بين كل جارين: ‏+1 حيث تبدأ سلسلة مفقودة، و −1 بعد نهايتها مباشرة.
- **258** — مواقع البدايات والنهايات.
- **259** — أطول سلسلة ÷ fps = ثوانٍ.

> **بالأرقام.** ‏miss = [0, 1, 1, 0, 1] ← مع الأصفار [0, 0, 1, 1, 0, 1, 0] ← الفروق [0, +1, 0, −1, +1, −1] ← البدايات
> ‏1، 4؛ والنهايات 3، 5 ← سلسلتان من 2 و 1 إطار ← ‏2 ÷ 30 = 0.07 ثانية.

## الأسطر 262–271 — `clean_recording()`: البداية

</div>

```python
# ---------------------------------------------------------------- one recording
def clean_recording(rec: Recording, log: Log, usual_torso: float | None = None) -> tuple[list[Recording], dict]:
    """usual_torso: the person's usual torso (from usual_torsos); used for video to find frames
    where the pose model followed something else. None = no size check."""
    depth_ok = bool(rec.meta.get("depth_reliable", True))
    dims = 3 if depth_ok else 2
    p = rec.joints.astype(np.float64).copy()
    conf = rec.extra.get("confidence", np.ones(p.shape[:2], dtype=np.float32)).astype(np.float64)
    stats = {"rec_id": rec.rec_id, "dataset": rec.dataset, "fps_in": rec.fps,
             "points_in": int(np.isfinite(p).all(axis=2).sum())}
```

<div dir="rtl" markdown="1">

- **262** — تعليق فاصل: تسجيل واحد من هنا.
- **263** — المدخل تسجيل واحد، والمسجّل (logger)، والجذع المعتاد للشخص. وتُرجع **قائمة** تسجيلات منظفة (واحد لكل منظر؛
  فارغة إن تُخطّي) وقاموس إحصاءات.
- **266** — `depth_ok` = False للفيديو (عمق MediaPipe تخمين).
- **267** — `dims`: القياس ثلاثي الأبعاد لـ Kinect، وثنائي للفيديو.
- **268** — نسخة float64 من النقاط.
- **269** — ثقة كل نقطة (كلها 1 إن لم يكن للمجموعة قيم ثقة).
- **270–271** — بداية الإحصاءات: الاسم، المجموعة، fps الداخل، وعدد النقاط التي لها قيمة.

## الأسطر 273–283 — الخطوة 0 (تبادل اليسار/اليمين) والخطوة 1 (الثقة المنخفضة)

</div>

```python
    # 0. left/right swaps (video data only: Kinect does not swap labels like this)
    stats["swaps_fixed"] = 0
    if not depth_ok:
        raw_torso = torso_length(p, dims=2)
        if np.isfinite(raw_torso) and raw_torso > 0:
            p, conf, stats["swaps_fixed"] = fix_left_right_swaps(p, conf, SWAP_MIN_JUMP * raw_torso)

    # 1. low confidence -> missing
    low = conf < MIN_CONF
    stats["low_conf_points"] = int((low & np.isfinite(p).all(axis=2)).sum())
    p[low] = np.nan
```

<div dir="rtl" markdown="1">

- **274** — صفر تبادلات ما لم نحاول.
- **275** — الفيديو فقط: Kinect لا يبدّل الوسوم بهذه الطريقة.
- **276** — الجذع قبل حذف أي شيء (ثنائي الأبعاد)، لتحويل 0.2 جذع إلى مسافة حقيقية.
- **277–278** — إن وُجد جذع، شغّل إصلاح التبادل بـ `min_jump` = ‏0.2 × الجذع.
- **281** — `low` = النقاط التي ثقتها أقل من 0.5.
- **282** — عُدّ التي كانت لها قيمة (للتقرير).
- **283** — تصبح NaN. ‏`p[low]` تستخدم جدول صح/خطأ (الإطارات × المفاصل) وتفرغ الإحداثيات الثلاثة لكل نقطة كهذه.

## الأسطر 285–299 — الخطوة 1b (الأجسام المستحيلة) و `skip()`

</div>

```python
    # 1b. impossible bodies -> missing (the whole frame: if the torso is wrong, nothing in it is right)
    own_torso = torso_length(p, dims=dims)
    size_ratio = own_torso / usual_torso if usual_torso and np.isfinite(usual_torso) else None
    body = np.isfinite(p[:, CORE, :dims]).all(axis=(1, 2))
    wrong = wrong_body_frames(p, dims, None if depth_ok else usual_torso)
    p[wrong] = np.nan
    stats.update(body_frames=int(body.sum()), wrong_body_frames=int(wrong.sum()),
                 wrong_body_share=float(wrong.sum() / max(body.sum(), 1)))

    def skip(why: str):
        if wrong.any():
            why += f" ({int(wrong.sum())} of {int(body.sum())} frames were an impossible body)"
        log.warn(f"{rec.rec_id}: {why}, skipped")
        stats.update(usable=False, flags="wrong_body" if stats["wrong_body_share"] > MAX_WRONG_BODY_SHARE else "")
        return [], stats
```

<div dir="rtl" markdown="1">

- **286** — جذع التسجيل نفسه، قبل حذف أي شيء (للملاحظة الخفيفة).
- **287** — نسبة الحجم إلى الجذع المعتاد للشخص؛ و `None` إن لم يوجد جذع معتاد.
- **288** — `body` = الإطارات التي تُظهر الكتفين والوركين (الإطارات القابلة للحكم).
- **289** — جِد الإطارات المستحيلة. اختبار الحجم يعمل للفيديو فقط: للبيانات ثلاثية الأبعاد يُستبدل الجذع المعتاد بـ `None`.
- **290** — **الإطار كله** يصبح NaN. إذا كان الجذع خطأ فلا شيء في ذلك الإطار صحيح.
- **291–292** — إحصاءات: الإطارات التي فيها جسم، والإطارات الخطأ، ونسبتها.
- **294–299** — `skip()` دالة **داخل** الدالة. تستطيع استخدام متغيرات الدالة الخارجية (`rec` و `log` و `wrong` و `body`
  و `stats`).
  - تضيف إلى السبب عدد الإطارات المستحيلة، وتكتب التحذير.
  - تعلّم التسجيل غير صالح، مع علامة `wrong_body` إن كان أكثر من 20% مستحيلًا.
  - تُرجع "لا تسجيلات + الإحصاءات".
  - كل حالات التخطي أدناه تستخدمها، فكلها تُبلَّغ بالطريقة نفسها.

## الأسطر 301–310 — الخطوة 2 (القفزات المفاجئة)

</div>

```python
    # 2. spikes
    torso = torso_length(p, dims=dims)
    if not np.isfinite(torso) or torso <= 0:
        return skip("no frame with shoulders and hips")
    t = frame_times(rec)
    order = np.r_[True, np.diff(t) > 0]
    if not order.all():
        log.warn(f"{rec.rec_id}: {int((~order).sum())} frames with repeated/backward times dropped")
        p, t, conf = p[order], t[order], conf[order]
    p, stats["spikes_removed"] = remove_spikes(p, t, SPIKE_TORSO * torso, dims=dims)
```

<div dir="rtl" markdown="1">

- **302** — الجذع بعد حذف الإطارات المستحيلة. هذا هو **مقياس** التسجيل.
- **303–304** — لم يبقَ جذع ← تخطٍّ.
- **305** — الأزمنة الحقيقية.
- **306** — `order` = صح حيث تقدّم الزمن (الإطار الأول يُحسب دائمًا).
- **307–309** — احذف الإطارات ذات الزمن المكرر أو الراجع للخلف، وحذّر. الاستيفاء يحتاج أزمنة تتقدم فقط.
- **310** — احذف القفزات؛ الحد = 0.25 × الجذع، بوحدات هذا التسجيل.

## الأسطر 312–321 — الخطوة 3 (القص) والخطوة 4 (إعادة أخذ العينات)

</div>

```python
    # 3. trim, 4. resample + fill
    cut = trim(p, t, {"conf": conf})
    if cut is None:
        return skip("fewer than 2 frames with shoulders and hips")
    p, t, rest = cut
    both = np.concatenate([p, rest["conf"][..., None]], axis=2)       # resample conf with the points
    both, t_new, filled = resample(both, t)
    p, conf = both[..., :3], np.nan_to_num(both[..., 3], nan=0.0)
    if not np.isfinite(p[:, CORE]).all(axis=(1, 2)).any():
        return skip("frames with shoulders and hips are too far apart to fill")
```

<div dir="rtl" markdown="1">

- **313** — قصّ، وقصّ الثقة بالطريقة نفسها.
- **314–315** — أقل من إطارين جيدين ← تخطٍّ.
- **316** — النقاط والأزمنة والثقة بعد القص.
- **317** — تُضاف الثقة كـ "إحداثي" رابع (`[..., None]` تضيف محورًا)، فيُعاد أخذ عيناتها مع النقاط.
- **318** — إعادة أخذ العينات إلى 30 إطارًا/ث.
- **319** — افصل مجددًا: النقاط والثقة (الثقة المفقودة ← 0).
- **320–321** — إذا لم يكن في أي إطار جديد مفاصل الأساس الأربعة (الإطارات الحقيقية متباعدة جدًا فلا تُملأ)، فتخطٍّ.

## الأسطر 323–327 — الخطوة 5 (التوسيط والقياس) والخطوة 6 (التنعيم)

</div>

```python
    # 5. centre + scale, 6. smooth
    center = np.nanmedian((p[:, LH] + p[:, RH]) / 2, axis=0)
    p = (p - center) / torso
    if rec.dataset not in NO_SMOOTHING:
        p = one_euro(p, TARGET_FPS, **ONE_EURO)
```

<div dir="rtl" markdown="1">

- **324** — المركز = وسيط منتصف الوركين (x, y, z).
- **325** — اطرحه واقسم على الجذع: الوركان الآن عند 0 والجذع طوله 1. البالغ الطويل والمريض الصغير يصبحان قابلين للمقارنة.
- **326–327** — نعّم، إلا ExeCheck. ‏`**ONE_EURO` تمرّر مفاتيح القاموس كوسائط مسمّاة
  (`min_cutoff=1.2, beta=1.15, d_cutoff=1.0`).

## الأسطر 329–339 — الخطوة 7 (المناظر)

</div>

```python
    # 7. views
    meta = dict(rec.meta)
    if depth_ok:
        p, yaw = face_forward(p)
        meta["yaw_turned_deg"] = round(yaw, 1)
        cams = views(p, meta.get("side"))
        extra_3d = {"joints_3d": p.astype(np.float32)}
    else:
        cam = meta.get("camera")
        cams = {f"camera_{cam}" if cam else "camera": p[..., [0, 1]]}
        extra_3d = {}
```

<div dir="rtl" markdown="1">

- **330** — نسخة من meta لنضيف إليها.
- **331–335** — البيانات ثلاثية الأبعاد: أدِرها لتواجه الكاميرا، واحفظ الزاوية، واصنع المنظرين الأمامي والجانبي، واحتفظ
  بالنقاط ثلاثية الأبعاد أيضًا (`joints_3d`).
- **336–339** — بيانات الفيديو: منظر واحد، كاميرتها الحقيقية. إذا كان القارئ يعرف موضع الكاميرا (‏MobiPhysio: `front`)
  يُسمّى المنظر `camera_front`؛ وإلا `camera` فقط. نحتفظ بـ x و y فقط.

## الأسطر 341–371 — الخطوة 8 (علامات الجودة)

</div>

```python
    # 8. quality
    duration = len(t_new) / TARGET_FPS
    missing = float(np.isnan(p[:, CORE]).any(axis=2).mean())         # core joints decide
    by_joint = {n: round(float(np.isnan(p[:, j]).any(axis=1).mean()), 3) for n, j in J.items()}
    gap = longest_gap_s(p, TARGET_FPS)
    flags = []
    if duration < MIN_DURATION_S:
        flags.append("too_short")
    if missing > MAX_MISSING_SHARE:
        flags.append("many_holes")
    if gap > 0:
        flags.append("long_gap")
    if "exclude_reason" in meta:
        flags.append("excluded_by_authors")
    if meta.get("side_test") is False:
        flags.append("side_mismatch")
    if meta.get("mirror_test") is not None and meta["mirror_test"] < 0.5:
        flags.append("mirror_suspect" if depth_ok else "mirror_test_low_video")
    facing = meta.get("facing_camera")
    if not depth_ok and meta.get("camera", "front") == "front" and facing is not None and facing < 0.5:
        flags.append("not_facing_camera")
    if meta.get("frames_without_patient"):
        flags.append("patient_not_visible")
    if stats["wrong_body_share"] > MAX_WRONG_BODY_SHARE:
        flags.append("wrong_body")
    if size_ratio is not None and not BODY_SIZE_RANGE[0] <= size_ratio <= BODY_SIZE_RANGE[1]:
        flags.append("torso_size_unusual")
    usable = not (set(flags) & HARD_FLAGS)
    stats.update(points_filled=int(filled.sum()), points_out=int(filled.size), missing_share=missing, longest_gap_s=gap,
                 limbs_missing=float(np.isnan(p).any(axis=2).mean()),
                 duration_s=duration, usable=usable, flags=";".join(flags), views=len(cams))
```

<div dir="rtl" markdown="1">

- **342** — المدة بالثواني.
- **343** — نسبة الإطارات التي ما زال فيها مفصل أساس مفقود.
- **344** — نسبة الفقد لكل مفصل، بالاسم.
- **345** — أطول ثقب متبقٍّ.
- **346–367** — العلامات، كل واحدة بـ `if`:
  - **347–348** ‏`too_short`: أقل من 0.5 ثانية.
  - **349–350** ‏`many_holes`: مفاصل الأساس مفقودة في أكثر من 20% من الإطارات.
  - **351–352** ‏`long_gap`: تُرك ثقب أطول من 0.5 ثانية فارغًا (ملاحظة).
  - **353–354** ‏`excluded_by_authors`: قارئ IRDS حفظ سبب المؤلفين.
  - **355–356** ‏`side_mismatch`: اختبار الجهة في المرحلة 2 **فشل**. ‏`is False` مهمة: ‏`None` (لا اختبار) لا تُحسب.
  - **357–358** اختبار المرآة أقل من 50%: في البيانات ثلاثية الأبعاد مشكلة حقيقية (`mirror_suspect`). وفي الفيديو يعتمد
    على تخمين العمق في MediaPipe، فهو ملاحظة فقط (`mirror_test_low_video`).
  - **359–361** ‏`not_facing_camera`: فيديو من كاميرا أمامية لا يواجه فيه الشخص الكاميرا معظم الوقت.
  - **362–363** ‏`patient_not_visible`: إطارات KIMORE التي تُتبَّع فيها شخص آخر فقط.
  - **364–365** ‏`wrong_body`: أكثر من 20% إطارات مستحيلة.
  - **366–367** ‏`torso_size_unusual`: جذع التسجيل خارج 0.6–1.5 × الجذع المعتاد للشخص (ملاحظة؛ مثل جلسة الكرسي المتحرك في IRDS).
- **368** — صالح = **لا** علامة صلبة. ‏`&` بين مجموعتين يُبقي المشترك بينهما.
- **369–371** — أضف كل شيء إلى الإحصاءات.

## الأسطر 373–393 — ‏meta، وتسجيل واحد لكل منظر

</div>

```python
    meta.update(cleaned={"swaps_fixed": stats["swaps_fixed"], "spikes_removed": stats["spikes_removed"],
                         "low_conf_points": stats["low_conf_points"], "wrong_body_frames": stats["wrong_body_frames"],
                         "points_filled": stats["points_filled"], "fps_in": rec.fps,
                         "norm_center": [round(float(c), 4) for c in center], "norm_scale": round(torso, 5),
                         "smoothed": rec.dataset not in NO_SMOOTHING},
                quality_flags=flags, quality=";".join(flags), usable=usable,
                missing_share=round(missing, 4), missing_by_joint=by_joint, longest_gap_s=round(gap, 2),
                wrong_body_share=round(stats["wrong_body_share"], 4),
                torso_size_ratio=None if size_ratio is None else round(float(size_ratio), 3),
                axes="2D view: x right, y up; hips centred, 1 = torso length")
    out = []
    for view, p2 in cams.items():
        m = dict(meta, view=view, view_type="virtual" if depth_ok else "camera")
        out.append(Recording(
            rec_id=f"{rec.rec_id}@{view}", dataset=rec.dataset, subject=rec.subject, exercise=rec.exercise,
            skeleton="common_13", joints=p2.astype(np.float32), units="torso", fps=TARGET_FPS,
            segmented=rec.segmented, labels=rec.labels, meta=m,
            extra={"time_s": t_new.astype(np.float32), "confidence": conf.astype(np.float32),
                   "filled": filled, **extra_3d},
        ))
    return out, stats
```

<div dir="rtl" markdown="1">

- **373–377** — `cleaned` = ما غيّرته هذه المرحلة: التبادلات، والقفزات، والنقاط منخفضة الثقة، وإطارات الجسم الخطأ، والنقاط
  المملوءة. ويحفظ أيضًا المركز والمقياس، فيستطيع أي أحد إعادة الأرقام إلى متر أو ارتفاعات صورة.
- **378–382** — نتائج الجودة، والمعنى الجديد للمحاور.
- **383–392** — تسجيل جديد **لكل منظر**:
  - ‏`rec_id` يأخذ `@front` أو `@side_left` أو `@camera_front`…؛
  - المفاصل ثنائية الأبعاد float32 (نصف الذاكرة)، والوحدة `"torso"`، و 30 إطارًا/ث؛
  - نفس الشخص والتمرين والوسوم كما كانت؛
  - ‏`extra` فيها الأزمنة الجديدة، والثقة، وعلامات الملء، و (للبيانات ثلاثية الأبعاد) النقاط ثلاثية الأبعاد؛
  - ‏`dict(meta, view=...)` تنسخ meta وتضيف اسم المنظر.
- **393** — القائمة والإحصاءات.

## الأسطر 396–407 — `run_dataset()`

</div>

```python
# ---------------------------------------------------------------- run + report
def run_dataset(name: str):
    log = Log(name)
    out, stats = [], []
    recordings = load_dataset(name, "2_mapped")
    usual = usual_torsos(recordings)
    for rec in recordings:
        recs, st = clean_recording(rec, log, usual.get((rec.subject, rec.exercise)))
        out += recs
        stats.append(st)
    save_dataset(name, out, log.items, stage="3_clean")
    return out, stats, log
```

<div dir="rtl" markdown="1">

- **398** — جامع تحذيرات لهذه المجموعة.
- **400** — حمّل نتيجة المرحلة 2.
- **401** — **مرور أول**: الجذع المعتاد لكل شخص (يحتاج كل التسجيلات قبل تنظيف أي منها).
- **402–405** — نظّف كل تسجيل بالجذع المعتاد لصاحبه. ‏`.get` تعطي `None` إن لم يوجد.
- **406** — احفظ في `3_clean/` (مع `index.csv` و `warnings.txt`).
- **407** — النتائج والإحصاءات والتحذيرات.

## الأسطر 410–446 — `stats_markdown()`: جدول التنظيف في التقرير

</div>

```python
def stats_markdown(df: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(df["dataset"])]:
        s = df[df.dataset == d]
        pts = s["points_in"].sum()
        flags = pd.Series([f for x in s["flags"].dropna() for f in str(x).split(";") if f]).value_counts()
        rows.append({
            "Dataset": TITLES[d], "Recordings in": len(s), "Usable": f"{int(s['usable'].sum())} ({s['usable'].mean():.0%})",
            "Views out": int(s["views"].sum()),
            "FPS in": f"{s['fps_in'].median():.0f}" + (f" ({s['fps_in'].min():.0f}-{s['fps_in'].max():.0f})"
                                                     if s['fps_in'].max() - s['fps_in'].min() > 1 else ""),
            "L/R swaps fixed": f"{int(s['swaps_fixed'].sum()):,}",
            "Low-confidence points": f"{s['low_conf_points'].sum() / max(pts, 1):.2%}",
            "Wrong-body frames": f"{int(s['wrong_body_frames'].sum()):,} "
                                 f"({s['wrong_body_frames'].sum() / max(s['body_frames'].sum(), 1):.2%})",
            "Spikes removed": f"{s['spikes_removed'].sum() / max(pts, 1):.3%}",
            "Points filled": f"{int(s['points_filled'].sum()):,} ({s['points_filled'].sum() / max(s['points_out'].sum(), 1):.2%})",
            "Still missing": f"{s['missing_share'].mean():.2%}",
            "Flags": ", ".join(f"{k} {v}" for k, v in flags.items()) or "-",
        })
    return [
        "## Cleaning", "",
        pd.DataFrame(rows).to_markdown(index=False), "",
        f"- Settings: {TARGET_FPS:.0f} fps, holes filled up to {MAX_GAP_S} s, confidence < {MIN_CONF} = missing, "
        f"left/right swap fixed if a limb jumps > {SWAP_MIN_JUMP} torso and swapping is {1 / SWAP_RATIO:.0f}x smoother (video only), "
        f"wrong-body frame = torso more than {UPSIDE_DOWN_DEG} deg from up, or (video) torso outside "
        f"{BODY_SIZE_RANGE[0]}-{BODY_SIZE_RANGE[1]} x the person's usual torso; "
        f"spike = jump > {SPIKE_TORSO} torso that comes straight back, One-Euro {ONE_EURO} "
        f"(not for {', '.join(sorted(NO_SMOOTHING))}).",
        "- **Views out**: 3D datasets give 2 views each (front + side, virtual camera); video datasets give 1 (their camera).",
        "- **Wrong-body frames**: the pose model fitted the skeleton upside down, or (video) jumped to a chair "
        "or to someone walking past. These frames are removed; above "
        f"{MAX_WRONG_BODY_SHARE:.0%} of the frames the recording gets the hard flag wrong_body.",
        "- **Usable** = no hard flag (" + ", ".join(sorted(HARD_FLAGS)) + "). Soft flags ("
        + ", ".join(SOFT_FLAGS) + ") are only notes.",
        "- See `cleaning_check.png`: a joint before (grey) and after (blue) cleaning.", "",
    ]
```

<div dir="rtl" markdown="1">

- **412–413** — كل مجموعة بالترتيب المعتاد، وصفوفها.
- **414** — كم نقطة دخلت (أساس النسب المئوية).
- **415** — عُدّ العلامات: علامات كل تسجيل نص واحد مثل `"long_gap;wrong_body"`؛ نقسمه عند `;` ونعدّ كل كلمة.
- **416–429** — صف واحد في الجدول:
  - عدد الصالح ونسبته؛
  - المناظر الخارجة؛
  - ‏fps الداخل (مع المدى إن تغيّر)؛
  - التبادلات المُصلحة، والنقاط منخفضة الثقة، وإطارات الجسم الخطأ، والقفزات المحذوفة، والنقاط المملوءة؛
  - ما زال مفقودًا، والعلامات.
- **430–446** — نص Markdown: الجدول، ثم سطر بكل الإعدادات والشروح. لأن سطر الإعدادات مبني من الثوابت، يُظهر التقرير دائمًا
  الأرقام التي استُخدمت فعلًا.

## الأسطر 449–488 — `draw_cleaning_check()`: مفصل قبل / بعد

</div>

```python
def draw_cleaning_check(df: pd.DataFrame) -> str:
    """Examples: the recording with the most spikes removed, and the usable ones with the most holes
    filled and the most wrong-body frames removed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    picks = []
    s = df[df.spikes_removed > 0].sort_values("spikes_removed", ascending=False)
    if len(s):
        picks.append(("Spikes removed", s.iloc[0]))
    f = df[df.usable & (df.points_filled > 0)].sort_values("points_filled", ascending=False)
    if len(f):
        picks.append(("Holes filled", f.iloc[0]))
    w = df[df.usable & (df.wrong_body_frames > 0)].sort_values("wrong_body_frames", ascending=False)
    if len(w):
        picks.append(("Wrong-body frames removed", w.iloc[0]))
    fig, axes = plt.subplots(len(picks), 1, figsize=(10, 3.2 * len(picks)), squeeze=False)
    for ax, (title, row) in zip(axes[:, 0], picks):
        raw = next(r for r in load_dataset(row.dataset, "2_mapped") if r.rec_id == row.rec_id)
        clean = next(r for r in load_dataset(row.dataset, "3_clean") if r.rec_id.startswith(row.rec_id + "@"))
        c = clean.meta["cleaned"]
        j = int(np.nanargmax(np.nanstd(raw.joints[:, :, 1], axis=0)))          # the joint that moves most up/down
        t_raw = frame_times(raw)
        y_raw = (raw.joints[:, j, 1] - c["norm_center"][1]) / c["norm_scale"]  # same centre/scale as the clean data
        ax.plot(t_raw, y_raw, ".", color="#999999", ms=3, label="before (2_mapped)")
        ax.plot(clean.extra["time_s"], clean.joints[:, j, 1], "-", color="#1f6feb", lw=1.5, label="after (3_clean)")
        filled = clean.extra["filled"][:, j]
        if filled.any():
            ax.plot(clean.extra["time_s"][filled], clean.joints[filled, j, 1], ".", color="#e8710a", ms=3,
                    label="filled hole")
        ax.set_title(f"{title}: {row.rec_id} — {COMMON_13[j]} (height)", fontsize=9)
        ax.set_xlabel("time (s)")
        ax.set_ylabel("height (torso lengths)")
        ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    out = INTERIM / "3_clean" / "cleaning_check.png"
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return str(out)
```

<div dir="rtl" markdown="1">

- **452–454** — ‏matplotlib تُستورد هنا (نحتاجها للصورة فقط). ‏`"Agg"` ترسم في ملف بدون فتح نافذة.
- **456–465** — حتى ثلاثة أمثلة:
  - التسجيل الذي فيه أكثر القفزات؛
  - التسجيل الصالح الذي فيه أكثر النقاط المملوءة؛
  - التسجيل الصالح الذي حُذف منه أكثر إطارات الجسم الخطأ.
- **466** — لوحة لكل مثال. ‏`squeeze=False` تُبقي شبكة محاور ثنائية حتى مع لوحة واحدة.
- **468–469** — التسجيل نفسه قبل (`2_mapped`) وبعد (`3_clean`، أول منظر له).
- **470** — ما غيّره التنظيف (المركز والمقياس المستخدمان).
- **471** — المفصل الذي يتحرك للأعلى والأسفل أكثر (أوضح للنظر).
- **472–473** — الارتفاع الخام بـ **نفس** المركز والمقياس، فيشترك المنحنيان في مقياس واحد.
- **474–475** — نقاط رمادية = قبل، وخط أزرق = بعد.
- **476–479** — نقاط برتقالية حيث مُلئ ثقب.
- **480–483** — العنوان والتسميات.
- **484–488** — احفظ الصورة في `3_clean/` وأغلقها (يحرر الذاكرة).

## الأسطر 491–515 — `main()`

</div>

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/2_mapped")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "2_mapped" / d / "recordings.pkl").exists()]
    all_stats, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, stats, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_stats += stats
        usable = sum(s.get("usable", False) for s in stats)
        print(f"    {len(stats)} recordings -> {len(out)} views, {usable} usable, "
              f"{len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_stats)
    path = INTERIM / "3_clean" / "stats.csv"
    if path.exists():                                   # keep the stats of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    df["usable"] = df["usable"].eq(True)                 # recordings that were skipped count as not usable
    print("report:", write_report("3_clean", "Phase 3 (CLEAN) report", "clean", timings, stats_markdown(df)))
    print("check picture:", draw_check("3_clean", "Phase 3 check (2D views, centred, 1 = torso)"))
    print("cleaning picture:", draw_cleaning_check(df))
```

<div dir="rtl" markdown="1">

- **492–494** — سطر الأوامر. ‏`RawDescriptionHelpFormatter` تحافظ على أسطر التوثيق في `--help`.
- **495** — لم تُعطَ أسماء ← كل مجموعة لها نتيجة من المرحلة 2، بالترتيب المعتاد.
- **496–505** — نظّف كل مجموعة، وقِس وقتها، واطبع سطرًا واحدًا (تسجيلات ← مناظر، الصالح، التحذيرات، الثواني).
- **506** — كل الإحصاءات في جدول واحد.
- **507–510** — احتفظ من `stats.csv` القديم بصفوف المجموعات التي **لم** يُعد تشغيلها هذه المرة (فتشغيل `clean keraal`
  وحده يعطي تقريرًا كاملًا).
- **511** — احفظ `stats.csv`.
- **512** — التسجيلات المتخطاة ليس لها قيمة `usable`؛ ‏`.eq(True)` تعدّها غير صالحة.
- **513–515** — التقرير، وصورة الهياكل، وصورة التنظيف.

## الأسطر 518–519

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **518–519** — شغّل `main()` عند تشغيل الملف مباشرة.

---

## الخلاصة
- كل تسجيل يُنظَّف على خطوات:
  - إصلاح التبادلات؛
  - حذف النقاط منخفضة الثقة والأجسام المستحيلة والقفزات؛
  - القص، ثم إعادة أخذ العينات إلى 30 إطارًا/ث على خط زمنه **الحقيقي** (ملء الثقوب حتى 0.5 ثانية، لا أطول أبدًا)؛
  - التوسيط على الوركين والقياس بحيث الجذع = 1؛
  - التنعيم بفلتر One-Euro الخاص بالتطبيق نفسه؛
  - التحويل إلى المناظر ثنائية الأبعاد التي كانت كاميرا التطبيق ستراها.
- الأجسام المستحيلة (مقلوبة، أو في الفيديو جذع بعيد عن حجم الشخص المعتاد) تُحذف إطارًا إطارًا. الحدود **قيست** على كل
  المجموعات أولًا.
- لا يُحذف شيء بصمت: العلامات الصلبة تجعل التسجيل غير صالح، والخفيفة ملاحظات، و `meta["cleaned"]` يسجّل كل تغيير.
- الصالح الآن: ‏UI-PRMD ‏2183/2200، و IRDS ‏2465/2589، و KERAAL ‏612/841، و ExeCheck ‏1400/1400، و KIMORE ‏383/385،
  و MobiPhysio ‏52/53.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
