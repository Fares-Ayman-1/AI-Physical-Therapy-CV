<div dir="rtl" markdown="1">

# ‏08 — المرحلة 2 (MAP): هيكل واحد ومجموعة محاور واحدة

بعد المرحلة 1 أصبحت كل مجموعة بيانات قائمة من كائنات `Recording`، لكن لكل منها ما زال هيكله الخاص (22 أو 25 أو 21 أو 33 مفصلًا)،
ووحداته الخاصة (سم، متر، كسور من الصورة…)، و**محاوره** الخاصة (أي اتجاه هو الأعلى، واليسار، ونحو الكاميرا).
المرحلة 2 تحوّلها كلها إلى:

- **‏13 مفصلًا مشتركًا** (الرأس، الكتفان، المرفقان، الرسغان، الوركان، الركبتان، الكاحلان) بترتيب MediaPipe، و
- **مجموعة محاور واحدة**: ‏x = يمين الصورة، y = الأعلى، z = نحو الكاميرا.

وهي أيضًا **تفحص** النتيجة (اختبار المرآة، اختبار المواجهة، اختبار الجهة، نسب الجسم). هذه الفحوص وجدت ثلاث مشاكل حقيقية في البيانات
الخام (جهات IRDS معكوسة، و s07/s10 في UI-PRMD يستخدمان اليسار، وملفات BlazePose المنحرفة في KERAAL)، ثم أُصلحت في القارئات.

</div>

```
1_read/<dataset>  --map_recording()-->  2_mapped/<dataset>   (+ checks.csv, report.md, skeleton_check.png)
```

<div dir="rtl" markdown="1">

---

**الملف:** [`data_pipeline/map.py`](../../../data_pipeline/map.py) — 262 سطرًا

## الأسطر 1–20 — التوثيق

</div>

```python
"""Phase 2 (MAP): every skeleton -> our common 13 joints, in ONE set of axes.

    python -m data_pipeline.map                 # every dataset found in data/interim/1_read
    python -m data_pipeline.map irds kimore     # only some

Common axes (the camera's point of view, right-handed):
    x = to the RIGHT of the image,  y = UP,  z = TOWARD the camera
A person facing the camera then has the left shoulder on the image right and the toes toward +z.
Each dataset is turned into these axes with a ROTATION only (never a mirror flip), so a left arm
always stays a left arm. The rotations were measured on the data (see AXES below).

Output (data/interim/2_mapped/): <dataset>/recordings.pkl, index.csv, warnings.txt,
report.md (with the checks below) and skeleton_check.png.

Checks written to the report:
  mirror test  the body is not a mirror image: (left hip - right hip) x up must point where the toes point
  facing       share of frames where the left shoulder is on the image right (person faces the camera)
  side test    in one-side exercises (e.g. "elbow_flexion_left") the named side moves more
  proportions  bone lengths / torso length per dataset (shows how the skeletons differ)
"""
```

<div dir="rtl" markdown="1">

- **3–4** — الأوامر.
- **6–8** — المحاور المشتركة، وكيف يبدو الشخص المواجه للكاميرا فيها.
- **9–10** — **دوران فقط، وليس عكسًا كالمرآة أبدًا**: المرآة ستحوّل الذراع اليسرى إلى يمنى.
- **12–13** — المخرجات.
- **15–19** — الفحوص الأربعة.

## الأسطر 21–33 — الاستيراد

</div>

```python
from __future__ import annotations

import argparse
import re
import time

import numpy as np
import pandas as pd

from .readers.common import Log
from .recording import INTERIM, Recording, load_dataset, save_dataset
from .report import ORDER, TITLES, draw_check, write_report
from .skeletons import COMMON_13, SKELETONS, TO_COMMON_13
```

<div dir="rtl" markdown="1">

- **24** — `re` (لإيجاد "left"/"right" في نهاية اسم التمرين).
- **30–33** — `Log`، وأدوات Recording، ودوال وقوائم التقرير، وجداول الهياكل.

## الأسطر 35–56 — الإعدادات المقاسة على البيانات

