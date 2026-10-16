<div dir="rtl" markdown="1">

# ‏02 — التطبيق التجريبي (الجزء 2): منطق التمرين

هذه الصفحة تشرح "عقل" التطبيق التجريبي: كيف يوصف التمرين (ملفات JSON)، وكيف تُعدّ التكرارات، وكيف
تُكتشف الأخطاء، وكيف يُقيَّم كل تكرار وكل جلسة، وكيف تُختار رسالة واحدة. لا يلمس أيٌّ من هذه الملفات
الكاميرا أو الشاشة — لهذا يمكن اختبارها بوضعيات مصنوعة (الصفحة 03).

</div>

```
tracker.py (one frame in):
   smooth points -> choose side -> angle -> counter.py (rep started / completed?)
                                          -> rules.py (errors during and at the end of a rep)
                                          -> session.py (score of the rep and of the session)
   -> messages -> feedback.py (choose ONE message, maybe speak it)
```

<div dir="rtl" markdown="1">

---

## ‏`exercises/*.json` — قاعدة المعرفة

كل تمرين ملف نصي صغير. تغيير رقم هنا يغيّر سلوك التطبيق بدون لمس كود Python.
**كل الحدود والأوزان أمثلة** ويجب أن يؤكدها أخصائي علاج طبيعي.

### ‏`squat.json`

**الملف:** [`prototype/exercises/squat.json`](../../../prototype/exercises/squat.json) — 25 سطرًا

</div>

```json
{
  "_note": "All thresholds and weights are EXAMPLES. Confirm them with a physiotherapist before use with patients.",
  "id": "squat",
  "name": "Deep squat",
  "camera_view": "side",
  "setup_hint": "Stand sideways to the camera. Your whole body must be visible.",
  "angle": {"points": ["hip", "knee", "ankle"], "label": "Knee"},
  "direction": "decrease",
  "rest_angle": 170,
  "enter_angle": 140,
  "exit_angle": 160,
  "target_angle": 100,
  "rom_tolerance": 10,
  "min_rep_seconds": 0.8,
  "required": ["shoulder", "hip", "knee", "ankle"],
```

<div dir="rtl" markdown="1">

- **1** — `{` تبدأ كائن JSON (مثل قاموس Python).
- **2** — `_note`: المفاتيح التي تبدأ بـ `_` تعليقات للبشر؛ والمحمّل يتجاهلها.
- **3–4** — `id` (يُستخدم في الكود وأسماء الملفات) و `name` (يظهر على الشاشة).
- **5** — `camera_view`: السكوات يُصوَّر من **الجانب** (زاوية الركبة واضحة من الجانب).
- **6** — `setup_hint`: أول رسالة يراها المستخدم.
- **7** — `angle`: النقاط الثلاث للزاوية المقاسة؛ والزاوية عند **الوسطى** (الركبة). ‏`label` الكلمة الظاهرة على الشاشة.
- **8** — `direction`: في السكوات **تقل** زاوية الركبة (من ~170° واقفًا إلى ~100°).
- **9** — `rest_angle` ‏170°: الوقوف.
- **10** — `enter_angle` ‏140°: النزول تحت هذا الخط **يبدأ** التكرار.
- **11** — `exit_angle` ‏160°: الرجوع فوق هذا الخط **ينهي** التكرار (انظر "التخلّف/hysteresis" لاحقًا).
- **12** — `target_angle` ‏100°: العمق المطلوب.
- **13** — `rom_tolerance` ‏10°: الوصول إلى 110° ما زال يُعدّ عميقًا بما يكفي.
- **14** — `min_rep_seconds` ‏0.8: "تكرار" أقصر من هذا ضجيج وليس تكرارًا.
- **15** — `required`: هذه النقاط يجب أن تظهر، وإلا يطلب التطبيق من المستخدم أن يدخل في الصورة.

</div>

```json
  "errors": [
    {"id": "incomplete_rom", "type": "rom", "weight": 10, "dimension": "completeness",
     "message": {"en": "Go a little deeper.", "ar": "انزل أعمق قليلًا."}},
    {"id": "trunk_lean", "type": "metric_max", "metric": "trunk_tilt", "threshold": 50, "weight": 8,
     "dimension": "alignment",
     "message": {"en": "Keep your chest up.", "ar": "ارفع صدرك وحافظ على استقامة ظهرك."}},
    {"id": "too_fast", "type": "too_fast", "min_seconds": 1.5, "weight": 4, "dimension": "tempo",
     "message": {"en": "Move more slowly.", "ar": "تحرّك ببطء أكثر."}}
  ]
}
```

<div dir="rtl" markdown="1">

- **16** — `errors`: قائمة الأخطاء التي نفحصها.
- **17–18** — `incomplete_rom` (النوع `rom`): ليس عميقًا بما يكفي. ‏`weight` ‏10 = كم يخصم من التقييم.
  ‏`dimension` = مجموعة الجودة في FitAQA. ‏`message` بالإنجليزية والعربية.
- **19–21** — `trunk_lean` (النوع `metric_max`): أثناء التكرار يجب أن يبقى القياس `trunk_tilt` تحت
  `threshold` ‏50°؛ وفوقه = الصدر ينزل للأمام. الوزن 8.
- **22–23** — `too_fast` (النوع `too_fast`): تكرار أقصر من `min_seconds` ‏1.5 ثانية. الوزن 4.
- **24–25** — إغلاق القائمة والكائن.

### ‏`shoulder_abduction.json`

**الملف:** [`prototype/exercises/shoulder_abduction.json`](../../../prototype/exercises/shoulder_abduction.json) — 28 سطرًا

</div>

```json
{
  "_note": "All thresholds and weights are EXAMPLES. Confirm them with a physiotherapist before use with patients.",
  "id": "shoulder_abduction",
  "name": "Shoulder abduction",
  "camera_view": "front",
  "setup_hint": "Face the camera. Show your upper body and hips. Raise the arm to the side.",
  "angle": {"points": ["hip", "shoulder", "elbow"], "label": "Shoulder"},
  "direction": "increase",
  "rest_angle": 20,
  "enter_angle": 60,
  "exit_angle": 35,
  "target_angle": 150,
  "rom_tolerance": 10,
  "min_rep_seconds": 0.8,
  "required": ["shoulder", "elbow", "hip"],
```

<div dir="rtl" markdown="1">

- نفس مفاتيح السكوات. الفروق:
- **5–6** — يُصوَّر من **الأمام**؛ والذراع تُرفع إلى الجانب.
- **7** — الزاوية عند **الكتف** بين ورك–كتف–مرفق.
- **8** — `increase`: الزاوية تكبر من ~20° (الذراع لأسفل) إلى الهدف 150°.
- **9–12** — الراحة 20°، يبدأ التكرار فوق 60°، وينتهي تحت 35°، والهدف 150°.
- **15** — النقاط المطلوبة: الكتف والمرفق والورك.

</div>

