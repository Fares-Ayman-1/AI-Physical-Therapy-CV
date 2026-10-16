<div dir="rtl" markdown="1">

# ‏03 — التطبيق التجريبي: الاختبارات

**الاختبار** برنامج صغير يشغّل الكود الحقيقي على مدخل معروف ويتحقق من الإجابة بـ `assert`
(إن كان الشرط خاطئًا يتوقف الاختبار بخطأ). هذه الاختبارات **لا تحتاج كاميرا**: تبني هياكل مزيفة بزوايا
معروفة ("أشخاص محاكون") وتدخلها إلى المتتبّع الحقيقي، فنعرف تمامًا كم تكرارًا وأي أخطاء يجب أن تُكتشف.

شغّلها بالأمر:

</div>

```bash
python prototype/tests/test_logic.py
```

<div dir="rtl" markdown="1">

---

## ‏`tests/test_logic.py`

**الملف:** [`prototype/tests/test_logic.py`](../../../prototype/tests/test_logic.py) — 169 سطرًا

### الأسطر 1–17 — التوثيق والاستيراد

</div>

```python
"""
Tests that need no camera: simulated people doing reps (good and bad) go through the real tracker.

    python -m pytest tests          (or)          python tests/test_logic.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pt_demo.counter import RepCounter                    # noqa: E402
from pt_demo.exercise import list_exercises, load_exercise  # noqa: E402
from pt_demo.geometry import joint_angle, tilt_from_vertical  # noqa: E402
from pt_demo.landmarks import NAMES                       # noqa: E402
from pt_demo.tracker import ExerciseTracker               # noqa: E402
```

<div dir="rtl" markdown="1">

- **1–5** — ماذا يختبر الملف وطريقتا تشغيله (pytest أو Python العادية).
- **6–7** — `sys` و `Path`.
- **9** — ‏numpy.
- **11** — الاختبارات في `prototype/tests/`؛ هذا السطر يضيف `prototype/` إلى الأماكن التي يبحث فيها Python
  عن الوحدات، فيعمل `import pt_demo`. (‏`.parent` = tests، و `.parent.parent` = prototype.)
- **13–17** — استيراد الأجزاء الحقيقية التي نختبرها. ‏`# noqa: E402` تخبر مدقق الأسلوب "نعم، الاستيراد
  يأتي بعد كود آخر عن قصد".

### الأسطر 19–30 — أدوات مشتركة

</div>

```python
FPS = 30
rng = np.random.default_rng(0)


def bump(u):
    """0 -> 1 -> 0 smoothly for u in [0, 1]."""
    return 0.5 - 0.5 * np.cos(2 * np.pi * u)


def put(xy, name, p):
    for side in ("left", "right"):
        xy[NAMES[f"{side}_{name}"]] = p
```

<div dir="rtl" markdown="1">

- **19** — الكاميرا المحاكاة تعمل بـ 30 إطارًا في الثانية.
- **20** — مولّد عشوائي ببذرة **ثابتة** (0): الضجيج "العشوائي" نفسه في كل تشغيل، فلا ينجح الاختبار يومًا
  ويفشل في اليوم التالي.
- **23–25** — `bump(u)`: تنتقل بنعومة 0 ← 1 ← 0 بينما `u` من 0 إلى 1 (منحنى جيب تمام). تشكّل تكرارًا واحدًا:
  نزول ثم صعود.
- **28–30** — `put()`: تضع نفس الموضع للنسخة اليسرى واليمنى من النقطة (في المنظر الجانبي الجهتان فوق بعض).

### الأسطر 33–53 — شخص محاكى يقوم بسكوات (منظر جانبي)

</div>

```python
# ---------------------------------------------------------------- simulated squat (side view)
def squat_pose(knee_deg, lean_deg):
    xy = np.zeros((33, 2))
    ankle = np.array([320.0, 420.0])
    knee = ankle + (0, -110)
    th = np.radians(knee_deg)
    hip = knee + 110 * np.array([-np.sin(th), np.cos(th)])       # hip moves back as the knee bends
    ph = np.radians(lean_deg)
    shoulder = hip + 130 * np.array([np.sin(ph), -np.cos(ph)])  # trunk leans forward
    for name, p in [("ankle", ankle), ("knee", knee), ("hip", hip), ("shoulder", shoulder),
                    ("ear", shoulder + (5, -45)), ("elbow", shoulder + (20, 60)), ("wrist", shoulder + (45, 100)),
                    ("heel", ankle + (-10, 10)), ("foot", ankle + (25, 12))]:
        put(xy, name, p)
    xy[0] = shoulder + (20, -40)
    return xy + rng.normal(0, 1.0, xy.shape)


def side_view_visibility():
    vis = np.full(33, 0.3)                     # the far (right) side is hidden
    vis[[0, 7, 11, 13, 15, 23, 25, 27, 29, 31]] = 0.95
    return vis
```

