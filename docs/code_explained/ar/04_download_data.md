<div dir="rtl" markdown="1">

# ‏04 — سكربت تحميل مجموعات البيانات

‏`data/download_data.py` يحمّل مجموعات البيانات إلى `data/01_UI-PRMD` … `data/09_FitAQA`. يستخدم
**Python الأساسية فقط** (بدون مكتبات إضافية)، ويستطيع **استكمال** تحميل توقف، و**يفك** الملفات المضغوطة.
كل مجموعة بيانات على موقع مختلف (Zenodo، خادم KERAAL، Dropbox، Google Drive، Harvard Dataverse،
Hugging Face)، لذلك لكل واحدة دالة صغيرة تبني قائمة ملفاتها.

</div>

```
main() -> run(keys) -> for each dataset: fn() gives a list of Items (url, destination, size)
                        -> download() each item (with resume) -> unpack() archives into raw/
```

<div dir="rtl" markdown="1">

---

**الملف:** [`data/download_data.py`](../../../data/download_data.py) — 319 سطرًا

## الأسطر 1–15 — التوثيق (وهو أيضًا نص `--help`)

</div>

```python
"""
Download the project datasets into  data/01_UI-PRMD ... data/09_FitAQA.

    python data/download_data.py --list          # what each dataset needs, and sizes
    python data/download_data.py all             # core files of every dataset (~5 GB)
    python data/download_data.py 01 02 09        # only some datasets
    python data/download_data.py 03 --extra      # also the big optional files

Only Python's standard library is used.
If a download stops, run the same command again: finished files are skipped and
unfinished ones continue where they stopped (".part" files).
Archives are kept in <folder>/archives/ and unpacked into <folder>/raw/.
Datasets 07 and 08 need a personal login (Kaggle / Qualcomm): the script only
prints the steps. Read the README.md in each folder for what the data means.
"""
```

<div dir="rtl" markdown="1">

- **1–15** — طريقة استخدام السكربت. هذا النص يظهر أيضًا مع `--help` (السطر 303 يمرر `__doc__`).
  وعوده المهمة: المكتبة الأساسية فقط؛ أعد التشغيل للاستكمال؛ الملفات المضغوطة في `archives/` والمفكوكة في `raw/`؛
  والمجموعتان 07 و 08 تحتاجان تسجيل دخولك أنت.

## الأسطر 16–27 — الاستيراد

</div>

```python
import argparse
import html
import json
import re
import sys
import tarfile
import time
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
```

<div dir="rtl" markdown="1">

- **16** — `argparse` (سطر الأوامر). **17** — `html` (تحويل `&amp;` إلى `&` في أسماء صفحات Google Drive).
- **18** — `json`. **19** — `re` (التعابير النمطية: إيجاد أنماط في النص).
- **20** — `sys` (الخروج برسالة). **21** — `tarfile` (فتح ملفات `.tar.xz`).
- **22** — `time` (الانتظار بين المحاولات، قياس السرعة). **23–24** — `urllib` (الإنترنت).
- **25** — `zipfile`. **26** — `dataclass`. **27** — `Path`.

## الأسطر 29–31 — الثوابت

</div>

```python
DATA = Path(__file__).resolve().parent
HEADERS = {"User-Agent": "Mozilla/5.0 (AI-Physical-Therapy dataset downloader)"}
MB = 1e6
```

<div dir="rtl" markdown="1">

- **29** — `DATA` = مجلد `data/` (مجلد هذا السكربت)، أينما شغّلته.
- **30** — "User-Agent" يشبه المتصفح: بعض الخوادم ترفض الطلبات التي لا تعرّف بنفسها.
- **31** — ميجابايت واحد = 1,000,000 بايت.

## الأسطر 34–40 — `Item`: ملف واحد للتحميل

</div>

```python
@dataclass
class Item:
    url: str
    dest: str             # path inside the dataset folder
    size: int = 0         # bytes, 0 = unknown
    extra: bool = False   # only with --extra
    unpack: bool = False  # unpack into raw/ after download
```

<div dir="rtl" markdown="1">