</div>

```python
CANONICAL_AXES = "common: x right (image), y up, z toward the camera"

# (sign x, sign y, sign z) per dataset = a 180-degree turn (2 signs -1) or nothing.
# Measured in phase 2 on the raw data (person's left, up and toe directions):
AXES = {
    "uiprmd": (1, 1, 1),       # Brekel: left +x, up +y, toes +z            -> already the common axes
    "irds": (-1, 1, -1),       # Kinect: left -x, up +y, toes -z            -> turn 180 deg around y
    "kimore": (-1, 1, -1),     # Kinect, same as irds
    "execheck": (1, -1, -1),   # authors' frame: left +x, up -y, toes -z    -> turn 180 deg around x
    "keraal": (1, -1, -1),     # MediaPipe image: left +x, y down, toes -z  -> turn 180 deg around x
    "mobiphysio": (1, -1, -1),
    "qevd": (1, -1, -1),
}
UNITS = {"cm": ("m", 0.01), "m": ("m", 1.0), "spine_lengths": ("spine_lengths", 1.0),
         "normalized": ("image_heights", 1.0)}
TOES = {  # source points used only for the mirror test
    "uiprmd_kinect_22": ("LeftFoot", "RightFoot", "LeftLegToes", "RightLegToes"),
    "kinect_v2_25": ("AnkleLeft", "AnkleRight", "FootLeft", "FootRight"),
    "azure_21": ("ANKLE_LEFT", "ANKLE_RIGHT", "FOOT_LEFT", "FOOT_RIGHT"),
    "mediapipe_33": ("left_ankle", "right_ankle", "left_foot_index", "right_foot_index"),
}
J = {n: i for i, n in enumerate(COMMON_13)}
```

<div dir="rtl" markdown="1">

- **35** — نص المحاور الذي يُحفظ في كل تسجيل محوّل.
- **37–47** — `AXES`: لكل مجموعة، الإشارة التي نضرب بها x و y و z. ‏إشارتان `-1` = دوران 180° (دوران حقيقي)؛ وإشارة واحدة
  أو ثلاث ستكون مرآة — وملف الاختبار يتحقق أن ذلك لا يحدث أبدًا. التعليقات تقول ما **قسناه** في كل مجموعة: إلى أين يشير
  يسار الشخص، واتجاه "الأعلى"، وأصابع القدم.
  - ‏UI-PRMD مطابقة للمحاور المشتركة أصلًا.
  - ‏Kinect ‏(IRDS و KIMORE): اليسار ‏−x والأصابع ‏−z ← دوران 180° حول المحور العمودي.
  - ‏ExeCheck وصور MediaPipe: ‏y تشير للأسفل ← دوران 180° حول محور اليسار–اليمين.
- **48–49** — `UNITS`: الوحدة الجديدة والمعامل (سم × 0.01 ← متر؛ كسور MediaPipe ← "ارتفاعات الصورة").
- **50–55** — `TOES`: نقاط الكاحل والأصابع لكل هيكل، يستخدمها اختبار المرآة فقط (ليست من المفاصل الـ 13).
- **56** — `J`: اسم المفصل المشترك ← العمود (`J["left_hip"]` = 7).

## الأسطر 59–69 — `to_common_axes()`

</div>

```python
# ---------------------------------------------------------------- conversion
def to_common_axes(rec: Recording, points: np.ndarray) -> np.ndarray:
    """[T, K, 3] source coordinates -> common axes and units (metres where known)."""
    p = points.astype(np.float64).copy()
    if rec.units == "normalized":                       # fractions of width / height -> same unit
        w, h = rec.meta.get("width"), rec.meta.get("height")
        aspect = (w / h) if w and h else 1.0
        p[..., 0] *= aspect
        p[..., 2] *= aspect                             # MediaPipe z uses the scale of x
    p *= UNITS[rec.units][1]
    return p * np.array(AXES[rec.dataset], dtype=np.float64)
```

<div dir="rtl" markdown="1">

