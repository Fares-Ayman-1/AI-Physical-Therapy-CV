<div dir="rtl" markdown="1">

# ‏00 — ابدأ هنا: الصورة الكاملة وأساسيات Python اللازمة

## ‏1. ما الذي بنيناه حتى الآن

في المشروع **ثلاثة أجزاء من الكود**، ولا يعتمد أيٌّ منها على الآخر حتى الآن:

</div>

```
PART A  The demo app (prototype/)                 runs NOW on a webcam
        camera -> MediaPipe -> 33 body points -> joint angle -> rep counter
               -> error rules -> feedback on screen + voice -> session report

PART B  The download script (data/download_data.py)
        internet -> data/01_UI-PRMD ... data/09_FitAQA   (archives/ + raw/)

PART C  The data pipeline (data_pipeline/)         prepares data to TRAIN models later
        data/*/raw  --phase 1 READ-->  data/interim/1_read/    (one common Recording format)
                    --phase 2 MAP--->  data/interim/2_mapped/  (13 joints, one set of axes)
                    --phase 3 CLEAN->  data/interim/3_clean/   (30 fps, cleaned, 2D views like the app)
                    --phase 4 CUT--->  data/interim/4_reps/    (one repetition per recording)
                    --phase 5 LABELS>  data/interim/5_labels/  (one label table: scope, source, status)
                    --phase 6 FEAT-->  data/interim/6_features/ (the app's angles per frame + summaries)
                    --phase 7 SPLIT->  data/interim/7_split/    (train / test by person, folds)
                    --(next) ...--> ML models --> back into PART A
```

<div dir="rtl" markdown="1">

- **الجزء A** يعمل بدون تعلّم آلي: قواعد مكتوبة يدويًا
  (مثال: "إذا لم تنزل زاوية الركبة تحت 110°، فالسكوات ليس عميقًا بما يكفي").
- **الجزء C** يجهّز آلاف التمارين المسجّلة حتى نستطيع لاحقًا **تدريب** نموذج يحل محل هذه القواعد اليدوية أو يحسّنها.
- الهيكل المشترك في الجزء C (‏13 مفصلًا بترتيب MediaPipe) اخترناه بحيث يمكن تركيب النموذج المدرَّب داخل الجزء A مباشرة.

## ‏2. أي صفحة تشرح أي ملف

| الصفحة | الملفات |
|---|---|
| 01 | `prototype/run_demo.py`, `download_model.py`, `pt_demo/landmarks.py`, `geometry.py`, `filters.py`, `pose.py`, `app.py`, `overlay.py` |
| 02 | `pt_demo/exercise.py`, `counter.py`, `rules.py`, `session.py`, `tracker.py`, `feedback.py`, `exercises/*.json` |
| 03 | `prototype/tests/test_logic.py` |
| 04 | `data/download_data.py` |
| 05 | `data_pipeline/__init__.py`, `skeletons.py`, `recording.py`, `read.py`, `report.py`, `precache.py`, `readers/__init__.py`, `readers/common.py` |
| 06 | `data_pipeline/readers/uiprmd.py`, `irds.py`, `execheck.py`, `kimore.py` |
| 07 | `data_pipeline/readers/video_pose.py`, `keraal.py`, `mobiphysio.py`, `qevd.py` |
| 08 | `data_pipeline/map.py` |
| 09 | `data_pipeline/clean.py` |
| 10 | `data_pipeline/cut_reps.py` |
| 11 | `data_pipeline/labels.py` |
| 12 | `data_pipeline/features.py` |
| 13 | `data_pipeline/split.py` |
| 14 | `data_pipeline/tests/test_readers.py`, `tests/test_map.py`, `tests/test_clean.py`, `tests/test_cut_reps.py`, `tests/test_labels.py`, `tests/test_features.py`, `tests/test_split.py` |

## ‏3. كيف تقرأ هذه الصفحات

كل ملف كود مقسَّم إلى أجزاء صغيرة. لكل جزء تجد:

1. عنوانًا **"الأسطر a–b — ماذا يفعل هذا الجزء"**،
2. الكود كما هو في الملف تمامًا (من السطر a إلى b)،
3. نقاطًا: **a** أو **a–b** ← ماذا يفعل هذا السطر و**لماذا**.

افتح ملف الكود بجانب الصفحة (الرابط تحت عنوان كل ملف) وتابع سطرًا بسطر.
الأسطر البسيطة (الاستيراد `import`، الأسطر الفارغة، قوس الإغلاق) نشرحها معًا.

## ‏4. ما تحتاجه من Python (مقدمة قصيرة)

كل ما يلي مستخدم مرات كثيرة في المشروع. اقرأه مرة واحدة؛ الصفحات التالية ترجع إليه.

