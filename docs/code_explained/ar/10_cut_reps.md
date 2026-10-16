<div dir="rtl" markdown="1">

# ‏10 — المرحلة 4 (CUT REPS): تكرار واحد في كل تسجيل

التطبيق يعدّ ويقيّم **تكرارًا واحدًا في كل مرة**، لذلك يجب أن تكون بيانات التدريب تكرارات مفردة أيضًا. بعد المرحلة 3 بعض
التسجيلات **مجموعات** كاملة:
- ‏KIMORE فيها نحو 5 تكرارات في كل تسجيل؛
- ‏MobiPhysio فيها نحو 9؛
- مجموعات UI-PRMD الكاملة الـ 200 فيها 10 تكرارات لكل منها.

المرحلة 4 تجد أين يبدأ كل تكرار وأين ينتهي، وتكتب تسجيلًا واحدًا لكل تكرار.

هي لا تخمّن عشوائيًا. هناك **مفتاحا إجابة** يقيسان القاطع:
- مؤلفو UI-PRMD نشروا أيضًا كل مجموعة مقطّعة إلى تكرارات مفردة، فنعرف الحدود الدقيقة لـ 2000 تكرار؛
- فريق بحثي آخر علّم كل تكرارات KIMORE يدويًا.

</div>

```
3_clean/<dataset>  --cut_recording()-->  4_reps/<dataset>   one Recording per REP and view
                                         (+ stats.csv, report.md, skeleton_check.png, cutting_check.png)
```

<div dir="rtl" markdown="1">

---

**الملف:** [`data_pipeline/cut_reps.py`](../../../data_pipeline/cut_reps.py) — 481 سطرًا

## الأسطر 1–33 — التوثيق

</div>

```python
"""Phase 4 (CUT REPS): one repetition per recording - the unit the app counts and scores.

    python -m data_pipeline.cut_reps                # every dataset found in data/interim/3_clean
    python -m data_pipeline.cut_reps kimore         # only some

What happens to each dataset (input: data/interim/3_clean, one Recording per view):
  - sets (KIMORE, MobiPhysio)   cut into repetitions; all views of a recording are cut at the same times
  - single repetitions          kept whole (UI-PRMD reps, IRDS, ExeCheck). The cutter still runs on them
                                as a check and flags files that hide several repetitions
  - KERAAL                      every recording is ONE execution (hiding face: raise, hold ~10 s, lower;
                                flank stretch / torso rotation: one side, then the other) -> kept whole
  - UI-PRMD full sets           NOT written: the authors' single reps are the very same frames. They are
                                the answer key that measures the cutter (10 reps per set, exact frames)

How a set is cut:
  1. a movement signal that goes UP during every repetition: the hips going down (squats, lunges), the
     highest wrist going up (arm raises), the highest ankle going up (leg raises); for every other
     exercise the main direction of motion (PCA), oriented so the starting pose is low
  2. peaks: every peak that rises above its neighbouring valleys (its "prominence") by at least 20 % of
     what the big peaks of the recording rise, and at least 0.6 s from the next peak
  3. a peak counts only if the signal comes back down about as far as it went up (a last movement that
     never returns, or a recording that starts mid-movement, is not a repetition)
  4. a rep starts at the last moment near rest before its peak and ends at the first moment back near
     rest after it (within 10 % of its movement) - like the app's counter (prototype/pt_demo/counter.py)

Every output says what it is (meta): unit = rep | execution | cut_rep | multi_rep_file; label_scope = what
its labels belong to (rep | execution | file | set); cut_reliability = not_cut | counts_checked |
not_checked | uncertain. A single-rep file in which the check finds 2+ repetitions stays whole but becomes
unit = multi_rep_file with segmented = False, so it is never taken for one repetition.

Output (data/interim/4_reps/): <dataset>/recordings.pkl (+ index.csv, warnings.txt), stats.csv,
report.md (with the checks against known answers), skeleton_check.png and cutting_check.png.
"""
```

<div dir="rtl" markdown="1">

- **1** — الهدف: تكرار واحد في كل تسجيل، لأن هذه هي الوحدة التي يعدّها التطبيق ويقيّمها.
- **3–4** — الأوامر.
- **6–13** — ماذا يحدث لكل مجموعة بيانات:
  - مجموعات KIMORE و MobiPhysio **تُقطَّع**.
  - الملفات التي هي تكرار واحد أصلًا تبقى كاملة، لكن القاطع يعمل عليها كفحص.
  - كل تسجيل في KERAAL تنفيذ واحد (نظرنا في الفيديوهات)، فيبقى كاملًا.
  - مجموعات UI-PRMD الكاملة لا تُكتب أبدًا (تكراراتها موجودة أصلًا)؛ هي مفتاح الإجابة.
- **15–24** — الخطوات الأربع لتقطيع مجموعة؛ كل خطوة مشروحة أدناه عند الكود الخاص بها.
- **25–29** — كل مخرج يقول **ما هو**:
  - ‏`unit` — تكرار حقيقي، أو تنفيذ واحد، أو تكرار قطعناه نحن، أو ملف فيه عدة تكرارات؛
  - ‏`label_scope` — لمن تنتمي وسومه؛
  - ‏`cut_reliability` — إلى أي حد فُحص التقطيع.

  الملف الذي يجب أن يحتوي تكرارًا واحدًا لكنه يحتوي عدة تكرارات يبقى كاملًا ويُعلَّم `multi_rep_file`، فلا يعدّه شيء
  لاحقًا تكرارًا واحدًا.
- **31–32** — ملفات المخرجات.

## الأسطر 34–47 — الاستيراد

</div>

```python
from __future__ import annotations

import argparse
import time
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from .readers.common import Log
from .recording import DATA, INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13
```

<div dir="rtl" markdown="1">

- **38** — `defaultdict(list)`: قاموس ينشئ قائمة فارغة عند أول استخدام لأي مفتاح.
- **42** — `find_peaks` من SciPy تجد القمم المحلية في الإشارة وتقيس مقدار بروز كل منها ("prominence").
- **44–47** — الأدوات المشتركة: سجل التحذيرات، والمجلدات (`DATA` و `INTERIM`)، والتحميل والحفظ، وأدوات التقرير، وأسماء
  المفاصل الـ 13.

## الأسطر 49–56 — الإعدادات

</div>

```python
# ---------------------------------------------------------------- settings (measured, see the report)
MIN_PEAK_GAP_S = 0.6     # two repetitions are never closer than this
REL_PROMINENCE = 0.2     # a peak must rise at least 20 % of what the recording's big peaks rise
RETURN_RATIO = 0.5       # ... and come back down at least half as far as it went up (and the other way)
REST_SHARE = 0.1         # "near rest" = within 10 % of the movement from the valley
MIN_REP_S = 0.5          # shorter "repetitions" are noise
REST_REF_S = 0.5         # PCA signal: the first 0.5 s = the starting pose (low side of the signal)
MAX_MISSING_SHARE = 0.2  # a cut rep with shoulders/hips missing in more frames than this is not usable
```

<div dir="rtl" markdown="1">