- **36** — عنوان الويب. **37** — أين يُحفظ داخل مجلد المجموعة (مثل `archives/x.zip`).
- **38** — الحجم المتوقع بالبايت (0 = غير معروف)؛ يُستخدم للتأكد أن التحميل اكتمل.
- **39** — `extra=True` ← يُحمَّل فقط مع `--extra` (ملفات كبيرة اختيارية).
- **40** — `unpack=True` ← يُفك إلى `raw/` بعد التحميل.

## الأسطر 43–54 — `get()`: قراءة صفحة ويب مع إعادة المحاولة

</div>

```python
# ---------------------------------------------------------------- small helpers
def get(url, timeout=60):
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as ex:  # network hiccup: wait and retry
            if attempt == 3:
                raise
            print(f"    retry ({ex})")
            time.sleep(3 * (attempt + 1))
```

<div dir="rtl" markdown="1">

- **45** — جهّز الطلب بالترويسات (headers) الخاصة بنا.
- **46** — حاول حتى 4 مرات.
- **47–49** — افتح العنوان (استسلم بعد `timeout` ثانية) وأعد كل البايتات. ‏`with` تغلق الاتصال تلقائيًا.
- **50** — أي مشكلة (انقطاع لحظي للإنترنت، خادم مشغول)…
- **51–52** — …عند الفشل الرابع استسلم: `raise` تمرر الخطأ للأعلى.
- **53–54** — وإلا اطبعه وانتظر 3 ثم 6 ثم 9 ثوانٍ قبل المحاولة التالية.

## الأسطر 57–62 — أداتان صغيرتان

</div>

```python
def get_json(url):
    return json.loads(get(url).decode("utf-8"))


def human(n):
    return f"{n / 1e9:.2f} GB" if n >= 1e9 else f"{n / MB:.1f} MB"
```

<div dir="rtl" markdown="1">

- **57–58** — `get_json()`: حمّل وفكّ JSON (واجهات Zenodo و Dataverse و Hugging Face تجيب بـ JSON).
- **61–62** — `human()`: ‏1 470 137 152 ← `"1.47 GB"`، و 5 437 ← `"0.0 MB"`؛ أحجام سهلة القراءة.

## الأسطر 65–75 — `download()`: التجهيز لتحميل قابل للاستكمال

</div>

```python
def download(url, dest: Path, size=0, quiet=False):
    """Download with resume. Returns the number of new bytes."""
    if dest.exists() and (not size or dest.stat().st_size == size):
        return 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(5):
        have = part.stat().st_size if part.exists() else 0
        headers = dict(HEADERS)
        if have:
            headers["Range"] = f"bytes={have}-"
```

<div dir="rtl" markdown="1">

- **67–68** — الملف موجود بالحجم الصحيح (أو الحجم غير معروف) ← لا شيء نفعله، 0 بايت جديدة.
  هذا ما يجعل "أعد تشغيل نفس الأمر" آمنًا.
- **69** — أنشئ المجلد.
- **70** — حمّل أولًا إلى `name.part`؛ والملف **المكتمل** فقط يأخذ الاسم الحقيقي. هكذا لا يُظن نصف الملف ملفًا منتهيًا.
- **71** — حتى 5 محاولات.
- **72** — كم بايت موجودة بالفعل في ملف `.part` من محاولة سابقة.
- **73–75** — إن وُجدت بايتات، اطلب من الخادم الباقي فقط: ترويسة HTTP ‏`Range: bytes=<have>-`
  تعني "من البايت <have> حتى النهاية".

> **فكرة أساسية — الاستكمال بـ HTTP Range.** ملف 8.7 جيجابايت توقف عند 5 جيجابايت. في التشغيل التالي:
> ‏`have = 5 000 000 000`، والطلب يقول `Range: bytes=5000000000-`، فيجيب الخادم **‏206 Partial Content**
> بالـ 3.7 جيجابايت الناقصة فقط، ونضيفها إلى ملف `.part`.

## الأسطر 76–104 — `download()`: استقبال البيانات

</div>

