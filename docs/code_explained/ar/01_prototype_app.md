<div dir="rtl" markdown="1">

# ‏01 — التطبيق التجريبي (الجزء 1): الكاميرا و MediaPipe والزوايا والرسم

التطبيق التجريبي موجود في مجلد `prototype/`. هذه الصفحة تشرح الملفات التي **تشغّل** التطبيق،
و**تتعامل مع الكاميرا و MediaPipe**، وتقوم **بالحسابات** (الزوايا والتنعيم)، و**ترسم** على الشاشة.
الصفحة 02 تشرح منطق التمرين (عدّ التكرارات، اكتشاف الأخطاء، التقييم، الرسائل).

رحلة إطار فيديو واحد داخل التطبيق:

</div>

```
run_demo.py -> app.run()
   loop:  camera frame --pose.py--> 33 points (pixels) + visibility
          --tracker.py (page 02)--> smoothing (filters.py), angle (geometry.py), reps, errors
          --feedback.py (page 02)--> one message
          --overlay.py--> skeleton, numbers, bar, banner drawn on the frame -> window
```

<div dir="rtl" markdown="1">

---

## ‏`run_demo.py` — الأمر الذي تكتبه

**الملف:** [`prototype/run_demo.py`](../../../prototype/run_demo.py) — 31 سطرًا

### الأسطر 1–7 — نص التوثيق (docstring)

</div>

```python
"""
AI Physical Therapy - live demo.

    python run_demo.py                               # squat, webcam
    python run_demo.py --exercise shoulder_abduction --side right --voice
    python run_demo.py --source my_squats.mp4        # analyse a recorded video
"""
```

<div dir="rtl" markdown="1">

- **1–7** — النص بين `"""` في أعلى الملف اسمه *docstring*: وصف للبشر.
  يعرض ثلاثة أوامر كمثال: سكوات على الكاميرا، رفع الكتف الجانبي بالجهة اليمنى مع الصوت، وملف فيديو مسجّل.

### الأسطر 8–11 — الاستيراد

</div>

```python
import argparse

from pt_demo.app import run
from pt_demo.exercise import list_exercises
```

<div dir="rtl" markdown="1">

- **8** — `argparse` يقرأ الكلمات المكتوبة بعد `python run_demo.py` (المقدمة 4.9).
- **10** — `run` هي الحلقة الرئيسية للتطبيق، في `pt_demo/app.py`.
- **11** — `list_exercises` تعيد أسماء التمارين الموجودة في `exercises/*.json`
  (‏`squat` و `shoulder_abduction` و `elbow_flexion`).

### الأسطر 14–27 — الدالة `main()`: الخيارات

</div>

```python
def main():
    p = argparse.ArgumentParser(description="Camera-based rehab exercise coach (prototype).")
    p.add_argument("--exercise", default="squat", choices=list_exercises())
    p.add_argument("--source", default="0", help="webcam number (0, 1, ...) or a video file path")
    p.add_argument("--side", default="auto", choices=["auto", "left", "right"],
                   help="body side to measure; auto = the side the camera sees best")
    p.add_argument("--model", default="full", choices=["lite", "full", "heavy"],
                   help="MediaPipe model size: lite is fastest, heavy is most accurate")
    p.add_argument("--voice", action="store_true", help="speak the feedback (Windows voice)")
    p.add_argument("--mirror", action=argparse.BooleanOptionalAction, default=None,
                   help="mirror the picture (default: on for webcam, off for files)")
    p.add_argument("--save-video", metavar="OUT.mp4", help="also save the annotated video")
    p.add_argument("--no-window", action="store_true", help="process without showing a window")
    run(p.parse_args())
```

<div dir="rtl" markdown="1">

- **14** — تعريف الدالة `main`.
- **15** — إنشاء قارئ سطر الأوامر مع وصف (يظهر عند `--help`).
- **16** — `--exercise`: أي تمرين؛ الافتراضي `squat`؛ و `choices=` ترفض أي اسم ليس له ملف JSON،
  فيُكتشف خطأ الكتابة فورًا.
- **17** — `--source`: القيمة `"0"` = أول كاميرا؛ أي نص آخر يُعامَل كمسار ملف فيديو.
- **18–19** — `--side`: أي جهة من الجسم نقيس؛ `auto` تجعل التطبيق يختار الجهة التي تراها الكاميرا
  أفضل (مفيد لتمارين المنظر الجانبي مثل السكوات).
- **20–21** — `--model`: حجم MediaPipe. ‏`lite` الأسرع (للأجهزة الضعيفة)، و `heavy` الأدق.
- **22** — `--voice`: ‏`store_true` تعني "إذا كُتبت الكلمة فالقيمة True".
- **23–24** — `--mirror` / `--no-mirror`: ‏`BooleanOptionalAction` تنشئ الكلمتين معًا. الافتراضي `None`
  = "قرّر تلقائيًا" (اعكس الكاميرا الحية لتبدو كالمرآة؛ لا تعكس ملفات الفيديو).
- **25** — `--save-video OUT.mp4`: احفظ الفيديو مع الرسومات في ملف أيضًا.
- **26** — `--no-window`: عالج بدون فتح نافذة (يُستخدم في الاختبارات).
- **27** — `p.parse_args()` تحوّل الكلمات المكتوبة إلى كائن (`args.exercise`، `args.source`، ...)
  وتعطيه للدالة `run()`.

### الأسطر 30–31 — شغّل `main()` فقط عند التشغيل المباشر

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **30–31** — الشرط `__name__ == "__main__"` يكون صحيحًا فقط عندما يكون هذا الملف هو الذي شغّلته
  (وليس عندما يستورده ملف آخر). هذا السطر موجود في نهاية كل سكربت في المشروع.

---

## ‏`download_model.py` — تحميل ملف نموذج MediaPipe

**الملف:** [`prototype/download_model.py`](../../../prototype/download_model.py) — 25 سطرًا

### الأسطر 1–7 — التوثيق والاستيراد والعنوان

</div>

```python
"""Download a MediaPipe Pose Landmarker model into models/.   Usage: python download_model.py [lite|full|heavy]"""
import sys
import urllib.request
from pathlib import Path

URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
       "pose_landmarker_{m}/float16/latest/pose_landmarker_{m}.task")
```

<div dir="rtl" markdown="1">