- **50** — لا يكون تكراران أقرب من 0.6 ثانية أبدًا (لا يوجد تمرين في بياناتنا بهذه السرعة).
- **51** — يجب أن ترتفع القمة 20% على الأقل مما ترتفعه القمم الكبيرة. التكرار الضحل لمريض يُحسب؛ والاهتزاز الصغير لا.
- **52** — **قاعدة العودة**: التكرار ينزل على الأقل نصف المسافة التي صعدها.
- **53** — "قرب الراحة" = ضمن 10% من الحركة بدءًا من القاع.
- **54** — أي شيء أقصر من 0.5 ثانية ضوضاء، وليس تكرارًا.
- **55** — للإشارة العامة: أول 0.5 ثانية تُظهر وضعية البداية.
- **56** — التكرار المقطوع الذي يغيب فيه الكتفان أو الوركان في أكثر من 20% من إطاراته غير صالح.

## الأسطر 57–77 — أي إشارة لأي تمرين، وقواعد المجموعات

</div>

```python
# A simple signal per exercise where the movement is clear (checked against known answers: e.g. side
# lunge 80 % -> 100 % exact counts, KIMORE squat 71 % -> 84 %); every other exercise uses PCA.
SIGNALS = {
    "hips_down": {"deep_squat", "inline_lunge", "side_lunge", "squatting", "squat"},
    "wrist_up": {"standing_shoulder_abduction", "standing_shoulder_scaption", "lifting_of_the_arms",
                 "abduction", "shoulder_abduction"},
    "ankle_up": {"standing_active_straight_leg_raise", "hurdle_step"},
}
CUT_SETS = {"kimore", "mobiphysio"}
ONE_EXECUTION = {"keraal"}
# KIMORE's hand-made annotations agree poorly for this exercise (31 % exact, 61 % within 1 rep): a small
# pelvis twist that Kinect follows badly. Its reps are cut but marked, and are not valid repetitions.
UNCERTAIN = {"pelvis_rotation"}
# Where our rep COUNTS were compared with hand-made annotations (KIMORE, 72-89 % exact). The boundaries
# themselves are not verified there (the annotators' video clock differs from the skeleton clock).
COUNTS_CHECKED = {"kimore"}
HARD_FLAGS = {"many_holes"}
ANNOTATIONS = DATA / "05_KIMORE" / "rep_annotations"          # optional, never uploaded (see .gitignore)

J = {n: i for i, n in enumerate(COMMON_13)}
CORE = [J["left_shoulder"], J["right_shoulder"], J["left_hip"], J["right_hip"]]
```

<div dir="rtl" markdown="1">

- **57–64** — `SIGNALS`: التمارين ذات الحركة الواضحة تأخذ إشارة بسيطة:
  - ‏`hips_down`: السكوات والطعنات (الوركان ينزلان)؛
  - ‏`wrist_up`: رفع الذراعين (الرسغ الأعلى يصعد)؛
  - ‏`ankle_up`: رفع الساق (الكاحل الأعلى يصعد).

  كل تمرين آخر يستخدم الاتجاه الرئيسي العام للحركة. الأسماء مكتوبة بالكامل (مجموعة أسماء): فلا يأخذ تمرين لم نفحصه إشارة
  بالخطأ.
- **65** — مجموعات البيانات التي تسجيلاتها مجموعات تكرارات وتُقطَّع.
- **66** — ‏KERAAL: تنفيذ واحد في كل تسجيل.
- **67–69** — دوران الحوض يتفق بشكل ضعيف مع التعليقات اليدوية، فتأخذ تكراراته علامة تحذير وهي **ليست تكرارات
  صالحة** (لا تُستخدم أبدًا كصفوف تدريب على مستوى التكرار في المرحلة 5).
- **70–72** — `COUNTS_CHECKED`: المجموعات التي قورنت **أعداد** تكراراتها بالتعليقات اليدوية (‏KIMORE). الأعداد فقط:
  الحدود غير مُتحقق منها، لأن ساعة فيديو المعلّقين تختلف عن ساعتنا.
- **73** — العلامة الصلبة الوحيدة للتكرار.
- **74** — مكان تعليقات KIMORE الاختيارية (على جهازنا فقط).
- **76–77** — اسم المفصل ← العمود، ومفاصل الأساس الأربعة (الكتفان، الوركان).

## الأسطر 80–90 — `fill_gaps()`

</div>

```python
# ---------------------------------------------------------------- the signal
def fill_gaps(p: np.ndarray) -> np.ndarray:
    """Missing values -> straight lines between the known ones (only to draw the signal; the rep's
    joints keep their holes). A coordinate that is never known becomes 0."""
    X = p.reshape(len(p), -1).astype(np.float64)
    for c in range(X.shape[1]):
        ok = np.isfinite(X[:, c])
        if ok.all():
            continue
        X[:, c] = np.interp(np.arange(len(X)), np.flatnonzero(ok), X[ok, c]) if ok.sum() > 1 else 0.0
    return X.reshape(p.shape)
```

<div dir="rtl" markdown="1">

- **80** — تعليق فاصل: دوال الإشارة تبدأ هنا.
- **84** — المفاصل كجدول ثنائي الأبعاد: صف لكل إطار، وعمود لكل إحداثي (‏13 × 3 = 39).
- **85–89** — لكل عمود فيه ثقوب، ارسم خطوطًا مستقيمة بين القيم المعروفة (`np.interp`). العمود الذي لا يُعرف أبدًا يصبح 0.
- **90** — العودة إلى `[frames, 13, dims]`.
- هذه النسخة تُستخدم فقط **لرسم الإشارة**. التكرار نفسه يحتفظ بثقوبه (NaN): المرحلة 4 لا تخترع بيانات أبدًا.

## الأسطر 93–94 — `signal_kind()`

</div>

```python
def signal_kind(exercise: str) -> str:
    return next((kind for kind, names in SIGNALS.items() if exercise in names), "main_motion")
```

<div dir="rtl" markdown="1">

- **94** — أول نوع تحتوي مجموعة أسمائه على التمرين؛ و `"main_motion"` إن لم يوجد. ‏`next(..., default)` تعيد أول عنصر من
  المولّد، أو القيمة الافتراضية إن كان فارغًا.

## الأسطر 97–112 — `movement_signal()`: رقم واحد لكل إطار

</div>

```python
def movement_signal(p: np.ndarray, exercise: str, fps: float) -> tuple[np.ndarray, str]:
    """[frames, 13, 2 or 3] (y up) -> a 1D signal that goes UP in every repetition, and its kind."""
    p = fill_gaps(p)
    kind = signal_kind(exercise)
    hip = (p[:, J["left_hip"], 1] + p[:, J["right_hip"], 1]) / 2
    if kind == "hips_down":
        return -hip, kind
    if kind == "wrist_up":
        return p[:, [J["left_wrist"], J["right_wrist"]], 1].max(axis=1) - hip, kind
    if kind == "ankle_up":
        return p[:, [J["left_ankle"], J["right_ankle"]], 1].max(axis=1) - hip, kind
    X = p.reshape(len(p), -1)
    direction = np.linalg.svd(X - X.mean(axis=0), full_matrices=False)[2][0]   # the main direction of motion
    s = X @ direction
    s = s - np.median(s[:max(1, int(REST_REF_S * fps))])                     # the starting pose -> 0
    return (s if abs(np.percentile(s, 95)) >= abs(np.percentile(s, 5)) else -s), kind
```