- **62** — نسخة float64 (لا نغيّر بيانات المرحلة 1 أبدًا).
- **63–67** — ‏MediaPipe تعطي x ككسر من **العرض** و y ككسر من **الارتفاع**. في فيديو 640×480 خطوة 0.1 في x تساوي 64 بكسل
  بينما 0.1 في y تساوي 48 بكسل. ضرب x (و z الخاص بـ MediaPipe، الذي يستخدم مقياس x) في العرض ÷ الارتفاع يضع كل شيء بوحدة
  "ارتفاعات الصورة"، فتصح الزوايا.
- **68** — معامل الوحدة (سم ← متر).
- **69** — اضرب في إشارات المجموعة (الدوران).

## الأسطر 72–83 — `confidence()`: مقدار الثقة في كل نقطة

</div>

```python
def confidence(rec: Recording, idx: list[int]) -> np.ndarray:
    """0..1 per joint and frame: Kinect tracking (2 -> 1, inferred -> 0.5), MediaPipe visibility,
    else 1. Always 0 where the joint is missing (NaN)."""
    T = rec.n_frames
    if "tracking" in rec.extra:
        c = np.select([rec.extra["tracking"] == 2, rec.extra["tracking"] == 1], [1.0, 0.5], 0.0)[:, idx]
    elif "visibility" in rec.extra:
        c = np.nan_to_num(rec.extra["visibility"][:, idx], nan=0.0)
    else:
        c = np.ones((T, len(idx)))
    c[~np.isfinite(rec.joints[:, idx]).all(axis=2)] = 0.0
    return c.astype(np.float32)
```

<div dir="rtl" markdown="1">

- **76–77** — حالة تتبع Kinect: ‏2 (متتبَّع) ← 1.0، و 1 (مُستنتج، تخمين) ← 0.5، و 0 ← 0. ‏`np.select` تختار قيمة حسب أول شرط صحيح؛
  و `[:, idx]` تُبقي المفاصل الـ 13.
- **78–79** — درجة ظهور MediaPipe (‏0–1)، و NaN ← 0.
- **80–81** — المجموعات الأخرى ليس لها قيمة جودة ← 1.
- **82** — حيث تكون النقطة مفقودة، الثقة دائمًا 0.

## الأسطر 86–101 — `map_recording()`: تسجيل واحد ← الهيكل المشترك

</div>

```python
def map_recording(rec: Recording) -> Recording:
    src = SKELETONS[rec.skeleton]
    idx = [src.index(n) for n in TO_COMMON_13[rec.skeleton]]
    joints = to_common_axes(rec, rec.joints[:, idx]).astype(np.float32)
    extra = {"confidence": confidence(rec, idx)}
    for key in ("time_s", "frame_index"):
        if key in rec.extra:
            extra[key] = rec.extra[key]
    if "world" in rec.extra:                            # MediaPipe 3D in metres (hip-centred)
        extra["world"] = (rec.extra["world"][:, idx] * np.array([1, -1, -1])).astype(np.float32)
    meta = dict(rec.meta)
    meta.update(axes=CANONICAL_AXES, source_skeleton=rec.skeleton, source_units=rec.units,
                depth_reliable=rec.units != "normalized")
    return Recording(rec_id=rec.rec_id, dataset=rec.dataset, subject=rec.subject, exercise=rec.exercise,
                     skeleton="common_13", joints=joints, units=UNITS[rec.units][0], fps=rec.fps,
                     segmented=rec.segmented, labels=rec.labels, meta=meta, extra=extra)
```

<div dir="rtl" markdown="1">

- **87–88** — قائمة مفاصل المصدر وأرقام الأعمدة الـ 13 التي نأخذها.
- **89** — خذ هذه المفاصل الـ 13 وحوّل محاورها ووحداتها.
- **90** — الثقة.
- **91–93** — احتفظ بأزمنة الإطارات وأرقامها (تحتاجها المرحلة 3).
- **94–95** — نقاط العالم من MediaPipe: نفس المفاصل الـ 13، ونفس الدوران (بدون تصحيح النسبة: هي بالمتر أصلًا).
- **96–98** — انسخ meta وأضف: المحاور المشتركة، والهيكل والوحدات الأصلية، و `depth_reliable`
  (‏False لبيانات صور MediaPipe، لأن z فيها تخمين تقريبي فقط).