- **1** — ماذا يفعل السكربت وكيف تستدعيه.
- **2** — `sys` تعطي الوصول إلى `sys.argv`، أي قائمة الكلمات المكتوبة في سطر الأوامر.
- **3** — `urllib.request` تحمّل الملفات من الإنترنت (جزء من Python الأساسية).
- **4** — `Path` لمسارات الملفات (المقدمة 4.8).
- **6–7** — عنوان النموذج عند Google. ‏`{m}` مكان فارغ يُملأ لاحقًا بـ
  `lite` أو `full` أو `heavy`. نصّان متجاوران داخل `( )` يُدمجان في نص واحد.

### الأسطر 10–21 — الدالة `main()`

</div>

```python
def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "full"
    if model not in ("lite", "full", "heavy"):
        raise SystemExit("model must be lite, full or heavy")
    out = Path(__file__).resolve().parent / "models" / f"pose_landmarker_{model}.task"
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        print(f"Already downloaded: {out}")
        return
    print(f"Downloading {model} model ...")
    urllib.request.urlretrieve(URL.format(m=model), out)
    print(f"Saved {out} ({out.stat().st_size / 1e6:.1f} MB)")
```

<div dir="rtl" markdown="1">

- **11** — خذ أول كلمة بعد اسم السكربت؛ وإن لم توجد استخدم `"full"`.
- **12–13** — ارفض أي شيء آخر؛ ‏`raise SystemExit("...")` تطبع الرسالة وتوقف البرنامج.
- **14** — الملف الهدف: `prototype/models/pose_landmarker_full.task`.
  ‏`Path(__file__).resolve().parent` = المجلد الذي يحتوي هذا السكربت، أينما شغّلته.
- **15** — أنشئ مجلد `models/` إن لم يوجد (`exist_ok=True` = لا خطأ إن كان موجودًا).
- **16–18** — إن كان الملف موجودًا قل ذلك وتوقّف (لا تحمّل 9 ميجابايت مرة أخرى).
- **19–20** — التحميل: `URL.format(m=model)` تملأ `{m}`، و `urlretrieve` تحفظ الملف.
- **21** — اطبع الحجم بالميجابايت (`st_size` بالبايت؛ `/ 1e6` ← ميجابايت؛ `:.1f` ← رقم عشري واحد).

### الأسطر 24–25

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **24–25** — شغّل `main()` عند تشغيل السكربت مباشرة.

---

## ‏`pt_demo/__init__.py` — يجعل المجلد حزمة (package)

**الملف:** [`prototype/pt_demo/__init__.py`](../../../prototype/pt_demo/__init__.py) — 1 سطرًا

</div>

```python
"""AI Physical Therapy - prototype exercise tracker."""
```

<div dir="rtl" markdown="1">

- **1** — ملف اسمه `__init__.py` يجعل مجلد `pt_demo` *حزمة*، فتستطيع الملفات الأخرى كتابة
  `from pt_demo.app import run`، والملفات بداخله تستطيع استخدام `from .geometry import ...`.
  لا يحتوي إلا على وصف.

---

## ‏`pt_demo/landmarks.py` — أسماء نقاط MediaPipe

**الملف:** [`prototype/pt_demo/landmarks.py`](../../../prototype/pt_demo/landmarks.py) — 27 سطرًا

يعيد MediaPipe **‏33 نقطة** بترتيب ثابت (0 = الأنف، 11 = الكتف الأيسر، ...). هذا الملف يعطي أسماء
للأرقام التي نستخدمها.

### الأسطر 1–14 — `NAMES`: الاسم ← الرقم

</div>

```python
"""MediaPipe Pose landmark indices and skeleton connections."""

NAMES = {
    "nose": 0,
    "left_ear": 7, "right_ear": 8,
    "left_shoulder": 11, "right_shoulder": 12,
    "left_elbow": 13, "right_elbow": 14,
    "left_wrist": 15, "right_wrist": 16,
    "left_hip": 23, "right_hip": 24,
    "left_knee": 25, "right_knee": 26,
    "left_ankle": 27, "right_ankle": 28,
    "left_heel": 29, "right_heel": 30,
    "left_foot": 31, "right_foot": 32,
}
```

<div dir="rtl" markdown="1">

- **1** — التوثيق.
- **3–14** — قاموس (`{مفتاح: قيمة}`): ‏`NAMES["left_knee"]` ← `25`. فقط النقاط التي يحتاجها التطبيق:
  الأنف، الأذنان (لفحص رفع الكتفين)، الكتفان، المرفقان، الرسغان، الوركان، الركبتان، الكاحلان،
  الكعبان والقدمان. "left" تعني الجهة اليسرى **من جسم الشخص نفسه**.

### الأسطر 16–22 — `SKELETON`: أي النقاط يُرسم بينها خط

</div>

```python
# Bones drawn on screen (face and fingers are left out on purpose).
SKELETON = [
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (27, 29), (29, 31), (27, 31),
    (24, 26), (26, 28), (28, 30), (30, 32), (28, 32),
]
```

<div dir="rtl" markdown="1">

- **16** — تعليق: الوجه والأصابع لا تُرسم، لتبقى الصورة واضحة.
- **17–22** — قائمة أزواج `(a, b)`: ارسم خطًا من النقطة `a` إلى النقطة `b`.
  السطر 18 = الكتفان والذراعان، 19 = الجذع، 20 = الساق اليسرى والقدم، 21 = الساق اليمنى والقدم.

### الأسطر 25–27 — الدالة `idx(joint, side)`

</div>

```python
def idx(joint: str, side: str) -> int:
    """'knee' + 'left' -> 25. Joints without a side (e.g. 'nose') are looked up directly."""
    return NAMES[joint] if joint in NAMES else NAMES[f"{side}_{joint}"]
```

<div dir="rtl" markdown="1">

- **25** — دالة تأخذ اسم مفصل وجهة وتعيد رقم MediaPipe.
- **26** — توثيق مع مثال.
- **27** — `A if condition else B` (شرط في سطر واحد). إن كان الاسم موجودًا وحده (مثل `"nose"`) استخدمه؛
  وإلا ألصق الجهة أمامه: `"left" + "_" + "knee"` ← `"left_knee"` ← `25`.
  هكذا تكتب ملفات التمارين `["hip", "knee", "ankle"]` مرة واحدة تصلح للجهتين.

---

## ‏`pt_demo/geometry.py` — الزوايا

**الملف:** [`prototype/pt_demo/geometry.py`](../../../prototype/pt_demo/geometry.py) — 30 سطرًا

### الأسطر 1–4

</div>

```python
"""Angles and simple body measurements in image (pixel) coordinates."""
import numpy as np

from .landmarks import idx
```

<div dir="rtl" markdown="1">