<div dir="rtl" markdown="1">

- **99** — املأ الثقوب (للإشارة فقط).
- **101** — ارتفاع منتصف الوركين في كل إطار (‏y للأعلى).
- **102–103** — السكوات والطعنات: **سالب** ارتفاع الوركين، فالنزول يجعل الإشارة **تصعد**.
- **104–105** — رفع الذراعين: الأعلى من الرسغين، مقاسًا من الوركين. أخذ الرسغ الأعلى يصلح لذراع واحدة وللذراعين معًا.
- **106–107** — رفع الساق: الكاحل الأعلى، من الوركين.
- **108–112** — كل تمرين آخر: **الاتجاه الرئيسي للحركة**.
  - **108** — كل إطار يصبح صفًا واحدًا فيه كل إحداثياته (‏39 رقمًا في ثلاثي الأبعاد).
  - **109** — اطرح الوضعية المتوسطة وشغّل SVD. نتيجته الثالثة تسرد الاتجاهات في هذا الفضاء ذي الـ 39 رقمًا، الأهم أولًا؛
    و `[0]` تأخذ الاتجاه الذي تنتشر عليه الوضعيات أكثر. هذه هي الحركة المكررة مرة بعد مرة.
  - **110** — أسقِط كل إطار عليه (`@`): رقم واحد لكل إطار.
  - **111** — اطرح وسيط أول 0.5 ثانية، فتصبح وضعية البداية 0.
  - **112** — الاتجاه الناتج من SVD بلا إشارة. اقلب الإشارة إن كانت تنزل أكثر مما تصعد، لتشير التكرارات **للأعلى**.

> **لماذا إشارة بسيطة عندما نستطيع؟** الاتجاه العام يتبع **أكبر** حركة. في بعض سكوات KIMORE يرفع الشخص ذراعيه للأمام أولًا
> ويثبتهما. هذه الحركة الكبيرة الواحدة للذراعين أكبر من السكوات، فترى الإشارة العامة نتوءًا طويلًا واحدًا. أما ارتفاع
> الوركين فلا يهتم بالذراعين. مقاسًا على مفاتيح الإجابة:
> - الطعنة الجانبية: 80% ← **100%** عدّ صحيح تمامًا؛
> - الطعنة الأمامية: 75% ← 85%؛
> - سكوات KIMORE: ‏71% ← **84%**.

## الأسطر 115–119 — `valleys()`

</div>

```python
# ---------------------------------------------------------------- the repetitions
def valleys(s: np.ndarray, peaks: np.ndarray) -> list[int]:
    """The lowest point before the first peak, between every two peaks, and after the last one."""
    edges = [0, *peaks, len(s) - 1]
    return [edges[i] + int(np.argmin(s[edges[i]:edges[i + 1] + 1])) for i in range(len(edges) - 1)]
```

<div dir="rtl" markdown="1">

- **118** — الحدود: البداية، وكل قمة، والنهاية.
- **119** — بين كل حدّين، موضع أقل قيمة (`argmin`). مع 3 قمم تحصل على 4 قيعان: قبل الأولى، وبين كل زوج، وبعد الأخيرة.

## الأسطر 122–147 — `find_reps()`: أين يبدأ كل تكرار وأين قمته وأين ينتهي

</div>

```python
def find_reps(s: np.ndarray, fps: float) -> list[tuple[int, int, int, float]]:
    """-> [(start, peak, end, prominence)] frame numbers of every repetition in signal s."""
    pk, props = find_peaks(s, prominence=1e-9, distance=max(1, int(MIN_PEAK_GAP_S * fps)))
    if not len(pk):
        return []
    prom = props["prominences"]
    typical = np.median(prom[prom >= 0.5 * prom.max()])                    # what the big peaks rise
    pk = pk[prom >= REL_PROMINENCE * typical]
    while len(pk):                                                          # the return rule
        v = valleys(s, pk)
        rise, drop = s[pk] - s[v[:-1]], s[pk] - s[v[1:]]
        ok = np.minimum(rise, drop) >= RETURN_RATIO * np.maximum(rise, drop)
        if ok.all():
            break
        pk = pk[ok]                                                         # valleys change: check again
    if not len(pk):
        return []
    v = valleys(s, pk)
    reps = []
    for i, k in enumerate(pk):
        lo, hi = v[i], v[i + 1]
        start = lo + int(np.flatnonzero(s[lo:k + 1] <= s[lo] + REST_SHARE * (s[k] - s[lo]))[-1])
        end = k + int(np.flatnonzero(s[k:hi + 1] <= s[hi] + REST_SHARE * (s[k] - s[hi]))[0])
        if (end - start) / fps >= MIN_REP_S:
            reps.append((start, int(k), end, float(min(s[k] - s[lo], s[k] - s[hi]))))
    return reps
```

<div dir="rtl" markdown="1">

- **124** — كل قمة محلية تبعد 0.6 ثانية على الأقل عن التالية، مع بروزها.
- **125–126** — لا قمة ← لا تكرار.
- **128** — الارتفاع "المعتاد": وسيط بروز القمم الكبيرة (التي لا تقل عن نصف أكبرها). الوسيط يتجاهل قيمة شاذة ضخمة واحدة.
- **129** — احتفظ بالقمم التي ترتفع 20% على الأقل من ذلك.
- **130–136** — **قاعدة العودة**:
  - لكل قمة، `rise` = كم صعدت من القاع قبلها، و `drop` = كم تنزل إلى القاع بعدها؛
  - الأصغر منهما يجب أن يكون نصف الأكبر على الأقل؛
  - حذف قمة يغيّر القيعان، فنفحص من جديد حتى تنجح كل القمم.
- **137–138** — لم يبقَ شيء ← لا تكرار.
- **139** — القيعان النهائية.
- **141–146** — لكل تكرار:
  - **142** — قاعه قبله (`lo`) وبعده (`hi`).
  - **143** — **البداية** = آخر إطار بين `lo` والقمة ما زال ضمن 10% من الحركة بدءًا من القاع. هذه لحظة مغادرة الجسم للراحة.
    و `[-1]` تأخذ الأخير.
  - **144** — **النهاية** = أول إطار بعد القمة يعود إلى ضمن 10% من القاع الذي بعدها.
  - **145–146** — احتفظ به إن استمر 0.5 ثانية على الأقل، مع بروزه (الأصغر من النزولين).

> **فكرة أساسية — البروز بالأرقام.** قمة عند 1.0 والقاع قبلها عند 0.1 والقاع بعدها عند 0.3: بروزها = 1.0 − 0.3 = **0.7**، أي
> كم تبرز فوق الأعلى من قاعيها. نتوءان لحركة بطيئة واحدة بينهما انخفاض 0.05 بروزهما صغير جدًا، فلا يُعدّان تكرارين.

> **فكرة أساسية — قاعدة العودة بالأرقام.** عشر رفعات للذراع، ثم يرفع الشخص الذراع مرة أخرى وينتهي التسجيل والذراع مرفوعة.
> القمة الأخيرة صعدت 2.0 لكنها تنزل 0.1 فقط قبل النهاية: ‏0.1 < 0.5 × 2.0، إذن **ليست تكرارًا**. ويحدث الشيء نفسه لتسجيل
> يبدأ في منتصف حركة (نزول بلا صعود).