- **99–101** — تسجيل جديد بهيكل `common_13`؛ والوسوم بلا تغيير.

## الأسطر 104–118 — `mirror_test()`

</div>

```python
# ---------------------------------------------------------------- checks
def mirror_test(rec: Recording) -> float | None:
    """Share of frames where the body is NOT a mirror image (should be ~1)."""
    names = SKELETONS[rec.skeleton]
    if rec.skeleton not in TOES:
        return None
    pts = to_common_axes(rec, rec.joints)
    g = lambda n: pts[:, names.index(n)]
    m = TO_COMMON_13[rec.skeleton]
    lh, rh, ls, rs = g(m[J["left_hip"]]), g(m[J["right_hip"]]), g(m[J["left_shoulder"]]), g(m[J["right_shoulder"]])
    la, ra, lt, rt = (g(n) for n in TOES[rec.skeleton])
    up = (ls + rs) / 2 - (lh + rh) / 2
    hand = np.einsum("ti,ti->t", np.cross(lh - rh, up), (lt - la + rt - ra) / 2)
    ok = np.isfinite(hand)
    return float((hand[ok] > 0).mean()) if ok.any() else None
```

<div dir="rtl" markdown="1">

- **107–109** — يحتاج نقاط الأصابع، لذا يعمل على هيكل **المصدر**.
- **110** — حوّل كل نقاط المصدر إلى المحاور المشتركة.
- **111** — `g(name)` = ذلك المفصل في كل الإطارات.
- **113** — الورك والكتف الأيسر والأيمن.
- **114** — الكاحلان والأصابع.
- **115** — "الأعلى" = من منتصف الوركين إلى منتصف الكتفين.
- **116** — لكل إطار: `cross(الورك الأيسر − الورك الأيمن، الأعلى)` · `(اتجاه الأصابع)`. موجب = جسم حقيقي.
- **117–118** — نسبة الإطارات ذات القيمة الموجبة.

> **فكرة أساسية — اختبار المرآة.** لشخص حقيقي (محاور يمينية): الخط من الورك الأيمن إلى الأيسر، مضروبًا ضربًا اتجاهيًا (cross)
> في "الأعلى"، يشير **للأمام** — حيث تشير أصابع القدم. وفي صورة المرآة يشير للخلف. مثال، شخص يواجه الكاميرا:
> من الورك الأيمن إلى الأيسر = ‏(1, 0, 0)، والأعلى = ‏(0, 1, 0)، والضرب الاتجاهي = ‏(0, 0, 1) = نحو الكاميرا؛ والأصابع تشير
> أيضًا إلى ‏+z ← الضرب النقطي > 0 ✓. تبديل وسمي اليسار/اليمين (أو قلب محور واحد) يجعله سالبًا.

## الأسطر 121–125 — `facing_share()`

</div>

```python
def facing_share(m: Recording) -> float | None:
    """Share of frames with the left shoulder on the image right (= facing the camera)."""
    d = m.joints[:, J["left_shoulder"], 0] - m.joints[:, J["right_shoulder"], 0]
    ok = np.isfinite(d)
    return float((d[ok] > 0).mean()) if ok.any() else None
```

<div dir="rtl" markdown="1">

- **123–125** — نسبة الإطارات التي يكون فيها x للكتف الأيسر أكبر من x للكتف الأيمن
  (الكتف الأيسر على يمين الصورة = الشخص يواجه الكاميرا).

## الأسطر 128–130 — كلمات تميّز الذراع من الساق

</div>

```python
ARM_WORDS = ("elbow", "shoulder", "arm", "abduction", "scaption", "extension", "rotation", "flexion")
LEG_WORDS = ("leg", "knee", "hip", "tap", "step")
EXECHECK_ONE_SIDE = {"high_knee_raise", "hip_abduction", "leg_extension", "shoulder_external_rotation"}
```