```json
  "errors": [
    {"id": "incomplete_rom", "type": "rom", "weight": 10, "dimension": "completeness",
     "message": {"en": "Raise your arm a little higher.", "ar": "ارفع ذراعك أعلى قليلًا."}},
    {"id": "trunk_lean", "type": "metric_max", "metric": "trunk_tilt_change", "threshold": 10, "weight": 8,
     "dimension": "alignment",
     "message": {"en": "Keep your body straight.", "ar": "حافظ على استقامة جسمك ولا تمِل للجانب."}},
    {"id": "shoulder_shrug", "type": "metric_max", "metric": "shoulder_elevation", "threshold": 0.35, "weight": 6,
     "dimension": "stability",
     "message": {"en": "Relax your shoulder down.", "ar": "أرخِ كتفك إلى الأسفل."}},
    {"id": "too_fast", "type": "too_fast", "min_seconds": 1.5, "weight": 4, "dimension": "tempo",
     "message": {"en": "Move more slowly.", "ar": "تحرّك ببطء أكثر."}}
  ]
}
```

<div dir="rtl" markdown="1">

- **17–18** — الذراع ليست مرتفعة بما يكفي (الوزن 10).
- **19–21** — `trunk_lean` يستخدم `trunk_tilt_change`: الميل **للجانب أكثر من 10° مقارنة ببداية التكرار**
  (يميل المرضى ليعوّضوا الارتفاع). الوزن 8.
- **22–24** — `shoulder_shrug`: ‏`shoulder_elevation` فوق 0.35 = الكتف اقترب من الأذن بنسبة 35%. الوزن 6.
- **25–26** — سريع جدًا (الوزن 4).

### ‏`elbow_flexion.json`

**الملف:** [`prototype/exercises/elbow_flexion.json`](../../../prototype/exercises/elbow_flexion.json) — 28 سطرًا

</div>

```json
{
  "_note": "All thresholds and weights are EXAMPLES. Confirm them with a physiotherapist before use with patients.",
  "id": "elbow_flexion",
  "name": "Elbow flexion",
  "camera_view": "side",
  "setup_hint": "Stand sideways with the working arm toward the camera.",
  "angle": {"points": ["shoulder", "elbow", "wrist"], "label": "Elbow"},
  "direction": "decrease",
  "rest_angle": 160,
  "enter_angle": 120,
  "exit_angle": 145,
  "target_angle": 50,
  "rom_tolerance": 10,
  "min_rep_seconds": 0.8,
  "required": ["shoulder", "elbow", "wrist", "hip"],
```

<div dir="rtl" markdown="1">

- **5–6** — منظر جانبي، والذراع العاملة نحو الكاميرا.
- **7** — الزاوية عند **المرفق**: كتف–مرفق–رسغ.
- **8–12** — تقل: الراحة 160° (الذراع مستقيمة)، يبدأ تحت 120°، ينتهي فوق 145°، والهدف 50°.
- **15** — الورك مطلوب أيضًا (لفحص تأرجح الجسم).

</div>

```json
  "errors": [
    {"id": "incomplete_rom", "type": "rom", "weight": 10, "dimension": "completeness",
     "message": {"en": "Bend your elbow a little more.", "ar": "اثنِ كوعك أكثر قليلًا."}},
    {"id": "upper_arm_drift", "type": "metric_max", "metric": "upper_arm_drift", "threshold": 25, "weight": 8,
     "dimension": "alignment",
     "message": {"en": "Keep your upper arm still at your side.", "ar": "ثبّت ذراعك العلوي بجانب جسمك."}},
    {"id": "body_swing", "type": "metric_max", "metric": "trunk_tilt_change", "threshold": 10, "weight": 6,
     "dimension": "stability",
     "message": {"en": "Don't swing your body.", "ar": "لا تهزّ جسمك."}},
    {"id": "too_fast", "type": "too_fast", "min_seconds": 1.5, "weight": 4, "dimension": "tempo",
     "message": {"en": "Move more slowly.", "ar": "تحرّك ببطء أكثر."}}
  ]
}
```

<div dir="rtl" markdown="1">

- **17–18** — ثني غير كافٍ (10).
- **19–21** — `upper_arm_drift`: الذراع العلوية تتحرك أكثر من 25° عن وضع البداية (الكتف يساعد — غش شائع). الوزن 8.
- **22–24** — `body_swing`: الجذع يميل أكثر من 10° مقارنة بالبداية (تأرجح). الوزن 6.
- **25–26** — سريع جدًا (4).

---

## ‏`pt_demo/exercise.py` — قراءة JSON إلى كائنات Python

**الملف:** [`prototype/pt_demo/exercise.py`](../../../prototype/pt_demo/exercise.py) — 78 سطرًا

### الأسطر 1–6

</div>

```python
"""Exercise definitions (the knowledge base) loaded from exercises/*.json."""
import json
from dataclasses import dataclass
from pathlib import Path

EXERCISE_DIR = Path(__file__).resolve().parent.parent / "exercises"
```

<div dir="rtl" markdown="1">

- **2** — `json` تقرأ نص JSON إلى قواميس وقوائم Python.
- **3** — `dataclass` (المقدمة 4.3). **4** — `Path`.
- **6** — المجلد `prototype/exercises/`.

### الأسطر 9–21 — `ErrorRule`: خطأ واحد

</div>

```python
@dataclass
class ErrorRule:
    id: str
    type: str                 # "rom" | "too_fast" | "metric_max"
    weight: float
    message: dict
    dimension: str = ""
    metric: str = ""          # for metric_max
    threshold: float = 0.0    # for metric_max
    min_seconds: float = 0.0  # for too_fast

    def text(self, lang: str = "en") -> str:
        return self.message.get(lang) or self.message["en"]
```

<div dir="rtl" markdown="1">

- **11–14** — لكل خطأ `id`، و `type` (‏`rom` أو `too_fast` أو `metric_max`)، و `weight`، وقاموس `message`.
- **15–18** — حقول اختيارية بقيم افتراضية؛ بعض الأنواع فقط تستخدمها (التعليقات تقول أيها).
- **20–21** — `text(lang)`: الرسالة باللغة المطلوبة؛ و `or` ترجع للإنجليزية إن لم توجد تلك اللغة.

### الأسطر 24–40 — `Exercise`: التمرين كاملًا

</div>

```python
@dataclass
class Exercise:
    id: str
    name: str
    camera_view: str
    setup_hint: str
    angle_points: tuple       # e.g. ("hip", "knee", "ankle"); the angle is measured at the middle point
    angle_label: str
    direction: str            # "decrease" (squat) or "increase" (arm raise)
    rest_angle: float
    enter_angle: float        # crossing this line starts a rep
    exit_angle: float         # crossing back over this line ends the rep (hysteresis)
    target_angle: float
    rom_tolerance: float
    min_rep_seconds: float
    required: list
    errors: list
```

<div dir="rtl" markdown="1">

- **26–40** — حقل لكل مفتاح في JSON. التعليقات في الأسطر 30 و 32 و 34 و 35 تشرح المهم منها:
  الزاوية عند النقطة الوسطى؛ و `direction`؛ وخط **الدخول** يبدأ التكرار؛ وخط **الخروج** ينهيه ("hysteresis").

### الأسطر 42–56 — قيم محسوبة

</div>

```python
    @property
    def sign(self) -> int:
        return 1 if self.direction == "increase" else -1

    @property
    def target_rom(self) -> float:
        return abs(self.target_angle - self.rest_angle)

    def progress(self, angle: float) -> float:
        """0 at rest, 1 at the target angle."""
        return (self.sign * (angle - self.rest_angle)) / self.target_rom

    @property
    def total_weight(self) -> float:
        return sum(e.weight for e in self.errors)
```

