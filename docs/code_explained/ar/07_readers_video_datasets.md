<div dir="rtl" markdown="1">

# ‏07 — قارئات مجموعات بيانات الفيديو

‏KERAAL و MobiPhysio و QEVD تعطينا **فيديوهات**. للحصول على الهياكل نشغّل **MediaPipe بأنفسنا** — نفس نموذج التطبيق —
فتبدو هذه الهياكل تمامًا مثل ما سيراه التطبيق. هذه الصفحة تشرح مشغّل MediaPipe ‏(`video_pose.py`) والقارئات الثلاثة التي تستخدمه.

</div>

```
video file --video_pose.pose_from_video()--> 33 points per frame (cached .npz)
           --reader--> Recording (+ labels from XML / CSV / JSON)
```

<div dir="rtl" markdown="1">

---

## ‏`readers/video_pose.py` — MediaPipe على ملف فيديو، مع ذاكرة مؤقتة

**الملف:** [`data_pipeline/readers/video_pose.py`](../../../data_pipeline/readers/video_pose.py) — 80 سطرًا

### الأسطر 1–6 — التوثيق

</div>

```python
"""Run MediaPipe Pose on a video file (for MobiPhysio and QEVD, which only have videos).

Uses the same model file as the app (prototype/models/pose_landmarker_<model>.task), so the
skeletons look exactly like what the app produces. Results are cached in
data/interim/_pose_cache/<dataset>/ so every video is processed only once.
"""
```

<div dir="rtl" markdown="1">

- **3–5** — نفس ملف نموذج التطبيق؛ والنتائج **تُحفظ مؤقتًا (cache)**: كل فيديو يُعالج مرة واحدة، والتشغيلات اللاحقة
  تحمّل النتيجة المحفوظة في جزء من الثانية.

### الأسطر 7–20 — الاستيراد، إسكات الرسائل، مجلد النموذج

</div>

```python
from __future__ import annotations

import os
from pathlib import Path

for _var, _value in (("TF_CPP_MIN_LOG_LEVEL", "2"), ("GLOG_minloglevel", "2")):
    os.environ.setdefault(_var, _value)

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from ..recording import INTERIM, ROOT  # noqa: E402

MODEL_DIR = ROOT / "prototype" / "models"
```

<div dir="rtl" markdown="1">

- **12–13** — أخفِ رسائل TensorFlow التقنية (يجب أن يحدث هذا قبل استيراد `cv2`/MediaPipe — ولهذا تحمل الاستيرادات
  التالية `# noqa: E402`، أي "الاستيراد ليس في الأعلى عن قصد").
- **18** — `INTERIM` (مكان الذاكرة المؤقتة) و `ROOT` (مجلد المشروع).
- **20** — مجلد نماذج التطبيق: `prototype/models/`.

### الأسطر 23–30 — الدالة والتحقق من الذاكرة المؤقتة

</div>

```python
def pose_from_video(video: Path, dataset: str, model: str = "full", stride: int = 1) -> dict:
    """-> {joints [T,33,3] (x, y fraction of the image, z depth), visibility [T,33],
           world [T,33,3] (metres, hip-centred), frame_index [T], fps, video_fps, width, height}.
    stride=2 keeps every 2nd frame (twice as fast)."""
    cache = INTERIM / "_pose_cache" / dataset / f"{video.stem}_{model}_s{stride}.npz"
    if cache.exists():
        with np.load(cache) as z:
            return {k: z[k] for k in z.files}
```

<div dir="rtl" markdown="1">

- **24–26** — ما تعيده: النقاط (كسور من الصورة + عمق تقريبي)، درجة الظهور، نقاط **العالم** (world: تقدير MediaPipe ثلاثي
  الأبعاد بالمتر، متمركز على الوركين)، أرقام الإطارات المستخدمة، الـ fps، وحجم الفيديو. ‏`stride=2` تستخدم إطارًا من كل اثنين.
- **27** — ملف الذاكرة المؤقتة: مثل `data/interim/_pose_cache/keraal/<video>_full_s1.npz`.
- **28–30** — منجز مسبقًا ← حمّله وأعده كقاموس عادي.

### الأسطر 32–43 — تحميل MediaPipe وإعداده

</div>

```python
    import mediapipe as mp
    from mediapipe.tasks import python as mp_tasks
    from mediapipe.tasks.python import vision

    model_path = MODEL_DIR / f"pose_landmarker_{model}.task"
    if not model_path.exists():
        raise FileNotFoundError(f"{model_path} not found. Run:  python prototype/download_model.py {model}")
    options = vision.PoseLandmarkerOptions(
        base_options=mp_tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1,
        min_pose_detection_confidence=0.5, min_pose_presence_confidence=0.5, min_tracking_confidence=0.5,
    )
```

<div dir="rtl" markdown="1">