> **فكرة أساسية — أين يبدأ التكرار.** القاع 0 والقمة 2.0، إذن "قرب الراحة" يعني حتى 0.2. يبدأ التكرار عند آخر إطار قيمته 0.2
> أو أقل قبل القمة، أي عندما تبدأ الحركة فعلًا. عدّاد التطبيق (الصفحة 02) يفعل الشيء نفسه: يبدأ التكرار عند آخر لحظة راحة.

## الأسطر 150–152 — `signal_of()`

</div>

```python
def signal_of(rec: Recording) -> tuple[np.ndarray, str]:
    """The movement signal of a cleaned recording (3D points if it has them, else its 2D view)."""
    return movement_signal(rec.extra.get("joints_3d", rec.joints), rec.exercise, rec.fps)
```

<div dir="rtl" markdown="1">

- **152** — إشارة تسجيل منظّف: من النقاط ثلاثية الأبعاد إن وُجدت (أدق)، وإلا من منظر الكاميرا ثنائي الأبعاد.

## الأسطر 155–168 — `rep_views()`: قطع كل منظر عند الإطارات نفسها

</div>

```python
# ---------------------------------------------------------------- one recording (all its views)
def rep_views(views: list[Recording], a: int, b: int, i: int, n: int, info: dict,
              segmented: bool = True) -> list[Recording]:
    """Frames a..b of every view -> one Recording per view. The labels are copied UNCHANGED (they still
    belong to what meta["label_scope"] says: a set's score is not this rep's score)."""
    out = []
    for v in views:
        base, view = v.rec_id.split("@")
        extra = {k: x[a:b + 1] for k, x in v.extra.items() if isinstance(x, np.ndarray) and len(x) == v.n_frames}
        out.append(Recording(
            rec_id=f"{base}#r{i:02d}@{view}", dataset=v.dataset, subject=v.subject, exercise=v.exercise,
            skeleton=v.skeleton, joints=v.joints[a:b + 1], units=v.units, fps=v.fps, segmented=segmented,
            labels=v.labels, meta=dict(v.meta, set_rec_id=base, rep_index=i, reps_in_set=n, **info), extra=extra))
    return out
```

<div dir="rtl" markdown="1">

- **155** — تعليق فاصل: تسجيل واحد (بكل مناظره) من هنا.
- **156–157** — ‏`segmented` صحيح ما لم يقل المستدعي غير ذلك (الملف متعدد التكرارات يمرّر False).
- **158–159** — الوسوم تُنسخ **بلا تغيير**. وتبقى تخص ما يقوله `label_scope`: تقييم المجموعة ليس تقييم هذا التكرار.
- **161–162** — لكل منظر، قسّم اسمه `"kimore/E_ID1_Es1@front"` إلى التسجيل والمنظر.
- **163** — اقطع كل مصفوفة خاصة بالإطارات في `extra` (الزمن، الثقة، علامات الملء، النقاط ثلاثية الأبعاد) إلى الإطارات a..b. فقط
  المصفوفات التي طولها بطول التسجيل خاصة بالإطارات، فتُقطع وحدها.
- **164–167** — التسجيل الجديد:
  - اسمه يضع رقم التكرار قبل المنظر: `kimore/E_ID1_Es1#r03@front` (‏`:02d` = رقمان)؛
  - الإطارات a..b (‏`b + 1` لأن الشريحة تتوقف قبل نهايتها)؛
  - ‏`segmented` كما أُعطي، والوسوم نفسها؛
  - ‏meta = ‏meta التسجيل + اسم المجموعة، ورقم التكرار، وعدد التكرارات، والمعلومات الإضافية `info`.

## الأسطر 171–225 — `cut_recording()`: تسجيل واحد ← تكراراته

</div>

```python
def cut_recording(views: list[Recording], log: Log) -> tuple[list[Recording], dict]:
    first = views[0]
    base = first.rec_id.split("@")[0]
    s, kind = signal_of(first)
    found = find_reps(s, first.fps)
    t = first.extra["time_s"]
    set_usable = bool(first.meta.get("usable", True))
    stats = {"rec_id": base, "dataset": first.dataset, "exercise": first.exercise, "signal": kind,
             "set_usable": set_usable, "reps_found": len(found)}
    out, flags_seen = [], []
```

<div dir="rtl" markdown="1">

- **172–173** — كل المناظر تشترك في الإطارات والأزمنة، فالمنظر الأول يكفي لإيجاد التكرارات.
- **174–176** — الإشارة، والتكرارات، وأزمنة الإطارات.
- **177** — هل كان التسجيل كله صالحًا في المرحلة 3؟
- **178–180** — إحصاءات للتقرير، وقوائم فارغة للمخرجات والعلامات المرصودة.

</div>

```python
    if first.dataset in CUT_SETS:
        stats.update(source="cut", unit="cut_rep")
        if not found:
            log.warn(f"{base}: no repetition found, nothing written")
        durations = np.array([(b - a) / first.fps for a, _, b, _ in found])
        proms = np.array([p for *_, p in found])
        for i, (a, k, b, prom) in enumerate(found, 1):
            flags = []
            if prom < 0.5 * np.median(proms):
                flags.append("small_rep")
            if durations[i - 1] > 2 * np.median(durations):
                flags.append("long_rep")
            if first.exercise in UNCERTAIN:
                flags.append("cut_uncertain")
            if np.isnan(first.joints[a:b + 1][:, CORE]).any(axis=(1, 2)).mean() > MAX_MISSING_SHARE:
                flags.append("many_holes")
            flags_seen += flags
            reliability = ("uncertain" if first.exercise in UNCERTAIN else
                           "counts_checked" if first.dataset in COUNTS_CHECKED else "not_checked")
            info = {"rep_source": "cut", "unit": "cut_rep", "label_scope": "set", "cut_reliability": reliability,
                    "rep_signal": kind, "rep_start_s": round(float(t[a]), 3),
                    "rep_peak_s": round(float(t[k]), 3), "rep_end_s": round(float(t[b]), 3),
                    "rep_flags": flags, "rep_quality": ";".join(flags), "set_usable": set_usable,
                    "usable": set_usable and not (set(flags) & HARD_FLAGS)}
            out += rep_views(views, a, b, i, len(found), info)
```

<div dir="rtl" markdown="1">

التسجيل **مجموعة تكرارات** (‏KIMORE، MobiPhysio):
- **182** — سجّل أنه قُطّع، بوحدة `cut_rep`.
- **183–184** — لم يُعثر على تكرار ← تحذير؛ ولا يُكتب شيء.
- **185–186** — مدة كل تكرار وبروزه، لمقارنة كل تكرار بباقي تكرارات المجموعة نفسها.
- **187** — `enumerate(found, 1)` ترقّم التكرارات بدءًا من 1.
- **189–190** — ‏`small_rep`: أقل من نصف الحجم المعتاد للمجموعة (ملاحظة).
- **191–192** — ‏`long_rep`: أكثر من ضعف المدة المعتادة (ملاحظة؛ ربما تكراران ملتصقان).
- **193–194** — ‏`cut_uncertain`: تمرين فُحص تقطيعه فوُجد ضعيفًا (دوران الحوض).
- **195–196** — ‏`many_holes` (صلبة): الكتفان أو الوركان مفقودون في أكثر من 20% من إطارات التكرار.
- **198–199** — إلى أي حد يمكن الوثوق بهذا التقطيع:
  - ‏`uncertain` لدوران الحوض؛
  - ‏`counts_checked` لـ KIMORE (الأعداد قورنت بالتعليقات اليدوية)؛
  - وإلا `not_checked` (‏MobiPhysio: لا تعليقات).