<div dir="rtl" markdown="1">

- **42–44** — `sign`: ‏+1 لـ `increase` و ‏−1 لـ `decrease`. ضرب الزوايا في `sign` يجعل **نفس** الكود يعمل
  للنوعين ("أعمق في الحركة" تعني دائمًا "أكبر").
- **46–48** — `target_rom`: المدى الكامل المطلوب، مثلًا للسكوات ‏|100 − 170| = ‏70°.
- **50–52** — `progress(angle)`: ‏0 عند الراحة و 1 عند الهدف (يستخدمه شريط التقدم).
  سكوات عند 135°: ‏(‎−1 × (135 − 170)) / 70 = ‏35 / 70 = **‏0.5**.
- **54–56** — `total_weight`: مجموع أوزان كل الأخطاء (السكوات: 10 + 8 + 4 = 22).

### الأسطر 59–74 — `load_exercise(name)`

</div>

```python
def load_exercise(name_or_path: str) -> Exercise:
    path = Path(name_or_path)
    if path.suffix != ".json":
        path = EXERCISE_DIR / f"{name_or_path}.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    errors = [ErrorRule(**{k: v for k, v in e.items() if not k.startswith("_")}) for e in d["errors"]]
    ex = Exercise(
        id=d["id"], name=d["name"], camera_view=d["camera_view"], setup_hint=d["setup_hint"],
        angle_points=tuple(d["angle"]["points"]), angle_label=d["angle"]["label"],
        direction=d["direction"], rest_angle=d["rest_angle"], enter_angle=d["enter_angle"],
        exit_angle=d["exit_angle"], target_angle=d["target_angle"], rom_tolerance=d["rom_tolerance"],
        min_rep_seconds=d["min_rep_seconds"], required=d["required"], errors=errors,
    )
    if ex.sign * ex.enter_angle <= ex.sign * ex.exit_angle:
        raise ValueError(f"{path.name}: enter_angle must be further into the movement than exit_angle")
    return ex
```

<div dir="rtl" markdown="1">

- **60–62** — يقبل مسارًا كاملًا لملف `.json`، أو اسمًا فقط مثل `"squat"` ← `exercises/squat.json`.
- **63** — اقرأ الملف وحلّله (UTF-8 بسبب الرسائل العربية).
- **64** — ابنِ `ErrorRule` لكل خطأ. ‏`{k: v for ... if not k.startswith("_")}` تحذف مفاتيح التعليقات؛
  و `**` تمرر القاموس كوسائط مسماة (`ErrorRule(id=..., type=..., ...)`).
- **65–71** — ابنِ كائن `Exercise`. ‏`tuple(...)` تجعل قائمة النقاط غير قابلة للتغيير.
- **72–73** — فحص أمان: خط الدخول يجب أن يكون أعمق في الحركة من خط الخروج، وإلا لن يعمل الـ hysteresis.
  الملف الخاطئ يتوقف فورًا برسالة واضحة.
- **74** — أعد التمرين.

### الأسطر 77–78 — `list_exercises()`

</div>

```python
def list_exercises() -> list:
    return sorted(p.stem for p in EXERCISE_DIR.glob("*.json"))
```

<div dir="rtl" markdown="1">

- **77–78** — أسماء كل ملفات JSON (`p.stem` = اسم الملف بدون `.json`) مرتبة.
  يستخدم `run_demo.py` هذه القائمة لخيارات `--exercise`.

---

## ‏`pt_demo/counter.py` — عدّ التكرارات

**الملف:** [`prototype/pt_demo/counter.py`](../../../prototype/pt_demo/counter.py) — 87 سطرًا

### الأسطر 1–4

</div>

```python
"""Repetition counter: a two-state machine with two threshold lines (hysteresis)."""
from dataclasses import dataclass

REST, ACTIVE = "REST", "ACTIVE"
```

<div dir="rtl" markdown="1">

- **1** — "آلة بحالتين وخطّي حد".
- **4** — الحالتان كثوابت (لتجنب أخطاء الكتابة في النصوص).

### الأسطر 7–30 — `RepStats`: ما نتذكره عن تكرار واحد

</div>

```python
@dataclass
class RepStats:
    start_t: float
    start_angle: float
    peak_t: float
    peak_angle: float
    end_t: float = 0.0

    @property
    def duration(self) -> float:
        return self.end_t - self.start_t

    @property
    def rom(self) -> float:
        return abs(self.peak_angle - self.start_angle)

    @property
    def going_s(self) -> float:
        """Time from the start to the deepest/highest point (e.g. going down in a squat)."""
        return self.peak_t - self.start_t

    @property
    def returning_s(self) -> float:
        return self.end_t - self.peak_t
```

<div dir="rtl" markdown="1">

- **9–13** — وقت البداية وزاويتها، ووقت وزاوية أعمق (أو أعلى) نقطة، ووقت النهاية.
- **15–17** — `duration` = النهاية − البداية.
- **19–21** — `rom` (مدى الحركة) = كم قطعت الزاوية من البداية حتى القمة.
- **23–26** — `going_s`: الزمن حتى القمة (مثل النزول في السكوات).
- **28–30** — `returning_s`: زمن الرجوع.

### الأسطر 33–36 — `RepEvent`

</div>

```python
@dataclass
class RepEvent:
    kind: str                 # "started" | "completed" | "ignored"
    rep: RepStats
```

<div dir="rtl" markdown="1">

- **35–36** — ماذا حدث للتو (`started` أو `completed` أو `ignored`) والتكرار المعني.

### الأسطر 39–53 — العدّاد وإعداداته

</div>

```python
class RepCounter:
    """
    REST --(angle passes the enter line)--> ACTIVE --(angle passes back over the exit line)--> REST (+1 rep)

    Between the two lines nothing changes, so jitter near one line cannot create fake reps.
    The rep's start time is the last moment the body was fully at rest, so the measured
    duration covers the whole movement, not just the part between the two lines.
    """

    def __init__(self, direction: str, enter_angle: float, exit_angle: float, min_rep_seconds: float):
        self.sign = 1 if direction == "increase" else -1
        self.enter = self.sign * enter_angle
        self.exit = self.sign * exit_angle
        self.min_rep_seconds = min_rep_seconds
        self.reset()
```

<div dir="rtl" markdown="1">

- **40–46** — التوثيق يرسم الآلة: REST ← (يعبر خط الدخول) ← ACTIVE ← (يعبر خط الخروج عائدًا) ← REST و +1 تكرار.
  بين الخطين لا يتغير شيء.
- **49** — `sign` كما في exercise.py.
- **50–51** — احفظ الخطين **مضروبين في sign**، فتصبح المقارنات التالية نفسها للسكوات (تقل) ورفع الذراع (تزيد).
- **52** — أقصر تكرار حقيقي. **53** — ابدأ فارغًا.

### الأسطر 55–60 — `reset()`

</div>

```python
    def reset(self):
        self.state = REST
        self.count = 0
        self.current: RepStats | None = None
        self._rest_t = None
        self._rest_angle = None
```

<div dir="rtl" markdown="1">

- **56–60** — الحالة REST، والعدد 0، ولا تكرار حالي، ولا "آخر لحظة راحة" بعد.