- **32–34** — استورد MediaPipe فقط عندما يجب معالجة فيديو فعلًا.
- **36–38** — ملف النموذج، مع رسالة واضحة إن كان مفقودًا.
- **39–43** — نفس خيارات التطبيق (الصفحة 01): نمط VIDEO، شخص واحد، مستويات ثقة 0.5.

### الأسطر 44–48 — فتح الفيديو

</div>

```python
    cap = cv2.VideoCapture(str(video))
    video_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    nan3 = np.full((33, 3), np.nan, dtype=np.float32)
    joints, vis, world, index = [], [], [], []
```

<div dir="rtl" markdown="1">

- **44–46** — افتح الملف؛ والـ fps الخاص به (30 إن لم يُعرف) وحجمه بالبكسل.
- **47** — إطار "لا شخص": ‏33 × 3 من NaN.
- **48** — قوائم نملؤها.

### الأسطر 49–69 — حلقة الإطارات

</div>

```python
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        i = 0
        while cap.grab():                                   # grab = decode cheaply; retrieve only kept frames
            if i % stride == 0:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                res = landmarker.detect_for_video(image, int(round(i * 1000.0 / video_fps)))
                if res.pose_landmarks:
                    lms, wl = res.pose_landmarks[0], res.pose_world_landmarks[0]
                    joints.append([[p.x, p.y, p.z] for p in lms])
                    vis.append([p.visibility if p.visibility is not None else np.nan for p in lms])
                    world.append([[p.x, p.y, p.z] for p in wl])
                else:
                    joints.append(nan3)
                    vis.append(np.full(33, np.nan))
                    world.append(nan3)
                index.append(i)
            i += 1
    cap.release()
```

<div dir="rtl" markdown="1">

- **49** — أنشئ الكاشف؛ و `with` تحرره في النهاية.
- **51** — `cap.grab()` تنتقل للإطار التالي دون فك ترميزه كاملًا (رخيص)؛ وتنتهي الحلقة عند نهاية الملف.
- **52–55** — فقط إطار كل `stride` يُفك (`retrieve`) ويُحلَّل.
- **56** — ‏BGR ← RGB، ملفوفة في صورة MediaPipe.
- **57** — شغّل MediaPipe؛ والطابع الزمني بالملّي ثانية من رقم الإطار والـ fps.
- **58–62** — وُجد شخص: النقاط الـ 33 (x، y، z)، ودرجة الظهور، ونقاط العالم.
- **63–66** — لا أحد: صفوف NaN، فيحتفظ كل إطار بمكانه في الزمن.
- **67** — تذكّر أي إطار من الفيديو هو هذا الصف.
- **69** — أغلق الفيديو.

### الأسطر 70–80 — بناء النتيجة وحفظ الذاكرة المؤقتة

</div>

```python
    out = {
        "joints": np.array(joints, dtype=np.float32).reshape(-1, 33, 3),
        "visibility": np.array(vis, dtype=np.float32).reshape(-1, 33),
        "world": np.array(world, dtype=np.float32).reshape(-1, 33, 3),
        "frame_index": np.array(index, dtype=np.int32),
        "fps": np.float32(video_fps / stride), "video_fps": np.float32(video_fps),
        "width": np.int32(width), "height": np.int32(height),
    }
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, **out)
    return out
```

<div dir="rtl" markdown="1">

- **70–77** — مصفوفات numpy (‏float32 للنقاط، int32 للأرقام)، والـ fps الفعلي (`video_fps / stride`).
- **78–79** — أنشئ مجلد الذاكرة المؤقتة واحفظ مضغوطًا (`savez_compressed`).
- **80** — أعد القاموس.

---

## ‏`readers/keraal.py` — KERAAL (المجموعة 03)

**الملف:** [`data_pipeline/readers/keraal.py`](../../../data_pipeline/readers/keraal.py) — 188 سطرًا

### الأسطر 1–20 — التوثيق

</div>

```python
"""KERAAL reader (dataset 03): BlazePose (= MediaPipe) skeletons of low-back-pain exercises.

SKELETONS: we run OUR OWN MediaPipe (same model as the app) on the KERAAL videos.
The authors' blazepose/ JSON files do NOT line up with the videos we have: checked in phase 2
by drawing them on the video frames and by comparing with our MediaPipe on 6 videos - the
vertical position matches (slope 1.0) but the horizontal one is squeezed to 65-97% and shifted
by up to 19% of the image, differently in every video. That would ruin every arm angle.
Our run also has visibility values and recovers the 2 recordings whose JSON files are empty.
Use source="authors" to read their JSON files anyway (e.g. to compare).

Labels:
  - group1A (patients) + group2A (healthy): two annotators, XML files (.anvil).
    Annotator A saved UTF-16, annotator B UTF-8 -> we give the parser the raw bytes so it
    detects the encoding itself.
    Global evaluation: Correct / Incorrect / Incomplete / Motionless.
    correct = 1 (Correct), 0 (Incorrect or Incomplete), None (Motionless or annotators disagree).
  - group3 (healthy people making errors on purpose): label in the file name,
    "C" = correct, "E2B3" = error type 2 on body part 3.
Frames: one JSON key per video frame ("1.0", "2.0", ...); the videos are 10 fps.
"""
```