- **200–204** — معلومات التكرار:
  - كيف صُنع: الوحدة `cut_rep`، و `label_scope = set` لأن وسومه تخص المجموعة كلها؛
  - الموثوقية والإشارة؛
  - البداية / القمة / النهاية بالثواني على خط زمن التسجيل؛
  - علاماته، وهل كانت المجموعة كلها صالحة، وصالح = المجموعة صالحة ولا علامة صلبة.
- **205** — تسجيل واحد لكل منظر لهذا التكرار.

</div>

```python
    else:
        source = "one_execution" if first.dataset in ONE_EXECUTION else "single_rep_file"
        stats["source"] = source
        flags = []
        if source == "single_rep_file" and len(found) != 1:
            flags.append("several_reps_inside" if len(found) > 1 else "no_rep_found")
        flags_seen += flags
        multi = "several_reps_inside" in flags            # kept whole, but NOT one repetition
        unit = "execution" if source == "one_execution" else "multi_rep_file" if multi else "rep"
        info = {"rep_source": source, "unit": unit,
                "label_scope": {"execution": "execution", "multi_rep_file": "file", "rep": "rep"}[unit],
                "cut_reliability": "not_cut", "rep_signal": kind, "rep_start_s": round(float(t[0]), 3),
                "rep_peak_s": round(float(t[int(np.argmax(s))]), 3), "rep_end_s": round(float(t[-1]), 3),
                "reps_found_check": len(found), "rep_flags": flags, "rep_quality": ";".join(flags),
                "set_usable": set_usable, "usable": set_usable}
        out = rep_views(views, 0, first.n_frames - 1, 1, 1, info, segmented=not multi)
        stats["unit"] = unit
    stats.update(reps_out=len(out) // len(views), usable_reps=sum(r.meta["usable"] for r in out) // len(views),
                 flags=";".join(flags_seen))
    return out, stats
```

<div dir="rtl" markdown="1">

التسجيل **تكرار واحد** أصلًا (أو تنفيذ واحد في KERAAL):
- **207–208** — ‏`one_execution` لـ KERAAL، وإلا `single_rep_file`.
- **210–211** — الفحص: ملف التكرار الواحد يجب أن يعطي 1 بالضبط. وإلا يأخذ `several_reps_inside` أو `no_rep_found` (ملاحظات).
  ‏KERAAL لا يُفحص، لأن التنفيذ الواحد له جهتان، فنتوءان أمر طبيعي.
- **213** — `multi` = الفحص وجد عدة تكرارات في ملف يجب أن يحتوي تكرارًا واحدًا.
- **214** — وحدته: `execution` (‏KERAAL)، أو `multi_rep_file` (عدة تكرارات داخله)، أو `rep`.
- **215–220** — المعلومات:
  - الوحدة، ولمن تنتمي وسومه (`execution` أو `file` أو `rep`)؛
  - ‏`not_cut`؛
  - التسجيل كله، مع أعلى نقطة في الإشارة كـ "قمة"؛
  - كم تكرارًا وجد الفحص، وعلاماته، والصلاحية.
- **221** — التسجيل كله (من الإطار 0 إلى الأخير) كتكرار 1 من 1. الملف متعدد التكرارات يأخذ `segmented = False`، فلا يُعدّ
  **أبدًا** تكرارًا واحدًا.
- **222** — الوحدة، للتقرير.
- **223–225** — إحصاءات لكل تسجيل (المخرجات ÷ المناظر = التكرارات)، والعلامات المرصودة.

## الأسطر 228–233 — `by_recording()`

</div>

```python
def by_recording(views: list[Recording]) -> dict[str, list[Recording]]:
    """3_clean has one Recording per view: group the views of each recording (same frames, same times)."""
    groups = defaultdict(list)
    for v in views:
        groups[v.rec_id.split("@")[0]].append(v)
    return groups
```

<div dir="rtl" markdown="1">

- **229–233** — المرحلة 3 كتبت تسجيلًا لكل منظر. اجمعها من جديد حسب الجزء من الاسم الذي قبل `@`.

## الأسطر 236–246 — `run_dataset()`

</div>

```python
def run_dataset(name: str):
    log = Log(name)
    out, stats = [], []
    for base, views in by_recording(load_dataset(name, "3_clean")).items():
        if name == "uiprmd" and not views[0].segmented:
            continue                                      # a full set: the answer key, not training data
        reps, st = cut_recording(views, log)
        out += reps
        stats.append(st)
    save_dataset(name, out, log.items, stage="4_reps")
    return out, stats, log
```

<div dir="rtl" markdown="1">

- **239** — كل تسجيل (بكل مناظره).
- **240–241** — مجموعات UI-PRMD الكاملة تُتخطى: هي الإطارات نفسها التي في تكرارات المؤلفين المفردة، والاحتفاظ بالاثنين
  سيضع الحركة نفسها مرتين في التدريب.
- **242–244** — قطّع، واجمع التكرارات والإحصاءات.
- **245** — احفظ في `4_reps/`.

## الأسطر 249–266 — `uiprmd_answer_key()`: الحدود الحقيقية

</div>

```python
# ---------------------------------------------------------------- checks against known answers
def uiprmd_answer_key() -> dict[str, list[tuple[float, float]]]:
    """UI-PRMD: each authors' single rep is an exact piece of the full set (checked: difference 0.0).
    Find where each one starts -> {set rec_id: [(start_s, end_s), ...]} (10 per set)."""
    raw = load_dataset("uiprmd", "1_read")
    reps = defaultdict(list)
    for r in raw:
        if r.segmented:
            reps[(r.subject, r.exercise, r.labels.get("correct"))].append(r)
    key = {}
    for full in (r for r in raw if not r.segmented):
        X = full.joints.reshape(full.n_frames, -1)
        spans = []
        for r in reps[(full.subject, full.exercise, full.labels.get("correct"))]:
            i = int(np.argmin(np.nanmax(np.abs(X - r.joints.reshape(r.n_frames, -1)[0]), axis=1)))
            spans.append((i / full.fps, (i + r.n_frames) / full.fps))
        key[full.rec_id] = sorted(spans)
    return key
```

<div dir="rtl" markdown="1">

- **249** — تعليق فاصل: الفحوص مقابل الإجابات المعروفة تبدأ هنا.
- **253** — بيانات **المرحلة 1**، كما هي في الملفات تمامًا (التنظيف سيغيّر المجموعة والتكرارات بشكل مختلف).
- **254–257** — اجمع التكرارات المفردة حسب الشخص والتمرين وصحيح/خاطئ.
- **259–260** — كل مجموعة كاملة كجدول: صف لكل إطار، بكل أرقامه.
- **262–264** — لكل تكرار منها: كم يبعد كل إطار من المجموعة عن **أول** إطار في التكرار (أكبر فرق بين كل الأرقام). الإطار
  الذي يكون فيه الفرق 0 هو حيث يبدأ التكرار. ونهايته = البداية + طول التكرار. أرقام الإطارات ÷ fps = ثوانٍ.