<div dir="rtl" markdown="1">

- **34** — ابنِ وضعية لزاوية ركبة وميل جذع معيّنين (بالدرجات).
- **35** — ‏33 نقطة، كلها عند (0, 0) في البداية.
- **36–37** — الكاحل في مكان ثابت؛ والركبة فوقه مباشرة بـ 110 بكسل.
- **38–39** — الورك: على بعد 110 بكسل من الركبة، في الاتجاه الذي يصنع `knee_deg` بالضبط عند الركبة
  (حساب مثلثات: `sin`/`cos` للزاوية). عندما تنثني الركبة يتحرك الورك للخلف وللأسفل.
- **40–41** — الكتف: على بعد 130 بكسل من الورك، مائلًا للأمام بمقدار `lean_deg`.
- **42–45** — ضع الأذن والمرفق والرسغ والكعب والقدم نسبة لتلك النقاط (للجهتين).
- **46** — الأنف. **47** — أضف ضجيجًا عشوائيًا 1 بكسل، مثل كاميرا حقيقية.
- **50–53** — درجة الظهور في منظر جانبي: نقاط الجهة القريبة (اليسرى) 0.95، والجهة المخفية 0.3.
  لذلك يجب أن يختار المتتبّع الجهة **اليسرى**.

### الأسطر 56–75 — `run_squats`: تشغيل جلسة كاملة

</div>

```python
def run_squats(reps):
    """reps: list of (bottom knee angle, seconds, peak trunk lean)."""
    tracker = ExerciseTracker(load_exercise("squat"))
    vis, t, results = side_view_visibility(), 0.0, []

    def frames(seconds, knee_fn, lean_fn):
        nonlocal t
        n = int(seconds * FPS)
        for i in range(n):
            u = i / max(n - 1, 1)
            res = tracker.process(squat_pose(knee_fn(u), lean_fn(u)), vis, t)
            if res.rep:
                results.append(res.rep)
            t += 1 / FPS

    frames(1.0, lambda u: 170, lambda u: 15)
    for bottom, seconds, lean in reps:
        frames(seconds, lambda u, b=bottom: 170 - (170 - b) * bump(u), lambda u, l=lean: 15 + (l - 15) * bump(u))
        frames(0.7, lambda u: 170, lambda u: 15)
    return tracker, results
```

<div dir="rtl" markdown="1">

- **57** — كل تكرار يوصف بـ (أعمق زاوية ركبة، المدة بالثواني، أكبر ميل للجذع).
- **58** — متتبّع حقيقي مع ملف `squat.json` الحقيقي.
- **59** — درجة الظهور، والساعة `t`، وقائمة التكرارات المنتهية.
- **61–69** — `frames(...)`: أنتج `seconds × 30` إطارًا؛ ‏`u` من 0 إلى 1 خلالها؛ زاوية الركبة والميل من
  الدوال المعطاة؛ أدخل كل إطار للمتتبّع؛ احتفظ بكل تكرار منتهٍ؛ وقدّم الساعة.
  ‏`nonlocal t` تسمح لهذه الدالة الداخلية بتغيير `t` الخاصة بالدالة الخارجية.
- **71** — ثانية واحدة من الوقوف الثابت (الركبة 170°، الميل 15°).
- **72–74** — لكل تكرار: حركة واحدة بشكل `bump` (‏170° ← القاع ← 170°، والميل 15° ← القمة ← 15°)،
  ثم 0.7 ثانية وقوف. ‏`b=bottom` و `l=lean` "تجمّدان" القيم الحالية داخل lambda
  (وإلا سترى كل lambda قيم آخر دورة — فخ مشهور في Python).
- **75** — أعد المتتبّع والتكرارات.

### الأسطر 78–81 — حسابات الزاوية

</div>

```python
def test_geometry():
    assert abs(joint_angle((400, 400), (550, 600), (450, 800)) - 116.57) < 0.1   # example from the guide
    assert abs(tilt_from_vertical((0, 100), (0, 0))) < 1e-6                      # straight up
    assert abs(tilt_from_vertical((0, 100), (100, 0)) - 45) < 1e-6
```

<div dir="rtl" markdown="1">

- **79** — مثال الدليل يجب أن يعطي 116.57° (±0.1).
- **80** — خط للأعلى تمامًا ميله 0°؛ و `1e-6` = "صفر عمليًا".
- **81** — خط بزاوية 45° يعطي 45°.

### الأسطر 84–86 — كل ملفات التمارين تُحمَّل