- **1** — التوثيق: كل القياسات هنا **بوحدة بكسل الصورة**.
- **2** — numpy لحسابات المتجهات. **4** — الدالة `idx` من الملف السابق.

### الأسطر 7–15 — `joint_angle(a, b, c)`: الزاوية عند النقطة b

</div>

```python
def joint_angle(a, b, c) -> float:
    """Angle at point b (degrees) between the arrows b->a and b->c."""
    ba = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    bc = np.asarray(c, dtype=float) - np.asarray(b, dtype=float)
    denom = np.linalg.norm(ba) * np.linalg.norm(bc)
    if denom < 1e-6:
        return float("nan")
    cos = np.dot(ba, bc) / denom
    return float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))))
```

<div dir="rtl" markdown="1">

- **7–8** — الزاوية عند النقطة الوسطى `b` (مثل الركبة) بين السهم b→a (إلى الورك) والسهم b→c (إلى الكاحل).
- **9–10** — السهمان: نقطة النهاية ناقص نقطة البداية. ‏`np.asarray(..., dtype=float)` تضمن أننا نعمل
  بأرقام numpy حتى لو أُعطيت tuple.
- **11** — `np.linalg.norm` = طول السهم. نضرب الطولين.
- **12–13** — إن كان طول أحد السهمين صفرًا تقريبًا (نقطتان فوق بعض) فالزاوية غير معرّفة: أعد `nan`
  ("ليس رقمًا") بدل أن يتوقف البرنامج بسبب القسمة على صفر.
- **14** — **الضرب النقطي** مقسومًا على الطولين = جيب تمام (cos) الزاوية.
- **15** — `np.clip(cos, -1, 1)` يحمي من أخطاء التقريب الصغيرة (مثل 1.0000001 التي تفشل معها `arccos`)؛
  `arccos` تعطي الزاوية بالراديان؛ و `np.degrees` تحوّلها إلى درجات؛ و `float(...)` تعيد رقم Python عاديًا.

> **فكرة أساسية — قانون الزاوية**
> θ = arccos( (BA · BC) / (|BA| · |BC|) )
> مثال (مستخدم في الاختبارات): الورك A = ‏(400, 400)، الركبة B = ‏(550, 600)، الكاحل C = ‏(450, 800).
> ‏BA = ‏(−150, −200)، ‏BC = ‏(−100, 200). ‏BA·BC = ‏15 000 − 40 000 = ‏−25 000.
> ‏|BA| = 250، ‏|BC| = 223.6 ← cos θ = ‏−25 000 / 55 902 = ‏−0.447 ← θ = **‏116.6°**.
> الساق المستقيمة ≈ 180°، والسكوات العميق ≈ 90° أو أقل.

### الأسطر 18–25 — `tilt_from_vertical(bottom, top)`

</div>

```python
def tilt_from_vertical(bottom, top) -> float:
    """Angle (degrees) between the line bottom->top and straight up in the image. 0 = perfectly upright."""
    v = np.asarray(top, dtype=float) - np.asarray(bottom, dtype=float)
    norm = np.linalg.norm(v)
    if norm < 1e-6:
        return float("nan")
    cos = np.dot(v, (0.0, -1.0)) / norm  # image y grows downward, so "up" is (0, -1)
    return float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))))
```

<div dir="rtl" markdown="1">

- **18–19** — كم يميل الخط من الأسفل إلى الأعلى عن "الاتجاه للأعلى تمامًا". 0° = مستقيم تمامًا.
- **20** — السهم من الأسفل إلى الأعلى. **21–23** — طول صفر ← `nan`.
- **24** — نفس فكرة جيب التمام، لكن مقابل الاتجاه الثابت `(0, −1)`. في الصور **تزيد y نحو الأسفل**،
  لذلك "للأعلى" هو y سالبة.
- **25** — clip ثم arccos ثم درجات، كما سبق.

### الأسطر 28–30 — `trunk_tilt(xy, side)`

</div>

```python
def trunk_tilt(xy, side: str) -> float:
    """How far the trunk (hip -> shoulder on the visible side) leans away from vertical, in degrees."""
    return tilt_from_vertical(xy[idx("hip", side)], xy[idx("shoulder", side)])
```

<div dir="rtl" markdown="1">

- **28–30** — ميل الجذع = ميل الخط من الورك إلى الكتف **في الجهة الظاهرة**
  (`xy[idx("hip", side)]` هو موضع ذلك الورك بالبكسل). في سكوات من الجانب، القيمة الكبيرة تعني
  أن الصدر ينزل للأمام.

---

## ‏`pt_demo/filters.py` — إزالة الاهتزاز

**الملف:** [`prototype/pt_demo/filters.py`](../../../prototype/pt_demo/filters.py) — 35 سطرًا

نقاط MediaPipe تهتز قليلًا من إطار لآخر حتى وأنت واقف. النقاط الخام تجعل الزاوية تقفز، فيعدّ العدّاد
تكرارات وهمية. هذا المرشّح (filter) ينعّم النقاط.

### الأسطر 1–15 — الكلاس وإعداداته و `reset`

</div>

```python
"""One-Euro filter (Casiez et al., CHI 2012): smooths a lot when the body moves slowly, little when it moves fast."""
import numpy as np


class OneEuroFilter:
    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.01, d_cutoff: float = 1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.reset()

    def reset(self):
        self._x = None
        self._dx = None
        self._t = None
```

<div dir="rtl" markdown="1">

- **1** — اسم الطريقة وبحثها. الفكرة: نعّم **كثيرًا** عندما يتحرك الجسم **ببطء** (يزيل الاهتزاز)،
  ونعّم **قليلًا** عندما يتحرك **بسرعة** (بدون تأخير).
- **5** — الكلاس = "آلة" تتذكر القيم بين الاستدعاءات.
- **6** — الإعدادات: `min_cutoff` (مقدار التنعيم عند الثبات: أقل = أنعم)،
  `beta` (سرعة نقص التنعيم مع الحركة السريعة)، `d_cutoff` (تنعيم السرعة نفسها).
- **7–9** — احفظ الإعدادات على الكائن (`self.`).
- **10** — ابدأ فارغًا.
- **12–15** — `reset()` تنسى آخر قيمة وسرعة ووقت (تُستخدم عندما يخرج الشخص من الصورة).

### الأسطر 17–20 — `_alpha`: كم نأخذ من القيمة الجديدة

</div>

```python
    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
```

<div dir="rtl" markdown="1">