### الأسطر 62–73 — `update()` في حالة الراحة REST

</div>

```python
    def update(self, angle: float, t: float) -> RepEvent | None:
        x = self.sign * angle
        if self.state == REST:
            if x <= self.exit:
                self._rest_t, self._rest_angle = t, angle
            if x > self.enter:
                self.state = ACTIVE
                start_t = self._rest_t if self._rest_t is not None else t
                start_angle = self._rest_angle if self._rest_angle is not None else angle
                self.current = RepStats(start_t, start_angle, t, angle)
                return RepEvent("started", self.current)
            return None
```

<div dir="rtl" markdown="1">

- **63** — `x` = الزاوية × sign ("كم نحن داخل الحركة").
- **65–66** — ما دمنا خلف خط الخروج (راحة كاملة)، تذكّر هذه اللحظة والزاوية. بداية التكرار ستكون
  **آخر لحظة راحة**، فتغطي المدة الحركة كلها.
- **67–72** — عبور خط الدخول ← ACTIVE؛ أنشئ إحصاءات التكرار (البداية = آخر لحظة راحة، أو الآن إن لم نرَ راحة)؛
  وأبلغ بـ `started`.
- **73** — وإلا لم يحدث شيء.

### الأسطر 75–87 — `update()` في حالة النشاط ACTIVE

</div>

```python
        rep = self.current
        if x > self.sign * rep.peak_angle:
            rep.peak_angle, rep.peak_t = angle, t
        if x < self.exit:
            self.state = REST
            self.current = None
            rep.end_t = t
            self._rest_t, self._rest_angle = t, angle
            if rep.duration < self.min_rep_seconds:
                return RepEvent("ignored", rep)
            self.count += 1
            return RepEvent("completed", rep)
        return None
```

<div dir="rtl" markdown="1">

- **76–77** — نقطة أعمق/أعلى جديدة ← تذكّرها كقمة.
- **78** — العبور فوق خط الخروج عائدًا ← انتهى التكرار:
- **79–82** — ارجع إلى REST، أغلق التكرار بوقت نهايته، وتذكّر لحظة الراحة هذه.
- **83–84** — قصير جدًا (مثل ارتعاشة) ← `ignored` ولا يُعدّ.
- **85–86** — وإلا +1 و `completed`.
- **87** — ما زلنا في منتصف التكرار.

> **فكرة أساسية — التخلّف (hysteresis): خطان بدل خط واحد.** السكوات: الدخول 140° والخروج 160°.
> مع خط **واحد** عند 150°، زاوية تهتز بين 149° و 151° ستعبره مرارًا ← تكرارات وهمية.
> مع خطين يبدأ التكرار فقط تحت 140° وينتهي فقط فوق 160°. الاهتزاز بين 140° و 160° لا يغيّر شيئًا.
> الاختبار `test_counter_ignores_jitter_near_one_line` يتحقق من هذا تمامًا.

---

## ‏`pt_demo/rules.py` — اكتشاف الأخطاء

**الملف:** [`prototype/pt_demo/rules.py`](../../../prototype/pt_demo/rules.py) — 91 سطرًا

### الأسطر 1–7

</div>

```python
"""Error detection: live checks while a rep is in progress, and end-of-rep checks."""
import numpy as np

from .counter import RepStats
from .exercise import Exercise
from .geometry import joint_angle, trunk_tilt
from .landmarks import idx
```

<div dir="rtl" markdown="1">

- **1** — نوعان من الفحوص: **حيّة** (كل إطار أثناء التكرار ← رسالة فورية) و**نهاية التكرار**.
- **2–7** — ‏numpy وأجزاء التطبيق التي يحتاجها.

### الأسطر 10–17 — قياسات الجذع

</div>

```python
# ---- metrics: each returns a number (or None when it cannot be measured) ----

def _trunk_tilt(xy, side, base):
    return trunk_tilt(xy, side)


def _trunk_tilt_change(xy, side, base):
    return abs(trunk_tilt(xy, side) - trunk_tilt(base, side))
```

<div dir="rtl" markdown="1">

- كل دالة قياس تأخذ النقاط الحالية `xy` والجهة `side` و `base` = النقاط عند **بداية التكرار**،
  وتعيد رقمًا (أو `None`).
- **12–13** — `_trunk_tilt`: الميل المطلق (تستخدمه السكوات: الصدر للأمام).
- **16–17** — `_trunk_tilt_change`: الميل **مقارنة ببداية التكرار** (الميل الجانبي، تأرجح الجسم).
  المقارنة بالبداية تزيل وقفة الشخص الطبيعية.

### الأسطر 20–27 — `_shoulder_elevation` (رفع الكتف)

</div>

```python
def _shoulder_elevation(xy, side, base):
    """How much the shoulder moved up toward the ear since the rep started (0.3 = 30% closer)."""
    ear, sh = idx("ear", side), idx("shoulder", side)
    gap_now = xy[sh][1] - xy[ear][1]
    gap_base = base[sh][1] - base[ear][1]
    if gap_base < 5:  # ear not clearly above the shoulder: cannot judge
        return None
    return (gap_base - gap_now) / gap_base
```

<div dir="rtl" markdown="1">

- **22** — نقطتا الأذن والكتف لتلك الجهة.
- **23–24** — الفجوة العمودية من الكتف إلى الأذن الآن وعند البداية (y تزيد للأسفل، لذا y الكتف − y الأذن
  موجبة عندما تكون الأذن أعلى).
- **25–26** — إن لم تكن الأذن أعلى من الكتف بوضوح (فجوة < 5 بكسل) لا نستطيع الحكم ← `None`.
- **27** — كم تقلصت الفجوة كنسبة. ‏0.35 = الكتف ارتفع 35% من المسافة إلى الأذن.

### الأسطر 30–33 — `_upper_arm_drift`

</div>

```python
def _upper_arm_drift(xy, side, base):
    """How much the upper arm moved away from its starting position (degrees)."""
    pts = [idx(j, side) for j in ("hip", "shoulder", "elbow")]
    return abs(joint_angle(*xy[pts]) - joint_angle(*base[pts]))
```

<div dir="rtl" markdown="1">

- **32** — النقاط: الورك، الكتف، المرفق.
- **33** — زاوية الكتف الآن ناقص زاويته عند البداية. ‏`*xy[pts]` تمرر النقاط الثلاث كثلاثة وسائط.
  في ثني المرفق يجب أن تبقى الذراع العلوية ثابتة.

### الأسطر 36–41 — `METRICS`: الاسم ← الدالة

</div>

```python
METRICS = {
    "trunk_tilt": _trunk_tilt,
    "trunk_tilt_change": _trunk_tilt_change,
    "shoulder_elevation": _shoulder_elevation,
    "upper_arm_drift": _upper_arm_drift,
}
```

<div dir="rtl" markdown="1">

- **36–41** — ملف JSON يقول `"metric": "trunk_tilt"`؛ وهذا القاموس يجد الدالة من ذلك النص.
  إضافة قياس جديد = اكتب الدالة + أضف سطرًا هنا.

### الأسطر 44–59 — `RepJudge`: التجهيز وبداية التكرار

</div>