</div>

```python
def test_all_exercise_files_load():
    for name in list_exercises():
        load_exercise(name)
```

<div dir="rtl" markdown="1">

- **85–86** — حمّل كل ملف JSON؛ الملف المعطوب (مثل خطي الدخول والخروج بترتيب خاطئ) سيرفع خطأً هنا.

### الأسطر 89–93 — الاهتزاز لا يصنع تكرارات

</div>

```python
def test_counter_ignores_jitter_near_one_line():
    counter = RepCounter("decrease", enter_angle=140, exit_angle=160, min_rep_seconds=0.8)
    for i in range(300):            # standing still, shaking around 160 deg
        counter.update(160 + rng.normal(0, 4), i / FPS)
    assert counter.count == 0
```

<div dir="rtl" markdown="1">

- **90** — عدّاد بخطوط السكوات (الدخول 140°، الخروج 160°).
- **91–92** — ‏300 إطار (10 ثوانٍ) لزاوية تهتز حول 160° (عشوائيًا، ±4° تقريبًا).
- **93** — يجب أن يبقى العدد **0** (التخلّف hysteresis، الصفحة 02).

### الأسطر 96–108 — جلسة سكوات كاملة بأخطاء معروفة

</div>

```python
def test_squat_session():
    reps = [(95, 2.4, 30),    # good
            (122, 2.4, 25),   # not deep enough
            (95, 1.4, 30),    # too fast
            (95, 2.4, 62),    # leans forward too much
            (95, 2.4, 30)]    # good
    tracker, results = run_squats(reps)
    got = [sorted(r.errors) for r in results]
    assert got == [[], ["incomplete_rom"], ["too_fast"], ["trunk_lean"], []], got
    assert tracker.sides.side == "left"
    s = tracker.session.summary()
    assert s["reps"] == 5 and s["correct"] == 2
    assert results[1].score < 100 and results[0].score == 100
```

<div dir="rtl" markdown="1">

- **97–101** — ‏5 تكرارات: جيد؛ غير عميق (122°)؛ سريع جدًا (1.4 ثانية)؛ ميل كبير (62°)؛ جيد.
- **102** — شغّلها.
- **103–104** — الأخطاء المكتشفة لكل تكرار يجب أن تكون بالضبط `[]` و `["incomplete_rom"]` و `["too_fast"]`
  و `["trunk_lean"]` و `[]`. الجزء `, got` يطبع ما وُجد إن فشل الاختبار.
- **105** — يجب أن يكون المتتبّع قد اختار الجهة الظاهرة (اليسرى).
- **106–107** — ‏5 تكرارات، 2 صحيحان.
- **108** — التكرار الذي فيه خطأ تقييمه أقل من 100؛ والتكرار الجيد تقييمه 100.

### الأسطر 111–127 — شخص محاكى يرفع ذراعه (منظر أمامي)

</div>

```python
# ---------------------------------------------------------------- simulated shoulder abduction (front view)
def abduction_pose(arm_deg, shrug_px):
    xy = np.zeros((33, 2))
    pts = {"left": (360.0, 1), "right": (280.0, -1)}   # the person's left appears on the image right
    for side, (x, d) in pts.items():
        sh = np.array([x, 200.0 - (shrug_px if side == "left" else 0)])
        a = np.radians(arm_deg if side == "left" else 20)
        elbow = sh + 90 * np.array([d * np.sin(a), np.cos(a)])
        xy[NAMES[f"{side}_shoulder"]] = sh
        xy[NAMES[f"{side}_elbow"]] = elbow
        xy[NAMES[f"{side}_wrist"]] = elbow + 80 * np.array([d * np.sin(a), np.cos(a)])
        xy[NAMES[f"{side}_hip"]] = (x - 10 * d, 380.0)
        xy[NAMES[f"{side}_ear"]] = (x - 15 * d, 150.0)
        xy[NAMES[f"{side}_knee"]] = (x - 10 * d, 500.0)
        xy[NAMES[f"{side}_ankle"]] = (x - 10 * d, 610.0)
    xy[0] = (320.0, 140.0)
    return xy + rng.normal(0, 0.8, xy.shape)
```

<div dir="rtl" markdown="1">

- **112** — وضعية لزاوية ذراع معيّنة ورفع كتف (الكتف مرفوع بـ `shrug_px` بكسل).
- **114** — في المنظر الأمامي تظهر يسار الشخص على **يمين** الصورة: موضع x والاتجاه (+1 / ‏−1) لكل جهة.
- **115–125** — لكل جهة: الكتف (الأيسر مرفوع بمقدار الرفع)، وزاوية الذراع (الذراع اليسرى تتحرك واليمنى تبقى 20°)،
  والمرفق والرسغ على امتداد الذراع، والورك والأذن والركبة والكاحل أسفل وأعلى.