```python
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
                if have and r.status != 206:      # server ignored the resume request: start again
                    have = 0
                if r.headers.get("Content-Type", "").startswith("text/html") and dest.suffix != ".html":
                    raise IOError("the server sent a web page instead of the file (limit or login?)")
                length = int(r.headers.get("Content-Length") or 0)
                total = size or (have + length)
                start, done = time.time(), have
                with open(part, "ab" if have else "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                        done += len(chunk)
                        if quiet:
                            continue
                        speed = (done - have) / max(time.time() - start, 1e-6) / MB
                        pct = f"{100 * done / total:5.1f}%" if total else ""
                        print(f"\r    {dest.name[:44]:44s} {human(done):>10s} {pct} {speed:5.1f} MB/s",
                              end="", flush=True)
            if not quiet:
                print()
            if size and part.stat().st_size != size:
                raise IOError(f"size is {part.stat().st_size}, expected {size}")
            part.replace(dest)
            return dest.stat().st_size - have
        except Exception as ex:
            print(f"\n    problem: {ex} - retrying in {5 * (attempt + 1)} s")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not download {url}")
```

<div dir="rtl" markdown="1">

- **77** — افتح الاتصال بترويساتنا (ومنها `Range`).
- **78–79** — الحالة **‏206** = الخادم قبل الاستكمال. أي حالة أخرى تعني أنه يرسل الملف كاملًا من جديد ←
  انسَ البايتات الجزئية وابدأ من 0.
- **80–81** — إن أرسل الخادم **صفحة ويب** (HTML) بدل الملف (مثل صفحة "حصة" من Google أو صفحة دخول)،
  توقّف بخطأ واضح بدل حفظ تلك الصفحة كبيانات.
- **82–83** — الحجم الذي أعلنه الخادم؛ والمجموع = الحجم المعروف، أو ما كان لدينا + ما سيأتي.
- **84** — وقت البدء والبايتات المنجزة (لحساب السرعة).
- **85** — افتح ملف `.part`: ‏`"ab"` = إضافة بايتات (استكمال)، و `"wb"` = كتابة من البداية.
- **86** — اقرأ 1 ميجابايت (`1 << 20` = 1 048 576 بايت) في كل مرة حتى لا يبقى شيء. ‏`:=` (عامل "الفظ/walrus")
  يُسند القيمة ويختبرها في خطوة واحدة.
- **87–88** — اكتب القطعة واحسبها.
- **89–90** — في الوضع الهادئ (آلاف ملفات KIMORE الصغيرة) تخطَّ سطر التقدم.
- **91–94** — السرعة بالميجابايت/ث، والنسبة المئوية، وسطر تقدم واحد يُعاد كتابته في مكانه
  (`\r` = ارجع لبداية السطر؛ `end=""` = بدون سطر جديد؛ `flush=True` = اعرضه الآن).
- **95–96** — أنهِ سطر التقدم.
- **97–98** — إن كنا نعرف الحجم ولم يطابق ← خطأ (اتصال مقطوع).
- **99** — اكتمل: غيّر الاسم `x.part` ← `x`.
- **100** — أعد البايتات الجديدة المحمّلة هذه المرة.
- **101–103** — أي مشكلة ← اطبعها وانتظر 5 ثم 10 ثم 15… ثانية، ثم تحاول الحلقة مجددًا
  (وستستكمل مما في ملف `.part`).
- **104** — ‏5 حالات فشل ← استسلم بخطأ.

## الأسطر 107–112 — `target_folder()`: تجنّب `raw/X/X/...`

</div>

```python
def target_folder(names, raw: Path, stem: str):
    """One folder per archive: raw/<top> if the archive already has a single top folder, else raw/<stem>."""
    names = [n[2:] if n.startswith("./") else n for n in names]
    tops = {n.split("/")[0] for n in names if n.strip("/")}
    single_dir = len(tops) == 1 and any("/" in n.strip("/") for n in names)
    return raw if single_dir else raw / stem
```

<div dir="rtl" markdown="1">

- **108** — بعض الملفات المضغوطة فيها مجلد علوي واحد (مثل `Movements/...`)، وبعضها فيها ملفات متفرقة.
- **109** — احذف `./` من بداية الأسماء (بعض ملفات tar تكتب `./annotatorA/...`).
- **110** — مجموعة الأجزاء الأولى من كل اسم (الأسماء "العلوية").
- **111** — اسم علوي واحد بالضبط وهو مجلد (يوجد اسم فيه `/` بعده).
- **112** — نعم ← فكّ مباشرة في `raw/` (فيصبح `raw/Movements/`)؛ لا ← في `raw/<اسم الملف المضغوط>/`
  (فلا تختلط ملفات ملفات مضغوطة مختلفة أبدًا — هذا أصلح اختلاط مجموعتي KERAAL ‏1A و 2A).