<div dir="rtl" markdown="1">

- **3–9** — **لماذا نشغّل MediaPipe بأنفسنا**: ملفات BlazePose الخاصة بالمؤلفين لا تنطبق على الفيديوهات التي لدينا
  (اكتشفنا ذلك في المرحلة 2 برسمها على الإطارات: مضغوطة أفقيًا 65–97% ومزاحة حتى 19%، بشكل مختلف في كل فيديو).
  هذا سيفسد كل زاوية للذراع. ‏`source="authors"` ما زالت تقرأ ملفاتهم.
- **11–18** — نوعا الوسوم: ملفات XML من **مُقيّمَين اثنين** (المجموعتان 1A/2A؛ حفظ A بـ UTF-16 و B بـ UTF-8)،
  ووسوم داخل اسم الملف (المجموعة 3: `C` أو `E2B3`).
- **16** — كيف تصبح كلمات الطبيب `correct`: ‏Correct ← 1؛ و Incorrect أو Incomplete ← 0؛
  و Motionless أو اختلاف المقيّمَين ← None.

### الأسطر 21–36 — الاستيراد والجداول

</div>

```python
from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import cv2
import numpy as np

from ..recording import Recording
from ..skeletons import MEDIAPIPE_33
from .common import Log, raw_dir
from .video_pose import pose_from_video

EXERCISES = {"CTK": "hiding_face", "ELK": "flank_stretch", "RTK": "torso_rotation"}
GROUPS = {"group1A": "patients_labelled", "group2A": "healthy_labelled", "group3": "healthy_errors_on_purpose"}
EVAL_TO_CORRECT = {"Correct": 1, "Incorrect": 0, "Incomplete": 0, "Motionless": None}
```

<div dir="rtl" markdown="1">

- **24** — قارئ XML في Python ‏(`ET`).
- **26** — ‏OpenCV، لقراءة حجم الفيديو.
- **32** — مشغّل MediaPipe أعلاه.
- **34** — رموز التمارين ← الأسماء. **35** — المجموعات الثلاث.
- **36** — كلمة التقييم ← الصحة (انظر السطر 16).

### الأسطر 39–54 — `read_blazepose()`: ملفات JSON الخاصة بالمؤلفين (محفوظة للمقارنة)

</div>

```python
def read_blazepose(path) -> np.ndarray | None:
    """-> [frames, 33, 3] in MediaPipe order (x, y = fraction of the image, z = relative depth).
    None if the file has no frames (2 files in group1A: BlazePose found nobody)."""
    frames = json.loads(path.read_text())["positions"]
    if not frames:
        return None
    keys = sorted(frames, key=float)
    n = int(float(keys[-1]))
    out = np.full((n, 33, 3), np.nan, dtype=np.float32)
    for k in keys:
        pts = frames[k]
        if not pts:
            continue
        lower = {name.lower(): xyz for name, xyz in pts.items()}
        out[int(float(k)) - 1] = [lower.get(name, (np.nan,) * 3) for name in MEDIAPIPE_33]
    return out
```

<div dir="rtl" markdown="1">

- **42–44** — الملف يحتوي `{"positions": {"1.0": {"Nose": [x, y, z], ...}, ...}}`؛ فارغ ← None.
- **45–47** — مفاتيح الإطارات مرتبة كأرقام؛ ومصفوفة NaN لكل الإطارات.
- **48–53** — املأ كل إطار؛ أسماء المفاصل تُطابق بالحروف الصغيرة مع أسماء MediaPipe (‏KERAAL تكتب `Left_shoulder`
  و MediaPipe تكتب `left_shoulder`).

### الأسطر 57–62 — `_time()`

</div>

```python
def _time(text):
    """Seconds, or None for broken values (2 files of annotator B have end="tart:")."""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None
```

<div dir="rtl" markdown="1">

- **57–62** — زمن بالثواني، أو None إن كان معطوبًا: ملفان من ملفات المقيّم B فيهما `end="tart:"` (خطأ كتابة).

### الأسطر 65–81 — `read_anvil()`: ملف XML لمقيّم واحد

</div>