<div dir="rtl" markdown="1">

- **128–129** — كلمات في أسماء التمارين تعني تمرين ذراع أو ساق.
- **130** — تمارين ExeCheck التي تُؤدى بجهة واحدة فقط (المعلَّمة [L] في جدول المؤلفين).

## الأسطر 133–149 — `stated_side()`: أي جهة يجب أن تتحرك

</div>

```python
def stated_side(m: Recording) -> tuple[str, str] | None:
    """(side, limb) the exercise says should move, e.g. ('left', 'arm'); None if not one-sided."""
    ex = m.exercise
    side = m.meta.get("side")
    if m.dataset == "execheck":
        if ex not in EXECHECK_ONE_SIDE:
            return None                                  # both sides move (squat, lunge, both arms, ...)
        side = "right" if m.meta.get("mirrored") else "left"   # [L] in the authors' table; mirror = right
    m_side = re.search(r"(left|right)$", ex)
    side = m_side.group(1) if m_side else side
    if side not in ("left", "right"):
        return None
    if any(w in ex for w in LEG_WORDS) and not any(w in ex for w in ("shoulder", "elbow")):
        return side, "leg"
    if any(w in ex for w in ARM_WORDS):
        return side, "arm"
    return None
```

<div dir="rtl" markdown="1">

- **136** — الجهة التي كتبها القارئ في `meta` (إن وُجدت).
- **137–140** — ‏ExeCheck: التمارين أحادية الجهة فقط؛ الأصلية تستخدم اليسار، والنسخ المعكوسة اليمين.
- **141–142** — الاسم الذي ينتهي بـ `left`/`right` يفوز (مثل `elbow_flexion_right`).
- **143–144** — لا جهة ← لا اختبار.
- **145–148** — قرّر ساق أم ذراع من الكلمات ("shoulder"/"elbow" تعنيان ذراعًا حتى لو ظهرت "extension").
- **149** — لا يمكن التحديد ← لا اختبار.

## الأسطر 152–164 — `side_test()`

</div>

```python
def side_test(m: Recording) -> bool | None:
    """True if the named side moves more than the other side (wrist for arms, ankle for legs)."""
    s = stated_side(m)
    if s is None:
        return None
    side, limb = s
    end = "wrist" if limb == "arm" else "ankle"
    hip = (m.joints[:, J["left_hip"]] + m.joints[:, J["right_hip"]]) / 2
    move = {k: np.nanstd(m.joints[:, J[f"{k}_{end}"]] - hip, axis=0).sum() for k in ("left", "right")}
    if not all(np.isfinite(v) for v in move.values()):
        return None
    other = "right" if side == "left" else "left"
    return bool(move[side] > move[other])
```

<div dir="rtl" markdown="1">

- **158** — قِس الرسغ لتمارين الذراع، والكاحل لتمارين الساق.
- **159** — منتصف الوركين (طرحه يزيل المشي أو تمايل الجسم كله).
- **160** — كم تتحرك نقطة نهاية كل جهة: الانحراف المعياري عبر الزمن، مجموعًا على x و y و z.
- **161–162** — لا يمكن القياس ← لا إجابة.
- **163–164** — صحيح إن تحركت الجهة المذكورة أكثر من الأخرى.

> هذا الاختبار اكتشف مشكلتين في الوسوم: إيماءات IntelliRehabDS "اليسرى" حرّكت الذراع **اليمنى** في 97.5% من الملفات
> (الأسماء كانت معكوسة)، والشخصان s07 و s10 في UI-PRMD استخدما الجهة اليسرى. بعد إصلاح القارئات: ينجح 97.5% و 98.5%.

## الأسطر 167–181 — `proportions()`

</div>