## الأسطر 115–122 — `unpack()`: البداية

</div>

```python
def unpack(archive: Path, raw: Path):
    marker = raw / f".unpacked_{archive.name}"
    if marker.exists():
        return
    raw.mkdir(parents=True, exist_ok=True)
    print(f"    unpacking {archive.name} ...")
    stem = archive.name.split(".")[0]                  # "group1A.tar.xz" -> "group1A"
    junk = ("__MACOSX", ".DS_Store")                   # macOS leftovers inside some zips
```

<div dir="rtl" markdown="1">

- **116–118** — ملف علامة مخفي `raw/.unpacked_<name>` يسجّل أن هذا الملف فُك من قبل ← تخطَّه في المرة القادمة.
- **119–120** — أنشئ `raw/` واطبع.
- **121** — `"group1A.tar.xz".split(".")[0]` ← `"group1A"`.
- **122** — مخلفات نتجاهلها: مجلدات `__MACOSX` وملفات `.DS_Store` التي تضيفها أجهزة Mac إلى ملفات zip
  (وجدناها في IntelliRehabDS).

## الأسطر 123–138 — `unpack()`: ‏zip و tar و zip داخل zip

</div>

```python
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            members = [n for n in z.namelist() if not n.startswith(junk)]
            target = target_folder(members, raw, stem)
            z.extractall(target, members)
    else:
        with tarfile.open(archive) as t:
            members = [m for m in t.getmembers() if not m.name.startswith(junk)]
            target = target_folder([m.name for m in members], raw, stem)
            t.extractall(target, members, filter="data")
        members = [m.name for m in members]
    for inner in [target / n for n in members if n.endswith(".zip")]:   # zips inside the zip
        with zipfile.ZipFile(inner) as z:
            z.extractall(inner.with_suffix(""), [n for n in z.namelist() if not n.startswith(junk)])
        inner.unlink()        # the unpacked copy is enough; the original stays in archives/
    marker.write_text("done\n")
```

<div dir="rtl" markdown="1">

- **123–127** — ملف `.zip`: اسرد الأسماء بدون المخلفات، اختر مجلد الهدف، وفكّ هذه الأسماء فقط.
- **128–133** — وإلا ملف tar ‏(`.tar.xz`): نفس الفكرة. ‏`filter="data"` خيار أمان في Python 3.12+:
  يرفض المدخلات الخطرة (مسارات مطلقة، أو `../` تكتب خارج المجلد). السطر 133 يبقي الأسماء فقط للخطوة التالية.
- **134–137** — ملف ExeCheck المضغوط يحتوي ملفين مضغوطين آخرين (`execheck.zip`، `uiprmd.zip`): فكّ كلًّا منهما
  في مجلد باسمه واحذف الملف الداخلي (الأصلي يبقى في `archives/`).
- **138** — اكتب علامة "done".

## الأسطر 141–148 — `zenodo()`: قوائم الملفات من Zenodo

</div>

```python
# ---------------------------------------------------------------- the 9 datasets
def zenodo(record, keep):
    out = []
    for f in get_json(f"https://zenodo.org/api/records/{record}")["files"]:
        if keep(f["key"]):
            out.append(Item(f["links"]["self"], f"archives/{f['key']}", f["size"],
                            unpack=f["key"].endswith(".zip")))
    return out
```

<div dir="rtl" markdown="1">

- **144** — واجهة Zenodo تعيد ملفات السجل مع الاسم (`key`) والحجم ورابط التحميل.
- **145** — `keep` دالة تقرر أي الملفات نريد.
- **146–147** — ‏`Item` لكل ملف مطلوب، يُحفظ في `archives/` ويُفك إن كان zip.

## الأسطر 151–157 — UI-PRMD و IntelliRehabDS

</div>

```python
def uiprmd():
    return zenodo(23104965, lambda name: True)


def irds():
    # the ten DepthImages*.zip files (41 GB) are not needed
    return zenodo(4610859, lambda name: name in ("SkeletonData.zip", "readme.txt"))
```