### ‏4.1 الاستيراد `import`

</div>

```python
import numpy as np                      # استخدم مكتبة numpy باسم مختصر np
from pathlib import Path                # خذ Path فقط من مكتبة pathlib
from .geometry import joint_angle       # النقطة . = من ملف في نفس المجلد
from ..recording import Recording       # النقطتان .. = من المجلد الأعلى بمستوى واحد
```

<div dir="rtl" markdown="1">

### ‏4.2 الدوال والقيم الافتراضية وتلميحات الأنواع

</div>

```python
def joint_angle(a, b, c) -> float:      # ‎-> float‎ تخبر القارئ فقط بنوع الناتج
    ...
def read(limit: int | None = None):     # ‎limit‎ عدد صحيح أو None، والافتراضي None
    ...
```

<div dir="rtl" markdown="1">

تلميحات الأنواع (`: int` و `-> float`) لا تفعل شيئًا أثناء تشغيل البرنامج. هي ملاحظات للبشر وللمحرّر.
`int | None` تعني "عدد صحيح، أو لا شيء".

### ‏4.3 `@dataclass` — كلاس معظمه بيانات

</div>

```python
from dataclasses import dataclass, field

@dataclass
class RepStats:
    start_t: float                      # حقل بدون قيمة افتراضية: يجب إعطاؤه
    peak_angle: float = 0.0             # حقل له قيمة افتراضية
    errors: list = field(default_factory=list)   # قائمة فارغة جديدة لكل كائن
```

<div dir="rtl" markdown="1">

‏Python تكتب الدالة `__init__` بدلًا منا: `RepStats(start_t=1.5)` تعمل مباشرة.
نحتاج `field(default_factory=list)` لأن `= []` ستجعل **كل** الكائنات تتشارك قائمة واحدة (خطأ مشهور).

### ‏4.4 `@property`

</div>

```python
@property
def duration(self):
    return self.end_t - self.start_t
```

<div dir="rtl" markdown="1">

تسمح بكتابة `rep.duration` (بدون أقواس) مع أنها تُحسب في كل مرة.

### ‏4.5 مصفوفات numpy وشكلها (shape)
خط البيانات يحفظ تسجيل الهيكل العظمي كمصفوفة ثلاثية الأبعاد:

</div>

```
joints.shape == (frames, joints, 3)      e.g. (300, 13, 3)
joints[10]          -> frame 10: 13 joints x (x, y, z)
joints[:, 4]        -> joint 4 in ALL frames: (300, 3)
joints[:, 4, 1]     -> the y of joint 4 in all frames: (300,)
joints[..., 0]      -> "..." = all the dimensions before: every x
```

<div dir="rtl" markdown="1">

دوال مفيدة: `np.nan` (قيمة "مفقودة")، `np.isnan`، `np.nanmean` و `np.nanstd` (تتجاهل القيم المفقودة)،
`np.linalg.norm` (طول المتجه)، `np.degrees`، `np.arccos`، `reshape` (نفس الأرقام بشكل جديد)،
`astype(np.float32)` (تغيير نوع الرقم لتوفير الذاكرة).

**البث (Broadcasting):** `joints * np.array([1, -1, -1])` تضرب x كل نقطة في 1 و y في ‎-1 و z في ‎-1 —
numpy تكرر المصفوفة الصغيرة على كل الإطارات والمفاصل تلقائيًا.

**`np.einsum("tij,tj->ti", R, v)`**: طريقة مختصرة لقول "لكل إطار t، اضرب المصفوفة 3×3 `R[t]` في المتجه `v[t]`".
الحروف تسمّي الأبعاد؛ والحرف الذي يختفي من الجهة اليمنى (`j`) يُجمع عليه.

### ‏4.6 المولّدات و `yield`

</div>

```python
def read():
    for path in files:
        yield Recording(...)            # أعطِ نتيجة واحدة ثم توقّف هنا مؤقتًا
recs = list(read())                     # شغّل حتى النهاية واجمع كل النتائج
```

<div dir="rtl" markdown="1">

الدالة التي فيها `yield` تُخرج النتائج واحدة بعد الأخرى. القارئات (readers) تستخدمها حتى نعالج
مجموعة بيانات دون بنائها كلها في الذاكرة أولًا، ويستطيع `limit` إيقافها مبكرًا.

### ‏4.7 النصوص المنسّقة f-strings

</div>

```python
f"{name}: {count} recordings, {fps:.1f} fps, {share:.0%}"
```

<div dir="rtl" markdown="1">

‏`{...}` تضع قيمة داخل النص؛ `:.1f` = رقم عشري واحد؛ `:.0%` = نسبة مئوية؛ `:5d` = عرض 5 خانات.