```python
class RepJudge:
    """Collects measurements during one rep and decides which errors happened."""

    def __init__(self, exercise: Exercise):
        self.ex = exercise
        self.live_rules = [e for e in exercise.errors if e.type == "metric_max"]
        for e in self.live_rules:
            if e.metric not in METRICS:
                raise ValueError(f"unknown metric '{e.metric}' in {exercise.id}")
        self.start(None, "left")

    def start(self, xy, side: str):
        self.baseline = None if xy is None else np.array(xy, copy=True)
        self.side = side
        self.maxima: dict = {}
        self.flagged: set = set()
```

<div dir="rtl" markdown="1">

- **49** — احتفظ بالقواعد الحية فقط (`metric_max`).
- **50–52** — توقّف فورًا إن ذكر ملف JSON قياسًا غير موجود.
- **53** — ابدأ فارغًا.
- **55–59** — `start()` تُستدعى عند بدء التكرار: انسخ النقاط كـ **خط أساس**، وتذكّر الجهة، وامسح القيم
  القصوى ومجموعة الأخطاء المُعلنة في هذا التكرار.

### الأسطر 61–74 — `update()`: الفحوص الحية في كل إطار

</div>

```python
    def update(self, xy) -> list:
        """Call every frame during a rep. Returns errors that just appeared (for instant feedback)."""
        fired = []
        if self.baseline is None:
            return fired
        for rule in self.live_rules:
            value = METRICS[rule.metric](xy, self.side, self.baseline)
            if value is None or np.isnan(value):
                continue
            self.maxima[rule.metric] = max(self.maxima.get(rule.metric, value), value)
            if value > rule.threshold and rule.id not in self.flagged:
                self.flagged.add(rule.id)
                fired.append(rule)
        return fired
```

<div dir="rtl" markdown="1">

- **64–65** — لم يبدأ تكرار ← لا شيء نفحصه.
- **66–67** — احسب كل قياس حيّ.
- **68–69** — لا يمكن القياس الآن (`None` أو `nan`) ← تخطَّ.
- **70** — تذكّر أكبر قيمة رأيناها في هذا التكرار.
- **71–73** — فوق الحد ولم يُعلن بعد في هذا التكرار ← علّمه وأضفه إلى `fired`
  (كل خطأ يُعلن **مرة واحدة** في التكرار، وليس في كل إطار).
- **74** — الأخطاء التي ظهرت **للتو**، للرسالة الفورية.

### الأسطر 76–85 — `finish()`: فحوص نهاية التكرار

</div>

```python
    def finish(self, rep: RepStats) -> list:
        """Call when a rep ends. Returns all errors of the rep, most important first."""
        errors = [r for r in self.ex.errors if r.id in self.flagged]
        s = self.ex.sign
        for rule in self.ex.errors:
            if rule.type == "rom" and s * rep.peak_angle < s * self.ex.target_angle - self.ex.rom_tolerance:
                errors.append(rule)
            elif rule.type == "too_fast" and rep.duration < rule.min_seconds:
                errors.append(rule)
        return sorted(errors, key=lambda r: -r.weight)
```

<div dir="rtl" markdown="1">

- **78** — ابدأ بالأخطاء الحية التي عُلّمت أثناء التكرار.
- **81–82** — قاعدة `rom`: القمة لم تصل إلى الهدف ناقص التسامح (مع `sign` لتعمل في الاتجاهين).
  سكوات: القمة 125° ← ‏−125 < ‏−100 − 10 = ‏−110 ← خطأ.
- **83–84** — قاعدة `too_fast`: المدة أقصر من `min_seconds` للقاعدة.
- **85** — رتّب حسب الوزن، الأهم أولًا (`key=lambda r: -r.weight` = الأكبر وزنًا أولًا).

### الأسطر 88–91 — `rep_score()`

</div>

```python
def rep_score(exercise: Exercise, errors: list) -> float:
    """Penalty score (from the MyoMechanix idea): 100 minus the weight of the errors found."""
    lost = sum(e.weight for e in errors)
    return round(100.0 * (1 - lost / exercise.total_weight), 1)
```

<div dir="rtl" markdown="1">

- **90** — مجموع أوزان الأخطاء الموجودة.
- **91** — التقييم = ‏100 × (1 − المفقود / مجموع الأوزان)، مقرّبًا لرقم عشري واحد.

> **فكرة أساسية — تقييم بالخصم.** أوزان السكوات: المدى 10، الجذع 8، الإيقاع 4 ← المجموع 22.
> تكرار فيه `trunk_lean` فقط ← ‏100 × (1 − 8/22) = **‏63.6**. بدون أخطاء ← **‏100**. الثلاثة معًا ← **‏0**.

---

## ‏`pt_demo/session.py` — النتائج وتقرير الجلسة

**الملف:** [`prototype/pt_demo/session.py`](../../../prototype/pt_demo/session.py) — 94 سطرًا

### الأسطر 1–11

</div>

```python
"""Per-rep results, the session score, and the saved session report."""
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .counter import RepStats
from .exercise import Exercise
from .rules import rep_score
```

<div dir="rtl" markdown="1">

- **2–5** — `json` (حفظ التقرير)، `time` (التواريخ)، أدوات dataclass (‏`asdict` تحوّل dataclass إلى قاموس)، `Path`.
  **7** — ‏numpy. **9–11** — أجزاء التطبيق.

### الأسطر 14–26 — `RepResult`: تكرار منتهٍ

</div>

```python
@dataclass
class RepResult:
    number: int
    start_angle: float
    peak_angle: float
    rom: float
    duration_s: float
    errors: list = field(default_factory=list)
    score: float = 100.0

    @property
    def correct(self) -> bool:
        return not self.errors
```

<div dir="rtl" markdown="1">

- **16–22** — الرقم، زاوية البداية، زاوية القمة، المدى، المدة، أرقام الأخطاء، والتقييم.
- **24–26** — `correct` = لا أخطاء (`not []` صحيحة).

### الأسطر 29–47 — `Session` و `add()`

</div>

```python
class Session:
    def __init__(self, exercise: Exercise, side: str = ""):
        self.ex = exercise
        self.side = side
        self.reps: list = []
        self.started = time.time()

    def add(self, rep: RepStats, errors: list) -> RepResult:
        result = RepResult(
            number=len(self.reps) + 1,
            start_angle=round(rep.start_angle, 1),
            peak_angle=round(rep.peak_angle, 1),
            rom=round(rep.rom, 1),
            duration_s=round(rep.duration, 2),
            errors=[e.id for e in errors],
            score=rep_score(self.ex, errors),
        )
        self.reps.append(result)
        return result
```

<div dir="rtl" markdown="1">

- **30–34** — التمرين، الجهة، قائمة التكرارات، وقت البدء (`time.time()` = الثواني منذ 1970).
- **36–47** — `add()` تحوّل `RepStats` من العدّاد + الأخطاء إلى `RepResult` مقرّب مع تقييمه، وتحفظه وتعيده.

### الأسطر 49–51 — `correct_count`

</div>

```python
    @property
    def correct_count(self) -> int:
        return sum(r.correct for r in self.reps)
```

<div dir="rtl" markdown="1">

- **51** — `sum` على True/False يعدّ قيم True ‏(True = 1).

### الأسطر 53–68 — `summary()`: الأجزاء الأربعة لتقييم الجلسة

</div>