<div dir="rtl" markdown="1">

- **151–152** — ‏UI-PRMD: خذ كل الملفات (`lambda name: True`).
- **155–157** — ‏IntelliRehabDS: الهياكل والملف التعريفي فقط — وليس ملفات صور العمق العشرة (41 جيجابايت).

## الأسطر 160–165 — KERAAL

</div>

```python
def keraal():
    base = "https://keraal.enstb.org/data/"   # https: plain http may be redirected by the provider
    return [Item(base + "readme_files_format.txt", "archives/readme_files_format.txt", 5437),
            Item(base + "group1A.tar.xz", "archives/group1A.tar.xz", 1470137152, unpack=True),
            Item(base + "group2A.tar.xz", "archives/group2A.tar.xz", 354174988, unpack=True),
            Item(base + "group3.tar.xz", "archives/group3.tar.xz", 8714472496, extra=True, unpack=True)]
```

<div dir="rtl" markdown="1">

- **161** — **https** عن قصد: وجدنا أن مزوّد الإنترنت يحوّل روابط `http` العادية إلى صفحته الخاصة.
- **162–165** — ملف تعريف الصيغ، والمجموعتان الموسومتان 1A و 2A، والمجموعة 3 (كبيرة، لذا `extra=True`).
  الأحجام الدقيقة تسمح لـ `download()` بالتحقق من كل ملف.

## الأسطر 168–175 — ExeCheck ‏(Dropbox)

</div>

```python
def execheck():
    base = "https://www.dropbox.com/scl/fo/afw5kn4tq12sd7t22nib9/"
    key = "?rlkey=utbatchbzwfafj5zg82xkp2cz&dl=1"
    # raw_data (48 GB of RGB-D videos) is left out on purpose
    return [Item(base + "AOqPX9v6zUT7ANJoYGD6CJ4/processing_scripts" + key,
                 "archives/processing_scripts.zip", 32172, unpack=True),
            Item(base + "ABJmQzmHzvySwmdxoicTp2k/processed_dataset" + key,
                 "archives/processed_dataset.zip", 138620451, unpack=True)]
```

<div dir="rtl" markdown="1">

- **169–170** — عنوان المجلد المشارك ومفتاحه؛ ‏`dl=1` = "حمّل" (وليس "اعرض صفحة الويب").
- **171** — ‏48 جيجابايت من الفيديوهات الخام نتخطاها.
- **172–175** — المجلدان الفرعيان، يرسلهما Dropbox كملفات zip.

## الأسطر 178–188 — سرد مجلد Google Drive (لـ KIMORE)

</div>

```python
KIMORE_ROOT = "1b1anGzSytePiCUyoz8AlGMV2G54e_ZeC"


def drive_list(folder_id):
    page = get(f"https://drive.google.com/embeddedfolderview?id={folder_id}").decode("utf-8", "replace")
    entries = []
    for m in re.finditer(r'<div class="flip-entry" id="entry-([^"]+)".*?'
                         r'<div class="flip-entry-title">(.*?)</div>', page, re.S):
        block = m.group(0)
        entries.append((m.group(1), html.unescape(m.group(2)), "/folders/" in block))
    return entries
```

<div dir="rtl" markdown="1">

- **178** — معرّف مجلد Drive المشارك لـ KIMORE.
- **182** — صفحة Google البسيطة "embedded folder view" تسرد مجلدًا بدون تسجيل دخول.
- **184–185** — **تعبير نمطي** يجد كل مدخل: معرّفه وعنوانه. ‏`.*?` = "أي نص، بأقل قدر ممكن"؛
  و `re.S` تجعل `.` تطابق الأسطر الجديدة أيضًا.
- **186–187** — نص المدخل يحتوي `/folders/` إن كان مجلدًا؛ و `html.unescape` تصلح `&amp;`.
- **188** — قائمة من (المعرّف، الاسم، هل هو مجلد).

## الأسطر 191–212 — `kimore()`: المرور على شجرة Drive مرة واحدة

</div>