- **17** — `@staticmethod`: دالة داخل الكلاس لا تحتاج `self`.
- **19** — `tau` = الثابت الزمني لمرشّح تمرير منخفض بهذا التردد الفاصل.
- **20** — `alpha` بين 0 و 1: وزن القياس **الجديد**. تردد فاصل صغير ← alpha صغيرة ← تنعيم قوي.

### الأسطر 22–35 — `__call__`: تنعيم قياس جديد واحد

</div>

```python
    def __call__(self, x, t: float):
        """Filter a value or array `x` observed at time `t` (seconds)."""
        x = np.asarray(x, dtype=float)
        if self._x is None:
            self._x, self._dx, self._t = x, np.zeros_like(x), t
            return x
        dt = max(t - self._t, 1e-3)
        dx = (x - self._x) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * self._dx
        a = self._alpha(self.min_cutoff + self.beta * np.abs(dx_hat), dt)
        x_hat = a * x + (1 - a) * self._x
        self._x, self._dx, self._t = x_hat, dx_hat, t
        return x_hat
```

<div dir="rtl" markdown="1">

- **22** — `__call__` تسمح باستخدام الكائن كأنه دالة: `smooth(xy, t)`.
- **24** — يقبل رقمًا واحدًا أو مصفوفة كاملة (كل النقاط الـ 33 دفعة واحدة — هذا يسمى "vectorized").
- **25–27** — أول استدعاء: لا شيء نقارن به؛ تذكّر القيمة، والسرعة 0، والوقت؛ وأعدها كما هي.
- **28** — الزمن منذ الإطار السابق (على الأقل 1 ملّي ثانية، لا يكون صفرًا أبدًا لتجنب القسمة على صفر).
- **29** — سرعة كل قيمة (بكسل في الثانية).
- **30–31** — نعّم السرعة قليلًا أيضًا (فهي مهتزة).
- **32** — السطر الأهم: التردد الفاصل **يزيد مع السرعة**: `min_cutoff + beta * |speed|`.
  حركة سريعة ← تردد أعلى ← alpha أكبر ← يتبع الحركة بسرعة.
- **33** — الخلط: `alpha * الجديد + (1 − alpha) * القديم`.
- **34** — تذكّر النتيجة والسرعة والوقت للمرة القادمة. **35** — أعد النتيجة.

> **فكرة أساسية — بالأرقام.** عند 30 إطارًا في الثانية (dt = ‏0.033 ث) والشخص ثابت: التردد الفاصل 1.2 هرتز ←
> ‏tau = ‏0.133 ← alpha ≈ **‏0.20** (نستخدم 20% فقط من القيمة الجديدة المهتزة).
> عند حركة بسرعة 300 بكسل/ث: التردد = 1.2 + 0.01×300 = ‏4.2 هرتز ← alpha ≈ **‏0.47** (يتبع أسرع).

---

## ‏`pt_demo/pose.py` — ‏MediaPipe: صورة ← 33 نقطة

**الملف:** [`prototype/pt_demo/pose.py`](../../../prototype/pt_demo/pose.py) — 52 سطرًا

### الأسطر 1–12 — الاستيراد، إسكات الرسائل، مجلد النموذج

</div>

```python
"""Thin wrapper around the MediaPipe Pose Landmarker (Tasks API, VIDEO mode)."""
import os
from pathlib import Path

import cv2
import numpy as np

# Keep the console readable: hide MediaPipe / TensorFlow start-up logs.
for var, value in (("TF_CPP_MIN_LOG_LEVEL", "2"), ("GLOG_minloglevel", "2"), ("TF_ENABLE_ONEDNN_OPTS", "0")):
    os.environ.setdefault(var, value)

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
```

<div dir="rtl" markdown="1">

- **1** — التوثيق: "Tasks API" هي واجهة MediaPipe الجديدة؛ ونمط VIDEO يستخدم الإطار السابق ليجد الشخص
  أسرع وبثبات أكثر.
- **2–6** — `os` (متغيرات البيئة)، `Path`، `cv2` (OpenCV: الفيديو والرسم)، numpy.
- **8–10** — ‏MediaPipe تستخدم TensorFlow Lite التي تطبع رسائل تقنية كثيرة. ضبط متغيرات البيئة هذه *قبل*
  تشغيل MediaPipe يخفيها. ‏`setdefault` لا تغيّر قيمة وضعها المستخدم مسبقًا.
- **12** — مجلد `models/` بجانب `pt_demo/` (حيث يحفظ `download_model.py` الملف).

### الأسطر 15–34 — إنشاء كاشف الوضعية (pose landmarker)

</div>

```python
class PoseEstimator:
    def __init__(self, model: str = "full"):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_tasks
        from mediapipe.tasks.python import vision

        path = MODEL_DIR / f"pose_landmarker_{model}.task"
        if not path.exists():
            raise FileNotFoundError(f"{path} not found. Run first:  python download_model.py {model}")
        options = vision.PoseLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(path)),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._mp = mp
        self._landmarker = vision.PoseLandmarker.create_from_options(options)
        self._last_ts = -1
```

<div dir="rtl" markdown="1">

- **15–16** — الكلاس؛ `model` = ‏`lite` أو `full` أو `heavy`.
- **17–19** — استيراد MediaPipe **داخل** الدالة: تستطيع الاختبارات استيراد هذا الملف بدون تثبيت
  MediaPipe، ولا تُحمَّل MediaPipe إلا عند استخدام الكاميرا فعلًا.
- **21–23** — مسار ملف النموذج؛ ورسالة واضحة إن لم يكن قد حُمّل بعد.
- **24–31** — الخيارات:
  `base_options` = أي ملف نموذج؛ `running_mode=VIDEO` = الإطارات تأتي بالترتيب الزمني؛
  `num_poses=1` = تتبّع شخصًا واحدًا؛ والقيم الثلاث `0.5` = مدى التأكد المطلوب لتقول MediaPipe
  "يوجد شخص هنا" (الاكتشاف)، "ما زال هنا" (الوجود)، وللاستمرار في التتبع.
- **32** — احتفظ بمرجع لوحدة `mediapipe` لاستخدامه لاحقًا (`self._mp.Image`).
- **33** — ابنِ الكاشف من الخيارات. **34** — آخر طابع زمني مستخدم: لا شيء بعد (−1).

### الأسطر 36–49 — `detect(frame, timestamp)`

</div>