```python
    def summary(self) -> dict:
        n = len(self.reps)
        if n == 0:
            return {"exercise": self.ex.id, "reps": 0}
        rom_achievement = float(np.mean([min(1.0, r.rom / self.ex.target_rom) for r in self.reps]))
        correct_ratio = self.correct_count / n
        durations = np.array([r.duration_s for r in self.reps])
        tempo = float(np.clip(1 - durations.std() / durations.mean(), 0, 1)) if n > 1 else 1.0
        live_ids = {e.id for e in self.ex.errors if e.type == "metric_max"}
        stability = sum(not (set(r.errors) & live_ids) for r in self.reps) / n
        score = 100 * (0.35 * rom_achievement + 0.35 * correct_ratio + 0.15 * tempo + 0.15 * stability)
        best = max(self.reps, key=lambda r: r.rom)
        error_counts: dict = {}
        for r in self.reps:
            for e in r.errors:
                error_counts[e] = error_counts.get(e, 0) + 1
```

<div dir="rtl" markdown="1">

- **55–56** — لا تكرارات ← ملخص صغير.
- **57** — **تحقيق المدى**: لكل تكرار مداه ÷ المدى المستهدف (بحد أقصى 1)، ثم المتوسط.
- **58** — **نسبة الصحيح**: التكرارات الصحيحة ÷ كل التكرارات.
- **59–60** — **ثبات الإيقاع**: ‏1 − (الانحراف المعياري ÷ المتوسط) للمدد. تكرارات بطول متساوٍ ← 1؛
  غير متساوية جدًا ← قرب 0. ومع تكرار واحد = 1.
- **61–62** — **الثبات**: نسبة التكرارات بدون أي خطأ **حيّ** (ميل، رفع كتف، انحراف ذراع، تأرجح).
  ‏`set(r.errors) & live_ids` = الأخطاء الموجودة في المجموعتين.
- **63** — تقييم الجلسة الموزون: ‏35% المدى + 35% الصحيح + 15% الإيقاع + 15% الثبات.
- **64** — التكرار ذو أكبر مدى.
- **65–68** — عُدّ كم مرة حدث كل خطأ.

> **مثال.** ‏5 تكرارات سكوات، تحقيق المدى 0.9، ‏3 من 5 صحيحة (0.6)، الإيقاع 0.85، الثبات 0.8 ←
> ‏100 × (0.35×0.9 + 0.35×0.6 + 0.15×0.85 + 0.15×0.8) = **‏77.3**.

### الأسطر 69–87 — قاموس الملخص

</div>

```python
        return {
            "exercise": self.ex.id,
            "side": self.side,
            "duration_s": round(time.time() - self.started, 1),
            "reps": n,
            "correct": self.correct_count,
            "incorrect": n - self.correct_count,
            "best_rom_deg": best.rom,
            "best_peak_angle_deg": best.peak_angle,
            "target_angle_deg": self.ex.target_angle,
            "errors": error_counts,
            "parts": {
                "rom_achievement": round(rom_achievement, 3),
                "correct_ratio": round(correct_ratio, 3),
                "tempo_consistency": round(tempo, 3),
                "stability": round(stability, 3),
            },
            "session_score": round(score, 1),
        }
```

<div dir="rtl" markdown="1">

- **69–87** — كل شيء في قاموس واحد: التمرين، الجهة، مدة الجلسة، الأعداد، أفضل مدى وقمة، الهدف،
  أعداد الأخطاء، الأجزاء الأربعة (مقرّبة لثلاثة أرقام عشرية) وتقييم الجلسة.

### الأسطر 89–94 — `save()`: كتابة تقرير JSON

</div>

```python
    def save(self, folder: Path) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"session_{self.ex.id}_{time.strftime('%Y%m%d_%H%M%S')}.json"
        data = {"summary": self.summary(), "reps": [asdict(r) for r in self.reps]}
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path
```

<div dir="rtl" markdown="1">

- **90** — أنشئ المجلد (`parents=True` تنشئ المجلدات الأب الناقصة أيضًا).
- **91** — اسم الملف بالتاريخ والوقت، مثل `session_squat_20261006_201530.json`.
- **92** — الملخص + كل تكرار (`asdict`).
- **93** — اكتبه بمسافات بادئة مرتبة؛ و `ensure_ascii=False` تبقي العربية مقروءة.

---

## ‏`pt_demo/tracker.py` — يجمع كل شيء لإطار واحد

**الملف:** [`prototype/pt_demo/tracker.py`](../../../prototype/pt_demo/tracker.py) — 135 سطرًا

### الأسطر 1–20 — التوثيق والاستيراد وإعدادان

</div>

```python
"""
ExerciseTracker: everything between the pose model and the screen.

pose landmarks -> smoothing -> side choice -> joint angle -> rep counter -> error rules -> results
It has no camera or drawing code, so it can be tested with synthetic poses (see tests/).
"""
from dataclasses import dataclass, field

import numpy as np

from .counter import ACTIVE, RepCounter
from .exercise import Exercise
from .filters import OneEuroFilter
from .geometry import joint_angle
from .landmarks import idx
from .rules import RepJudge
from .session import RepResult, Session

VISIBLE = 0.5            # landmarks below this visibility are not trusted
MISSING_GRACE_S = 1.0    # how long key joints may be hidden before we warn the patient
```

<div dir="rtl" markdown="1">

- **1–6** — سلسلة الخطوات؛ لا كود كاميرا أو رسم هنا، فتستطيع الاختبارات إدخال وضعيات مصنوعة.
- **7–17** — الاستيراد.
- **19** — النقاط بدرجة ظهور أقل من 0.5 لا نثق بها.
- **20** — يمكن أن تختفي المفاصل المهمة ثانية واحدة قبل أن ننبّه المريض (الاختفاء القصير طبيعي).

### الأسطر 23–34 — `FrameResult`: ما ينتجه إطار واحد

</div>

```python
@dataclass
class FrameResult:
    xy: np.ndarray | None = None
    vis: np.ndarray | None = None
    visible: bool = False
    side: str = "left"
    angle: float | None = None
    state: str = "REST"
    count: int = 0
    live_errors: set = field(default_factory=set)
    messages: list = field(default_factory=list)   # (priority, kind, text) candidates for the feedback manager
    rep: RepResult | None = None
```

<div dir="rtl" markdown="1">

- **25–34** — النقاط، درجة الظهور، هل المفاصل المطلوبة ظاهرة، الجهة، الزاوية، حالة العدّاد وعدده،
  الأخطاء الحية، الرسائل المرشحة `(priority, kind, text)`، والتكرار المنتهي (فقط في الإطار الذي ينتهي فيه).

### الأسطر 37–55 — `SidePicker`: أي جهة نقيس

</div>

```python
class SidePicker:
    """Picks the body side the camera sees best, and avoids flipping back and forth."""

    def __init__(self, joints: list, fixed: str = "auto"):
        self.joints = joints
        self.fixed = fixed
        self.score = {"left": 0.0, "right": 0.0}
        self.side = "left" if fixed == "auto" else fixed

    def update(self, vis: np.ndarray) -> str:
        if self.fixed != "auto":
            return self.fixed
        for s in ("left", "right"):
            v = float(np.mean([vis[idx(j, s)] for j in self.joints]))
            self.score[s] = 0.9 * self.score[s] + 0.1 * v
        other = "right" if self.side == "left" else "left"
        if self.score[other] > self.score[self.side] + 0.15:
            self.side = other
        return self.side
```