- **265** — الفترات العشر للمجموعة، بترتيب الزمن.

> **لماذا ينجح هذا.** فحصنا ذلك أولًا: كل تكرار مفرد في UI-PRMD يساوي قطعة من مجموعته الكاملة حتى آخر رقم (الفرق 0.0). إذن
> يمكن إيجاد نقاط قطع المؤلفين بدقة؛ ولا يوجد أي تخمين بشري.

## الأسطر 269–301 — `check_uiprmd()`: القاطع مقابل المؤلفين

</div>

```python
def check_uiprmd(key: dict) -> tuple[list[str], pd.DataFrame]:
    rows = []
    for base, views in by_recording(load_dataset("uiprmd", "3_clean")).items():
        if views[0].segmented or base not in key:
            continue
        r, truth = views[0], key[base]
        t = r.extra["time_s"]
        s, kind = signal_of(r)
        found = find_reps(s, r.fps)
        hit = {j for _, k, _, _ in found for j, (a, b) in enumerate(truth) if a <= t[k] < b}
        offsets = [(t[a] - truth[j][0], t[b] - truth[j][1]) for a, k, b, _ in found
                   for j, (ta, tb) in enumerate(truth) if ta <= t[k] < tb]
        rows.append({"exercise": r.exercise, "signal": kind, "true": len(truth), "found": len(found),
                     "matched": len(hit), "extra": len(found) - len(hit),
                     "start_off": np.median([o[0] for o in offsets]) if offsets else np.nan,
                     "end_off": np.median([o[1] for o in offsets]) if offsets else np.nan})
    df = pd.DataFrame(rows)
    g = df.groupby("exercise")
    table = pd.DataFrame({"signal": g.signal.first(), "sets": g.size(),
                          "exact count": g.apply(lambda x: f"{(x.found == x.true).mean():.0%}", include_groups=False),
                          "within 1": g.apply(lambda x: f"{((x.found - x.true).abs() <= 1).mean():.0%}", include_groups=False),
                          "reps found": g.apply(lambda x: f"{x.matched.sum() / x.true.sum():.1%}", include_groups=False),
                          "extra reps": g.extra.sum()})
    md = ["### UI-PRMD full sets vs. the authors' own cuts", "",
          f"{len(df)} sets, {int(df.true.sum())} true repetitions with exact boundaries. "
          f"**Exact count: {(df.found == df.true).mean():.1%}**, within 1 rep: "
          f"{((df.found - df.true).abs() <= 1).mean():.1%}, true reps found in the right place: "
          f"{df.matched.sum() / df.true.sum():.1%}, extra reps: {int(df.extra.sum())}.", "",
          table.to_markdown(), "",
          f"- Our reps start {df.start_off.median():+.2f} s and end {df.end_off.median():+.2f} s from the "
          "authors' (median). The authors cut back to back, so their reps include the pause between "
          "repetitions; ours start when the movement starts and end when it is back at rest, like the app.", ""]
    return md, df
```

<div dir="rtl" markdown="1">

- **271–273** — كل مجموعة كاملة لها إجابة.
- **274–277** — الفترات الحقيقية، وإشارتنا، وتكراراتنا.
- **278** — `hit` = التكرارات الحقيقية التي تحتوي إحدى قممنا (مجموعة set، فيُحسب كل تكرار حقيقي مرة واحدة).
- **279–280** — لكل تطابق: كم تبعد بدايتنا ونهايتنا عن بداية المؤلفين ونهايتهم.
- **281–284** — صف لكل مجموعة: العدد الحقيقي، والعدد الذي وجدناه، والمتطابق، والزائد (وجدناه لكنه لا يطابق شيئًا)، ووسيط
  الإزاحات.
- **285–291** — لكل تمرين: الإشارة المستخدمة، ونسبة المجموعات ذات العدد الصحيح تمامًا، وضمن تكرار واحد، ونسبة التكرارات
  الحقيقية المكتشفة، والتكرارات الزائدة. ‏`include_groups=False` تخبر pandas ألا تمرر عمود التجميع نفسه إلى الدالة.
- **292–301** — نص Markdown. الإزاحات مشروحة: المؤلفون قطّعوا التكرارات متلاصقة (والتوقفات داخلها)، بينما نحن نقطع من بداية
  الحركة إلى العودة للراحة، مثل التطبيق.

## الأسطر 304–316 — `kimore_annotations()`

</div>

```python
def kimore_annotations() -> dict | None:
    """Hand-made rep annotations (Abedi et al. 2023, github.com/abediai/repetition-segmentation), if
    downloaded: {(person, exercise_no): (number of reps, first start s, last end s)}."""
    reps_file, map_file = ANNOTATIONS / "kimore_annotations_all_exercises.csv", ANNOTATIONS / "video_person_exercise_mapping.csv"
    if not (reps_file.exists() and map_file.exists()):
        return None
    a = pd.read_csv(reps_file)
    m = pd.read_csv(map_file)
    seconds = lambda x: sum(float(v) * f for v, f in zip(str(x).split(":"), (3600, 60, 1)))
    a["ex"] = a["Exercise"].str[-1].astype(int)          # their exercises are numbered 0-4, KIMORE's 1-5
    a["t0"], a["t1"] = a["Start"].map(seconds), a["End"].map(seconds)
    a = a.merge(m, left_on=["ex", "Video"], right_on=["ExerciseNum", "AnnotationVideoNum"])
    return {(p, ex + 1): (len(g), g.t0.min(), g.t1.max()) for (p, ex), g in a.groupby(["PersonID", "ex"])}
```

<div dir="rtl" markdown="1">

- **307–309** — الملفان اختياريان: إن غابا، أعد `None` (فيُتخطى الفحص).
- **310–311** — اقرأ ملف التكرارات والملف الذي يربط أرقام فيديوهاتهم بأشخاص KIMORE.
- **312** — ‏`"0:00:05.22"` ← ‏5.22 ثانية (الساعات × 3600 + الدقائق × 60 + الثواني).
- **313** — تمارينهم مرقّمة 0–4؛ آخر حرف في `"Exercise_0"` يعطي الرقم.
- **314** — البداية والنهاية بالثواني.
- **315** — اربط الجدولين: كل تكرار يعرف الآن شخصه (مثل `E_ID12`).
- **316** — لكل (شخص، تمرين KIMORE من 1 إلى 5): عدد التكرارات، وأول بداية، وآخر نهاية.

## الأسطر 319–348 — `check_kimore()`: الأعداد مقابل التعليقات اليدوية

</div>