```python
def kimore():
    index = DATA / "05_KIMORE" / "_drive_index.json"
    if index.exists():
        files = json.loads(index.read_text(encoding="utf-8"))
    else:
        print("    reading the Google Drive folder tree (one time, ~1,200 small requests) ...")
        files, todo = [], [(KIMORE_ROOT, "")]
        while todo:
            fid, path = todo.pop()
            time.sleep(0.1)   # be gentle with Google Drive
            for eid, name, is_folder in drive_list(fid):
                if is_folder or "." not in name:
                    todo.append((eid, f"{path}{name}/"))
                else:
                    files.append([eid, path + name])
            print(f"\r    folders left: {len(todo):4d}   files found: {len(files):5d}", end="", flush=True)
        print()
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text(json.dumps(sorted(files, key=lambda f: f[1]), indent=0), encoding="utf-8")
    return [Item(f"https://drive.google.com/uc?export=download&id={fid}", f"raw/{path}",
                 extra=path.lower().endswith(".avi"))
            for fid, path in files if path.lower().endswith((".csv", ".xlsx", ".avi"))]
```

<div dir="rtl" markdown="1">

- **192–194** — إن حُفظت قائمة الملفات من قبل، أعد استخدامها (لا داعي لسؤال Google مجددًا).
- **196–197** — وإلا: قائمة "مهام" بالمجلدات، تبدأ بالجذر.
- **198–205** — خذ مجلدًا، اسرده، ضع المجلدات الفرعية في قائمة المهام وتذكّر الملفات بمساراتها.
  الاسم بدون نقطة يُعامل كمجلد أيضًا. ‏`time.sleep(0.1)` = كن مهذبًا مع Google.
- **206** — عدّاد حي للمجلدات المتبقية والملفات الموجودة.
- **208–209** — احفظ القائمة في `_drive_index.json` مرتبة حسب المسار.
- **210–212** — عناصر `Item` لملفات CSV و Excel (وفيديوهات العمق `.avi` كـ `extra`)، تُحفظ تحت `raw/` بنفس شجرة
  المجلدات. ملفات Drive تُحمَّل عبر `uc?export=download&id=...`.

> **فكرة أساسية — المرور على شجرة بقائمة مهام.** البداية: المهام = [الجذر]. خذ مجلدًا، اسرده، أضف مجلداته
> الفرعية لقائمة المهام. كرّر حتى تفرغ القائمة. ‏KIMORE: حوالي 1,200 مجلد و 4,100 ملف.

## الأسطر 215–234 — MobiPhysio ‏(Harvard Dataverse)

</div>

```python
def mobiphysio():
    meta = get_json("https://dataverse.harvard.edu/api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/XSI0QN")
    items = []
    for f in meta["data"]["latestVersion"]["files"]:
        d = f["dataFile"]
        name, url = d["filename"], f"https://dataverse.harvard.edu/api/access/datafile/{d['id']}"
        if not name.endswith(".mp4"):
            if d.get("originalFileFormat"):        # Dataverse converted it to .tab: ask for the original
                name, url = d.get("originalFileName", name), url + "?format=original"
            items.append(Item(url, f"raw/{name}", d.get("originalFileSize") or d.get("filesize", 0)))
            continue
        parts = name[:-4].split("_")
        if len(parts) != 5:
            continue
        ex, person, angle, variation, _ = parts
        front_full = angle == "AF" and variation == "VFL"
        core = front_full and (ex == "E01" or person == "P02")
        if core or front_full:
            items.append(Item(url, f"raw/videos/{name}", d.get("filesize", 0), extra=not core))
    return items
```

<div dir="rtl" markdown="1">

- **216** — وصف المجموعة من واجهة Dataverse (كل الملفات الـ 3,688 مع المعرّف والحجم).
- **218–220** — لكل ملف: اسمه وعنوان تحميله.
- **221–225** — ليس فيديو (ملف التقييمات CSV والوصف): يُحمَّل دائمًا. إن حوّل Dataverse جدولًا إلى صيغته `.tab`،
  فإن `?format=original` تطلب الملف الأصلي.