```python
    def detect(self, frame_bgr, timestamp_ms: int):
        """Returns (xy, visibility): (33, 2) pixel coordinates and (33,) scores, or (None, None)."""
        ts = max(int(timestamp_ms), self._last_ts + 1)  # MediaPipe needs strictly increasing timestamps
        self._last_ts = ts
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, ts)
        if not result.pose_landmarks:
            return None, None
        h, w = frame_bgr.shape[:2]
        lms = result.pose_landmarks[0]
        xy = np.array([[lm.x * w, lm.y * h] for lm in lms], dtype=float)   # fractions -> pixels
        vis = np.array([lm.visibility if lm.visibility is not None else 0.0 for lm in lms], dtype=float)
        return xy, vis
```

<div dir="rtl" markdown="1">

- **37** — تعيد النقاط الـ 33 **بالبكسل** ودرجة ظهور لكل نقطة، أو `(None, None)`.
- **38–39** — نمط VIDEO يرفض طابعًا زمنيًا ليس أكبر من السابق؛ إن وصل إطاران في نفس الملّي ثانية
  نضيف 1 ملّي ثانية. ثم نتذكّره.
- **40** — ‏OpenCV تعطي الألوان بترتيب BGR؛ و MediaPipe تريد RGB.
- **41** — غلّف الصورة في كائن `Image` الخاص بـ MediaPipe.
- **42** — شغّل النموذج على هذا الإطار.
- **43–44** — لم يوجد شخص ← `None, None`.
- **45** — ارتفاع الصورة وعرضها.
- **46** — النقاط الـ 33 للشخص الأول (الوحيد).
- **47** — ‏MediaPipe تعطي x و y **ككسور** من العرض والارتفاع (0–1)؛ نضرب للحصول على البكسل.
  الاختصار (list comprehension) يبني مصفوفة بشكل `(33, 2)`.
- **48** — درجة الظهور (0–1: مدى التأكد أن النقطة ظاهرة فعلًا)؛ 0 إن لم تعطها MediaPipe.
- **49** — أعد الاثنين.

### الأسطر 51–52 — `close()`

</div>

```python
    def close(self):
        self._landmarker.close()
```

<div dir="rtl" markdown="1">

- **51–52** — حرّر ذاكرة النموذج عند انتهاء التطبيق.

---

## ‏`pt_demo/app.py` — الحلقة الرئيسية

**الملف:** [`prototype/pt_demo/app.py`](../../../prototype/pt_demo/app.py) — 128 سطرًا

### الأسطر 1–15 — الاستيراد وثابتان

</div>

```python
"""Live demo loop: camera or video -> pose -> angle -> reps -> errors -> feedback on screen (and voice)."""
import sys
import time
from pathlib import Path

import cv2

from .exercise import load_exercise
from .feedback import Feedback
from .overlay import render
from .pose import PoseEstimator
from .tracker import ExerciseTracker

REPORT_DIR = Path(__file__).resolve().parent.parent / "reports"
WINDOW = "AI Physical Therapy - demo"
```

<div dir="rtl" markdown="1">

- **2–4** — `sys` (نظام التشغيل)، `time` (الساعة)، `Path`.
- **6** — ‏OpenCV.
- **8–12** — أجزاء التطبيق نفسه: تحميل ملف تمرين، مدير الرسائل، دالة الرسم، كاشف الوضعية، والمتتبّع
  (الصفحتان 01 و 02).
- **14** — مكان حفظ تقارير الجلسات: `prototype/reports/`.
- **15** — عنوان النافذة.

### الأسطر 18–26 — `open_source`: كاميرا أم ملف فيديو

</div>

```python
def open_source(source: str):
    """Returns (capture, is_live). A number means a webcam index; anything else is a video file."""
    if source.isdigit():
        backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
        cap = cv2.VideoCapture(int(source), backend)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        return cap, True
    return cv2.VideoCapture(source), False
```

<div dir="rtl" markdown="1">

- **19** — تعيد "مصدر الفيديو" وهل هو كاميرا حية.
- **20** — `"0".isdigit()` صحيحة ← إنه رقم كاميرا.
- **21** — على Windows استخدم مشغّل DirectShow (`CAP_DSHOW`) الذي يفتح الكاميرات أسرع وأكثر ثباتًا؛
  وعلى الأنظمة الأخرى دع OpenCV تختار.
- **22–24** — افتح الكاميرا واطلب دقة 1280×720 ‏(HD).
- **25** — أعدها، والحية = True.
- **26** — وإلا افتح ملف فيديو، والحية = False.

### الأسطر 29–32 — `print_rep`: سطر لكل تكرار ينتهي

</div>

```python
def print_rep(rep):
    verdict = "OK" if rep.correct else "errors: " + ", ".join(rep.errors)
    print(f"  Rep {rep.number}: peak {rep.peak_angle:.0f} deg | ROM {rep.rom:.0f} deg | "
          f"{rep.duration_s:.1f} s | score {rep.score:.0f} | {verdict}")
```

<div dir="rtl" markdown="1">

- **30** — "OK" أو قائمة الأخطاء مفصولة بفواصل.
- **31–32** — مثال: `Rep 3: peak 98 deg | ROM 72 deg | 2.4 s | score 100 | OK`.
  ‏`:.0f` = بدون أرقام عشرية. ‏ROM = مدى الحركة (كم تحرك المفصل).

### الأسطر 35–47 — `print_summary`: نص نهاية الجلسة

</div>

```python
def print_summary(s: dict):
    print("\nSession summary")
    if not s.get("reps"):
        print("  No complete reps were counted.")
        return
    print(f"  Reps: {s['reps']} ({s['correct']} correct, {s['incorrect']} incorrect)")
    print(f"  Best ROM: {s['best_rom_deg']:.0f} deg (peak angle {s['best_peak_angle_deg']:.0f}, "
          f"target {s['target_angle_deg']:.0f})")
    if s["errors"]:
        print("  Errors: " + ", ".join(f"{k} x{v}" for k, v in s["errors"].items()))
    p = s["parts"]
    print(f"  Score: {s['session_score']:.0f}/100  (ROM {p['rom_achievement']:.0%}, correct {p['correct_ratio']:.0%}, "
          f"tempo {p['tempo_consistency']:.0%}, stability {p['stability']:.0%})")
```

<div dir="rtl" markdown="1">

- **37–39** — لم يُعدّ أي تكرار ← قل ذلك وتوقّف. ‏`s.get("reps")` تعيد `None` إن لم يوجد المفتاح.
- **40** — عدد التكرارات والصحيحة والخاطئة.
- **41–42** — أفضل مدى حركة وأعمق زاوية وصلها مقارنة بالهدف.
- **43–44** — كل خطأ وعدد مرات حدوثه، مثل `trunk_lean x2`.
- **45–47** — تقييم الجلسة وأجزاؤه الأربعة كنسب مئوية (`:.0%`)؛ مشروحة في الصفحة 02.