<div dir="rtl" markdown="1">

- **40–44** — مفاصل التمرين، جهة ثابتة (أو `auto`)، تقييم متحرك لكل جهة، الجهة الحالية.
- **47–48** — جهة فرضها المستخدم ← دائمًا تلك الجهة.
- **49–51** — تقييم كل جهة = متوسط درجة ظهور مفاصلها بعد التنعيم (90% قديم + 10% جديد).
- **52–54** — بدّل فقط إن كانت الجهة الأخرى أفضل بوضوح (+0.15). بدون هذا الهامش قد تتقلب الجهة ذهابًا
  وإيابًا عندما تتشابه الجهتان.
- **55** — أعد الجهة المختارة.

### الأسطر 58–78 — إنشاء المتتبّع، التصفير، التنعيم

</div>

```python
class ExerciseTracker:
    def __init__(self, exercise: Exercise, side: str = "auto", lang: str = "en", smooth: bool = True):
        self.ex = exercise
        self.lang = lang
        self.filter = OneEuroFilter() if smooth else None
        self.sides = SidePicker(list(exercise.angle_points), side)
        self.counter = RepCounter(exercise.direction, exercise.enter_angle, exercise.exit_angle,
                                  exercise.min_rep_seconds)
        self.judge = RepJudge(exercise)
        self.session = Session(exercise)
        self._missing_since = None
        self._correct_streak = 0

    def reset(self):
        self.counter.reset()
        self.session = Session(self.ex, self.sides.side)
        self._correct_streak = 0

    def _smooth(self, xy, t):
        xy = np.array(xy, dtype=float)
        return self.filter(xy, t) if self.filter is not None else xy
```

<div dir="rtl" markdown="1">

- **59–69** — التمرين، اللغة، مرشّح One-Euro (إلا إن أُطفئ)، مختار الجهة، العدّاد (بخطوط التمرين)،
  الحَكَم، جلسة جديدة، "مفقود منذ"، وسلسلة التكرارات الصحيحة المتتالية.
- **71–74** — `reset()`: حالة عدّاد جديدة وجلسة جديدة (مع الإبقاء على الجهة).
- **76–78** — `_smooth()`: نعّم النقاط إن كان المرشّح مفعّلًا.

### الأسطر 80–97 — `process()`: الخطوات الأولى

</div>

```python
    def process(self, xy, vis, t: float) -> FrameResult:
        """Process one frame. `xy` is (33, 2) pixels or None when no person was found."""
        res = FrameResult(side=self.sides.side, state=self.counter.state, count=self.counter.count,
                          live_errors=set(self.judge.flagged) if self.counter.state == ACTIVE else set())
        if xy is None:
            return self._missing(res, t)

        vis = np.asarray(vis, dtype=float)
        side = self.sides.update(vis)
        self.session.side = side
        xy = self._smooth(xy, t)
        res.xy, res.vis, res.side = xy, vis, side

        needed = [idx(j, side) for j in self.ex.required]
        if np.min(vis[needed]) < VISIBLE:
            return self._missing(res, t)
        self._missing_since = None
        res.visible = True
```

<div dir="rtl" markdown="1">

- **82–83** — جهّز النتيجة بالجهة/الحالة/العدد الحالي؛ واعرض الأخطاء المعلَّمة فقط أثناء تكرار نشط.
- **84–85** — لا شخص ← تعامل مع "مفقود".
- **87–89** — اختر الجهة من درجة الظهور؛ واحفظها في الجلسة.
- **90–91** — نعّم النقاط؛ واحفظها في النتيجة.
- **93–95** — إن كان أحد المفاصل المطلوبة غير ظاهر بما يكفي ← "مفقود".
- **96–97** — ظاهر مجددًا ← امسح مؤقت الفقدان.

### الأسطر 99–109 — الزاوية، العدّاد، الأخطاء الحية

</div>

```python
        a, b, c = (xy[idx(j, side)] for j in self.ex.angle_points)
        angle = joint_angle(a, b, c)
        res.angle = angle
        event = self.counter.update(angle, t)

        if event and event.kind == "started":
            self.judge.start(xy, side)
        if self.counter.state == ACTIVE:
            for rule in self.judge.update(xy):
                res.messages.append((rule.weight, "error", rule.text(self.lang)))
            res.live_errors = set(self.judge.flagged)
```

<div dir="rtl" markdown="1">

- **99** — النقاط الثلاث للزاوية لهذه الجهة (مولّد يُفكّ إلى a و b و c).
- **100–101** — الزاوية (geometry.py).
- **102** — أعطها للعدّاد؛ وربما يعود حدث.
- **104–105** — بدأ تكرار ← الحَكَم يأخذ الوضعية الحالية كخط أساس.
- **106–109** — أثناء التكرار ← الفحوص الحية؛ كل خطأ جديد يصبح رسالة **أولويتها وزنه**؛ وحدّث الأخطاء الحية.

### الأسطر 111–128 — انتهى تكرار للتو

</div>

```python
        if event and event.kind == "completed":
            errors = self.judge.finish(event.rep)
            res.rep = self.session.add(event.rep, errors)
            if errors:
                self._correct_streak = 0
                top = errors[0]
                if top.id not in self.judge.flagged:   # live errors were already announced
                    res.messages.append((top.weight, "error", top.text(self.lang)))
            else:
                self._correct_streak += 1
                if self._correct_streak % 3 == 0:
                    res.messages.append((0, "good", "Great, keep going!" if self.lang == "en" else "رائع، استمر!"))
                else:
                    res.messages.append((0, "good", "Good rep!" if self.lang == "en" else "تكرار ممتاز!"))
            res.live_errors = set(r.id for r in errors)

        res.state, res.count = self.counter.state, self.counter.count
        return res
```

<div dir="rtl" markdown="1">

- **112–113** — قائمة الأخطاء النهائية؛ واحفظ التكرار في الجلسة (مع تقييمه).
- **114–118** — توجد أخطاء ← صفّر السلسلة؛ وقل الخطأ الأهم **إلا** إن كان خطأً حيًّا أُعلن أثناء التكرار.
- **119–124** — لا أخطاء ← زِد السلسلة؛ كل تكرار صحيح ثالث "Great, keep going!" وإلا "Good rep!"
  (الأولوية 0 = الأدنى؛ ونص عربي إن لم تكن `lang` إنجليزية).
- **125** — أخطاء التكرار (يصبح الهيكل أحمر إن وُجدت).
- **127–128** — انسخ حالة العدّاد وعدده؛ وأعد النتيجة.

### الأسطر 130–135 — `_missing()`

</div>

```python
    def _missing(self, res: FrameResult, t: float) -> FrameResult:
        if self._missing_since is None:
            self._missing_since = t
        if t - self._missing_since > MISSING_GRACE_S:
            res.messages.append((1, "info", "Make sure your whole body is visible."))
        return res
```

<div dir="rtl" markdown="1">

- **131–132** — تذكّر متى اختفت المفاصل أول مرة.
- **133–134** — مفقودة لأكثر من ثانية ← اطلب من المريض إظهار جسمه كاملًا.