- **226–229** — قسّم اسم الفيديو `E01_P02_AF_VFL_GM` إلى أجزائه الخمسة (وتخطَّ الأسماء غير المطابقة).
- **230** — الكاميرا الأمامية **و** الإضاءة الكاملة.
- **231** — مجموعة الاختبار الأساسية: ‏E01 (رفع الذراع الجانبي) للجميع، والشخص P02 لكل التمارين.
- **232–233** — الفيديوهات الأساسية عادية، والفيديوهات الأمامية بإضاءة كاملة الأخرى `extra`.
- **234** — أعد القائمة (الفيديوهات الـ 3,600 الأخرى، 159 جيجابايت، لا تُحمَّل أبدًا).

## الأسطر 237–241 — FitAQA ‏(Hugging Face)

</div>

```python
def fitaqa():
    repo = "https://huggingface.co/api/datasets/Kelly0510/FitAQA/tree/main?recursive=true"
    return [Item(f"https://huggingface.co/datasets/Kelly0510/FitAQA/resolve/main/{f['path']}",
                 f"raw/{f['path']}", f.get("size", 0))
            for f in get_json(repo) if f["type"] == "file" and f["path"] != ".gitattributes"]
```

<div dir="rtl" markdown="1">

- **238** — الواجهة التي تسرد كل ملفات مستودع المجموعة.
- **239–241** — كل ملف ما عدا `.gitattributes`، يُحمَّل عبر عنوان `resolve/main/`.

## الأسطر 244–261 — جدول مجموعات البيانات

</div>

```python
MANUAL_07 = """    Needs a Kaggle login - do it yourself (see 07_QEVD-FIT-COACH/README.md):
      1. sign in at kaggle.com   2. open kaggle.com/datasets/martinp77/qevd-fit-coach
      3. Download (1.55 GB)      4. unzip into data/07_QEVD-FIT-COACH/raw/"""
MANUAL_08 = """    Needs a Qualcomm login + accepting a research license - do it yourself
    (see 08_QEVD-FIT-300K/README.md). Not needed now; very large."""

DATASETS = {
    "01": ("01_UI-PRMD", uiprmd, None, "all 7 files"),
    "02": ("02_IntelliRehabDS", irds, None, "skeletons only, no depth images"),
    "03": ("03_KERAAL", keraal, None, "labelled groups 1A + 2A  | extra: group 3"),
    "04": ("04_ExeCheck", execheck, None, "processed data + scripts, no 48 GB raw videos"),
    "05": ("05_KIMORE", kimore, None, "skeleton CSV + score Excel  | extra: depth videos"),
    "06": ("06_MobiPhysio", mobiphysio, None, "scores + ~1 GB test videos  | extra: front/full-light set"),
    "07": ("07_QEVD-FIT-COACH", None, MANUAL_07, "manual (Kaggle login)"),
    "08": ("08_QEVD-FIT-300K", None, MANUAL_08, "manual (Qualcomm login), not needed now"),
    "09": ("09_FitAQA", fitaqa, None, "all files (annotations only)"),
}
ESTIMATES = {"05": (0.47e9, 9.1e9)}    # Drive does not give sizes: measured core, estimated depth videos
```

<div dir="rtl" markdown="1">

- **244–248** — النص المطبوع للمجموعتين 07 و 08 اللتين تحتاجان تسجيل دخول شخصي (لا يجب أن يسجّل السكربت الدخول بدلًا منك).
- **250–260** — صف لكل مجموعة: اسم المجلد، الدالة التي تسرد ملفاتها (أو `None`)، النص اليدوي، ووصف قصير لـ `--list`.
- **261** — ‏Google Drive لا تعطي أحجام الملفات، لذا أحجام KIMORE مكتوبة يدويًا (مقاسة).

## الأسطر 264–275 — `--list`

</div>

```python
def show_list():
    print(f"{'':3s} {'folder':20s} {'core':>10s} {'extra':>10s}   what")
    for key, (folder, fn, manual, what) in DATASETS.items():
        if fn is None:
            core = extra = "-"
        elif key in ESTIMATES:
            core, extra = (f"~{human(x)}" for x in ESTIMATES[key])
        else:
            items = fn()
            core = human(sum(i.size for i in items if not i.extra))
            extra = human(sum(i.size for i in items if i.extra))
        print(f"{key:3s} {folder:20s} {core:>10s} {extra:>10s}   {what}")
```

<div dir="rtl" markdown="1">