### الأسطر 50–68 — `run(args)`: تجهيز كل شيء

</div>

```python
def run(args):
    ex = load_exercise(args.exercise)
    cap, live = open_source(args.source)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open video source: {args.source}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    mirror = live if args.mirror is None else args.mirror
    show = not args.no_window

    estimator = PoseEstimator(args.model)
    tracker = ExerciseTracker(ex, side=args.side)
    feedback = Feedback(voice=args.voice)
    writer = None

    print(f"\n{ex.name}  ({ex.camera_view} view)\n  {ex.setup_hint}")
    if show:
        print("  Keys: q = quit, r = reset, v = voice on/off, space = pause\n")
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    feedback.offer([(1, "info", ex.setup_hint)], 0.0)
```

<div dir="rtl" markdown="1">

- **51** — اقرأ ملف JSON للتمرين (الزوايا والحدود والأخطاء والرسائل).
- **52–54** — افتح الكاميرا أو الملف؛ وتوقّف برسالة واضحة إن فشل.
- **55** — عدد إطارات الملف في الثانية (`or 30.0` إن لم يذكرها الملف).
- **56** — قرار العكس: إن لم يختر المستخدم، اعكس الكاميرا الحية فقط.
- **57** — أظهر نافذة إلا مع `--no-window`.
- **59–62** — أنشئ كاشف الوضعية، والمتتبّع (للجهة المختارة)، ومدير الرسائل؛ ولا كاتب فيديو بعد.
- **64** — اطبع اسم التمرين، ومنظر الكاميرا (جانبي/أمامي)، وكيف تقف.
- **65–67** — اطبع المفاتيح وافتح نافذة يمكن تغيير حجمها.
- **68** — أول رسالة على الشاشة: كيف تقف (الأولوية 1، النوع "info"، عند الزمن 0).

### الأسطر 70–98 — الحلقة: إطار واحد في كل دورة

</div>

```python
    t0 = time.monotonic()
    frame_i, fps, last_tick = 0, 0.0, time.monotonic()
    display, paused = None, False
    try:
        while True:
            if not paused:
                ok, frame = cap.read()
                if not ok:
                    break
                t = (time.monotonic() - t0) if live else frame_i / src_fps
                frame_i += 1

                xy, vis = estimator.detect(frame, t * 1000)
                res = tracker.process(xy, vis, t)
                feedback.offer(res.messages, t)
                if res.rep:
                    print_rep(res.rep)

                tick = time.monotonic()
                fps = 0.9 * fps + 0.1 / max(tick - last_tick, 1e-3)
                last_tick = tick

                display = cv2.flip(frame, 1) if mirror else frame.copy()
                render(display, ex, res, tracker.session, feedback.current(t), fps, feedback.voice, mirror)
                if args.save_video:
                    if writer is None:
                        h, w = display.shape[:2]
                        writer = cv2.VideoWriter(args.save_video, cv2.VideoWriter_fourcc(*"mp4v"), src_fps, (w, h))
                    writer.write(display)
```

<div dir="rtl" markdown="1">

- **70** — `t0` = وقت البدء. ‏`monotonic()` ساعة لا ترجع للخلف أبدًا.
- **71** — عدّاد الإطارات، والـ FPS المقاسة، ووقت الإطار السابق.
- **72** — آخر صورة مرسومة؛ متوقف أم لا.
- **73–74** — `try:` (مع `finally` في السطر 116) + حلقة لا تنتهي حتى نستخدم `break`.
- **75–78** — إن لم يكن متوقفًا، اقرأ الإطار التالي؛ ‏`ok` تكون False في نهاية الملف ← اخرج من الحلقة.
- **79** — زمن هذا الإطار بالثواني: الساعة الحقيقية للكاميرا؛ ورقم الإطار ÷ fps للملف
  (فيعطي الملف نفس النتيجة مهما كانت سرعة الحاسوب).
- **80** — عُدّ الإطار.
- **82** — ‏MediaPipe: النقاط + درجة الظهور (الزمن بالملّي ثانية).
- **83** — المتتبّع يقوم بالتنعيم والزاوية والتكرارات والأخطاء (الصفحة 02)؛ ويعيد كائن نتيجة.
- **84** — أعطِ رسائل النتيجة لمدير الرسائل (هو يختار واحدة لعرضها / نطقها).
- **85–86** — انتهى تكرار للتو ← اطبع سطره.
- **88–90** — الـ FPS المقاسة بعد التنعيم: 90% القيمة القديمة + 10% الجديدة، فيبقى الرقم ثابتًا.
- **92** — الصورة التي نرسم عليها: معكوسة يمينًا ويسارًا إن كان العكس مفعّلًا، وإلا نسخة.
- **93** — ارسم كل شيء (overlay.py).
- **94–98** — مع `--save-video`: أنشئ الكاتب عند أول إطار (بحجم الصورة، ترميز `mp4v`، ونفس الـ fps)
  واكتب كل إطار.

### الأسطر 100–115 — عرض النافذة وقراءة المفاتيح

</div>

```python
            if show and display is not None:
                cv2.imshow(WINDOW, display)
                wait = 1
                if not live and not paused:  # play files at their real speed
                    ahead = frame_i / src_fps - (time.monotonic() - t0)
                    wait = max(1, int(ahead * 1000))
                key = cv2.waitKey(30 if paused else wait) & 0xFF
                if key in (ord("q"), 27) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
                if key == ord("r"):
                    tracker.reset()
                    print("  (reset)")
                elif key == ord("v"):
                    feedback.voice = not feedback.voice
                elif key == ord(" "):
                    paused = not paused
```

<div dir="rtl" markdown="1">

- **100–101** — اعرض آخر صورة.
- **102–105** — مدة انتظار المفتاح: 1 ملّي ثانية للكاميرا؛ وللملف ننتظر حتى الزمن الحقيقي للإطار، فيُعرض
  الفيديو بسرعته الطبيعية بدل أقصى سرعة ممكنة.
- **106** — `waitKey` تنتظر وتعيد المفتاح المضغوط؛ و `& 0xFF` تبقي رمز المفتاح فقط.
- **107–108** — `q` أو `Esc` (27) أو إغلاق النافذة ← اخرج من الحلقة.
- **109–111** — `r` ← صفّر العدّاد والجلسة.
- **112–113** — `v` ← شغّل/أطفئ الصوت.
- **114–115** — المسافة ← إيقاف مؤقت / متابعة.