```python
def read_anvil(path) -> dict:
    """One annotator's XML -> {evaluation, global_errors[], temporal_errors[], bad_times}."""
    root = ET.fromstring(path.read_bytes())       # bytes: the parser reads the encoding itself
    out = {"evaluation": None, "global_errors": [], "temporal_errors": [], "bad_times": 0}
    for track in root.iter("track"):
        name = track.get("name")
        for el in track.iter("el"):
            attrs = {a.get("name").lower(): a.text for a in el.iter("attribute")}
            span = {"start_s": _time(el.get("start")), "end_s": _time(el.get("end"))}
            out["bad_times"] += (span["start_s"] is None) + (span["end_s"] is None)
            if name == "Global evaluation":
                out["evaluation"] = attrs.get("evaluation")
            elif name in ("Global error", "Temporal error"):
                err = {"error_type": attrs.get("type"), "body_part": attrs.get("bodypart"),
                       "severity": attrs.get("evaluation"), **span}
                out["global_errors" if name == "Global error" else "temporal_errors"].append(err)
    return out
```

<div dir="rtl" markdown="1">

- **67** — أعطِ المحلّل **البايتات الخام**: يقرأ الترميز من الملف نفسه (UTF-16 مع علامة ترتيب البايتات، أو UTF-8).
  فكّ الترميز بأنفسنا أفسد نصف الملفات في المحاولة الأولى.
- **68** — ما نجمعه.
- **69–71** — كل "مسار/track" ‏(Global evaluation، Global error، Temporal error) وكل عنصر فيه.
- **72** — خصائصه كقاموس، والأسماء بالحروف الصغيرة (`bodyPart` ← `bodypart`).
- **73–74** — زمنا البداية والنهاية؛ وعُدّ المعطوب منها.
- **75–76** — كلمة التقييم العام.
- **77–80** — الأخطاء: النوع (`Error1`…)، جزء الجسم (`BothArms`، `Spine`…)، الشدة (`SmallError`، `LargeError`)
  والفترة الزمنية — تُحفظ في قائمة الأخطاء العامة أو الزمنية.

### الأسطر 84–100 — `labels_from_annotators()`: دمج A و B

</div>

```python
def labels_from_annotators(ann: dict, log: Log, rec: str) -> dict:
    evals = {a: d["evaluation"] for a, d in ann.items()}
    votes = {EVAL_TO_CORRECT.get(e) for e in evals.values()}
    agree = len(votes) == 1
    correct = votes.pop() if agree else None
    if not agree:
        log.warn(f"{rec}: annotators disagree {evals} -> correct=None")
    first = next((d["global_errors"][0] for d in ann.values() if d["global_errors"]), {})
    types = {d["global_errors"][0]["error_type"] for d in ann.values() if d["global_errors"]}
    return {
        "correct": correct, "annotators_agree": agree, "evaluations": evals,
        # error type / body part only when the annotators name the same error type
        "error_type": first.get("error_type") if len(types) == 1 and correct == 0 else None,
        "body_part": first.get("body_part") if len(types) == 1 and correct == 0 else None,
        "error_spans": [[e["start_s"], e["end_s"]] for d in ann.values() for e in d["temporal_errors"]],
        "annotators": ann,
    }
```

<div dir="rtl" markdown="1">

- **85** — كلمة تقييم كل مقيّم.
- **86–88** — حوّل الكلمات إلى 1 / 0 / None؛ إن أعطى كل المقيّمين نفس القيمة فهم **متفقون**.
- **89–90** — الاختلاف ← تحذير (حدث في 62 من حوالي 300 تسجيل).
- **91–92** — أول خطأ عام، ومجموعة أنواع الأخطاء التي ذكرها المقيّمون.
- **93–100** — الوسوم: الصحة، الاتفاق، الكلمات، نوع الخطأ وجزء الجسم (فقط إن كان التسجيل خاطئًا وذكر الاثنان نفس النوع)،
  كل الفترات الزمنية للأخطاء، والتقييمات الكاملة.

### الأسطر 103–112 — `video_info()`

</div>

```python
def video_info(video_dir, stem_tail: str) -> tuple[float, int | None, int | None]:
    """fps, width, height of the matching video. Width/height are needed later: x and y are
    fractions of the image, so angles are only right after scaling x by width and y by height."""
    matches = list(video_dir.glob(f"*{stem_tail}.*")) if video_dir.exists() else []
    if not matches:
        return 10.0, None, None
    cap = cv2.VideoCapture(str(matches[0]))
    fps, w, h = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    cap.release()
    return (float(fps) if fps and fps > 0 else 10.0), int(w) or None, int(h) or None
```

<div dir="rtl" markdown="1">

- **104–105** — الـ fps والعرض والارتفاع لفيديو المجموعة. العرض والارتفاع **ضروريان**: ‏x و y عند MediaPipe كسور من العرض والارتفاع،
  فالزوايا لا تصح إلا بعد إعادتهما إلى المقياس الصحيح.
- **106–112** — جد الفيديو بالاسم، اقرأ القيم الثلاث، والافتراضي 10 إطارات/ث.

### الأسطر 115–130 — `read()`: كل مجموعة، كل فيديو