```python
def check_kimore(stats: pd.DataFrame) -> list[str]:
    ann = kimore_annotations()
    if ann is None:
        return ["### KIMORE vs. hand-made annotations", "",
                f"Not checked: the annotation files are not in `{ANNOTATIONS.relative_to(DATA.parent)}`.", ""]
    rows, short = [], 0
    durations = {b: v[0].duration_s for b, v in by_recording(load_dataset("kimore", "3_clean")).items()}
    for _, st in stats[stats.dataset == "kimore"].iterrows():
        person, es = st.rec_id.split("/")[1].rsplit("_Es", 1)
        if (person, int(es)) not in ann:
            continue
        n, t0, t1 = ann[(person, int(es))]
        if durations[st.rec_id] < 0.7 * (t1 - t0):          # the skeleton file is shorter than the video
            short += 1
            continue
        rows.append({"exercise": st.exercise, "signal": st.signal, "annotated": n, "found": st.reps_found})
    df = pd.DataFrame(rows)
    g = df.groupby("exercise")
    table = pd.DataFrame({"signal": g.signal.first(), "recordings": g.size(),
                          "annotated reps (median)": g.annotated.median(), "found (median)": g.found.median(),
                          "exact count": g.apply(lambda x: f"{(x.found == x.annotated).mean():.0%}", include_groups=False),
                          "within 1": g.apply(lambda x: f"{((x.found - x.annotated).abs() <= 1).mean():.0%}", include_groups=False)})
    return ["### KIMORE vs. hand-made annotations", "",
            "Two researchers marked every repetition on the KIMORE videos (Abedi et al. 2023, "
            "github.com/abediai/repetition-segmentation; kept locally, not uploaded). Their video clock differs "
            "from the skeleton clock by up to ~10 s, so only the **counts** are compared. "
            f"{len(df)} recordings ({short} skipped: the skeleton file is much shorter than the annotated video).", "",
            table.to_markdown(), "",
            "- Trunk rotation and lateral tilt: one repetition = one side + the other side, as the annotators count.",
            "- Pelvis rotation agrees poorly, so its reps carry the flag `cut_uncertain`.", ""]
```

<div dir="rtl" markdown="1">

- **321–323** — لا ملفات تعليقات ← قل ذلك في التقرير.
- **325** — مدة كل تسجيل KIMORE منظّف.
- **326–329** — كل تسجيل KIMORE عليه تعليقات (‏`"kimore/E_ID1_Es3"` ← الشخص `E_ID1`، التمرين 3).
- **330–333** — تخطَّ التسجيل الذي ملف هيكله أقصر بكثير من الفيديو المعلَّق (بعض ملفات KIMORE تتوقف مبكرًا؛ والمعلّقون رأوا
  الفيديو كله).
- **334** — صف واحد: التمرين، والإشارة، والعدد المعلَّق، وعددنا.
- **335–340** — لكل تمرين: الوسيطات، ونسبة العدد الصحيح تمامًا وضمن تكرار واحد.
- **341–348** — نص Markdown. تُقارن **الأعداد** فقط: ساعة فيديو المعلّقين تبعد حتى ~10 ثوانٍ عن ساعة الهيكل، فلا يمكن مقارنة
  أزمنتهم مباشرة.

## الأسطر 351–365 — `check_single_files()`

</div>

```python
def check_single_files(stats: pd.DataFrame) -> list[str]:
    single = stats[stats.source == "single_rep_file"]
    if single.empty:
        return []
    rows = []
    for d in [x for x in ORDER if x in set(single.dataset)]:
        s = single[single.dataset == d]
        rows.append({"Dataset": TITLES[d], "Files": len(s), "Exactly 1 rep found": f"{(s.reps_found == 1).mean():.1%}",
                     "0 found": int((s.reps_found == 0).sum()), "2 or more found": int((s.reps_found > 1).sum())})
    return ["### Files that should hold one repetition", "",
            "The cutter also runs on files that already are single repetitions; it should find exactly 1.", "",
            pd.DataFrame(rows).to_markdown(index=False), "",
            "- Some IntelliRehabDS files are 10-175 s long and hold several repetitions. They are kept whole "
            "(their one label covers the whole file) but become `unit = multi_rep_file`, `segmented = False`, "
            "`label_scope = file`: they are never treated as one repetition.", ""]
```

<div dir="rtl" markdown="1">

- **352–354** — فقط الملفات التي يجب أن تحتوي تكرارًا واحدًا.
- **356–359** — لكل مجموعة: عدد الملفات، ونسبة التي وُجد فيها 1 بالضبط، وكم أعطت 0، وكم أعطت 2 أو أكثر.
- **360–365** — نص Markdown. ملفات IRDS التي تخفي عدة تكرارات مشروحة: تبقى كاملة لكنها تُعلَّم `multi_rep_file`،
  و `segmented = False`، و `label_scope = file`.

## الأسطر 368–404 — `stats_markdown()`: جدول التقطيع

</div>

```python
# ---------------------------------------------------------------- report
def stats_markdown(df: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(df.dataset)]:
        s = df[df.dataset == d]
        flags = pd.Series([f for x in s["flags"].dropna() for f in str(x).split(";") if f]).value_counts()
        cut = s[s.source == "cut"]
        rows.append({
            "Dataset": TITLES[d], "Recordings in": len(s), "How": ", ".join(sorted(set(s.source))),
            "Reps out": int(s.reps_out.sum()), "Usable reps": int(s.usable_reps.sum()),
            "Reps per set": (f"{cut.reps_out.median():.0f} ({cut.reps_out.min()}-{cut.reps_out.max()})"
                             if len(cut) else "1"),
            "Units": ", ".join(f"{k} {v}" for k, v in s["unit"].value_counts().items()),
            "Signals": ", ".join(f"{k} {v}" for k, v in s.signal.value_counts().items()),
            "Flags": ", ".join(f"{k} {v}" for k, v in flags.items()) or "-",
        })
    return ["## Cutting", "",
            "Counts are per recording (each rep is written once per view: front + side for 3D data).", "",
            pd.DataFrame(rows).to_markdown(index=False), "",
            f"- Settings: peaks at least {MIN_PEAK_GAP_S} s apart that rise at least {REL_PROMINENCE:.0%} of the "
            f"recording's big peaks and come back down at least {RETURN_RATIO:.0%} as far; a rep runs from the last "
            f"moment within {REST_SHARE:.0%} of rest before its peak to the first one after it; reps shorter than "
            f"{MIN_REP_S} s are dropped.",
            "- Rep flags: `many_holes` (hard: shoulders/hips missing in more than "
            f"{MAX_MISSING_SHARE:.0%} of the rep) and the notes `small_rep` (less than half the set's usual size), "
            "`long_rep` (more than twice the usual duration), `cut_uncertain`, `several_reps_inside`, `no_rep_found`.",
            "- A rep is usable if its recording was usable in phase 3 and it has no hard flag.",
            "- **Units** (the table counts recordings): `rep` = the authors' single repetition, "
            "`execution` = one KERAAL execution, `cut_rep` = a repetition we cut from a set (its labels belong to "
            "the SET: `label_scope = set`), `multi_rep_file` = a file that should hold one repetition but holds "
            "several (kept whole, `label_scope = file`).",
            "- `cut_reliability`: `counts_checked` (KIMORE: counts compared with hand annotations; boundaries not "
            "verified), `uncertain` (pelvis rotation: not valid repetitions), `not_checked` (MobiPhysio: no "
            "annotations to compare with), `not_cut` (we did not cut it).",
            "- See `cutting_check.png`: the movement signal with the reps found (blue) and, for UI-PRMD, the "
            "authors' cuts (red lines).", "",
            "## Checks against known answers", ""]
```