### ‏4.8 `pathlib.Path`

</div>

```python
root = Path("data") / "01_UI-PRMD" / "raw"     # العلامة / تربط أسماء المجلدات (تعمل على Windows أيضًا)
for f in sorted(root.glob("*.txt")): ...        # كل ملفات ‎.txt‎ بترتيب ثابت
f.stem, f.name, f.suffix                         # "m01_s01", "m01_s01.txt", ".txt"
```

<div dir="rtl" markdown="1">

### ‏4.9 `argparse` — قراءة سطر الأوامر

</div>

```python
p = argparse.ArgumentParser()
p.add_argument("datasets", nargs="*")           # صفر كلمة أو أكثر بعد الأمر
p.add_argument("--limit", type=int)             # اختياري: ‎--limit 5‎
args = p.parse_args()                            # ‎-> args.datasets, args.limit‎
```

<div dir="rtl" markdown="1">

### ‏4.10 `pickle`
يحفظ كائنات Python (القوائم والقواميس ومصفوفات numpy) في ملف ويعيد تحميلها كما هي تمامًا.
خط البيانات يحفظ كل مجموعة بيانات في ملف `recordings.pkl`.

### ‏4.11 `try / except`

</div>

```python
try:
    value = float(text)
except ValueError:                  # النص لم يكن رقمًا (مثل "-∞")
    value = float("nan")
```

<div dir="rtl" markdown="1">

مستخدم في كل مكان قد تكون فيه البيانات الخام معطوبة: البرنامج يسجّل تحذيرًا بدل أن يتوقف.

### ‏4.12 الاختصارات (Comprehensions)

</div>

```python
[n * 2 for n in nums if n > 0]                   # قائمة جديدة
{name: i for i, name in enumerate(names)}        # قاموس: الاسم ← مكانه
```

<div dir="rtl" markdown="1">

## ‏5. ملف إضافي: `.gitignore`

**الملف:** [`.gitignore`](../../../.gitignore) — 18 سطرًا

هذا الملف يخبر Git (و GitHub) أي ملفات **لا** يرفعها.

</div>

```gitignore
# Datasets are far too big for GitHub: teammates run  python data/download_data.py
# (the README.md files, data_links.txt and download_data.py ARE uploaded)
data/*/archives/
data/*/raw/
data/*/archive.zip
data/05_KIMORE/_drive_index.json
# third-party KIMORE rep annotations (no license file): used locally to check phase 4, never uploaded
data/05_KIMORE/rep_annotations/
data/interim/
data/processed/
```

<div dir="rtl" markdown="1">

- **1–2** — تعليقات (`#`). مجموعات البيانات بعشرات الجيجابايت، و GitHub يرفض الملفات الكبيرة.
  زملاؤك يحصلون على البيانات بتشغيل `download_data.py`. أما ملفات README وسكربت التحميل فتُرفع.
- **3–4** — `data/*/archives/` و `data/*/raw/`: الملفات المضغوطة المحمّلة والبيانات المفكوكة في كل
  مجلد بيانات (`*` = أي اسم مجلد).
- **5** — ملف Kaggle المضغوط للمجموعة 07.
- **6** — قائمة ملفات Google Drive الخاصة بـ KIMORE، يصنعها سكربت التحميل.
- **7–8** — تعليقات التكرارات اليدوية لـ KIMORE (من فريق بحثي آخر، نستخدمها لفحص المرحلة 4). مستودعهم بلا ملف ترخيص،
  لذلك نحتفظ بها على جهازنا فقط ولا نرفعها أبدًا.
- **9–10** — نتائج خط البيانات (`interim` ولاحقًا `processed`): يستطيع أي شخص إعادة بنائها بأوامر الخط.

</div>

```gitignore
# MediaPipe model: re-download with  python prototype/download_model.py full
prototype/models/*.task
prototype/reports/

__pycache__/
*.pyc
.pytest_cache/
```

<div dir="rtl" markdown="1">

- **12–13** — ملف نموذج MediaPipe (‏`.task`، ‏9 ميجابايت): يُعاد تحميله بـ `download_model.py`.
- **14** — تقارير الجلسات التي يكتبها التطبيق التجريبي.
- **16–18** — ملفات ينشئها Python و pytest تلقائيًا أثناء التشغيل (كود مترجم وذاكرة مؤقتة).

## الخلاصة
- ثلاثة أجزاء: التطبيق التجريبي (قواعد، يعمل الآن)، سكربت التحميل، خط البيانات (للتدريب).
- كل صفحة: جزء كود ← شرح سطر بسطر ← "لماذا".
- احفظ كلمات المقدمة: dataclass، شكل numpy ‏`(frames, joints, 3)`، `yield`، f-string، `Path`.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