</div>

```python
def read(limit: int | None = None, log: Log | None = None, source: str = "mediapipe"):
    log = log or Log("keraal")
    root = raw_dir("03_KERAAL")
    count = 0
    for group in GROUPS:
        gdir = root / group
        if not gdir.exists():
            log.warn(f"{group} not downloaded")
            continue
        fps = width = height = None
        videos = sorted((gdir / "videos").glob("*-Anon-*.*"))
        for n_vid, video in enumerate(videos, 1):
            parts = video.stem.replace("-Anon-", "-BP-").split("-")   # G1A-BP-CTK-R1-Brest-022 / G3-BP-CTK-P1T1-Unknown-E2B3-4
            ex, person, clinic = parts[2], parts[3], parts[4]
            if fps is None:                            # same camera setup for the whole group
                fps, width, height = video_info(gdir / "videos", "-".join(parts[2:]))
```

<div dir="rtl" markdown="1">

- **119–123** — المجموعات الثلاث؛ مجموعة مفقودة ← تحذير.
- **125** — الفيديوهات المجهّلة للمجموعة (`*-Anon-*`).
- **127** — `G1A-Anon-CTK-R1-Brest-022` ← الأجزاء `[G1A, BP, CTK, R1, Brest, 022]` (نعيد `BP` حتى تطابق الأسماء ملفات الوسوم).
- **128** — التمرين، رمز الشخص، العيادة.
- **129–130** — الـ fps والحجم للمجموعة، من أول فيديو فقط (نفس الكاميرا للمجموعة كلها).

### الأسطر 131–149 — مصدر الهيكل و meta

</div>

```python
            extra = {}
            if source == "mediapipe":
                print(f"\r    MediaPipe {group} {n_vid}/{len(videos)}  {video.name:40s}", end="", flush=True)
                pose = pose_from_video(video, "keraal")
                joints = pose["joints"]
                extra = {"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]}
                skel_source = f"{group}/videos/{video.name} (our MediaPipe)"
            else:
                path = gdir / "blazepose" / ("-".join(parts) + ".json")
                joints = read_blazepose(path) if path.exists() else None
                if joints is None:
                    log.warn(f"{path.name}: BlazePose file missing or empty, skipped")
                    continue
                skel_source = f"{group}/blazepose/{path.name} (authors, misaligned in x)"
            meta = {"group": group, "group_type": GROUPS[group], "clinic": clinic,
                    "width": width, "height": height, "pose_model": "mediapipe_full" if source == "mediapipe"
                    else "authors_blazepose",
                    "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                    "source": skel_source}
```

<div dir="rtl" markdown="1">

- **132–137** — الافتراضي: MediaPipe الخاص بنا على الفيديو (من الذاكرة المؤقتة)، مع درجة الظهور ونقاط العالم وأرقام الإطارات.
- **138–144** — `source="authors"`: ملفات JSON الخاصة بهم بدلًا من ذلك (مفقودة أو فارغة ← تخطَّ).
- **145–149** — المجموعة، العيادة، حجم الفيديو، أي نموذج وضعية، المحاور، المصدر.

### الأسطر 150–156 — وسوم المجموعة 3 من اسم الملف

</div>

```python
            if group == "group3":
                label, rec_no = parts[5], parts[6]
                subject = f"keraal_G3_{person[:2]}"    # P1T1 = person 1, trial 1
                meta.update(trial=person[2:], recording=int(rec_no))
                labels = ({"correct": 1} if label == "C" else
                          {"correct": 0, "error_type": f"Error{label[1]}", "body_part": f"Bodypart{label[3]}"})
                labels["label_raw"] = label
```

<div dir="rtl" markdown="1">

- **151** — `...-E2B3-4` ← الوسم `E2B3`، والتسجيل `4`.
- **152** — `P1T1` = الشخص 1، المحاولة 1 ← الشخص `keraal_G3_P1` (كل محاولات الشخص = شخص واحد).
- **154–156** — `C` ← صحيح؛ و `E2B3` ← خاطئ، `Error2`، `Bodypart3`؛ واحتفظ بالوسم الخام.

### الأسطر 157–175 — وسوم المجموعتين 1A / 2A من المقيّمَين

</div>

```python
            else:
                rec_no = parts[5]
                subject = f"keraal_{person}_{clinic}"
                meta["recording"] = int(rec_no)
                ann = {}
                for who in ("A", "B"):
                    f = gdir / f"annotator{who}" / f"{parts[0]}-{ex}-{person}-{clinic}-{rec_no}.anvil"
                    if f.exists():
                        try:
                            ann[who] = read_anvil(f)
                        except ET.ParseError as e:
                            log.warn(f"{f.name}: cannot parse annotation ({e})")
                            continue
                        if ann[who].pop("bad_times"):
                            log.warn(f"annotator{who}/{f.name}: a start/end time is not a number, stored as None")
                stem = "-".join(parts)
                if not ann:
                    log.warn(f"{stem}: no annotation file")
                labels = labels_from_annotators(ann, log, stem) if ann else {"correct": None}
```