---

## ‏`pt_demo/feedback.py` — رسالة واحدة في كل مرة (وصوت)

**الملف:** [`prototype/pt_demo/feedback.py`](../../../prototype/pt_demo/feedback.py) — 69 سطرًا

### الأسطر 1–8 — إعدادات التوقيت

</div>

```python
"""Feedback manager: one message at a time, most important first, with a cool-down. Optional voice."""
import subprocess
import sys

COOLDOWN_S = 2.5        # a message stays at least this long unless something more important comes
SHOW_S = 2.5            # how long a message stays on screen
REPEAT_GAP_S = 6.0      # the same sentence is not repeated within 6 seconds
PENDING_MAX_S = 2.0     # a waiting message is dropped if it could not be shown within 2 seconds
```

<div dir="rtl" markdown="1">

- **2–3** — `subprocess` (تشغيل PowerShell للصوت)، `sys` (أي نظام).
- **5** — الرسالة المعروضة تبقى 2.5 ثانية على الأقل إلا إن جاءت أهم منها.
- **6** — الرسالة تبقى على الشاشة 2.5 ثانية.
- **7** — نفس الجملة لا تُكرَّر خلال 6 ثوانٍ (إلحاح).
- **8** — رسالة منتظرة أقدم من ثانيتين تُحذف (ستكون قديمة).

### الأسطر 11–27 — `Speaker`: صوت Windows

</div>

```python
class Speaker:
    """Speaks English text with the Windows built-in voice (System.Speech) without blocking the video."""

    def __init__(self):
        self.enabled = sys.platform == "win32"
        self._proc = None

    def say(self, text: str):
        if not self.enabled or (self._proc is not None and self._proc.poll() is None):
            return  # still speaking the previous message
        safe = text.replace("'", "''")
        cmd = ("Add-Type -AssemblyName System.Speech; "
               "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 1; "
               f"$s.Speak('{safe}')")
        self._proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", cmd],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
```

<div dir="rtl" markdown="1">

- **15** — على Windows فقط. **16** — عملية النطق الجارية، إن وُجدت.
- **19–20** — لا تبدأ جملة جديدة ما دامت السابقة تُنطق (`poll()` تعيد `None` أثناء عمل العملية).
- **21** — ضاعف علامات `'` حتى لا تكسر جملة مثل "Don't swing" أمر PowerShell.
- **22–24** — أمر PowerShell: حمّل مكتبة النطق، أنشئ صوتًا، انطق النص.
- **25–27** — شغّل PowerShell **في الخلفية** (`Popen` لا تنتظر)، وأخفِ مخرجاتها ونافذتها، فلا يتجمد الفيديو أبدًا أثناء النطق.

### الأسطر 30–43 — `Feedback`: الحالة

</div>

```python
class Feedback:
    """
    Call offer() every frame with the new candidate messages: (priority, kind, text).
    - During the cool-down only a MORE important message can replace the one on screen.
    - Otherwise the best candidate waits (up to 2 s) and is shown when the cool-down ends.
    """

    def __init__(self, voice: bool = False):
        self.voice = voice
        self.speaker = Speaker()
        self.text, self.kind, self.priority = "", "info", -1
        self._shown_at = -1e9
        self._pending = None          # ((priority, kind, text), time offered)
        self._history: dict = {}
```

<div dir="rtl" markdown="1">

- **31–35** — القواعد بالكلمات.
- **38–39** — الصوت مفعّل أم لا، والناطق.
- **40** — الرسالة على الشاشة ونوعها وأولويتها (لا شيء بعد: ‏−1).
- **41** — متى عُرضت (منذ زمن بعيد).
- **42** — الرسالة المنتظرة ومتى عُرضت للاختيار.
- **43** — متى عُرضت كل جملة آخر مرة (لفجوة التكرار).

### الأسطر 45–64 — `offer()`: اختيار ما يُعرض

</div>

```python
    def offer(self, candidates: list, now: float):
        if candidates:
            best = max(candidates, key=lambda c: c[0])
            if self._pending is None or best[0] > self._pending[0][0]:
                self._pending = (best, now)
        if self._pending is None:
            return
        (priority, kind, text), since = self._pending
        if now - since > PENDING_MAX_S:
            self._pending = None
            return
        if now - self._shown_at < COOLDOWN_S and priority <= self.priority:
            return  # wait: what is on screen is at least as important
        self._pending = None
        if now - self._history.get(text, -1e9) < REPEAT_GAP_S:
            return
        self.text, self.kind, self.priority, self._shown_at = text, kind, priority, now
        self._history[text] = now
        if self.voice:
            self.speaker.say(text)
```

<div dir="rtl" markdown="1">

- **46–49** — خذ أهم مرشح جديد؛ ويصبح المنتظَر إن لم يكن هناك منتظِر أو كان أهم منه.
- **50–51** — لا شيء منتظر ← لا شيء نفعله.
- **52** — فكّ الرسالة المنتظرة.
- **53–55** — انتظرت أكثر من ثانيتين ← احذفها.
- **56–57** — أثناء فترة التهدئة، الرسالة **غير الأهم** من المعروضة تنتظر.
- **58** — ستُعالج الآن: أزلها من مكان الانتظار.
- **59–60** — نفس الجملة عُرضت قبل أقل من 6 ثوانٍ ← تخطَّ.
- **61–62** — اعرضها: النص، النوع، الأولوية، الوقت؛ وتذكّرها في السجل.
- **63–64** — انطقها إن كان الصوت مفعّلًا.

### الأسطر 66–69 — `current()`

</div>

```python
    def current(self, now: float):
        if now - self._shown_at <= SHOW_S:
            return self.text, self.kind
        return None, None
```

<div dir="rtl" markdown="1">

- **67–69** — الرسالة إن عُرضت قبل أقل من 2.5 ثانية، وإلا لا شيء (يختفي الشريط).

> **مثال (الاختبار):** عند t=0 تُعرض "Good rep!" (الأولوية 0). عند t=1 تأتي "Keep your chest up." (الأولوية 8)
> ← أهم ← تحل محلها فورًا. عند t=2 تأتي "Great, keep going!" (0) ← تنتظر. عند t=3.6 تنتهي التهدئة ←
> تظهر الرسالة المنتظرة. عند t=7 نفس الجملة مرة أخرى ← لا تُكرر (فجوة 6 ثوانٍ).

---

## الخلاصة
- التمارين بيانات (JSON): نقاط الزاوية، الاتجاه، زوايا الراحة/الدخول/الخروج/الهدف، والأخطاء بأوزانها.
- ‏`sign` (‏+1/‏−1) يجعل كودًا واحدًا يعمل للتمارين التي تكبر فيها الزاوية أو تصغر.
- خطّا الحد (hysteresis) يمنعان الاهتزاز من صنع تكرارات وهمية؛ ويبدأ التكرار من آخر لحظة راحة.
- الأخطاء: حية (`metric_max`، مرة لكل تكرار) ونهاية التكرار (`rom` و `too_fast`)؛ التقييم = ‏100 × (1 − الوزن المفقود / المجموع).
- الرسائل تُعرض واحدة في كل مرة: أولوية، تهدئة، طابور انتظار، ولا تكرار خلال 6 ثوانٍ.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