<div dir="rtl" markdown="1">

- **368** — تعليق فاصل: التقرير يبدأ هنا.
- **371–373** — كل مجموعة بالترتيب المعتاد، وعدد علاماتها (‏`"a;b"` ← `a` و `b`).
- **374** — التسجيلات التي قُطّعت.
- **375–383** — صف واحد في الجدول:
  - التسجيلات الداخلة، وكيف عولجت، والتكرارات الخارجة، والتكرارات الصالحة؛
  - التكرارات لكل مجموعة (الوسيط والمدى)؛
  - الوحدات (كم `rep` و `execution` و `cut_rep` و `multi_rep_file`)؛
  - الإشارات المستخدمة، والعلامات.
- **385–404** — نص Markdown:
  - الجدول، والإعدادات (مبنية من الثوابت، فيُظهر التقرير دائمًا الأرقام المستخدمة فعلًا)؛
  - معاني العلامات، والوحدات، وقيم `cut_reliability`؛
  - عنوان قسم الفحوص.

## الأسطر 407–444 — `draw_cutting_check()`: الصورة

</div>

```python
def draw_cutting_check(uiprmd_key: dict | None) -> str:
    """One example per dataset/exercise kind: the signal and the reps found."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    examples = []
    for d in ("kimore", "mobiphysio"):
        if (INTERIM / "3_clean" / d / "recordings.pkl").exists():
            seen = set()
            for base, views in by_recording(load_dataset(d, "3_clean")).items():
                if views[0].exercise not in seen and views[0].meta.get("usable") and len(seen) < 5:
                    seen.add(views[0].exercise)
                    examples.append(views[0])
    if uiprmd_key:
        sets = [v[0] for b, v in by_recording(load_dataset("uiprmd", "3_clean")).items() if not v[0].segmented]
        examples += [next(r for r in sets if r.exercise == ex) for ex in ("side_lunge", "standing_shoulder_extension")]
    fig, axes = plt.subplots(len(examples), 1, figsize=(11, 1.9 * len(examples)), squeeze=False)
    for ax, r in zip(axes[:, 0], examples):
        s, kind = signal_of(r)
        t = r.extra["time_s"]
        ax.plot(t, s, color="#444444", lw=1)
        found = find_reps(s, r.fps)
        for a, k, b, _ in found:
            ax.axvspan(t[a], t[b], color="#1f6feb", alpha=0.18)
            ax.plot(t[k], s[k], "x", color="#1f6feb")
        base = r.rec_id.split("@")[0]
        if uiprmd_key and base in uiprmd_key:
            for a, b in uiprmd_key[base]:
                ax.axvline(a, color="#d1242f", lw=0.8)
        ax.set_title(f"{base} [{r.exercise}] signal: {kind}, {len(found)} reps", fontsize=8)
        ax.tick_params(labelsize=7)
    axes[-1, 0].set_xlabel("time (s)")
    fig.tight_layout()
    out = INTERIM / "4_reps" / "cutting_check.png"
    fig.savefig(out, dpi=100)
    plt.close(fig)
    return str(out)
```

<div dir="rtl" markdown="1">

- **409–411** — ‏matplotlib، ترسم في ملف بدون نافذة.
- **413–420** — مثال صالح واحد لكل تمرين من KIMORE و MobiPhysio (حتى 5 لكل منهما).
- **421–423** — مجموعتان كاملتان من UI-PRMD: واحدة بإشارة بسيطة (الطعنة الجانبية) وواحدة بالإشارة العامة (مدّ الكتف).
- **424–438** — لكل مثال:
  - الإشارة كخط رمادي؛
  - كل تكرار وُجد كشريط أزرق، مع × عند قمته؛
  - في UI-PRMD، بداية كل تكرار عند المؤلفين كخط أحمر.
- **439–444** — التسميات، والحفظ في `4_reps/`، والإغلاق.

## الأسطر 447–477 — `main()`

</div>

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/3_clean")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "3_clean" / d / "recordings.pkl").exists()]
    all_stats, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, stats, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_stats += stats
        print(f"    {len(stats)} recordings -> {sum(s['reps_out'] for s in stats)} reps "
              f"({len(out)} with all views), {len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_stats)
    path = INTERIM / "4_reps" / "stats.csv"
    if path.exists():                                   # keep the stats of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    md = stats_markdown(df)
    key = None
    if (INTERIM / "1_read" / "uiprmd" / "recordings.pkl").exists() and (INTERIM / "3_clean" / "uiprmd").exists():
        key = uiprmd_answer_key()
        md += check_uiprmd(key)[0]
    if "kimore" in set(df.dataset):
        md += check_kimore(df)
    md += check_single_files(df)
    print("report:", write_report("4_reps", "Phase 4 (CUT REPS) report", "cut_reps", timings, md))
    print("check picture:", draw_check("4_reps", "Phase 4 check (one repetition each)"))
    print("cutting picture:", draw_cutting_check(key))
```

<div dir="rtl" markdown="1">

- **448–451** — سطر الأوامر؛ لا أسماء ← كل مجموعة لها نتيجة من المرحلة 3.
- **453–460** — قطّع كل مجموعة، وقِس وقتها، واطبع سطرًا واحدًا (تسجيلات ← تكرارات، بكل المناظر، التحذيرات، الثواني).
- **461–466** — احفظ `stats.csv`، مع الاحتفاظ بصفوف المجموعات التي لم يُعد تشغيلها هذه المرة.
- **467** — جدول التقطيع.
- **468–471** — فحص UI-PRMD (يحتاج المرحلة 1 والمرحلة 3 لـ UI-PRMD).
- **472–473** — فحص KIMORE.
- **474** — فحص الملفات المفردة.
- **475–477** — التقرير، وصورة الهياكل، وصورة التقطيع.

## الأسطر 480–481

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **480–481** — شغّل `main()` عند تشغيل الملف مباشرة.

---

## الخلاصة
- المجموعات (‏KIMORE، MobiPhysio) تُقطَّع إلى تكرارات. ملفات التكرار الواحد وتنفيذات KERAAL تبقى كاملة، مع فحص. ومجموعات
  UI-PRMD الكاملة تُستخدم فقط كمفتاح إجابة.
- كل تسجيل يصبح إشارة واحدة ترتفع في كل تكرار:
  - إشارة بسيطة حيث الحركة واضحة (الوركان للأسفل، الرسغ للأعلى، الكاحل للأعلى)؛
  - وإلا الاتجاه الرئيسي للحركة.
- التكرار قمة بارزة (بروز) تعود إلى الأسفل. يمتد من آخر لحظة راحة إلى أول لحظة عودة للراحة، مثل عدّاد التطبيق.
- مقاسًا على إجابات معروفة:
  - ‏UI-PRMD: ‏93.5% أعداد صحيحة تمامًا، و 99% من التكرارات الحقيقية وُجدت؛
  - أعداد KIMORE اليدوية: ‏85–89% صحيحة تمامًا للسكوات ورفع الذراعين؛
  - دوران الحوض ضعيف ومعلَّم.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