<div dir="rtl" markdown="1">

- **159** — الشخص = الرمز + العيادة (`R1_Brest`): ‏`S1` موجود في Brest و Roscoff وهما شخصان مختلفان.
- **161–171** — اقرأ ملف المقيّم A والمقيّم B إن وُجدا؛ ملف XML معطوب أو زمن معطوب ← تحذير.
- **172–175** — لا ملف ← تحذير؛ وإلا ادمجهما.

### الأسطر 176–188 — التسجيل

</div>

```python
            missing = np.isnan(joints[:, 0, 0]).mean()
            if missing > 0.2:
                log.warn(f"{video.name}: {missing:.0%} of frames have no skeleton")
            yield Recording(
                rec_id=f"keraal/{'-'.join(parts).replace('-BP-', '-')}", dataset="keraal", subject=subject,
                exercise=EXERCISES.get(ex, ex), skeleton="mediapipe_33", joints=joints,
                units="normalized", fps=fps, segmented=False, labels=labels, meta=meta, extra=extra,
            )
            count += 1
            if limit and count >= limit:
                return
        if source == "mediapipe" and videos:
            print()
```

<div dir="rtl" markdown="1">

- **176–178** — أكثر من 20% من الإطارات بدون هيكل ← تحذير.
- **179–183** — التسجيل: هيكل MediaPipe بكسور الصورة، 10 إطارات/ث، مجموعة كاملة (تُقسم إلى تكرارات في المرحلة 4)،
  الوسوم، meta والإضافات.
- **187–188** — أنهِ سطر التقدم.

---

## ‏`readers/mobiphysio.py` — MobiPhysio (المجموعة 06)

**الملف:** [`data_pipeline/readers/mobiphysio.py`](../../../data_pipeline/readers/mobiphysio.py) — 90 سطرًا

### الأسطر 1–7 — التوثيق

</div>

```python
"""MobiPhysio reader (dataset 06): phone videos + physiotherapist scores. TEST data only.

No skeletons in the dataset, so we run MediaPipe ourselves (video_pose.py, cached).
Scores file: 3 rows per video (one per physiotherapist); the average (0-100) is on the
first row. We keep the judges' numbers but not their names.
File name: E01_P02_AF_VFL_GM = exercise, person, camera angle, variation, gender.
"""
```

<div dir="rtl" markdown="1">

- **1** — **بيانات اختبار فقط** (لا تُستخدم للتدريب أبدًا، حتى يبقى الاختبار النهائي عادلًا).
- **4–5** — ملف التقييمات فيه 3 صفوف لكل فيديو؛ نحتفظ بالأرقام لكن **ليس بأسماء المحكّمين**.

### الأسطر 8–23 — الاستيراد وجداول الرموز

</div>

```python
from __future__ import annotations

import csv

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir
from .video_pose import pose_from_video

EXERCISES = {"E01": "abduction", "E02": "adduction", "E03": "lateral_rotation", "E04": "medial_rotation",
             "E05": "circumduction", "E06": "wrist_extension", "E07": "hip_joint_flexion",
             "E08": "both_leg_flexion", "E09": "back_extension"}
ANGLES = {"AF": "front", "AL": "left", "AR": "right"}
VARIATIONS = {"VFL": "full_light", "VML": "medium_light", "VLL": "low_light", "VLJ": "low_jitter",
              "VHJ": "high_jitter", "VO": "occlusion", "VLR": "low_resolution"}
```

<div dir="rtl" markdown="1">

- **18–20** — `E01`…`E09` ← أسماء التمارين. **21** — زوايا الكاميرا. **22–23** — ظروف التسجيل السبعة.

### الأسطر 26–30 — `_num()`

</div>

```python
def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None
```

<div dir="rtl" markdown="1">

- **26–30** — رقم، أو None لخلية فارغة.

### الأسطر 33–50 — `read_scores()`

</div>

```python
def read_scores(path) -> dict:
    """-> {video name: {"score": average 0-100, "judges": [{primary, control, total, score_100}, ...]}}"""
    scores, current = {}, None
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    for row in rows[2:]:                                    # 2 header rows
        if len(row) < 11:
            continue
        if row[0].strip():
            current = row[0].strip()
            avg = _num(row[12]) if len(row) > 12 and _num(row[12]) is not None else _num(row[11])
            scores[current] = {"score": avg, "judges": []}
        if current:
            scores[current]["judges"].append({
                "primary": [_num(x) for x in row[2:6]], "control": [_num(x) for x in row[6:9]],
                "total": _num(row[9]), "score_100": _num(row[10]),
            })
    return scores
```