- **126–127** — الأنف، وضجيج 0.8 بكسل.

### الأسطر 130–147 — جلسة رفع الكتف الجانبي

</div>

```python
def test_shoulder_abduction_session():
    tracker = ExerciseTracker(load_exercise("shoulder_abduction"), side="left")
    vis, t, results = np.full(33, 0.95), 0.0, []
    plan = [(150, 0), (120, 0), (150, 25)]     # good, too low, shrugging
    segments = [(1.0, lambda u: 20, lambda u: 0)]
    for top, shrug in plan:
        segments.append((2.6, lambda u, a=top: 20 + (a - 20) * bump(u), lambda u, s=shrug: s * bump(u)))
        segments.append((0.7, lambda u: 20, lambda u: 0))
    for seconds, arm, shrug in segments:
        n = int(seconds * FPS)
        for i in range(n):
            u = i / max(n - 1, 1)
            res = tracker.process(abduction_pose(arm(u), shrug(u)), vis, t)
            if res.rep:
                results.append(res.rep)
            t += 1 / FPS
    got = [sorted(r.errors) for r in results]
    assert got == [[], ["incomplete_rom"], ["shoulder_shrug"]], got
```

<div dir="rtl" markdown="1">

- **131** — متتبّع والجهة مثبتة على "left".
- **132** — كل النقاط ظاهرة (منظر أمامي).
- **133** — ‏3 تكرارات: جيد (150°)، منخفض (120°)، ارتفاع جيد لكن مع رفع كتف 25 بكسل.
- **134–137** — ابنِ المقاطع: ثانية راحة، ثم لكل تكرار حركة 2.6 ثانية وراحة 0.7 ثانية.
- **138–145** — مرّر كل إطار عبر المتتبّع، كما في `run_squats`.
- **146–147** — الأخطاء المتوقعة: لا شيء، `incomplete_rom`، ‏`shoulder_shrug`.

### الأسطر 150–161 — قواعد توقيت الرسائل

</div>

```python
def test_feedback_priority_and_cooldown():
    from pt_demo.feedback import Feedback
    fb = Feedback()
    fb.offer([(0, "good", "Good rep!")], 0.0)
    fb.offer([(8, "error", "Keep your chest up.")], 1.0)     # more important: replaces at once
    assert fb.current(1.0)[0] == "Keep your chest up."
    fb.offer([(0, "good", "Great, keep going!")], 2.0)       # less important: waits for the cool-down
    assert fb.current(2.0)[0] == "Keep your chest up."
    fb.offer([], 3.6)                                         # cool-down over -> the waiting message appears
    assert fb.current(3.6)[0] == "Great, keep going!"
    fb.offer([(0, "good", "Great, keep going!")], 7.0)       # same sentence within 6 s is not repeated
    assert fb.current(7.0)[0] is None
```

<div dir="rtl" markdown="1">

- **151–152** — مدير رسائل (الاستيراد داخل الاختبار: هذا الاختبار فقط يحتاجه).
- **153** — عند t=0 تُعرض "Good rep!" (الأولوية 0).
- **154–155** — عند t=1 خطأ (الأولوية 8) أهم ← يحل محل الرسالة فورًا.
- **156–157** — عند t=2 رسالة بأولوية 0 يجب أن تنتظر؛ ويبقى الخطأ على الشاشة.
- **158–159** — عند t=3.6 انتهت التهدئة ← تظهر الرسالة المنتظرة.
- **160–161** — عند t=7 نفس الجملة مرة أخرى بعد أقل من 6 ثوانٍ ← لا تُعرض.

### الأسطر 164–169 — تشغيل كل الاختبارات بدون pytest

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

- **165** — `globals()` = كل ما عُرّف في هذا الملف؛ نمرّ عليه.
- **166–168** — كل دالة يبدأ اسمها بـ `test_` تُستدعى؛ وإن لم يفشل أي `assert` اطبع PASS.
- **169** — الوصول إلى هذا السطر يعني أن كل الاختبارات نجحت.

---

## الخلاصة
- الاختبارات تبني أشخاصًا مزيفين بزوايا **معروفة**، فالإجابة الصحيحة معروفة مسبقًا.
- البذرة العشوائية الثابتة تجعل الاختبارات تتكرر بالضبط.
- تفحص الحسابات، والملفات، والعدّاد (لا تكرارات وهمية)، والأخطاء لكل تكرار، واختيار الجهة،
  والتقييمات، وتوقيت الرسائل — كل ذلك بدون كاميرا.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