### الأسطر 116–128 — تنظيف دائمًا، ثم الملخص

</div>

```python
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        estimator.close()
        if show:
            cv2.destroyAllWindows()

    summary = tracker.session.summary()
    print_summary(summary)
    if summary.get("reps"):
        print(f"  Report saved: {tracker.session.save(REPORT_DIR)}")
    return summary
```

<div dir="rtl" markdown="1">

- **116** — `finally:` تعمل حتى لو حدث خطأ أو ضغط المستخدم `q`: الكاميرا تُحرَّر دائمًا
  (وإلا قد تبقى مقفلة أمام البرامج الأخرى).
- **117–122** — حرّر الكاميرا، وكاتب الفيديو، و MediaPipe، وأغلق النوافذ.
- **124–125** — احسب الملخص واطبعه.
- **126–127** — إن عُدّ تكرار واحد على الأقل، احفظ تقرير JSON واطبع مكانه.
- **128** — أعد الملخص (تستخدمه الاختبارات).

---

## ‏`pt_demo/overlay.py` — كل ما يُرسم على الفيديو

**الملف:** [`prototype/pt_demo/overlay.py`](../../../prototype/pt_demo/overlay.py) — 106 سطرًا

### الأسطر 1–14 — الاستيراد والألوان

</div>

```python
"""Everything drawn on the video: skeleton, angle, rep counter, progress bar, feedback banner."""
import cv2
import numpy as np

from .landmarks import SKELETON, idx

FONT = cv2.FONT_HERSHEY_SIMPLEX
WHITE = (255, 255, 255)
GREY = (190, 190, 190)
GREEN = (90, 200, 90)
RED = (70, 70, 235)
ORANGE = (40, 160, 245)
NAVY = (100, 56, 31)
BANNER = {"error": (40, 40, 200), "good": (60, 150, 60), "info": (100, 56, 31)}
```

<div dir="rtl" markdown="1">

- **5** — قائمة العظام و `idx` من landmarks.py.
- **7** — الخط.
- **8–13** — الألوان. **‏OpenCV تستخدم (أزرق، أخضر، أحمر)** وليس RGB: ‏`RED = (70, 70, 235)` رقمه الثالث كبير.
- **14** — لون الشريط لكل نوع رسالة: خطأ = أحمر، جيد = أخضر، معلومة = كحلي.

### الأسطر 17–26 — `_pt` و `put`

</div>

```python
def _pt(p):
    return int(round(p[0])), int(round(p[1]))


def put(img, text, org, scale=0.6, color=WHITE, thick=1):
    """Text with a dark drop shadow so it is readable on any background.
    (Same thickness for both layers: newer OpenCV versions draw thicker text with wider letters.)"""
    x, y = org
    cv2.putText(img, text, (x + 2, y + 2), FONT, scale, (0, 0, 0), thick, cv2.LINE_AA)
    cv2.putText(img, text, (x, y), FONT, scale, color, thick, cv2.LINE_AA)
```

<div dir="rtl" markdown="1">

- **17–18** — ‏OpenCV تحتاج مواقع بكسل بأرقام صحيحة: قرّب x و y.
- **21–23** — `put` تكتب نصًا مع ظل حتى يُقرأ على الخلفيات الفاتحة والداكنة. الملاحظة تشرح خطأ أصلحناه:
  طبقة ظل أسمك كانت تبدو منحرفة مع OpenCV 5، فأصبحت الطبقتان بنفس السماكة.
- **24** — موضع النص.
- **25** — أولًا الظل الأسود، منزاح 2 بكسل لليمين والأسفل.
- **26** — ثم النص الملوّن فوقه. ‏`LINE_AA` = حواف ناعمة.

### الأسطر 29–36 — `shade`: مربع داكن شفاف

</div>

```python
def shade(img, x1, y1, x2, y2, color=(25, 25, 25), alpha=0.6):
    h, w = img.shape[:2]
    x1, x2 = max(0, x1), min(w, x2)
    y1, y2 = max(0, y1), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return
    roi = img[y1:y2, x1:x2]
    cv2.addWeighted(np.full_like(roi, color), alpha, roi, 1 - alpha, 0, roi)
```

<div dir="rtl" markdown="1">

- **30–32** — أبقِ المربع داخل الصورة.
- **33–34** — لم يبقَ شيء لرسمه ← توقّف.
- **35** — `roi` ("منطقة الاهتمام") = ذلك الجزء من الصورة. وهو *عرض* (view): تغيير `roi` يغيّر الصورة نفسها.
- **36** — امزج مربعًا بلون ثابت مع الصورة: `alpha` من اللون + `1 − alpha` من الصورة، واكتب النتيجة في `roi`.

### الأسطر 39–48 — `draw_skeleton`

</div>

```python
def draw_skeleton(img, xy, vis, chain, ok):
    for a, b in SKELETON:
        if vis[a] > 0.5 and vis[b] > 0.5:
            cv2.line(img, _pt(xy[a]), _pt(xy[b]), GREY, 2, cv2.LINE_AA)
    color = GREEN if ok else RED
    for a, b in zip(chain, chain[1:]):
        cv2.line(img, _pt(xy[a]), _pt(xy[b]), color, 5, cv2.LINE_AA)
    for i in chain:
        cv2.circle(img, _pt(xy[i]), 8, color, -1, cv2.LINE_AA)
        cv2.circle(img, _pt(xy[i]), 8, WHITE, 1, cv2.LINE_AA)
```

<div dir="rtl" markdown="1">

- **40–42** — كل عظمة بالرمادي، فقط إن كانت نقطتاها ظاهرتين (> 0.5).
- **43** — السلسلة المقاسة (مثل ورك–ركبة–كاحل) خضراء عند عدم وجود خطأ وحمراء عند وجوده.
- **44–45** — `zip(chain, chain[1:])` يقرن كل نقطة بجارتها: (ورك، ركبة)، (ركبة، كاحل). خطوط سميكة.
- **46–48** — دائرة ممتلئة على كل نقطة من السلسلة مع حلقة بيضاء رفيعة.

### الأسطر 51–64 — بداية `render`: الحجم والهيكل

</div>

```python
def render(img, ex, res, session, feedback, fps, voice_on, mirror):
    """Draw the whole user interface on `img` (already mirrored if `mirror`)."""
    h, w = img.shape[:2]
    s = max(0.5, min(w, 1280) / 1280 * 1.0 + 0.15)  # text scale that suits 640px and 1280px wide video

    if res.xy is not None and res.visible:
        xy = res.xy.copy()
        if mirror:
            xy[:, 0] = w - 1 - xy[:, 0]
        chain = [idx(j, res.side) for j in ex.angle_points]
        draw_skeleton(img, xy, res.vis, chain, ok=not res.live_errors)
        if res.angle is not None:
            jx, jy = _pt(xy[chain[1]])
            put(img, f"{res.angle:.0f} deg", (jx + 14, jy - 14), 0.75 * s, WHITE, 2)
```