<div dir="rtl" markdown="1">

- **36–37** — اقرأ ملف CSV (‏`utf-8-sig` تزيل علامة خفية تبدأ بها بعض ملفات Excel).
- **38** — تخطَّ صفّي العناوين.
- **41–44** — صف فيه اسم فيديو يبدأ فيديو جديدًا: متوسط التقييم في العمود الأخير (أو الذي قبله).
- **45–49** — كل صف (الأول والتاليان) محكّم واحد: ‏4 عوامل أساسية، و 3 عوامل تحكم، والمجموع، والتقييم من 100.
- **50** — `{اسم الفيديو: {"score": ..., "judges": [...]}}`.

### الأسطر 53–74 — `read()`: التقييمات ثم كل فيديو

</div>

```python
def read(limit: int | None = None, log: Log | None = None, model: str = "full"):
    log = log or Log("mobiphysio")
    root = raw_dir("06_MobiPhysio")
    score_files = sorted(root.glob("Physiotherapist Exercise Marking*.csv"))
    scores = read_scores(score_files[0]) if score_files else {}
    if not scores:
        log.warn("scores CSV not found or empty")
    videos = sorted((root / "videos").glob("*.mp4"))
    for n, video in enumerate(videos[:limit] if limit else videos, 1):
        parts = video.stem.split("_")
        if len(parts) != 5:
            log.warn(f"unexpected file name: {video.name}")
            continue
        ex, person, angle, variation, gender = parts
        print(f"\r    MediaPipe {n}/{len(videos)}  {video.name:32s}", end="", flush=True)
        pose = pose_from_video(video, "mobiphysio", model=model)
        missing = float(np.isnan(pose["joints"][:, 0, 0]).mean())
        if missing > 0.2:
            log.warn(f"{video.name}: no person found in {missing:.0%} of frames")
        sc = scores.get(video.stem)
        if sc is None:
            log.warn(f"{video.name}: no score in the CSV")
```

<div dir="rtl" markdown="1">

- **56–59** — جد ملف التقييمات واقرأه (اسمه ينتهي بمسافة قبل `.csv`).
- **60–61** — كل فيديو محمّل (أو أول `limit` فقط).
- **62–66** — `E01_P02_AF_VFL_GM` ← أجزاؤه الخمسة.
- **67–68** — سطر التقدم؛ و MediaPipe (من الذاكرة المؤقتة بعد التشغيل الأول).
- **69–71** — حذّر إن لم تجد MediaPipe أحدًا في أكثر من 20% من الإطارات.
- **72–74** — تقييمات الفيديو؛ لا توجد ← تحذير (التقييمات موجودة فقط للأشخاص P01–P24).

### الأسطر 75–90 — التسجيل

</div>

```python
        yield Recording(
            rec_id=f"mobiphysio/{video.stem}", dataset="mobiphysio", subject=f"mobiphysio_{person}",
            exercise=EXERCISES.get(ex, ex), skeleton="mediapipe_33", joints=pose["joints"],
            units="normalized", fps=float(pose["fps"]), segmented=None,
            labels={"correct": None, "score": sc["score"] if sc else None, "score_max": 100,
                    "judges": sc["judges"] if sc else []},
            meta={"exercise_code": ex, "camera": ANGLES.get(angle, angle),
                  "variation": VARIATIONS.get(variation, variation), "gender": {"GM": "M", "GF": "F"}.get(gender),
                  "width": int(pose["width"]), "height": int(pose["height"]), "pose_model": f"mediapipe_{model}",
                  "test_only": True,
                  "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                  "source": f"videos/{video.name}"},
            extra={"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]},
        )
    if videos:
        print()
```

<div dir="rtl" markdown="1">

- **76–78** — الشخص `mobiphysio_P02`؛ هيكل MediaPipe؛ الـ fps الحقيقي للفيديو؛ التقسيم غير معروف.
- **79–80** — لا وسم صحيح/خاطئ، تقييم من 100 وأرقام المحكّمين الثلاثة.
- **81–86** — رمز التمرين، زاوية الكاميرا، الظرف، الجنس، حجم الفيديو، النموذج، **test_only**، المحاور، المصدر.
- **87** — درجة الظهور، نقاط العالم، أرقام الإطارات.

---

## ‏`readers/qevd.py` — QEVD-FIT-COACH (المجموعة 07)

**الملف:** [`data_pipeline/readers/qevd.py`](../../../data_pipeline/readers/qevd.py) — 47 سطرًا

### الأسطر 1–6 — التوثيق

</div>

```python
"""QEVD-FIT-COACH reader (dataset 07, Kaggle copy): home workout videos + exercise start/end times.

No skeletons and no coach comments in this copy. We run MediaPipe ourselves (cached).
SLOW: 100 videos x ~3.7 min. Default stride=2 (every 2nd frame, ~11 fps) halves the time.
Not part of the default run: use   python -m data_pipeline.read qevd [--limit 2]
"""
```