- **265** — صف عناوين (`:20s` = عرض 20 حرفًا، و `:>10s` = محاذاة لليمين في 10).
- **267–268** — المجموعات اليدوية: بدون أحجام.
- **269–270** — ‏KIMORE: التقديرات.
- **271–274** — الباقي: ابنِ قائمة الملفات واجمع أحجام الملفات الأساسية والإضافية.
- **275** — صف لكل مجموعة.

## الأسطر 278–299 — `run()`: تحميل المجموعات المختارة

</div>

```python
def run(keys, extra):
    total = 0
    for key in keys:
        folder, fn, manual, _ = DATASETS[key]
        print(f"\n=== {folder}")
        if fn is None:
            print(manual)
            continue
        root = DATA / folder
        items = [i for i in fn() if extra or not i.extra]
        print(f"    {len(items)} files, {human(sum(i.size for i in items)) if all(i.size for i in items) else 'size unknown'}")
        many = len(items) > 20          # many small files: one counter line instead of one line each
        for n, item in enumerate(items, 1):
            dest = root / item.dest
            if many:
                print(f"\r    file {n}/{len(items)}  {dest.name[:50]:50s}", end="", flush=True)
            total += download(item.url, dest, item.size, quiet=many)
            if item.unpack:
                unpack(dest, root / "raw")
        if many:
            print()
    print(f"\nDone. Downloaded {human(total)} this time.")
```

<div dir="rtl" markdown="1">

- **281–285** — لكل مجموعة: اطبع اسمها؛ والمجموعات اليدوية تطبع خطواتها فقط.
- **286–287** — مجلد المجموعة وملفاتها (مع الإضافية أو بدونها).
- **288** — عدد الملفات ومجموع حجمها (إن كانت كل الأحجام معروفة).
- **289** — أكثر من 20 ملفًا (‏KIMORE: حوالي 2,000) ← اعرض سطر عدّاد واحدًا بدل سطر لكل ملف.
- **290–296** — حمّل كل ملف؛ وفكّه إن لزم.
- **297–299** — أنهِ سطر العدّاد؛ واطبع المجموع المحمّل.

## الأسطر 302–315 — `main()`

</div>

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="01 ... 09, or 'all'")
    p.add_argument("--extra", action="store_true", help="also download the big optional files")
    p.add_argument("--list", action="store_true", help="show sizes and exit")
    args = p.parse_args()
    if args.list or not args.datasets:
        show_list()
        return
    keys = list(DATASETS) if "all" in args.datasets else [k.zfill(2) for k in args.datasets]
    bad = [k for k in keys if k not in DATASETS]
    if bad:
        sys.exit(f"unknown dataset(s): {bad}. Use 01 ... 09 or all.")
    run(keys, args.extra)
```

<div dir="rtl" markdown="1">

- **303** — `description=__doc__` تعرض التوثيق في `--help`؛ و `RawDescriptionHelpFormatter` تحافظ على فواصل أسطره.
- **304–306** — أرقام المجموعات، `--extra`، `--list`.
- **308–310** — `--list` أو لم تُعطَ مجموعة ← اعرض الجدول وتوقّف.
- **311** — `all` ← كل المجموعات؛ وإلا `"3"` ← `"03"` (‏`zfill(2)` تضيف صفرًا في البداية).
- **312–314** — أرقام غير معروفة ← توقّف برسالة.
- **315** — ابدأ.

## الأسطر 318–319

</div>

```python
if __name__ == "__main__":
    main()
```

<div dir="rtl" markdown="1">

- **318–319** — شغّل `main()` عند التشغيل المباشر.

---

## الخلاصة
- دالة لكل موقع تبني قائمة `Item`؛ أما `download()` و `unpack()` فمشتركتان.
- آمن لإعادة التشغيل: الملفات المكتملة تُتخطى، وملفات `.part` تُستكمل بـ HTTP ‏`Range`، والملفات المضغوطة تُفك مرة واحدة (ملف علامة).
- حمايات أضفناها بعد مشاكل حقيقية: https لـ KERAAL، رفض صفحات HTML بدل الملفات، تجاهل مخلفات Mac،
  مجلد لكل ملف مضغوط، وفك ملفات zip الداخلية.

</div>

---

<div dir="rtl" markdown="1">

*هذا الشرح مطابق للكود بتاريخ 2026-10-17.*

</div>