```python
def proportions(m: Recording) -> dict:
    """Median bone lengths divided by the torso length (mid-shoulder to mid-hip)."""
    p = m.joints
    seg = lambda a, b: np.linalg.norm(p[:, J[a]] - p[:, J[b]], axis=1)
    torso = np.linalg.norm((p[:, J["left_shoulder"]] + p[:, J["right_shoulder"]]) / 2
                           - (p[:, J["left_hip"]] + p[:, J["right_hip"]]) / 2, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return {
            "shoulder width": np.nanmedian(seg("left_shoulder", "right_shoulder") / torso),
            "hip width": np.nanmedian(seg("left_hip", "right_hip") / torso),
            "upper arm": np.nanmedian((seg("left_shoulder", "left_elbow") + seg("right_shoulder", "right_elbow")) / 2 / torso),
            "forearm": np.nanmedian((seg("left_elbow", "left_wrist") + seg("right_elbow", "right_wrist")) / 2 / torso),
            "thigh": np.nanmedian((seg("left_hip", "left_knee") + seg("right_hip", "right_knee")) / 2 / torso),
            "shin": np.nanmedian((seg("left_knee", "left_ankle") + seg("right_knee", "right_ankle")) / 2 / torso),
        }
```

<div dir="rtl" markdown="1">

- **170** — `seg(a, b)` = طول العظمة a–b في كل إطار.
- **171–172** — طول الجذع: من منتصف الكتفين إلى منتصف الوركين.
- **173** — أخفِ التحذيرات للإطارات التي فيها شيء مفقود (القسمة على NaN).
- **174–181** — وسيط كل طول ÷ الجذع: عرض الكتفين، عرض الوركين، الذراع العلوية، الساعد، الفخذ، الساق
  (متوسط اليسار واليمين). القسمة على الجذع تجعل الطويل والقصير قابلين للمقارنة.

## الأسطر 184–206 — `run_dataset()`: تحويل مجموعة واحدة

</div>

```python
# ---------------------------------------------------------------- run
def run_dataset(name: str):
    log = Log(name)
    src = load_dataset(name, "1_read")
    out, checks = [], []
    for rec in src:
        if rec.skeleton not in TO_COMMON_13:
            log.warn(f"{rec.rec_id}: no mapping for skeleton {rec.skeleton}")
            continue
        m = map_recording(rec)
        c = {"mirror_ok": mirror_test(rec), "facing": facing_share(m), "side_ok": side_test(m),
             **proportions(m)}
        m.meta.update(mirror_test=round(c["mirror_ok"], 3) if c["mirror_ok"] is not None else None,
                      facing_camera=round(c["facing"], 3) if c["facing"] is not None else None,
                      side_test=c["side_ok"])
        if c["mirror_ok"] is not None and c["mirror_ok"] < 0.5:
            log.warn(f"{rec.rec_id}: mirror test failed in {1 - c['mirror_ok']:.0%} of frames")
        if c["side_ok"] is False:
            log.warn(f"{rec.rec_id}: '{rec.exercise}' but the other side moves more")
        out.append(m)
        checks.append({"dataset": name, "camera": rec.meta.get("camera", "front"), **c})
    save_dataset(name, out, log.items, stage="2_mapped")
    return out, checks, log
```

<div dir="rtl" markdown="1">

- **187** — حمّل المجموعة من `1_read`.
- **189–192** — هيكل بدون تحويل ← تحذير.
- **193** — حوّله.
- **194–195** — شغّل الفحوص.
- **196–198** — احفظ النتائج في meta التسجيل (لتستطيع المراحل اللاحقة الفلترة، مثل حذف التسجيلات التي تفشل في اختبار الجهة).
- **199–202** — تحذيرات للفحوص الفاشلة.
- **205** — احفظ في `2_mapped/`.

## الأسطر 209–235 — `checks_markdown()`: جزء الفحوص في التقرير

</div>