<div dir="rtl" markdown="1">

- **3–5** — نسخة Kaggle فيها فيديوهات وأزمنة التمارين لكن **بدون تعليقات المدرّب**؛ بطيئة (100 فيديو طويل)،
  لذا ليست في التشغيل الافتراضي.

### الأسطر 7–15 — الاستيراد

</div>

```python
from __future__ import annotations

import json

import numpy as np

from ..recording import Recording
from .common import Log, raw_dir
from .video_pose import pose_from_video
```

<div dir="rtl" markdown="1">

- **9** — `json` لملف الوسوم.

### الأسطر 18–35 — `read()`: كل فيديو تمرين

</div>

```python
def read(limit: int | None = None, log: Log | None = None, model: str = "full", stride: int = 2):
    log = log or Log("qevd")
    root = raw_dir("07_QEVD-FIT-COACH") / "QEVD-FIT-COACH-Competition-CVPR2025"
    entries = json.loads((root / "feedbacks_long_range.json").read_text(encoding="utf-8"))
    entries = entries[:limit] if limit else entries
    for n, e in enumerate(entries, 1):
        video = root / e["long_range_video_file"]
        if not video.exists():
            log.warn(f"{video.name}: video missing")
            continue
        print(f"\r    MediaPipe {n}/{len(entries)}  {video.name}", end="", flush=True)
        pose = pose_from_video(video, "qevd", model=model, stride=stride)
        segments = [{"exercise": x, "start_s": float(a), "end_s": float(b)}
                    for x, a, b in zip(e["exercises"], e["exercise_start_timestamps"], e["exercise_end_timestamps"])]
        times = np.load(root / e["video_timestamps"]) if (root / e["video_timestamps"]).exists() else None
        extra = {"visibility": pose["visibility"], "world": pose["world"], "frame_index": pose["frame_index"]}
        if times is not None and len(times) > pose["frame_index"].max():
            extra["time_s"] = times[pose["frame_index"]].astype(np.float32)
```

<div dir="rtl" markdown="1">

- **18** — `stride=2` افتراضيًا (حوالي 11 إطارًا/ث بدل 22: نصف العمل).
- **20–22** — مجلد المجموعة وقائمة JSON الخاصة بها (مدخل لكل فيديو)، مقصوصة إلى `limit`.
- **24–27** — ملف الفيديو؛ مفقود ← تحذير.
- **29** — ‏MediaPipe (محفوظ مؤقتًا).
- **30–31** — تمارين الجلسة مع ثواني بدايتها ونهايتها، مضمومة معًا.
- **32** — ملف الزمن لكل إطار، إن وُجد.
- **33–35** — الإضافات؛ والزمن الحقيقي لكل إطار استخدمناه (فقط إن غطى ملف الزمن كل الإطارات).

### الأسطر 36–47 — التسجيل

</div>

```python
        yield Recording(
            rec_id=f"qevd/{video.stem}", dataset="qevd", subject=f"qevd_{video.stem}",
            exercise="workout", skeleton="mediapipe_33", joints=pose["joints"],
            units="normalized", fps=float(pose["fps"]), segmented=False,
            labels={"correct": None, "segments": segments},
            meta={"n_exercises": len(segments), "stride": stride, "pose_model": f"mediapipe_{model}",
                  "subject_note": "the person in each video is not identified; one subject per video",
                  "axes": "image: x right, y DOWN (fraction of width/height), z = depth (MediaPipe)",
                  "source": e["long_range_video_file"]},
            extra=extra,
        )
    print()
```

<div dir="rtl" markdown="1">

- **37** — الأشخاص في QEVD غير معرّفين، لذا كل فيديو "شخص" مستقل.
- **38–40** — التمرين "workout" (عدة تمارين)، مجموعة كاملة، والمقاطع كوسوم.
- **41–44** — عدد التمارين، الـ stride، النموذج، ملاحظة عن الأشخاص، المحاور، المصدر.

---

## الخلاصة
- ‏`pose_from_video()` تشغّل نموذج MediaPipe الخاص بالتطبيق على الفيديو مرة واحدة وتحفظ النتيجة.
- ‏KERAAL: ‏MediaPipe الخاص بنا يحل محل BlazePose المنحرف الخاص بالمؤلفين؛ والوسوم من ملفات XML لمقيّمَين
  (‏UTF-16 / UTF-8، تُقرأ من البايتات الخام) أو من أسماء ملفات المجموعة 3؛ والاختلاف ← غير معروف.
- ‏MobiPhysio: تقييمات الأخصائيين من CSV (‏3 محكّمين، بدون أسماء)؛ للاختبار فقط.
- ‏QEVD: مقاطع التمارين كوسوم؛ كل فيديو شخص مستقل.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