<div dir="rtl" markdown="1">

- **53** — حجم الصورة.
- **54** — معامل واحد `s` لحجم النص حتى يبدو التصميم صحيحًا على فيديو بعرض 640 أو 1280 بكسل.
- **56** — ارسم الهيكل فقط عند وجود شخص وظهور النقاط المطلوبة.
- **57–59** — النقاط وُجدت على الصورة الأصلية؛ إن كانت الصورة المعروضة معكوسة نعكس x أيضًا (`w − 1 − x`)،
  وإلا سيظهر الهيكل في الجهة الخطأ.
- **60** — سلسلة التمرين (`angle_points` مثل `["hip", "knee", "ankle"]`) كأرقام للجهة المقاسة.
- **61** — ارسمها؛ `ok` = لا أخطاء حية الآن.
- **62–64** — اكتب الزاوية بجانب المفصل الأوسط (`chain[1]`، مثل الركبة).

### الأسطر 66–78 — اللوحة العلوية اليسرى

</div>

```python
    # ---- top-left panel ----
    shade(img, 0, 0, int(330 * s), int(128 * s))
    y = int(28 * s)
    put(img, ex.name, (12, y), 0.75 * s, WHITE, 2)
    put(img, f"Reps: {res.count}    Correct: {session.correct_count}", (12, y + int(30 * s)), 0.65 * s, GREEN, 2)
    angle_txt = "--" if res.angle is None else f"{res.angle:.0f}"
    put(img, f"{ex.angle_label} angle: {angle_txt}   target: {ex.target_angle:.0f}",
        (12, y + int(58 * s)), 0.55 * s)
    if session.reps:
        last = session.reps[-1]
        note = "OK" if last.correct else ", ".join(e.replace("_", " ") for e in last.errors)
        put(img, f"Last rep: {last.score:.0f}/100  {note}", (12, y + int(86 * s)), 0.5 * s,
            GREEN if last.correct else ORANGE)
```

<div dir="rtl" markdown="1">

- **67** — مربع داكن. **68** — ارتفاع أول سطر نص.
- **69** — اسم التمرين. **70** — عدد التكرارات والصحيحة.
- **71–73** — الزاوية الحالية (أو `--`) والزاوية الهدف.
- **74–78** — تقييم آخر تكرار و "OK" أو أخطاؤه (الشرطات السفلية تُستبدل بمسافات)، بالأخضر إن كان صحيحًا
  وبالبرتقالي إن لم يكن.

### الأسطر 80–95 — الحالة في الأعلى يمينًا وشريط التقدم

</div>

```python
    # ---- top-right status ----
    status = f"{fps:4.1f} FPS | side: {res.side} | voice: {'on' if voice_on else 'off'}"
    (tw, _), _ = cv2.getTextSize(status, FONT, 0.5 * s, 1)
    put(img, status, (w - tw - 12, int(24 * s)), 0.5 * s, GREY)

    # ---- progress bar toward the target angle (right edge) ----
    bx1, bx2 = w - int(44 * s), w - int(20 * s)
    by1, by2 = int(60 * s), h - int(90 * s)
    shade(img, bx1, by1, bx2, by2, alpha=0.5)
    frac = 0.0 if res.angle is None else float(np.clip(ex.progress(res.angle), 0, 1.15))
    full = by2 - by1
    fill_top = by2 - int(full * frac / 1.15)
    cv2.rectangle(img, (bx1, fill_top), (bx2, by2), GREEN if frac >= 0.93 else ORANGE, -1)
    ty = by2 - int(full * 1.0 / 1.15)
    cv2.line(img, (bx1 - 6, ty), (bx2 + 6, ty), WHITE, 2)
    put(img, "target", (bx1 - int(62 * s), ty + 5), 0.45 * s)
```

<div dir="rtl" markdown="1">

- **81–83** — الـ FPS، والجهة المقاسة، والصوت مفعّل أم لا، بمحاذاة اليمين (`getTextSize` تقيس عرض النص أولًا).
- **86–88** — مستطيل الشريط على الحافة اليمنى مع خلفية داكنة.
- **89** — التقدم من 0 إلى 1 (‏1 = وصل الهدف؛ وقد يتجاوزه قليلًا حتى 1.15). الدالة `progress()` معرّفة
  في exercise.py (الصفحة 02).
- **90–92** — املأ الشريط من الأسفل؛ أخضر عند ≥ 93% من الهدف، وبرتقالي تحت ذلك.
- **93–95** — خط أبيض عند مستوى الهدف مع كلمة "target".

### الأسطر 97–106 — شريط الرسائل

</div>

```python
    # ---- feedback banner (bottom) ----
    text, kind = feedback
    if text:
        bh = int(52 * s)
        shade(img, 0, h - bh, w, h, BANNER.get(kind, BANNER["info"]), alpha=0.85)
        (tw, th), _ = cv2.getTextSize(text, FONT, 0.85 * s, 2)
        put(img, text, ((w - tw) // 2, h - (bh - th) // 2), 0.85 * s, WHITE, 2)
    else:
        put(img, "q quit   r reset   v voice   space pause", (12, h - 14), 0.45 * s, GREY)
    return img
```

<div dir="rtl" markdown="1">

- **98** — الرسالة ونوعها من مدير الرسائل.
- **99–103** — إن وجدت رسالة: شريط ملوّن في الأسفل والنص في منتصفه.
- **104–105** — وإلا اعرض المفاتيح.
- **106** — أعد الصورة.

---

## الخلاصة
- ‏`run_demo.py` يقرأ الخيارات؛ و `app.run()` تدور: إطار ← MediaPipe ← المتتبّع ← الرسائل ← الرسم.
- ‏MediaPipe تعطي 33 نقطة ككسور؛ و `pose.py` يحوّلها إلى بكسل.
- الزاوية عند مفصل = arccos للضرب النقطي؛ ومرشّح One-Euro يزيل الاهتزاز بدون تأخير.
- ‏`overlay.py` يرسم بألوان **BGR**؛ والسلسلة المقاسة تصبح حمراء أثناء حدوث خطأ.
- التنظيف في `finally` يحرّر الكاميرا دائمًا.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