```python
def checks_markdown(checks: pd.DataFrame) -> list[str]:
    rows = []
    for d in [x for x in ORDER if x in set(checks["dataset"])]:
        c = checks[checks.dataset == d]
        front = c[c.camera == "front"]
        side = c["side_ok"].dropna().astype(bool)
        rows.append({
            "Dataset": TITLES[d],
            "Mirror test (frames OK)": f"{c['mirror_ok'].mean():.1%}",
            "Faces camera (front views)": f"{front['facing'].mean():.1%}" if len(front) else "-",
            "Side test (one-side exercises)": f"{side.mean():.1%} of {len(side)}" if len(side) else "-",
        })
    props = (checks.groupby("dataset")[["shoulder width", "hip width", "upper arm", "forearm", "thigh", "shin"]]
             .median().reindex([d for d in ORDER if d in set(checks["dataset"])]).round(2))
    props.index = [TITLES[d] for d in props.index]
    return [
        "## Checks", "",
        pd.DataFrame(rows).to_markdown(index=False), "",
        "- **Mirror test**: (left hip - right hip) x up must point where the toes point. "
        "100% = the body is a real body, not a mirror image (left/right correct).",
        "- **Faces camera**: left shoulder on the image right. Expected ~100% for front views.",
        "- **Side test**: in exercises named left/right, that side's wrist (arms) or ankle (legs) moves more.", "",
        "## Body proportions (median length / torso length)", "",
        props.to_markdown(), "",
        "Big differences between rows come from how each skeleton defines its points "
        "(e.g. Kinect puts the hips close together). Phase 3 must not assume one body shape.", "",
    ]
```

<div dir="rtl" markdown="1">

- **211–220** — صف لكل مجموعة: نسبة اختبار المرآة، نسبة المواجهة (تسجيلات الكاميرا الأمامية فقط)، نسبة اختبار الجهة
  وعدد التسجيلات التي لها جهة.
- **221–223** — جدول النسب: الوسيط لكل مجموعة، بالترتيب المعتاد، مقرّبًا.
- **224–235** — نص Markdown: الجدولان وشروحهما.

## الأسطر 238–258 — `main()`

</div>

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="default: every dataset in data/interim/1_read")
    args = p.parse_args()
    names = args.datasets or [d for d in ORDER if (INTERIM / "1_read" / d / "recordings.pkl").exists()]
    all_checks, timings = [], {}
    for name in names:
        t0 = time.time()
        print(f"=== {name}")
        out, checks, log = run_dataset(name)
        timings[name] = time.time() - t0
        all_checks += checks
        print(f"    {len(out)} recordings mapped, {len(log.items)} warnings, {timings[name]:.0f} s")
    df = pd.DataFrame(all_checks)
    path = INTERIM / "2_mapped" / "checks.csv"
    if path.exists():                                   # keep the checks of datasets not run this time
        old = pd.read_csv(path)
        df = pd.concat([old[~old["dataset"].isin(names)], df], ignore_index=True)
    df.to_csv(path, index=False)
    print("report:", write_report("2_mapped", "Phase 2 (MAP) report", "map", timings, checks_markdown(df)))
    print("check picture:", draw_check("2_mapped", "Phase 2 check (common 13 joints, common axes)"))
```

<div dir="rtl" markdown="1">

- **242** — لم تُعطَ أسماء ← كل مجموعة لها نتيجة من المرحلة 1.
- **244–250** — حوّل كل مجموعة واطبع سطرًا.
- **251–256** — احفظ كل صفوف الفحص في `checks.csv`؛ وصفوف المجموعات التي لم يُعد تشغيلها هذه المرة تُحفظ من الملف السابق
  (فتشغيل `map keraal` وحده يعطي تقريرًا كاملًا).
- **257–258** — تقرير وصورة فحص `2_mapped`.

## الأسطر 261–262

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **261–262** — شغّل `main()` عند التشغيل المباشر.

---

## الخلاصة
- اختر 13 مفصلًا، حوّل الوحدات، و**أدِر** (لا تعكس أبدًا) كل مجموعة إلى x لليمين / y للأعلى / z نحو الكاميرا.
- كسور MediaPipe تُضرب في العرض ÷ الارتفاع لتصح الزوايا.
- كل تسجيل محوّل يحصل على **ثقة** لكل مفصل ويحتفظ بأزمنته.
- الفحوص (المرآة، المواجهة، الجهة، النسب) تثبت أن اليسار/اليمين والمحاور صحيحة — ووجدت 3 مشاكل حقيقية في البيانات.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
